from __future__ import annotations

import json
import re
from datetime import date
from typing import List, Optional

import httpx
from pydantic import ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.db.base import utc_now
from app.models.client import Client
from app.models.evidence import EvidenceReference
from app.models.project import Project
from app.models.project_management import Commitment, Task
from app.models.question import ClientQuestion
from app.models.requirement import Requirement
from app.models.requirement_history import RequirementHistory
from app.models.source import Source
from app.models.transcript_suggestion import TranscriptSuggestion
from app.schemas.extraction import AnalysisResultSummary
from app.schemas.transcript import (
    GeminiTranscriptExtractionOutput,
    ImportedTranscriptDetail,
    ImportedTranscriptSummary,
    SuggestionActionResponse,
    TranscriptSuggestionApproveRequest,
    TranscriptSuggestionResponse,
    TranscriptSuggestionUpdateRequest,
)
from app.services import ai_extraction, intelligence_service, transcript_parser, workspace_service

_ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")


def _build_transcript_prompt(project: Project, source: Source) -> str:
    return f"""You are a senior project analyst for BriefReady.
Analyze the following client meeting transcript and extract actionable, evidence-backed suggestions.

PROJECT CONTEXT:
- Project Name: {project.name}
- Project Type: {project.project_type}
- Meeting Title: {source.meeting_title or source.title}
- Meeting Date: {source.meeting_date or "Unknown"}
- Participants / Speakers: {source.participants or "Unknown"}

EXTRACT ITEMS INTO THESE EXACT `suggestion_type` VALUES:
- "requirement": functional, design, technical, or scope requirement explicitly requested or clarified
- "decision": concrete choice or agreement made during the meeting
- "deliverable": tangible asset/output to be delivered (e.g., mockup, prototype, repo, report)
- "action_item": concrete task someone needs to complete
- "commitment": explicit promise made by freelancer/agency or client
- "deadline": explicit due date, launch date, or time constraint stated in the transcript (NEVER invent deadlines)
- "unresolved_question": open question, ambiguity, or missing info needing client clarification

STRICT RULES:
1. Never fabricate requirements, statements, speakers, timestamps, or deadlines.
2. For every item, `exact_quotation` MUST be an exact, verbatim substring copied from the TRANSCRIPT below.
3. Extract `speaker` and `timestamp` when present in the transcript line (e.g. "[00:01:12] Priya: ..."), otherwise null.
4. Set `owner_party` to "freelancer", "client", "shared", or "unspecified".
5. Set `due_date_text` ONLY if a deadline was explicitly stated (e.g. "2026-12-30" or "by next Friday"), otherwise null.
6. Set `confidence_score` between 0.0 and 1.0.

Return ONLY valid JSON matching this structure:
{{
  "suggestions": [
    {{
      "suggestion_type": "requirement | decision | deliverable | action_item | commitment | deadline | unresolved_question",
      "title": "Short title",
      "description": "Clear, concise summary grounded in the transcript",
      "priority": "low | medium | high | urgent",
      "owner_party": "freelancer | client | shared | unspecified",
      "due_date_text": "Explicit deadline or null",
      "exact_quotation": "Verbatim quote from transcript",
      "speaker": "Speaker name or null",
      "timestamp": "Timestamp label or null",
      "confidence_score": 0.9,
      "rationale": "Why this item matters"
    }}
  ]
}}

TRANSCRIPT:
\"\"\"
{source.raw_content}
\"\"\"
"""


def _parse_optional_iso_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    m = _ISO_DATE_RE.search(value)
    if not m:
        return None
    try:
        return date.fromisoformat(m.group(1))
    except ValueError:
        return None


def _parse_speakers(speakers_json: Optional[str]) -> List[str]:
    if not speakers_json:
        return []
    try:
        parsed = json.loads(speakers_json)
        if isinstance(parsed, list):
            return [str(s) for s in parsed if str(s).strip()]
    except Exception:
        pass
    return []


