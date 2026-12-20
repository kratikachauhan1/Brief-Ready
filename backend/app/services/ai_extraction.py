import json
import re
from typing import Dict, List, Optional, Tuple

import httpx
from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.base import utc_now
from app.models.evidence import EvidenceReference
from app.models.project import Project
from app.models.requirement import Requirement
from app.models.requirement_history import RequirementHistory
from app.models.source import Source
from app.schemas.extraction import (
    AnalysisResultSummary,
    ExtractedRequirementItem,
    GeminiExtractionOutput,
)

PROJECT_CHECKLISTS: Dict[str, List[str]] = {
    "Web Application": [
        "User authentication, roles, and access control",
        "Core user workflows and functional features",
        "Data model, storage, and export/reporting needs",
        "Responsive UI/UX and browser support",
        "Third-party integrations and APIs",
        "Security, privacy, and compliance constraints",
        "Timeline, milestones, and launch criteria",
    ],
    "Mobile App": [
        "Target platforms (iOS, Android, cross-platform)",
        "Authentication and user onboarding",
        "Core mobile screens and offline behavior",
        "Push notifications and device permissions",
        "Backend API synchronization",
        "App Store / Play Store release requirements",
    ],
    "SaaS Platform": [
        "Multi-tenancy and organization/workspace model",
        "Authentication, SSO, and RBAC permissions",
        "Subscription billing, plans, and usage limits",
        "Core SaaS workflows and admin dashboard",
        "Audit logging, security, and SLA/uptime targets",
        "Integrations, webhooks, and API access",
    ],
    "AI / Data Product": [
        "Data sources, ingestion formats, and volume",
        "AI/ML model behavior, accuracy, and latency targets",
        "Human-in-the-loop review and verification rules",
        "Data privacy, PII handling, and retention",
        "Evaluation metrics and fallback behavior",
    ],
    "E-commerce": [
        "Authentication",
        "Product catalogue",
        "Categories",
        "Search",
        "Shopping cart",
        "Checkout",
        "Payment gateway",
        "Shipping",
        "Order management",
        "Admin dashboard",
        "Product management",
        "Security",
        "Responsive design",
        "Budget",
        "Delivery timeline",
    ],
    "API / Backend Service": [
        "API endpoints, protocols, and payload schemas",
        "Authentication, rate limiting, and authorization",
        "Database persistence and data retention",
        "Error handling, observability, and SLAs",
        "Deployment environment and scaling targets",
    ],
    "Internal Tool": [
        "Internal user roles and SSO/directory auth",
        "Core operational workflows and data entry",
        "Existing internal systems/databases to integrate",
        "Audit trail and approval workflows",
    ],
    "UI/UX Redesign": [
        "Target user journeys and pain points",
        "Brand guidelines, design system, and accessibility",
        "Responsive breakpoints and device priorities",
        "Scope exclusions (what must not change)",
    ],
    "Other": [
        "Primary goals and target users",
        "Core functional scope and exclusions",
        "Non-functional constraints (security, performance, budget, timeline)",
        "External dependencies and integrations",
    ],
}


def get_project_checklist_items(
    project_type: str, checklist_json: Optional[str] = None
) -> List[dict]:
    """Return configured checklist items for a project, defaulting to project_type."""
    if checklist_json:
        try:
            parsed = json.loads(checklist_json)
            if isinstance(parsed, list) and parsed:
                return [
                    {
                        "field": str(item.get("field", "")).strip(),
                        "enabled": bool(item.get("enabled", True)),
                        "required": bool(item.get("required", True)),
                    }
                    for item in parsed
                    if str(item.get("field", "")).strip()
                ]
        except Exception:
            pass

    defaults = PROJECT_CHECKLISTS.get(project_type, PROJECT_CHECKLISTS["Other"])
    return [{"field": field, "enabled": True, "required": True} for field in defaults]


def get_project_checklist(
    project_type: str, checklist_json: Optional[str] = None
) -> List[str]:
    return [
        item["field"]
        for item in get_project_checklist_items(project_type, checklist_json)
        if item["enabled"]
    ]


def verify_quotation_in_source(
    quotation: Optional[str],
    raw_content: str,
    status: str,
) -> Tuple[str, Optional[int], Optional[int], bool]:
    """Verify that an AI-provided quotation exists verbatim in the source text."""
    if status == "MISSING":
        return "Absent from source (checklist gap)", None, None, True

    if not quotation or not quotation.strip():
        return "", None, None, False

    quote = quotation.strip()

    # 1. Exact substring match
    idx = raw_content.find(quote)
    if idx != -1:
        return quote, idx, idx + len(quote), True

    # 2. Case-insensitive exact match
    lower_idx = raw_content.lower().find(quote.lower())
    if lower_idx != -1:
        matched = raw_content[lower_idx : lower_idx + len(quote)]
        return matched, lower_idx, lower_idx + len(quote), True

    # 3. Whitespace-normalized match (handles line-wrapping differences)
    norm_quote = re.sub(r"\s+", " ", quote).strip()
    if norm_quote and len(norm_quote) >= 8:
        pattern = re.escape(norm_quote).replace(r"\ ", r"\s+")
        match = re.search(pattern, raw_content, flags=re.IGNORECASE)
        if match:
            return match.group(0), match.start(), match.end(), True

    return quote, None, None, False


