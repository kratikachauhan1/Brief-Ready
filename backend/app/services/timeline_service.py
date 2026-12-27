from __future__ import annotations

import json
from datetime import timezone
from typing import Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.communication import (
    AudioRecording,
    CommunicationAuditLog,
    CommunicationChangeAlert,
    WhatsAppImport,
)
from app.models.meeting import Meeting
from app.models.project import Project
from app.models.project_management import Commitment, Task
from app.models.requirement import Requirement
from app.models.source import Source
from app.models.transcript_suggestion import TranscriptSuggestion
from app.schemas.communication import (
    ProjectIntelligenceOverview,
    TimelineLinkedItem,
    UnifiedTimelineEntry,
    WhatsAppMessageResponse,
)
from app.services import workspace_service


def _parse_list(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    try:
        v = json.loads(raw)
        return [str(x) for x in v if str(x).strip()] if isinstance(v, list) else []
    except Exception:
        return []


def _utc_sort_key(dt):
    if dt is None:
        return 0.0
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc).timestamp()
    return dt.timestamp()


def _collect_linked_items_for_source(
    source_id: int,
    sugs_by_src: Dict[int, List[TranscriptSuggestion]],
    reqs_by_src: Dict[int, List[Requirement]],
    cms_by_src: Dict[int, List[Commitment]],
    tasks_by_src: Dict[int, List[Task]],
    alerts_by_src: Dict[int, List[CommunicationChangeAlert]],
) -> tuple[List[TimelineLinkedItem], Dict[str, int]]:
    linked: List[TimelineLinkedItem] = []
    counts = {"pending": 0, "approved": 0, "rejected": 0}

    for s in sugs_by_src.get(source_id, []):
        st = "rejected" if s.approval_status == "dismissed" else s.approval_status
        counts[st] = counts.get(st, 0) + 1
        linked.append(
            TimelineLinkedItem(
                id=s.id,
                item_kind="suggestion",
                item_type=s.suggestion_type,
                title=s.title,
                description=s.description,
                speaker=s.speaker,
                timestamp_label=s.source_date_label or s.timestamp_label,
                quote=s.exact_quotation,
                approval_status=s.approval_status,
                classification=s.classification,
                due_date_text=s.due_date_text,
            )
        )
    for r in reqs_by_src.get(source_id, []):
        linked.append(
            TimelineLinkedItem(
                id=r.id,
                item_kind="requirement",
                item_type=r.status,
                title=r.title,
                description=r.description,
                approval_status=r.approval_status,
            )
        )
    for c in cms_by_src.get(source_id, []):
        linked.append(
            TimelineLinkedItem(
                id=c.id,
                item_kind="commitment",
                item_type=c.kind,
                title=c.title,
                description=c.description,
                speaker=c.party,
                approval_status="approved",
                due_date_text=c.due_date.isoformat() if c.due_date else None,
            )
        )
    for t in tasks_by_src.get(source_id, []):
        linked.append(
            TimelineLinkedItem(
                id=t.id,
                item_kind="task",
                item_type=t.status,
                title=t.title,
                description=t.description,
                speaker=t.origin_speaker,
                timestamp_label=t.origin_timestamp,
                quote=t.origin_quote,
                approval_status="approved",
                due_date_text=t.due_date.isoformat() if t.due_date else None,
            )
        )
    for a in alerts_by_src.get(source_id, []):
        if a.status == "pending":
            counts["pending"] = counts.get("pending", 0) + 1
        linked.append(
            TimelineLinkedItem(
                id=a.id,
                item_kind="change_alert",
                item_type=f"{a.alert_kind}:{a.change_category}",
                title=a.title,
                description=a.summary,
                speaker=a.new_speaker,
                timestamp_label=a.new_date_label,
                quote=a.new_quote,
                approval_status=a.status,
                due_date_text=a.resolved_date_text,
            )
        )
    return linked, counts