def _get_source_with_context(
    db: Session, source_id: int, workspace_id: int
) -> tuple[Source, Project]:
    row = db.execute(
        select(Source, Project)
        .join(Project, Source.project_id == Project.id)
        .where(
            Source.id == source_id,
            workspace_service.project_workspace_filter(Project, workspace_id),
        )
    ).first()
    if not row:
        raise ValueError(f"Transcript source {source_id} not found.")
    return row[0], row[1]


def extract_suggestions_for_source(
    db: Session,
    source_id: int,
    http_client: Optional[httpx.Client] = None,
) -> AnalysisResultSummary:
    """Run existing Gemini REST helper on a transcript Source into pending suggestions only."""
    ws = workspace_service.get_current_workspace(db)
    source, project = _get_source_with_context(db, source_id, ws.id)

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
                "GEMINI_API_KEY is not configured on the backend server. "
                "Transcript was saved without AI extraction."
            ),
        )

    prompt = _build_transcript_prompt(project, source)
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

    # Non-destructive: only replace still-pending suggestions; preserve approved/dismissed.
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
            rationale = (
                f"{rationale} [Evidence warning: exact quote not found verbatim in transcript.]"
            ).strip()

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
                start_offset=start_off,
                end_offset=end_off,
                is_verified=is_verified,
                confidence_score=round(float(item.confidence_score), 3),
                rationale=rationale or None,
                approval_status="pending",
            )
        )
        created_count += 1

    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=source.client_id or project.client_id,
        entity_type="transcript",
        entity_id=source.id,
        action="extracted",
        summary=(
            f"Extracted {created_count} pending suggestion(s) from transcript '{source.title}' "
            f"({verified_count} verified quote(s))."
        ),
    )
    db.commit()

    return AnalysisResultSummary(
        status="completed",
        model=model,
        extracted_count=created_count,
        verified_evidence_count=verified_count,
        unverified_evidence_count=unverified_count,
        message=(
            f"Extracted {created_count} pending suggestion(s) for review "
            f"({verified_count} verified against original transcript). "
            "No tasks or requirements were changed yet."
        ),
    )


