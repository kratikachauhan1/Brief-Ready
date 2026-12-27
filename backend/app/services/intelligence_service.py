from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import date, datetime
from typing import Dict, List, Optional, Tuple

import httpx
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.db.base import utc_now
from app.models.communication import (
    CommunicationAuditLog,
    CommunicationChangeAlert,
)
from app.models.evidence import EvidenceReference
from app.models.project import Project
from app.models.project_management import Commitment, Milestone, Task
from app.models.requirement import Requirement
from app.models.requirement_history import RequirementHistory
from app.models.source import Source
from app.models.transcript_suggestion import TranscriptSuggestion
from app.schemas.communication import (
    ChangeAlertDecisionRequest,
    ChangeAlertResponse,
    ChangeDetectionRunResponse,
)
from app.schemas.extraction import AnalysisResultSummary
from app.schemas.transcript import (
    GeminiTranscriptExtractionOutput,
    SimilarTaskMatch,
)
from app.services import ai_extraction, workspace_service

logger = logging.getLogger(__name__)

_STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "will", "should", "need",
    "needs", "have", "has", "been", "into", "also", "want", "please", "let", "lets",
    "make", "sure", "about", "would", "could", "can", "are", "was", "were", "your",
    "our", "their", "them", "they", "you", "not", "yes", "but", "all", "new", "add",
    "build", "create", "update", "send", "share", "client", "project", "meeting",
}

_DATE_PATTERNS = [
    re.compile(r"\b(\d{4}-\d{2}-\d{2})\b"),
    re.compile(
        r"\b(\d{1,2})\s+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
        r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
        r"(?:\s+(\d{4}))?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
        r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
        r"\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b",
        re.IGNORECASE,
    ),
]
_MONTH_MAP = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if len(w) >= 3 and w not in _STOP_WORDS}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def _extract_date_mentions(text: str) -> List[Tuple[str, Optional[date]]]:
    """Extract normalized date mentions (label, optional parsed date) from prose."""
    found: List[Tuple[str, Optional[date]]] = []
    seen: set[str] = set()
    ref_year = date.today().year

    for m in _DATE_PATTERNS[0].finditer(text):
        iso = m.group(1)
        if iso in seen:
            continue
        seen.add(iso)
        try:
            d = date.fromisoformat(iso)
            found.append((iso, d))
        except ValueError:
            pass

    for m in _DATE_PATTERNS[1].finditer(text):
        day = int(m.group(1))
        mon = _MONTH_MAP.get(m.group(2)[:3].lower())
        yr = int(m.group(3)) if m.group(3) else ref_year
        if mon:
            try:
                d = date(yr, mon, day)
                lbl = m.group(0).strip()
                if d.isoformat() not in seen:
                    seen.add(d.isoformat())
                    found.append((lbl, d))
            except ValueError:
                pass

    for m in _DATE_PATTERNS[2].finditer(text):
        mon = _MONTH_MAP.get(m.group(1)[:3].lower())
        day = int(m.group(2))
        yr = int(m.group(3)) if m.group(3) else ref_year
        if mon:
            try:
                d = date(yr, mon, day)
                lbl = m.group(0).strip()
                if d.isoformat() not in seen:
                    seen.add(d.isoformat())
                    found.append((lbl, d))
            except ValueError:
                pass

    return found


def parse_flexible_date(text: Optional[str]) -> Optional[date]:
    if not text:
        return None
    mentions = _extract_date_mentions(text)
    for _, d in mentions:
        if d is not None:
            return d
    return None


def find_similar_tasks(
    db: Session,
    project_id: int,
    title: str,
    description: str = "",
    threshold: float = 0.45,
) -> List[SimilarTaskMatch]:
    """Detect existing tasks that overlap substantially with a proposed task (duplicate prevention)."""
    tasks = list(
        db.scalars(
            select(Task).where(Task.project_id == project_id).order_by(Task.id.desc())
        ).all()
    )
    cand_title_tokens = _tokens(title)
    cand_all_tokens = cand_title_tokens | _tokens(description)
    matches: List[SimilarTaskMatch] = []
    for t in tasks:
        t_title_tokens = _tokens(t.title)
        t_all_tokens = t_title_tokens | _tokens(t.description or "")
        sim_title = _jaccard(cand_title_tokens, t_title_tokens)
        sim_all = _jaccard(cand_all_tokens, t_all_tokens)
        exact = title.strip().lower() == t.title.strip().lower()
        score = 1.0 if exact else max(sim_title, sim_all * 0.9)
        if score >= threshold:
            matches.append(
                SimilarTaskMatch(
                    task_id=t.id,
                    title=t.title,
                    status=t.status,
                    due_date=t.due_date,
                    similarity=round(score, 2),
                )
            )
    matches.sort(key=lambda x: x.similarity, reverse=True)
    return matches[:5]


def log_audit(
    db: Session,
    *,
    workspace_id: int,
    project_id: int,
    entity_type: str,
    action: str,
    entity_id: Optional[int] = None,
    source_id: Optional[int] = None,
    alert_id: Optional[int] = None,
    suggestion_id: Optional[int] = None,
    previous_value: Optional[str] = None,
    new_value: Optional[str] = None,
    note: Optional[str] = None,
    actor_name: str = "Workspace Owner",
) -> CommunicationAuditLog:
    row = CommunicationAuditLog(
        workspace_id=workspace_id,
        project_id=project_id,
        source_id=source_id,
        alert_id=alert_id,
        suggestion_id=suggestion_id,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        previous_value=previous_value,
        new_value=new_value,
        note=note,
        actor_name=(actor_name or "Workspace Owner")[:150],
    )
    db.add(row)
    return row


# --- AI Intelligence Extraction (Audio + WhatsApp + Transcripts) ---