def get_unified_project_timeline(
    db: Session,
    project_id: int,
    *,
    kind: Optional[str] = None,
    search: Optional[str] = None,
    order: str = "desc",
) -> List[UnifiedTimelineEntry]:
    """Combine Meetings, Audio Recordings, WhatsApp Chats, and Sources into one linked timeline."""
    ws = workspace_service.get_current_workspace(db)
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            workspace_service.project_workspace_filter(Project, ws.id),
        )
    )
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    meetings = list(
        db.scalars(
            select(Meeting)
            .where(Meeting.project_id == project.id, Meeting.workspace_id == ws.id)
        ).all()
    )
    audios = list(
        db.scalars(
            select(AudioRecording)
            .where(AudioRecording.project_id == project.id, AudioRecording.workspace_id == ws.id)
        ).all()
    )
    whatsapps = list(
        db.scalars(
            select(WhatsAppImport)
            .options(selectinload(WhatsAppImport.messages))
            .where(WhatsAppImport.project_id == project.id, WhatsAppImport.workspace_id == ws.id)
        ).all()
    )
    sources = list(
        db.scalars(select(Source).where(Source.project_id == project.id)).all()
    )

    sugs_by_src: Dict[int, List[TranscriptSuggestion]] = {}
    for s in db.scalars(select(TranscriptSuggestion).where(TranscriptSuggestion.project_id == project.id)).all():
        sugs_by_src.setdefault(s.source_id, []).append(s)

    reqs_by_src: Dict[int, List[Requirement]] = {}
    for r in db.scalars(select(Requirement).where(Requirement.project_id == project.id, Requirement.source_id.is_not(None))).all():
        if r.source_id:
            reqs_by_src.setdefault(r.source_id, []).append(r)

    cms_by_src: Dict[int, List[Commitment]] = {}
    for c in db.scalars(select(Commitment).where(Commitment.project_id == project.id, Commitment.source_id.is_not(None))).all():
        if c.source_id:
            cms_by_src.setdefault(c.source_id, []).append(c)

    tasks_by_src: Dict[int, List[Task]] = {}
    for t in db.scalars(select(Task).where(Task.project_id == project.id, Task.source_id.is_not(None))).all():
        if t.source_id:
            tasks_by_src.setdefault(t.source_id, []).append(t)

    alerts_by_src: Dict[int, List[CommunicationChangeAlert]] = {}
    for a in db.scalars(
        select(CommunicationChangeAlert).where(
            CommunicationChangeAlert.project_id == project.id,
            CommunicationChangeAlert.new_source_id.is_not(None),
        )
    ).all():
        if a.new_source_id:
            alerts_by_src.setdefault(a.new_source_id, []).append(a)

    src_map = {s.id: s for s in sources}
    represented_source_ids: set[int] = set()
    entries: List[UnifiedTimelineEntry] = []

    # 1. Audio Recordings
    for rec in audios:
        if rec.source_id:
            represented_source_ids.add(rec.source_id)
        linked, summary_counts = (
            _collect_linked_items_for_source(
                rec.source_id, sugs_by_src, reqs_by_src, cms_by_src, tasks_by_src, alerts_by_src
            )
            if rec.source_id
            else ([], {"pending": 0, "approved": 0, "rejected": 0})
        )
        entries.append(
            UnifiedTimelineEntry(
                entry_id=f"audio:{rec.id}",
                entry_kind="audio_recording",
                source_id=rec.source_id,
                meeting_id=rec.meeting_id,
                audio_recording_id=rec.id,
                title=rec.title,
                subtitle=rec.description or f"{rec.file_format.upper()} recording ({rec.original_filename})",
                event_at=rec.created_at,
                speakers=_parse_list(rec.speakers_json),
                status=rec.status,
                approval_summary=summary_counts,
                raw_content=rec.transcript_text,
                audio_stream_url=f"/api/audio/{rec.id}/stream",
                audio_download_url=f"/api/audio/{rec.id}/download",
                duration_seconds=rec.duration_seconds,
                linked_items=linked,
            )
        )

    # 2. WhatsApp Chats
    for imp in whatsapps:
        if imp.source_id:
            represented_source_ids.add(imp.source_id)
        linked, summary_counts = (
            _collect_linked_items_for_source(
                imp.source_id, sugs_by_src, reqs_by_src, cms_by_src, tasks_by_src, alerts_by_src
            )
            if imp.source_id
            else ([], {"pending": 0, "approved": 0, "rejected": 0})
        )
        entries.append(
            UnifiedTimelineEntry(
                entry_id=f"whatsapp:{imp.id}",
                entry_kind="whatsapp_chat",
                source_id=imp.source_id,
                whatsapp_import_id=imp.id,
                title=imp.title,
                subtitle=imp.description or f"{imp.message_count} messages ({imp.original_filename})",
                event_at=imp.last_message_at or imp.created_at,
                speakers=_parse_list(imp.senders_json),
                status=imp.status,
                approval_summary=summary_counts,
                raw_content=src_map[imp.source_id].raw_content if imp.source_id in src_map else imp.original_content,
                message_count=imp.message_count,
                whatsapp_messages=[WhatsAppMessageResponse.model_validate(m) for m in imp.messages],
                linked_items=linked,
            )
        )

    # 3. Meetings
    for m in meetings:
        if m.source_id:
            represented_source_ids.add(m.source_id)
        linked, summary_counts = (
            _collect_linked_items_for_source(
                m.source_id, sugs_by_src, reqs_by_src, cms_by_src, tasks_by_src, alerts_by_src
            )
            if m.source_id
            else ([], {"pending": 0, "approved": 0, "rejected": 0})
        )
        src = src_map.get(m.source_id) if m.source_id else None
        entries.append(
            UnifiedTimelineEntry(
                entry_id=f"meeting:{m.id}",
                entry_kind="meeting",
                source_id=m.source_id,
                meeting_id=m.id,
                title=m.title,
                subtitle=m.description or f"Meeting · Transcription: {m.transcription_status}",
                event_at=m.start_time or m.created_at,
                speakers=_parse_list(src.speakers_json) if src else _parse_list(m.attendees_json),
                status=m.status,
                approval_summary=summary_counts,
                raw_content=src.raw_content if src else None,
                duration_seconds=float(m.duration_seconds) if m.duration_seconds else None,
                meet_link=m.meet_link,
                linked_items=linked,
            )
        )

    # 4. Standalone Sources (manual notes, emails, imported transcripts, Google Meet transcripts)
    for s in sources:
        if s.id in represented_source_ids:
            continue
        entry_kind = (
            "transcript"
            if s.source_type in {"manual_transcript", "google_meet"}
            else "manual_source"
        )
        linked, summary_counts = _collect_linked_items_for_source(
            s.id, sugs_by_src, reqs_by_src, cms_by_src, tasks_by_src, alerts_by_src
        )
        speakers = _parse_list(s.speakers_json)
        if not speakers and s.participants:
            speakers = [p.strip() for p in s.participants.split(",") if p.strip()]
        entries.append(
            UnifiedTimelineEntry(
                entry_id=f"source:{s.id}",
                entry_kind=entry_kind,
                source_id=s.id,
                title=s.title,
                subtitle=s.meeting_title or s.source_type.replace("_", " ").title(),
                event_at=s.created_at,
                speakers=speakers,
                status="saved",
                approval_summary=summary_counts,
                raw_content=s.raw_content,
                linked_items=linked,
            )
        )

    if kind and kind != "all":
        entries = [e for e in entries if e.entry_kind == kind]

    if search and search.strip():
        needle = search.strip().lower()
        entries = [
            e for e in entries
            if needle in (e.title or "").lower()
            or needle in (e.subtitle or "").lower()
            or needle in (e.raw_content or "").lower()
            or any(needle in sp.lower() for sp in e.speakers)
            or any(needle in li.title.lower() or needle in (li.quote or "").lower() for li in e.linked_items)
        ]

    entries.sort(key=lambda e: _utc_sort_key(e.event_at), reverse=(order != "asc"))
    return entries