def import_transcript_file(
    db: Session,
    *,
    file_name: str,
    file_bytes: bytes,
    project_id: int,
    client_id: Optional[int] = None,
    meeting_title: Optional[str] = None,
    meeting_date: Optional[date] = None,
    meeting_ref: Optional[str] = None,
    title: Optional[str] = None,
    participants: Optional[str] = None,
    analyze: bool = True,
    file_format_override: Optional[str] = None,
    http_client: Optional[httpx.Client] = None,
) -> ImportedTranscriptDetail:
    """Parse, deduplicate, persist, and optionally run Gemini suggestion extraction."""
    ws = workspace_service.get_current_workspace(db)
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            workspace_service.project_workspace_filter(Project, ws.id),
        )
    )
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    resolved_client_id = client_id if client_id is not None else project.client_id
    if resolved_client_id is not None:
        client = db.scalar(
            select(Client).where(
                Client.id == resolved_client_id, Client.workspace_id == ws.id
            )
        )
        if not client:
            raise ValueError(f"Client {resolved_client_id} not found.")

    parsed = transcript_parser.parse_transcript_file(file_name=file_name, data=file_bytes)

    # Duplicate protection: same transcript content hash in the same project
    dup_hash = db.scalar(
        select(Source).where(
            Source.project_id == project.id,
            Source.content_hash == parsed.content_hash,
        )
    )
    if dup_hash is not None:
        raise FileExistsError(
            f"This transcript content has already been imported into '{project.name}' "
            f"as '{dup_hash.title}'."
        )

    clean_meeting_ref = meeting_ref.strip() if meeting_ref and meeting_ref.strip() else None
    external_ref = (
        f"meeting:{clean_meeting_ref}"
        if clean_meeting_ref
        else f"transcript:{parsed.content_hash[:24]}"
    )
    dup_ref = db.scalar(
        select(Source).where(
            Source.project_id == project.id,
            Source.external_ref == external_ref,
        )
    )
    if dup_ref is not None:
        raise FileExistsError(
            f"A transcript for this meeting reference ({clean_meeting_ref}) has already "
            f"been imported into '{project.name}'."
        )

    clean_title = (
        title.strip()
        if title and title.strip()
        else (meeting_title.strip() if meeting_title and meeting_title.strip() else parsed.file_name)
    )
    resolved_participants = (
        participants.strip()
        if participants and participants.strip()
        else (", ".join(parsed.speakers) if parsed.speakers else None)
    )

    source = Source(
        project_id=project.id,
        client_id=resolved_client_id,
        title=clean_title[:200],
        source_type="manual_transcript",
        participants=resolved_participants[:500] if resolved_participants else None,
        raw_content=parsed.normalized_text,
        original_content=parsed.original_text,
        external_ref=external_ref[:500],
        meeting_title=meeting_title.strip()[:250] if meeting_title and meeting_title.strip() else None,
        meeting_date=meeting_date,
        meeting_ref=clean_meeting_ref[:500] if clean_meeting_ref else None,
        file_name=parsed.file_name[:255] if not file_format_override else None,
        file_format=file_format_override or parsed.file_format,
        content_hash=parsed.content_hash,
        speakers_json=json.dumps(parsed.speakers) if parsed.speakers else None,
    )
    db.add(source)
    db.flush()

    project.updated_at = utc_now()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=resolved_client_id,
        entity_type="transcript",
        entity_id=source.id,
        action="imported",
        summary=(
            f"Imported {parsed.file_format.upper()} transcript '{source.title}' "
            f"({parsed.entry_count} line(s), {len(parsed.speakers)} speaker(s))."
        ),
    )
    db.commit()
    db.refresh(source)

    analysis: Optional[AnalysisResultSummary] = None
    if analyze:
        analysis = extract_suggestions_for_source(
            db, source.id, http_client=http_client
        )

    detail = get_transcript_detail(db, source.id)
    detail.analysis = analysis
    return detail


def _build_summary(
    source: Source,
    project: Project,
    client_name: Optional[str],
    counts: dict[str, int],
) -> ImportedTranscriptSummary:
    return ImportedTranscriptSummary(
        id=source.id,
        project_id=project.id,
        project_name=project.name,
        client_id=source.client_id or project.client_id,
        client_name=client_name,
        title=source.title,
        source_type=source.source_type,
        meeting_title=source.meeting_title,
        meeting_date=source.meeting_date,
        meeting_ref=source.meeting_ref,
        file_name=source.file_name,
        file_format=source.file_format,
        speakers=_parse_speakers(source.speakers_json),
        participants=source.participants,
        pending_count=counts.get("pending", 0),
        approved_count=counts.get("approved", 0),
        dismissed_count=counts.get("dismissed", 0),
        created_at=source.created_at,
    )


def list_imported_transcripts(
    db: Session,
    project_id: Optional[int] = None,
    client_id: Optional[int] = None,
) -> List[ImportedTranscriptSummary]:
    ws = workspace_service.get_current_workspace(db)
    stmt = (
        select(Source, Project, Client.name)
        .join(Project, Source.project_id == Project.id)
        .outerjoin(
            Client,
            func.coalesce(Source.client_id, Project.client_id) == Client.id,
        )
        .where(
            workspace_service.project_workspace_filter(Project, ws.id),
            Source.source_type.in_(("manual_transcript", "google_meet")),
        )
        .order_by(Source.created_at.desc(), Source.id.desc())
    )
    if project_id is not None:
        stmt = stmt.where(Source.project_id == project_id)
    if client_id is not None:
        stmt = stmt.where(
            (Source.client_id == client_id) | (Project.client_id == client_id)
        )

    rows = db.execute(stmt).all()
    if not rows:
        return []

    source_ids = [r[0].id for r in rows]
    count_rows = db.execute(
        select(
            TranscriptSuggestion.source_id,
            TranscriptSuggestion.approval_status,
            func.count(TranscriptSuggestion.id),
        )
        .where(TranscriptSuggestion.source_id.in_(source_ids))
        .group_by(TranscriptSuggestion.source_id, TranscriptSuggestion.approval_status)
    ).all()
    counts_by_source: dict[int, dict[str, int]] = {}
    for sid, st, cnt in count_rows:
        counts_by_source.setdefault(sid, {})[st] = cnt

    return [
        _build_summary(src, proj, cname, counts_by_source.get(src.id, {}))
        for src, proj, cname in rows
    ]