def _build_intelligence_prompt(
    project: Project,
    source: Source,
    approved_reqs: List[Requirement],
    mode: str,
) -> str:
    approved_block = "\n".join(
        f"- [{r.code or r.id}] {r.title}: {r.description}" for r in approved_reqs[:25]
    ) or "None yet."

    if mode == "whatsapp":
        mode_guidance = (
            "This is an imported WhatsApp conversation between freelancer and client. "
            "Carefully distinguish between casual DISCUSSION, tentative SUGGESTIONS, direct INSTRUCTIONS, "
            "and CONFIRMED DECISIONS. Do NOT treat every client message as an approved requirement! "
            "Preserve the exact date and time label in `source_date_label` (e.g. '12/01/2026, 10:30 am')."
        )
    elif mode == "audio_recording":
        mode_guidance = (
            "This is a transcribed audio recording of a client call. "
            "Explicitly separate client promises (`client_promise`), freelancer promises (`freelancer_promise`), "
            "deadlines, decisions, tasks/action items, requirements, and changes in project expectations (`scope_change`)."
        )
    else:
        mode_guidance = "This is a client meeting transcript."

    return f"""You are a senior project intelligence analyst for BriefReady.
{mode_guidance}

PROJECT CONTEXT:
- Project Name: {project.name}
- Project Type: {project.project_type}
- Target End Date: {project.target_end_date.isoformat() if project.target_end_date else "Not set"}
- Source Title: {source.title}
- Source Type: {source.source_type}
- Participants: {source.participants or "Unknown"}

EXISTING APPROVED REQUIREMENTS (compare for scope changes or conflicts):
{approved_block}

EXTRACT ITEMS INTO THESE EXACT `suggestion_type` VALUES:
- "requirement": concrete client requirement
- "decision": confirmed project decision
- "instruction": direct instruction from client
- "deliverable": tangible deliverable to produce
- "action_item": concrete task / action item
- "commitment": general shared commitment
- "client_promise": something the client explicitly promised to provide or do
- "freelancer_promise": something the freelancer explicitly promised to deliver or do
- "deadline": explicit due date, launch date, or schedule change
- "scope_change": change, addition, modification, or removal relative to existing approved scope
- "unresolved_question": open ambiguity needing clarification

CLASSIFICATION (required for every item):
- "confirmed_decision": explicitly agreed or confirmed by both parties / clearly stated final decision
- "instruction": explicit directive from client
- "suggestion": idea, "maybe", "we could", brainstorming — NOT yet approved
- "discussion": informational context or open debate without decision
- "unspecified": when unclear

STRICT RULES:
1. Never invent facts, quotes, speakers, timestamps, or dates.
2. `exact_quotation` MUST be a verbatim substring from the SOURCE TEXT below.
3. Extract `speaker`, `timestamp` (e.g. '02:14' or '10:30 am'), and `source_date_label` (if date exists) verbatim.
4. Set `owner_party` to "freelancer", "client", "shared", or "unspecified".
5. Set `due_date_text` ONLY if a deadline was explicitly stated.
6. Set `confidence_score` between 0.0 and 1.0.

Return ONLY valid JSON:
{{
  "suggestions": [
    {{
      "suggestion_type": "requirement | decision | instruction | deliverable | action_item | commitment | client_promise | freelancer_promise | deadline | scope_change | unresolved_question",
      "classification": "confirmed_decision | instruction | suggestion | discussion | unspecified",
      "title": "Short title",
      "description": "Clear grounded description",
      "priority": "low | medium | high | urgent",
      "owner_party": "freelancer | client | shared | unspecified",
      "due_date_text": "Explicit deadline or null",
      "exact_quotation": "Verbatim quote from source",
      "speaker": "Speaker/sender name or null",
      "timestamp": "Timestamp label or null",
      "source_date_label": "Date/time label or null",
      "confidence_score": 0.9,
      "rationale": "Why extracted and why this classification applies"
    }}
  ]
}}

SOURCE TEXT:
\"\"\"
{source.raw_content}
\"\"\"
"""