def _build_gemini_prompt(project: Project, source: Source) -> str:
    checklist = get_project_checklist(project.project_type, project.checklist_json)
    checklist_bullets = "\n".join(f"- {item}" for item in checklist)

    return f"""You are a senior requirements analyst for BriefReady.
Analyze the following client conversation/transcript and extract atomic, evidence-backed requirements.

PROJECT CONTEXT:
- Project Name: {project.name}
- Project Type: {project.project_type}
- Project Description: {project.description or "N/A"}
- Source Title: {source.title}
- Source Type: {source.source_type}
- Participants: {source.participants or "Unknown"}

SELECTED PROJECT CHECKLIST (for evaluating MISSING items):
{checklist_bullets}

STRICT RULES:
1. Extract atomic requirements — one clear concern per item. Do NOT invent requirements that are not supported by the text or checklist.
2. Classify each item's `status` as EXACTLY ONE of:
   - "STATED": Explicitly mentioned and defined in the source.
   - "UNCLEAR": Mentioned in the source, but ambiguous, incomplete, or lacking concrete acceptance criteria.
   - "MISSING": Absent from the source even though it is part of the Selected Project Checklist above.
   - "CONFLICT": Contradictory statements exist in the source (or a later statement contradicts an earlier one without clear resolution).
3. Handle nuance explicitly:
   - Explicit exclusions & negations (e.g., "we do NOT want X", "exclude Y"): set `polarity` to "exclusion" or "negation" and explain what is excluded.
   - Later corrections (e.g., "actually, let's change X to Y"): set `polarity` to "correction" and explain what superseded what (or mark "CONFLICT" if unresolved).
   - Separate developer/team commitments from client requests using `actor_type`:
     - "client_request" (requested by client/stakeholder)
     - "developer_commitment" (promised or proposed by developer/agency/engineer)
     - "shared_constraint" (agreed timeline/budget/compliance constraint)
     - "unspecified" (e.g. for MISSING checklist items)
4. For every non-MISSING item, `exact_quotation` MUST be an exact, verbatim substring copied from the SOURCE TEXT below. For MISSING items, set `exact_quotation` to null.
5. Extract `speaker` and `timestamp` if present in the source text (e.g., "[00:02:15] Sarah: ..."), otherwise null.
6. Provide `confidence_score` between 0.0 and 1.0, and a concise `explanation`.

Return ONLY valid JSON matching this exact structure:
{{
  "requirements": [
    {{
      "requirement_id": "REQ-001",
      "title": "Short requirement title",
      "description": "Atomic requirement or gap description",
      "category": "functional | non_functional | security | integration | constraint | scope_exclusion",
      "priority": "high | medium | low",
      "status": "STATED | UNCLEAR | MISSING | CONFLICT",
      "confidence_score": 0.92,
      "explanation": "Why this status, actor_type, and polarity apply",
      "actor_type": "client_request | developer_commitment | shared_constraint | unspecified",
      "polarity": "requirement | exclusion | negation | correction",
      "checklist_field": "Matching checklist field name or null",
      "previous_statement": "Earlier statement if corrected or contradicted, else null",
      "exact_quotation": "Verbatim quote from source text or null for MISSING",
      "speaker": "Speaker name or null",
      "timestamp": "Timestamp label or null"
    }}
  ]
}}

SOURCE TEXT:
\"\"\"
{source.raw_content}
\"\"\"
"""


def _strip_json_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _call_gemini_api(
    prompt: str,
    api_key: str,
    model: str,
    http_client: Optional[httpx.Client] = None,
) -> GeminiExtractionOutput:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }

    own_client = http_client is None
    client = http_client or httpx.Client(timeout=60.0)
    try:
        response = client.post(
            url,
            params={"key": api_key},
            json=payload,
            headers={"Content-Type": "application/json"},
        )
    finally:
        if own_client:
            client.close()

    if response.status_code >= 400:
        detail = response.text[:300]
        raise RuntimeError(f"Gemini API error ({response.status_code}): {detail}")

    data = response.json()
    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini API returned no candidates.")

    parts = candidates[0].get("content", {}).get("parts") or []
    text_chunks = [part.get("text", "") for part in parts if "text" in part]
    raw_json = _strip_json_fences("".join(text_chunks))
    if not raw_json:
        raise RuntimeError("Gemini API returned an empty response.")

    parsed = json.loads(raw_json)
    return GeminiExtractionOutput.model_validate(parsed)