def get_transcript_detail(db: Session, source_id: int) -> ImportedTranscriptDetail:
    ws = workspace_service.get_current_workspace(db)
    source, project = _get_source_with_context(db, source_id, ws.id)
    eff_client_id = source.client_id or project.client_id
    client_name = None
    if eff_client_id is not None:
        client = db.get(Client, eff_client_id)
        client_name = client.name if client else None

    suggestions = list(
        db.scalars(
            select(TranscriptSuggestion)
            .where(TranscriptSuggestion.source_id == source.id)
            .order_by(TranscriptSuggestion.id.asc())
        ).all()
    )
    counts: dict[str, int] = {}
    for s in suggestions:
        counts[s.approval_status] = counts.get(s.approval_status, 0) + 1

    base = _build_summary(source, project, client_name, counts)
    return ImportedTranscriptDetail(
        **base.model_dump(),
        raw_content=source.raw_content,
        original_content=source.original_content,
        external_ref=source.external_ref,
        content_hash=source.content_hash,
        suggestions=[TranscriptSuggestionResponse.model_validate(s) for s in suggestions],
    )


def update_suggestion(
    db: Session,
    suggestion_id: int,
    payload: TranscriptSuggestionUpdateRequest,
) -> TranscriptSuggestionResponse:
    """Allow users to edit AI-extracted suggestions before approving them."""
    ws = workspace_service.get_current_workspace(db)
    sug = db.scalar(
        select(TranscriptSuggestion).where(
            TranscriptSuggestion.id == suggestion_id,
            TranscriptSuggestion.workspace_id == ws.id,
        )
    )
    if not sug:
        raise ValueError(f"Suggestion {suggestion_id} not found.")
    if sug.approval_status == "approved":
        raise ValueError("Cannot edit a suggestion that has already been approved.")

    prev = f"{sug.title}: {sug.description}"
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if isinstance(v, str):
            v = v.strip()
        setattr(sug, k, v)
    sug.edited_by_user = True

    intelligence_service.log_audit(
        db,
        workspace_id=ws.id,
        project_id=sug.project_id,
        source_id=sug.source_id,
        suggestion_id=sug.id,
        entity_type="transcript_suggestion",
        entity_id=sug.id,
        action="edited_before_approval",
        previous_value=prev,
        new_value=f"{sug.title}: {sug.description}",
        actor_name="Workspace Owner",
    )
    db.commit()
    db.refresh(sug)
    return TranscriptSuggestionResponse.model_validate(sug)