def extract_intelligence_for_source(
    db: Session,
    source_id: int,
    *,
    mode: str = "transcript",
    http_client: Optional[httpx.Client] = None,
) -> AnalysisResultSummary:
    """Run Gemini AI extraction for audio transcripts or WhatsApp chats into pending suggestions."""
    ws = workspace_service.get_current_workspace(db)
    row = db.execute(
        select(Source, Project)
        .join(Project, Source.project_id == Project.id)
        .where(
            Source.id == source_id,
            workspace_service.project_workspace_filter(Project, ws.id),
        )
    ).first()
    if not row:
        raise ValueError(f"Source {source_id} not found.")
    source, project = row[0], row[1]

    api_key = ai_extraction.settings.gemini_api_key
    model = ai_extraction.settings.gemini_model or "gemini-3.5-flash-lite"
    if not api_key:
        return AnalysisResultSummary(
            status="skipped",
            model=model,
            extracted_count=0,
            verified_evidence_count=0,
            unverified_evidence_count=0,
            message=(
                "GEMINI_API_KEY is not configured. Original communication was saved securely; "
                "deterministic scope-change and conflict checks can still run."
            ),
        )

    approved_reqs = list(
        db.scalars(
            select(Requirement).where(
                Requirement.project_id == project.id,
                Requirement.approval_status == "approved",
            )
        ).all()
    )
    prompt = _build_intelligence_prompt(project, source, approved_reqs, mode=mode)
    try:
        raw_json = ai_extraction._call_gemini_raw_json(
            prompt=prompt,
            api_key=api_key,
            model=model,
            http_client=http_client,
        )
        validated = GeminiTranscriptExtractionOutput.model_validate(raw_json)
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

    # Preserve previously decided suggestions; prevent duplicates
    existing_decided = list(
        db.scalars(
            select(TranscriptSuggestion).where(
                TranscriptSuggestion.source_id == source.id,
                TranscriptSuggestion.approval_status.in_(("approved", "dismissed")),
            )
        ).all()
    )
    decided_keys = {
        (s.suggestion_type, s.title.strip().lower(), (s.exact_quotation or "").strip().lower())
        for s in existing_decided
    }
    db.execute(
        delete(TranscriptSuggestion).where(
            TranscriptSuggestion.source_id == source.id,
            TranscriptSuggestion.approval_status == "pending",
        )
    )
    db.flush()

    verified_count = 0
    unverified_count = 0
    created_count = 0
    for item in validated.suggestions:
        key = (
            item.suggestion_type,
            item.title.strip().lower(),
            (item.exact_quotation or "").strip().lower(),
        )
        if key in decided_keys:
            continue

        excerpt, start_off, end_off, is_verified = ai_extraction.verify_quotation_in_source(
            item.exact_quotation,
            source.raw_content,
            status="STATED",
        )
        if is_verified:
            verified_count += 1
        else:
            unverified_count += 1

        rationale = (item.rationale or "").strip()
        if not is_verified and item.exact_quotation:
            rationale = f"{rationale} [Evidence warning: exact quote not found verbatim in source.]".strip()

        db.add(
            TranscriptSuggestion(
                workspace_id=ws.id,
                project_id=project.id,
                source_id=source.id,
                suggestion_type=item.suggestion_type,
                title=item.title.strip()[:250],
                description=item.description.strip(),
                priority=item.priority,
                owner_party=item.owner_party,
                due_date_text=item.due_date_text.strip()[:120] if item.due_date_text else None,
                exact_quotation=excerpt or item.exact_quotation,
                speaker=item.speaker.strip()[:150] if item.speaker else None,
                timestamp_label=item.timestamp.strip()[:60] if item.timestamp else None,
                source_date_label=item.source_date_label.strip()[:80] if item.source_date_label else None,
                classification=item.classification,
                start_offset=start_off,
                end_offset=end_off,
                is_verified=is_verified,
                confidence_score=round(float(item.confidence_score), 3),
                rationale=rationale or None,
                approval_status="pending",
            )
        )
        created_count += 1

    log_audit(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        source_id=source.id,
        entity_type=mode,
        entity_id=source.id,
        action="ai_extracted",
        new_value=f"{created_count} suggestion(s) ({verified_count} verified)",
        actor_name="ai_extractor",
    )
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=source.client_id or project.client_id,
        entity_type=mode,
        entity_id=source.id,
        action="extracted",
        summary=f"Extracted {created_count} pending item(s) from '{source.title}' ({verified_count} verified).",
    )
    db.commit()

    return AnalysisResultSummary(
        status="completed",
        model=model,
        extracted_count=created_count,
        verified_evidence_count=verified_count,
        unverified_evidence_count=unverified_count,
        message=(
            f"Extracted {created_count} pending item(s) for review "
            f"({verified_count} verified quote(s)). No approved project records were modified."
        ),
    )


# --- Scope Change & Conflict Detection ---


class _GeminiAlertItem(BaseModel):
    alert_kind: str = "scope_change"  # scope_change | conflict
    change_category: str = "modified_requirement"
    severity: str = "medium"
    title: str
    summary: str
    reason: str
    impact_assessment: Optional[str] = None
    existing_entity_type: Optional[str] = None  # requirement | project | task | milestone | commitment
    existing_entity_id: Optional[int] = None
    existing_statement: Optional[str] = None
    new_source_id: Optional[int] = None
    new_statement: str
    new_quote: Optional[str] = None
    new_speaker: Optional[str] = None
    new_date_label: Optional[str] = None
    confidence_score: float = Field(default=0.75, ge=0.0, le=1.0)


class _GeminiAlertOutput(BaseModel):
    alerts: List[_GeminiAlertItem] = Field(default_factory=list)


_ADDITION_CUES = (
    "also add", "add a ", "add an ", "additional ", "extra ", "new feature",
    "let's also", "lets also", "include a ", "include an ", "in addition",
    "expand scope", "need to add", "want to add", "plus a ", "plus ",
)
_REMOVAL_CUES = (
    "remove ", "drop ", "don't need", "do not need", "skip ", "exclude ",
    "no longer need", "cancel ", "cut ", "take out",
)
_MODIFY_CUES = (
    "change ", "instead of", "replace ", "switch to", "move from", "push to",
    "extend ", "delay ", "postpone", "moved to", "update the", "reschedule",
    "actually,", "actually ", "revision", "revise",
)