def _persist_extracted_requirements(
    db: Session,
    project: Project,
    source: Source,
    items: List[ExtractedRequirementItem],
) -> Tuple[int, int, int]:
    # Replace prior AI-extracted requirements for this specific source on re-analysis.
    db.execute(
        delete(Requirement).where(
            Requirement.project_id == project.id,
            Requirement.source_id == source.id,
        )
    )
    db.flush()

    verified_count = 0
    unverified_count = 0

    for idx, item in enumerate(items, start=1):
        code = item.requirement_id.strip() or f"REQ-{idx:03d}"
        excerpt, start_off, end_off, is_verified = verify_quotation_in_source(
            item.exact_quotation,
            source.raw_content,
            item.status,
        )

        explanation = item.explanation.strip()
        if item.status != "MISSING" and not is_verified:
            unverified_count += 1
            explanation = (
                f"{explanation} [Evidence verification warning: exact quotation "
                f"was not found verbatim in source text.]"
            )
        else:
            verified_count += 1

        req = Requirement(
            project_id=project.id,
            source_id=source.id,
            code=code,
            title=item.title.strip()[:250],
            description=item.description.strip(),
            category=item.category.strip()[:50] or "functional",
            priority=item.priority.strip()[:30] or "medium",
            status=item.status,
            confidence_score=round(float(item.confidence_score), 3),
            explanation=explanation,
            actor_type=item.actor_type,
            polarity=item.polarity,
            checklist_field=item.checklist_field.strip() if item.checklist_field else None,
            previous_statement=item.previous_statement.strip()
            if item.previous_statement
            else None,
            approval_status="pending",
            is_missing_info=item.status in ("MISSING", "UNCLEAR"),
            has_conflict=item.status == "CONFLICT",
        )
        db.add(req)
        db.flush()

        if item.previous_statement and item.previous_statement.strip():
            db.add(
                RequirementHistory(
                    requirement_id=req.id,
                    change_type="ai_detected_revision",
                    previous_status=None,
                    new_status=item.status,
                    previous_description=item.previous_statement.strip(),
                    new_description=item.description.strip(),
                    note=f"Detected {item.polarity} in source '{source.title}'.",
                    changed_by="ai_extractor",
                )
            )

        if excerpt:
            evidence = EvidenceReference(
                requirement_id=req.id,
                source_id=source.id,
                excerpt=excerpt,
                speaker=item.speaker.strip() if item.speaker else None,
                timestamp_label=item.timestamp.strip() if item.timestamp else None,
                start_offset=start_off,
                end_offset=end_off,
                is_verified=is_verified,
            )
            db.add(evidence)

    project.updated_at = utc_now()
    if project.status in ("draft", "source_added") and items:
        project.status = "in_review"
    db.commit()

    return len(items), verified_count, unverified_count


def analyze_source(
    db: Session,
    project_id: int,
    source_id: int,
    http_client: Optional[httpx.Client] = None,
) -> AnalysisResultSummary:
    """Run Gemini AI extraction, Pydantic validation, quote verification, and SQLite persistence."""
    project = db.get(Project, project_id)
    source = db.scalar(
        select(Source).where(Source.id == source_id, Source.project_id == project_id)
    )
    if not project or not source:
        raise ValueError(f"Source {source_id} not found for project {project_id}.")

    api_key = settings.gemini_api_key
    model = settings.gemini_model or "gemini-3.5-flash-lite"

    if not api_key:
        return AnalysisResultSummary(
            status="skipped",
            model=model,
            extracted_count=0,
            verified_evidence_count=0,
            unverified_evidence_count=0,
            message=(
                "GEMINI_API_KEY is not configured in backend/.env. "
                "Source was saved without AI extraction."
            ),
        )

    prompt = _build_gemini_prompt(project, source)
    try:
        validated = _call_gemini_api(
            prompt=prompt,
            api_key=api_key,
            model=model,
            http_client=http_client,
        )
        total, verified, unverified = _persist_extracted_requirements(
            db=db,
            project=project,
            source=source,
            items=validated.requirements,
        )
        return AnalysisResultSummary(
            status="completed",
            model=model,
            extracted_count=total,
            verified_evidence_count=verified,
            unverified_evidence_count=unverified,
            message=(
                f"Extracted {total} requirement(s) with {verified} verified "
                f"evidence reference(s)."
            ),
        )
    except (ValidationError, json.JSONDecodeError) as exc:
        return AnalysisResultSummary(
            status="failed",
            model=model,
            message=f"AI output failed schema validation: {exc}",
        )
    except Exception as exc:
        return AnalysisResultSummary(
            status="failed",
            model=model,
            message=str(exc),
        )