def approve_suggestion(
    db: Session,
    suggestion_id: int,
    payload: Optional[TranscriptSuggestionApproveRequest] = None,
) -> SuggestionActionResponse:
    """Explicitly approve a suggestion with duplicate-task prevention and full provenance."""
    ws = workspace_service.get_current_workspace(db)
    sug = db.scalar(
        select(TranscriptSuggestion).where(
            TranscriptSuggestion.id == suggestion_id,
            TranscriptSuggestion.workspace_id == ws.id,
        )
    )
    if not sug:
        raise ValueError(f"Suggestion {suggestion_id} not found.")

    if sug.approval_status == "approved":
        return SuggestionActionResponse(
            suggestion=TranscriptSuggestionResponse.model_validate(sug),
            created_entity_type=sug.applied_entity_type,
            created_entity_id=sug.applied_entity_id,
            message="Suggestion was already approved.",
        )

    project = db.get(Project, sug.project_id)
    source = db.get(Source, sug.source_id)
    if not project or not source:
        raise ValueError("Parent project or source no longer exists.")

    opts = payload or TranscriptSuggestionApproveRequest()
    actor = opts.actor_name.strip() or "Workspace Owner"
    parsed_due = intelligence_service.parse_flexible_date(sug.due_date_text) or _parse_optional_iso_date(sug.due_date_text)

    created_type: str
    created_id: int
    stype = sug.suggestion_type
    dup_matches = []

    if stype in ("requirement", "instruction", "scope_change"):
        req = Requirement(
            project_id=project.id,
            source_id=source.id,
            code=f"{'SC' if stype == 'scope_change' else 'TR'}-{sug.id:03d}",
            title=sug.title[:250],
            description=sug.description,
            category="functional",
            priority=sug.priority if sug.priority in {"low", "medium", "high"} else "high",
            status="STATED",
            confidence_score=sug.confidence_score,
            explanation=sug.rationale or f"Approved from '{source.title}'.",
            actor_type="client_request" if sug.owner_party == "client" else "shared_constraint",
            polarity="correction" if stype == "scope_change" else "requirement",
            approval_status="approved",
            is_missing_info=False,
            has_conflict=False,
        )
        db.add(req)
        db.flush()

        if sug.exact_quotation:
            db.add(
                EvidenceReference(
                    requirement_id=req.id,
                    source_id=source.id,
                    excerpt=sug.exact_quotation,
                    speaker=sug.speaker,
                    timestamp_label=sug.source_date_label or sug.timestamp_label,
                    start_offset=sug.start_offset,
                    end_offset=sug.end_offset,
                    is_verified=sug.is_verified,
                )
            )
        db.add(
            RequirementHistory(
                requirement_id=req.id,
                change_type="communication_suggestion_approved",
                previous_status=None,
                new_status="STATED",
                previous_description=None,
                new_description=req.description,
                note=f"Approved from {source.source_type} '{source.title}'.",
                changed_by=actor,
            )
        )
        created_type, created_id = "requirement", req.id

    elif stype in ("action_item", "deliverable", "deadline"):
        if opts.link_to_existing_task_id is not None:
            existing_task = db.scalar(
                select(Task).where(
                    Task.id == opts.link_to_existing_task_id,
                    Task.project_id == project.id,
                )
            )
            if not existing_task:
                raise ValueError(f"Existing task {opts.link_to_existing_task_id} not found in project.")
            note_add = f"\n[Linked evidence from '{source.title}']: \"{sug.exact_quotation or sug.description}\""
            if opts.update_existing_due_date and parsed_due:
                prev_due = existing_task.due_date.isoformat() if existing_task.due_date else "none"
                existing_task.due_date = parsed_due
                note_add += f" (Due date updated: {prev_due} -> {parsed_due.isoformat()})"
            existing_task.notes = f"{existing_task.notes or ''}{note_add}".strip()
            existing_task.updated_at = utc_now()
            sug.linked_task_id = existing_task.id
            created_type, created_id = "task", existing_task.id
        else:
            dup_matches = intelligence_service.find_similar_tasks(
                db, project.id, sug.title, sug.description
            )
            user = workspace_service.get_current_user(db)
            notes_parts = [f"Approved from '{source.title}' ({source.source_type})."]
            if sug.due_date_text:
                notes_parts.append(f"Stated deadline: {sug.due_date_text}")
            if sug.exact_quotation:
                notes_parts.append(f'Evidence: "{sug.exact_quotation}"')
            task = Task(
                workspace_id=ws.id,
                project_id=project.id,
                assignee_id=user.id,
                source_id=source.id,
                title=sug.title[:250],
                description=sug.description,
                status="not_started",
                priority=sug.priority if sug.priority in {"low", "medium", "high", "urgent"} else "medium",
                due_date=parsed_due,
                notes="\n".join(notes_parts),
                origin_type=source.source_type,
                origin_quote=sug.exact_quotation,
                origin_speaker=sug.speaker,
                origin_timestamp=sug.source_date_label or sug.timestamp_label,
                why_created=sug.rationale or f"Approved {stype.replace('_', ' ')} from '{source.title}'.",
            )
            db.add(task)
            db.flush()
            created_type, created_id = "task", task.id

    elif stype in ("decision", "commitment", "client_promise", "freelancer_promise"):
        if stype == "client_promise":
            party = "client"
        elif stype == "freelancer_promise":
            party = "freelancer"
        else:
            party = (
                sug.owner_party
                if sug.owner_party in {"freelancer", "client", "shared"}
                else "shared"
            )
        cm = Commitment(
            workspace_id=ws.id,
            project_id=project.id,
            kind="decision" if stype == "decision" else "commitment",
            party=party,
            title=sug.title[:250],
            description=sug.description,
            due_date=parsed_due,
            status="open",
            source_id=source.id,
        )
        db.add(cm)
        db.flush()
        created_type, created_id = cm.kind, cm.id

    else:  # unresolved_question
        q = ClientQuestion(
            project_id=project.id,
            question_text=sug.description if len(sug.description) > len(sug.title) else sug.title,
            rationale=sug.rationale or (f'Quote: "{sug.exact_quotation}"' if sug.exact_quotation else None),
            status="open",
        )
        db.add(q)
        db.flush()
        created_type, created_id = "question", q.id

    sug.approval_status = "approved"
    sug.applied_entity_type = created_type
    sug.applied_entity_id = created_id
    sug.reviewed_at = utc_now()
    project.updated_at = utc_now()

    intelligence_service.log_audit(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        source_id=source.id,
        suggestion_id=sug.id,
        entity_type=created_type,
        entity_id=created_id,
        action="linked_existing_task" if opts.link_to_existing_task_id else "approved_suggestion",
        new_value=f"{sug.title}",
        note=f"Approved {stype} from '{source.title}'.",
        actor_name=actor,
    )
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=source.client_id or project.client_id,
        entity_type=created_type,
        entity_id=created_id,
        action="approved_from_communication",
        summary=f"Approved {stype.replace('_', ' ')} '{sug.title}' into {created_type}.",
        actor_name=actor,
    )
    db.commit()
    db.refresh(sug)

    msg = (
        f"Linked evidence to existing task #{created_id}."
        if opts.link_to_existing_task_id
        else f"Approved and created {created_type} '{sug.title}'."
    )
    return SuggestionActionResponse(
        suggestion=TranscriptSuggestionResponse.model_validate(sug),
        created_entity_type=created_type,
        created_entity_id=created_id,
        duplicate_matches=dup_matches,
        message=msg,
    )