def _fingerprint(parts: List[str]) -> str:
    joined = "|".join(re.sub(r"\s+", " ", (p or "").strip().lower()) for p in parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def _parse_source_line(line: str) -> Tuple[Optional[str], Optional[str], str]:
    """Extract (date_or_ts, speaker, text) from normalized '[ts] speaker: text' lines."""
    m = re.match(r"^\[([^\]]+)\]\s*([^:\n]{1,120}):\s*(.+)$", line.strip())
    if m:
        return m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
    m2 = re.match(r"^\[([^\]]+)\]\s*(.+)$", line.strip())
    if m2:
        return m2.group(1).strip(), None, m2.group(2).strip()
    return None, None, line.strip()


def _run_heuristic_detection(
    db: Session,
    project: Project,
    approved_reqs: List[Requirement],
    tasks: List[Task],
    milestones: List[Milestone],
    sources: List[Source],
) -> List[dict]:
    """Deterministic fallback detecting deadline conflicts, scope additions, removals, and modifications."""
    candidates: List[dict] = []
    evidence_by_req: Dict[int, EvidenceReference] = {}
    for req in approved_reqs:
        if req.evidence_references:
            evidence_by_req[req.id] = req.evidence_references[0]

    for src in sources:
        lines = [ln.strip() for ln in (src.raw_content or "").split("\n") if ln.strip()]
        # Skip pure system lines
        for line in lines:
            if "[System]:" in line:
                continue
            date_lbl, speaker, body = _parse_source_line(line)
            low = body.lower()
            if len(body) < 12:
                continue

            # 1. Check for deadline conflicts against project target_end_date, tasks, milestones, and approved reqs
            date_mentions = _extract_date_mentions(body)
            is_deadline_line = any(
                kw in low
                for kw in (
                    "deliver", "delivery", "deadline", "launch", "due", "handover",
                    "go live", "ship", "target date", "final date", "complete by",
                    "finish by", "submit by",
                )
            )
            if date_mentions and is_deadline_line:
                for raw_lbl, parsed_dt in date_mentions:
                    if not parsed_dt:
                        continue
                    # Compare with project target_end_date
                    if project.target_end_date and parsed_dt != project.target_end_date:
                        # Skip if this exact source line simply matches an earlier baseline
                        candidates.append(
                            {
                                "alert_kind": "conflict",
                                "change_category": "deadline_change",
                                "severity": "high",
                                "title": f"Deadline conflict: {parsed_dt.isoformat()} vs target {project.target_end_date.isoformat()}",
                                "summary": (
                                    f"New communication mentions {raw_lbl} ({parsed_dt.isoformat()}), "
                                    f"which differs from the approved project target date {project.target_end_date.isoformat()}."
                                ),
                                "reason": "Detected a different delivery/deadline date than the project's current target end date.",
                                "impact_assessment": "May shift project schedule, milestones, and client delivery expectations.",
                                "existing_entity_type": "project",
                                "existing_entity_id": project.id,
                                "existing_statement": f"Project target end date: {project.target_end_date.isoformat()}",
                                "existing_source_id": None,
                                "existing_quote": None,
                                "existing_speaker": None,
                                "existing_date_label": project.target_end_date.isoformat(),
                                "new_source_id": src.id,
                                "new_statement": body[:500],
                                "new_quote": body[:500],
                                "new_speaker": speaker,
                                "new_date_label": date_lbl,
                                "confidence_score": 0.82,
                                "detection_method": "heuristic",
                                "fingerprint": _fingerprint(["proj_deadline", str(project.id), parsed_dt.isoformat(), str(src.id)]),
                                "resolved_date_text": parsed_dt.isoformat(),
                            }
                        )
                    # Compare with approved requirement date mentions
                    for req in approved_reqs:
                        if req.source_id == src.id:
                            continue
                        req_dates = _extract_date_mentions(f"{req.title} {req.description}")
                        for req_lbl, req_dt in req_dates:
                            if req_dt and req_dt != parsed_dt:
                                ev = evidence_by_req.get(req.id)
                                candidates.append(
                                    {
                                        "alert_kind": "conflict",
                                        "change_category": "deadline_change",
                                        "severity": "high",
                                        "title": f"Conflicting date for '{req.title[:60]}'",
                                        "summary": (
                                            f"Approved requirement states {req_lbl} ({req_dt.isoformat()}), "
                                            f"while '{src.title}' mentions {raw_lbl} ({parsed_dt.isoformat()})."
                                        ),
                                        "reason": "Two communication sources contain different dates for delivery/timeline.",
                                        "impact_assessment": "Risk of missed deadline or misaligned client expectation.",
                                        "existing_entity_type": "requirement",
                                        "existing_entity_id": req.id,
                                        "existing_statement": f"{req.title}: {req.description}",
                                        "existing_source_id": req.source_id,
                                        "existing_quote": ev.excerpt if ev else None,
                                        "existing_speaker": ev.speaker if ev else None,
                                        "existing_date_label": ev.timestamp_label if ev else req_lbl,
                                        "new_source_id": src.id,
                                        "new_statement": body[:500],
                                        "new_quote": body[:500],
                                        "new_speaker": speaker,
                                        "new_date_label": date_lbl,
                                        "confidence_score": 0.85,
                                        "detection_method": "heuristic",
                                        "fingerprint": _fingerprint(["req_deadline", str(req.id), parsed_dt.isoformat(), str(src.id)]),
                                        "resolved_date_text": parsed_dt.isoformat(),
                                    }
                                )
                    # Compare with tasks that have due_date and overlapping tokens
                    body_toks = _tokens(body)
                    for t in tasks:
                        if not t.due_date or t.due_date == parsed_dt or t.source_id == src.id:
                            continue
                        if len(body_toks & _tokens(t.title)) >= 1:
                            candidates.append(
                                {
                                    "alert_kind": "conflict",
                                    "change_category": "deadline_change",
                                    "severity": "medium",
                                    "title": f"Task deadline conflict: '{t.title[:60]}'",
                                    "summary": (
                                        f"Task '{t.title}' is due {t.due_date.isoformat()}, "
                                        f"but '{src.title}' mentions {raw_lbl} ({parsed_dt.isoformat()})."
                                    ),
                                    "reason": "Overlapping task topic references a different due date.",
                                    "impact_assessment": "Task schedule may need confirmation with the client.",
                                    "existing_entity_type": "task",
                                    "existing_entity_id": t.id,
                                    "existing_statement": f"{t.title} (due {t.due_date.isoformat()})",
                                    "existing_source_id": t.source_id,
                                    "existing_quote": t.origin_quote,
                                    "existing_speaker": t.origin_speaker,
                                    "existing_date_label": t.due_date.isoformat(),
                                    "new_source_id": src.id,
                                    "new_statement": body[:500],
                                    "new_quote": body[:500],
                                    "new_speaker": speaker,
                                    "new_date_label": date_lbl,
                                    "confidence_score": 0.72,
                                    "detection_method": "heuristic",
                                    "fingerprint": _fingerprint(["task_deadline", str(t.id), parsed_dt.isoformat(), str(src.id)]),
                                    "resolved_date_text": parsed_dt.isoformat(),
                                }
                            )

            # 2. Detect explicit scope additions (e.g., "also add a blog section and 3 additional pages")
            has_addition = any(cue in low for cue in _ADDITION_CUES)
            has_removal = any(cue in low for cue in _REMOVAL_CUES)
            has_modify = any(cue in low for cue in _MODIFY_CUES)
            if has_addition or has_removal or has_modify:
                body_toks = _tokens(body)
                best_req: Optional[Requirement] = None
                best_overlap = 0.0
                for req in approved_reqs:
                    if req.source_id == src.id:
                        continue
                    ov = _jaccard(body_toks, _tokens(f"{req.title} {req.description}"))
                    shared = len(body_toks & _tokens(f"{req.title} {req.description}"))
                    if shared >= 1 and ov >= best_overlap:
                        best_overlap = ov
                        best_req = req

                if has_removal and best_req is not None:
                    ev = evidence_by_req.get(best_req.id)
                    candidates.append(
                        {
                            "alert_kind": "scope_change",
                            "change_category": "removed_requirement",
                            "severity": "high",
                            "title": f"Possible removal of '{best_req.title[:60]}'",
                            "summary": f"'{src.title}' suggests removing or dropping work related to '{best_req.title}'.",
                            "reason": "Removal cue detected alongside keywords matching an approved requirement.",
                            "impact_assessment": "Potential scope reduction; confirm before deleting approved deliverables.",
                            "existing_entity_type": "requirement",
                            "existing_entity_id": best_req.id,
                            "existing_statement": f"{best_req.title}: {best_req.description}",
                            "existing_source_id": best_req.source_id,
                            "existing_quote": ev.excerpt if ev else None,
                            "existing_speaker": ev.speaker if ev else None,
                            "existing_date_label": ev.timestamp_label if ev else None,
                            "new_source_id": src.id,
                            "new_statement": body[:500],
                            "new_quote": body[:500],
                            "new_speaker": speaker,
                            "new_date_label": date_lbl,
                            "confidence_score": 0.72,
                            "detection_method": "heuristic",
                            "fingerprint": _fingerprint(["remove", str(best_req.id), str(src.id), body[:80]]),
                        }
                    )
                elif has_modify and best_req is not None:
                    ev = evidence_by_req.get(best_req.id)
                    candidates.append(
                        {
                            "alert_kind": "conflict",
                            "change_category": "modified_requirement",
                            "severity": "medium",
                            "title": f"Possible change to '{best_req.title[:60]}'",
                            "summary": f"'{src.title}' may modify previously approved requirement '{best_req.title}'.",
                            "reason": "Modification cue detected referencing an already-approved requirement.",
                            "impact_assessment": "Review side-by-side to avoid working against outdated specifications.",
                            "existing_entity_type": "requirement",
                            "existing_entity_id": best_req.id,
                            "existing_statement": f"{best_req.title}: {best_req.description}",
                            "existing_source_id": best_req.source_id,
                            "existing_quote": ev.excerpt if ev else None,
                            "existing_speaker": ev.speaker if ev else None,
                            "existing_date_label": ev.timestamp_label if ev else None,
                            "new_source_id": src.id,
                            "new_statement": body[:500],
                            "new_quote": body[:500],
                            "new_speaker": speaker,
                            "new_date_label": date_lbl,
                            "confidence_score": 0.70,
                            "detection_method": "heuristic",
                            "fingerprint": _fingerprint(["modify", str(best_req.id), str(src.id), body[:80]]),
                        }
                    )
                elif has_addition:
                    ev = evidence_by_req.get(best_req.id) if best_req else None
                    # Avoid noisy single-word matches when no approved reqs exist at all
                    if best_req is not None or any(
                        kw in low for kw in ("also add", "additional pages", "additional feature", "new feature", "let's also add", "lets also add")
                    ):
                        candidates.append(
                            {
                                "alert_kind": "scope_change",
                                "change_category": "new_requirement",
                                "severity": "medium",
                                "title": f"Possible scope addition from '{src.title[:50]}'",
                                "summary": f"New communication appears to expand project scope beyond approved items.",
                                "reason": "Detected scope-expansion phrasing (e.g., 'also add', 'additional', 'new feature').",
                                "impact_assessment": "May increase effort, cost, or timeline — confirm approval and pricing impact.",
                                "existing_entity_type": "requirement" if best_req else None,
                                "existing_entity_id": best_req.id if best_req else None,
                                "existing_statement": f"{best_req.title}: {best_req.description}" if best_req else "Current approved baseline scope",
                                "existing_source_id": best_req.source_id if best_req else None,
                                "existing_quote": ev.excerpt if ev else None,
                                "existing_speaker": ev.speaker if ev else None,
                                "existing_date_label": ev.timestamp_label if ev else None,
                                "new_source_id": src.id,
                                "new_statement": body[:500],
                                "new_quote": body[:500],
                                "new_speaker": speaker,
                                "new_date_label": date_lbl,
                                "confidence_score": 0.68,
                                "detection_method": "heuristic",
                                "fingerprint": _fingerprint(["add", str(src.id), body[:100]]),
                            }
                        )

    return candidates


def _run_gemini_change_detection(
    project: Project,
    approved_reqs: List[Requirement],
    tasks: List[Task],
    commitments: List[Commitment],
    sources: List[Source],
    http_client: Optional[httpx.Client] = None,
) -> Optional[List[dict]]:
    api_key = ai_extraction.settings.gemini_api_key
    if not api_key or not sources:
        return None
    model = ai_extraction.settings.gemini_model or "gemini-3.5-flash-lite"

    req_lines = "\n".join(
        f"- REQ id={r.id} source_id={r.source_id}: {r.title} — {r.description}" for r in approved_reqs[:30]
    ) or "None."
    task_lines = "\n".join(
        f"- TASK id={t.id} due={t.due_date}: {t.title}" for t in tasks[:25]
    ) or "None."
    cm_lines = "\n".join(
        f"- COMMITMENT id={c.id} kind={c.kind} due={c.due_date}: {c.title}" for c in commitments[:20]
    ) or "None."
    src_blocks = "\n\n".join(
        f"[SOURCE id={s.id} type={s.source_type} title={s.title}]\n{(s.raw_content or '')[:3500]}"
        for s in sources[:8]
    )

    prompt = f"""You are a scope-change and conflict analyst for BriefReady.
Compare the EXISTING APPROVED BASELINE against the COMMUNICATION SOURCES below.
Identify ONLY genuine possible scope changes or conflicting instructions/dates.
Do NOT classify casual small talk or already-approved items as scope changes.

PROJECT: {project.name} (target_end_date: {project.target_end_date.isoformat() if project.target_end_date else "Not set"})

APPROVED REQUIREMENTS:
{req_lines}

EXISTING TASKS:
{task_lines}

COMMITMENTS & DECISIONS:
{cm_lines}

COMMUNICATION SOURCES:
{src_blocks}

Return ONLY valid JSON:
{{
  "alerts": [
    {{
      "alert_kind": "scope_change | conflict",
      "change_category": "new_requirement | modified_requirement | removed_requirement | conflicting_instruction | deadline_change | deliverable_change | commitment_change",
      "severity": "low | medium | high",
      "title": "Short clear title",
      "summary": "Plain-language summary of what changed or conflicts",
      "reason": "Why this was flagged",
      "impact_assessment": "Impact on scope, timeline, or deliverables",
      "existing_entity_type": "requirement | project | task | milestone | commitment | null",
      "existing_entity_id": 123,
      "existing_statement": "Previously approved statement",
      "new_source_id": 456,
      "new_statement": "New instruction or statement",
      "new_quote": "Verbatim quote from the source",
      "new_speaker": "Speaker name or null",
      "new_date_label": "Date/time label or null",
      "confidence_score": 0.85
    }}
  ]
}}
"""
    try:
        raw = ai_extraction._call_gemini_raw_json(
            prompt=prompt, api_key=api_key, model=model, http_client=http_client
        )
        parsed = _GeminiAlertOutput.model_validate(raw)
    except Exception as exc:
        logger.warning("Gemini scope-change detection failed, using heuristic fallback: %s", exc)
        return None

    results: List[dict] = []
    valid_source_ids = {s.id for s in sources}
    for item in parsed.alerts:
        if item.new_source_id and item.new_source_id not in valid_source_ids:
            continue
        results.append(
            {
                "alert_kind": item.alert_kind if item.alert_kind in {"scope_change", "conflict"} else "scope_change",
                "change_category": item.change_category,
                "severity": item.severity if item.severity in {"low", "medium", "high"} else "medium",
                "title": item.title[:250],
                "summary": item.summary,
                "reason": item.reason,
                "impact_assessment": item.impact_assessment,
                "existing_entity_type": item.existing_entity_type,
                "existing_entity_id": item.existing_entity_id,
                "existing_statement": item.existing_statement,
                "existing_source_id": None,
                "existing_quote": None,
                "existing_speaker": None,
                "existing_date_label": None,
                "new_source_id": item.new_source_id,
                "new_statement": item.new_statement,
                "new_quote": item.new_quote,
                "new_speaker": item.new_speaker,
                "new_date_label": item.new_date_label,
                "confidence_score": round(float(item.confidence_score), 3),
                "detection_method": "gemini",
                "fingerprint": _fingerprint([
                    item.alert_kind,
                    item.change_category,
                    str(item.existing_entity_id or ""),
                    str(item.new_source_id or ""),
                    item.new_statement[:100],
                ]),
                "resolved_date_text": (
                    parse_flexible_date(item.new_statement).isoformat()
                    if item.change_category == "deadline_change" and parse_flexible_date(item.new_statement)
                    else None
                ),
            }
        )
    return results


def _enrich_alert_responses(db: Session, alerts: List[CommunicationChangeAlert]) -> List[ChangeAlertResponse]:
    if not alerts:
        return []
    sids = {a.existing_source_id for a in alerts if a.existing_source_id} | {
        a.new_source_id for a in alerts if a.new_source_id
    }
    src_map: Dict[int, Source] = {}
    if sids:
        for s in db.scalars(select(Source).where(Source.id.in_(sids))).all():
            src_map[s.id] = s

    out: List[ChangeAlertResponse] = []
    for a in alerts:
        resp = ChangeAlertResponse.model_validate(a)
        if a.existing_source_id and a.existing_source_id in src_map:
            resp.existing_source_title = src_map[a.existing_source_id].title
            resp.existing_source_type = src_map[a.existing_source_id].source_type
        if a.new_source_id and a.new_source_id in src_map:
            resp.new_source_title = src_map[a.new_source_id].title
            resp.new_source_type = src_map[a.new_source_id].source_type
        out.append(resp)
    return out


def list_change_alerts(
    db: Session,
    project_id: int,
    *,
    alert_kind: Optional[str] = None,
    status: Optional[str] = None,
) -> List[ChangeAlertResponse]:
    ws = workspace_service.get_current_workspace(db)
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            workspace_service.project_workspace_filter(Project, ws.id),
        )
    )
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    stmt = (
        select(CommunicationChangeAlert)
        .where(
            CommunicationChangeAlert.project_id == project.id,
            CommunicationChangeAlert.workspace_id == ws.id,
        )
        .order_by(CommunicationChangeAlert.created_at.desc(), CommunicationChangeAlert.id.desc())
    )
    if alert_kind and alert_kind != "all":
        stmt = stmt.where(CommunicationChangeAlert.alert_kind == alert_kind)
    if status and status != "all":
        stmt = stmt.where(CommunicationChangeAlert.status == status)
    return _enrich_alert_responses(db, list(db.scalars(stmt).all()))