def get_project_intelligence_overview(
    db: Session, project_id: int
) -> ProjectIntelligenceOverview:
    ws = workspace_service.get_current_workspace(db)
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            workspace_service.project_workspace_filter(Project, ws.id),
        )
    )
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    audio_count = db.scalar(select(func.count(AudioRecording.id)).where(AudioRecording.project_id == project.id)) or 0
    wa_count = db.scalar(select(func.count(WhatsAppImport.id)).where(WhatsAppImport.project_id == project.id)) or 0
    meeting_count = db.scalar(select(func.count(Meeting.id)).where(Meeting.project_id == project.id)) or 0
    transcript_count = (
        db.scalar(
            select(func.count(Source.id)).where(
                Source.project_id == project.id,
                Source.source_type.notin_(("audio_recording", "whatsapp_chat")),
            )
        )
        or 0
    )
    pending_sugs = (
        db.scalar(
            select(func.count(TranscriptSuggestion.id)).where(
                TranscriptSuggestion.project_id == project.id,
                TranscriptSuggestion.approval_status == "pending",
            )
        )
        or 0
    )
    pending_scope = (
        db.scalar(
            select(func.count(CommunicationChangeAlert.id)).where(
                CommunicationChangeAlert.project_id == project.id,
                CommunicationChangeAlert.alert_kind == "scope_change",
                CommunicationChangeAlert.status == "pending",
            )
        )
        or 0
    )
    pending_conflicts = (
        db.scalar(
            select(func.count(CommunicationChangeAlert.id)).where(
                CommunicationChangeAlert.project_id == project.id,
                CommunicationChangeAlert.alert_kind == "conflict",
                CommunicationChangeAlert.status == "pending",
            )
        )
        or 0
    )
    approved_reqs = (
        db.scalar(
            select(func.count(Requirement.id)).where(
                Requirement.project_id == project.id,
                Requirement.approval_status == "approved",
            )
        )
        or 0
    )
    extracted_tasks = (
        db.scalar(
            select(func.count(Task.id)).where(
                Task.project_id == project.id,
                Task.source_id.is_not(None),
            )
        )
        or 0
    )
    audit_count = (
        db.scalar(
            select(func.count(CommunicationAuditLog.id)).where(
                CommunicationAuditLog.project_id == project.id
            )
        )
        or 0
    )
    return ProjectIntelligenceOverview(
        project_id=project.id,
        total_communications=audio_count + wa_count + meeting_count + transcript_count,
        audio_count=audio_count,
        whatsapp_count=wa_count,
        meeting_count=meeting_count,
        transcript_count=transcript_count,
        pending_suggestions=pending_sugs,
        pending_scope_changes=pending_scope,
        pending_conflicts=pending_conflicts,
        approved_requirements=approved_reqs,
        extracted_tasks=extracted_tasks,
        audit_log_count=audit_count,
    )