def dismiss_suggestion(db: Session, suggestion_id: int) -> SuggestionActionResponse:
    ws = workspace_service.get_current_workspace(db)
    sug = db.scalar(
        select(TranscriptSuggestion).where(
            TranscriptSuggestion.id == suggestion_id,
            TranscriptSuggestion.workspace_id == ws.id,
        )
    )
    if not sug:
        raise ValueError(f"Suggestion {suggestion_id} not found.")

    sug.approval_status = "dismissed"
    sug.reviewed_at = utc_now()
    intelligence_service.log_audit(
        db,
        workspace_id=ws.id,
        project_id=sug.project_id,
        source_id=sug.source_id,
        suggestion_id=sug.id,
        entity_type="transcript_suggestion",
        entity_id=sug.id,
        action="dismissed_suggestion",
        previous_value=sug.title,
        note="Dismissed without modifying project records.",
    )
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=sug.project_id,
        entity_type="transcript_suggestion",
        entity_id=sug.id,
        action="dismissed",
        summary=f"Dismissed suggestion '{sug.title}'.",
    )
    db.commit()
    db.refresh(sug)
    return SuggestionActionResponse(
        suggestion=TranscriptSuggestionResponse.model_validate(sug),
        message="Suggestion dismissed without modifying project records.",
    )