def detect_changes_for_project(
    db: Session,
    project_id: int,
    *,
    focus_source_id: Optional[int] = None,
    http_client: Optional[httpx.Client] = None,
) -> ChangeDetectionRunResponse:
    """Compare project communications against approved requirements, tasks, and deadlines."""
    ws = workspace_service.get_current_workspace(db)
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            workspace_service.project_workspace_filter(Project, ws.id),
        )
    )
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    approved_reqs = list(
        db.scalars(
            select(Requirement)
            .options(selectinload(Requirement.evidence_references))
            .where(
                Requirement.project_id == project.id,
                Requirement.approval_status == "approved",
            )
        ).all()
    )
    tasks = list(db.scalars(select(Task).where(Task.project_id == project.id)).all())
    milestones = list(db.scalars(select(Milestone).where(Milestone.project_id == project.id)).all())
    commitments = list(db.scalars(select(Commitment).where(Commitment.project_id == project.id)).all())

    src_stmt = select(Source).where(Source.project_id == project.id).order_by(Source.created_at.asc())
    if focus_source_id is not None:
        src_stmt = src_stmt.where(Source.id == focus_source_id)
    sources = list(db.scalars(src_stmt).all())

    if not sources:
        pending = list_change_alerts(db, project.id, status="pending")
        return ChangeDetectionRunResponse(
            project_id=project.id,
            detection_method="none",
            alerts_created=0,
            alerts_total_pending=len(pending),
            message="No communication sources found yet to analyze.",
            alerts=pending,
        )

    method = "heuristic"
    candidates = _run_gemini_change_detection(
        project, approved_reqs, tasks, commitments, sources, http_client=http_client
    )
    if candidates is not None:
        method = "gemini"
        # Also include deterministic deadline checks to guarantee exact date mismatches are never missed
        heur = _run_heuristic_detection(db, project, approved_reqs, tasks, milestones, sources)
        deadline_heur = [c for c in heur if c["change_category"] == "deadline_change"]
        candidates.extend(deadline_heur)
    else:
        candidates = _run_heuristic_detection(db, project, approved_reqs, tasks, milestones, sources)

    existing_fps = set(
        db.scalars(
            select(CommunicationChangeAlert.fingerprint).where(
                CommunicationChangeAlert.project_id == project.id
            )
        ).all()
    )

    created = 0
    for c in candidates:
        fp = c["fingerprint"]
        if fp in existing_fps:
            continue
        existing_fps.add(fp)
        db.add(
            CommunicationChangeAlert(
                workspace_id=ws.id,
                project_id=project.id,
                alert_kind=c["alert_kind"],
                change_category=c["change_category"],
                severity=c["severity"],
                title=c["title"],
                summary=c["summary"],
                reason=c["reason"],
                impact_assessment=c.get("impact_assessment"),
                existing_entity_type=c.get("existing_entity_type"),
                existing_entity_id=c.get("existing_entity_id"),
                existing_statement=c.get("existing_statement"),
                existing_source_id=c.get("existing_source_id"),
                existing_quote=c.get("existing_quote"),
                existing_speaker=c.get("existing_speaker"),
                existing_date_label=c.get("existing_date_label"),
                new_source_id=c.get("new_source_id"),
                new_statement=c["new_statement"],
                new_quote=c.get("new_quote"),
                new_speaker=c.get("new_speaker"),
                new_date_label=c.get("new_date_label"),
                confidence_score=c.get("confidence_score"),
                detection_method=c["detection_method"],
                fingerprint=fp,
                resolved_date_text=c.get("resolved_date_text"),
                status="pending",
            )
        )
        created += 1

    if created > 0:
        workspace_service.log_activity(
            db,
            workspace_id=ws.id,
            project_id=project.id,
            client_id=project.client_id,
            entity_type="change_alert",
            action="detected",
            summary=f"Detected {created} potential scope change(s) or conflict(s) for review ({method}).",
        )
    db.commit()

    all_pending = list_change_alerts(db, project.id, status="pending")
    return ChangeDetectionRunResponse(
        project_id=project.id,
        detection_method=method,
        alerts_created=created,
        alerts_total_pending=len(all_pending),
        message=(
            f"Found {created} new item(s) requiring review ({len(all_pending)} total pending). "
            "Approved scope and deadlines were NOT modified automatically."
        ),
        alerts=all_pending,
    )


def decide_change_alert(
    db: Session,
    project_id: int,
    alert_id: int,
    payload: ChangeAlertDecisionRequest,
) -> ChangeAlertResponse:
    """Human approval/edit/rejection of a detected scope change or conflict with full audit trail."""
    ws = workspace_service.get_current_workspace(db)
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            workspace_service.project_workspace_filter(Project, ws.id),
        )
    )
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    alert = db.scalar(
        select(CommunicationChangeAlert).where(
            CommunicationChangeAlert.id == alert_id,
            CommunicationChangeAlert.project_id == project.id,
            CommunicationChangeAlert.workspace_id == ws.id,
        )
    )
    if not alert:
        raise ValueError(f"Change alert {alert_id} not found.")

    actor = payload.actor_name.strip() or "Workspace Owner"
    note = (payload.resolution_note or "").strip() or None
    now = utc_now()

    if payload.action == "reject":
        alert.status = "rejected"
        alert.resolution_note = note or "Rejected without changing approved project records."
        alert.resolved_by = actor
        alert.resolved_at = now
        alert.updated_at = now

        log_audit(
            db,
            workspace_id=ws.id,
            project_id=project.id,
            source_id=alert.new_source_id,
            alert_id=alert.id,
            entity_type="change_alert",
            entity_id=alert.id,
            action="rejected",
            previous_value=alert.existing_statement,
            new_value=None,
            note=alert.resolution_note,
            actor_name=actor,
        )
        workspace_service.log_activity(
            db,
            workspace_id=ws.id,
            project_id=project.id,
            client_id=project.client_id,
            entity_type="change_alert",
            entity_id=alert.id,
            action="rejected",
            summary=f"Rejected suggested change '{alert.title}'.",
            actor_name=actor,
        )
        db.commit()
        db.refresh(alert)
        return _enrich_alert_responses(db, [alert])[0]

    # approve or edit_approve
    if payload.choice == "keep_existing":
        final_value = alert.existing_statement or alert.new_statement
        applied_type = alert.existing_entity_type
        applied_id = alert.existing_entity_id
        prev_val = alert.existing_statement
        alert.status = "approved"
        alert.resolved_value = final_value
        alert.resolution_note = note or "Kept existing approved information after conflict review."
        alert.resolved_by = actor
        alert.resolved_at = now
        alert.applied_entity_type = applied_type
        alert.applied_entity_id = applied_id
        log_audit(
            db,
            workspace_id=ws.id,
            project_id=project.id,
            source_id=alert.new_source_id,
            alert_id=alert.id,
            entity_type=applied_type or "change_alert",
            entity_id=applied_id or alert.id,
            action="conflict_kept_existing",
            previous_value=prev_val,
            new_value=final_value,
            note=alert.resolution_note,
            actor_name=actor,
        )
        db.commit()
        db.refresh(alert)
        return _enrich_alert_responses(db, [alert])[0]

    final_value = (
        payload.resolved_value.strip()
        if payload.action == "edit_approve" and payload.resolved_value and payload.resolved_value.strip()
        else (payload.resolved_value.strip() if payload.resolved_value and payload.resolved_value.strip() else alert.new_statement)
    )
    resolved_date = parse_flexible_date(payload.resolved_date_text or alert.resolved_date_text or final_value)
    prev_value = alert.existing_statement
    applied_type: Optional[str] = None
    applied_id: Optional[int] = None

    if alert.change_category == "deadline_change" and alert.existing_entity_type == "project" and resolved_date:
        prev_value = project.target_end_date.isoformat() if project.target_end_date else None
        project.target_end_date = resolved_date
        project.updated_at = now
        applied_type, applied_id = "project", project.id

    elif alert.change_category == "deadline_change" and alert.existing_entity_type == "task" and alert.existing_entity_id and resolved_date:
        task = db.get(Task, alert.existing_entity_id)
        if task and task.project_id == project.id:
            prev_value = task.due_date.isoformat() if task.due_date else None
            task.due_date = resolved_date
            task.notes = f"{task.notes or ''}\n[Approved date update {now.date().isoformat()}]: {note or alert.summary}".strip()
            task.updated_at = now
            applied_type, applied_id = "task", task.id

    elif alert.existing_entity_type == "requirement" and alert.existing_entity_id and alert.change_category in (
        "modified_requirement", "removed_requirement", "deadline_change", "conflicting_instruction", "deliverable_change"
    ):
        req = db.get(Requirement, alert.existing_entity_id)
        if req and req.project_id == project.id:
            prev_value = req.description
            if not req.previous_statement:
                req.previous_statement = req.description
            if alert.change_category == "removed_requirement":
                req.polarity = "exclusion"
                req.description = final_value
                req.status = "STATED"
            else:
                req.description = final_value
                req.status = "STATED"
                req.conflict_resolved = True
                req.has_conflict = False
            req.conflict_resolution_note = note or f"Updated via approved change alert #{alert.id}."
            req.updated_at = now
            db.add(
                RequirementHistory(
                    requirement_id=req.id,
                    change_type="approved_scope_change",
                    previous_status=req.status,
                    new_status="STATED",
                    previous_description=prev_value,
                    new_description=final_value,
                    note=note or alert.summary,
                    changed_by=actor,
                )
            )
            if alert.new_source_id and alert.new_quote:
                db.add(
                    EvidenceReference(
                        requirement_id=req.id,
                        source_id=alert.new_source_id,
                        excerpt=alert.new_quote,
                        speaker=alert.new_speaker,
                        timestamp_label=alert.new_date_label,
                        is_verified=True,
                    )
                )
            applied_type, applied_id = "requirement", req.id
    else:
        # New requirement / scope addition -> create approved Requirement with evidence!
        req = Requirement(
            project_id=project.id,
            source_id=alert.new_source_id,
            code=f"SC-{alert.id:03d}",
            title=alert.title[:250],
            description=final_value,
            category="functional",
            priority="high" if alert.severity == "high" else "medium",
            status="STATED",
            confidence_score=alert.confidence_score,
            explanation=note or alert.reason,
            actor_type="client_request",
            polarity="requirement",
            approval_status="approved",
            is_missing_info=False,
            has_conflict=False,
        )
        db.add(req)
        db.flush()
        if alert.new_source_id and alert.new_quote:
            db.add(
                EvidenceReference(
                    requirement_id=req.id,
                    source_id=alert.new_source_id,
                    excerpt=alert.new_quote,
                    speaker=alert.new_speaker,
                    timestamp_label=alert.new_date_label,
                    is_verified=True,
                )
            )
        db.add(
            RequirementHistory(
                requirement_id=req.id,
                change_type="scope_addition_approved",
                previous_status=None,
                new_status="STATED",
                previous_description=None,
                new_description=final_value,
                note=note or f"Approved from scope change alert #{alert.id}.",
                changed_by=actor,
            )
        )
        applied_type, applied_id = "requirement", req.id

    alert.status = "edited_approved" if payload.action == "edit_approve" else "approved"
    alert.resolved_value = final_value
    alert.resolved_date_text = resolved_date.isoformat() if resolved_date else payload.resolved_date_text
    alert.resolution_note = note or "Approved and applied to project."
    alert.resolved_by = actor
    alert.resolved_at = now
    alert.applied_entity_type = applied_type
    alert.applied_entity_id = applied_id
    alert.updated_at = now
    project.updated_at = now

    log_audit(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        source_id=alert.new_source_id,
        alert_id=alert.id,
        entity_type=applied_type or "change_alert",
        entity_id=applied_id or alert.id,
        action=alert.status,
        previous_value=prev_value,
        new_value=final_value,
        note=alert.resolution_note,
        actor_name=actor,
    )
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type=applied_type or "change_alert",
        entity_id=applied_id or alert.id,
        action=alert.status,
        summary=f"Approved change '{alert.title}' and updated {applied_type or 'project'}.",
        actor_name=actor,
    )
    db.commit()
    db.refresh(alert)
    return _enrich_alert_responses(db, [alert])[0]


def list_audit_logs(db: Session, project_id: int, limit: int = 100) -> List[CommunicationAuditLog]:
    ws = workspace_service.get_current_workspace(db)
    return list(
        db.scalars(
            select(CommunicationAuditLog)
            .where(
                CommunicationAuditLog.project_id == project_id,
                CommunicationAuditLog.workspace_id == ws.id,
            )
            .order_by(CommunicationAuditLog.created_at.desc(), CommunicationAuditLog.id.desc())
            .limit(limit)
        ).all()
    )
