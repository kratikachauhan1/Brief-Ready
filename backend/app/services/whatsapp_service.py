from __future__ import annotations

import json
from typing import Dict, List, Optional

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db.base import utc_now
from app.models.communication import (
    CommunicationChangeAlert,
    WhatsAppImport,
    WhatsAppMessage,
)
from app.models.project import Project
from app.models.source import Source
from app.models.transcript_suggestion import TranscriptSuggestion
from app.schemas.communication import (
    WhatsAppImportDetail,
    WhatsAppImportSummary,
    WhatsAppMessageResponse,
    WhatsAppPreviewMessage,
    WhatsAppPreviewResponse,
)
from app.schemas.extraction import AnalysisResultSummary
from app.schemas.transcript import TranscriptSuggestionResponse
from app.services import intelligence_service, whatsapp_parser, workspace_service


def _parse_senders(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [str(x) for x in data if str(x).strip()]
    except Exception:
        pass
    return []


def _get_suggestion_counts(db: Session, source_ids: List[int]) -> Dict[int, Dict[str, int]]:
    if not source_ids:
        return {}
    rows = db.execute(
        select(
            TranscriptSuggestion.source_id,
            TranscriptSuggestion.approval_status,
            func.count(TranscriptSuggestion.id),
        )
        .where(TranscriptSuggestion.source_id.in_(source_ids))
        .group_by(TranscriptSuggestion.source_id, TranscriptSuggestion.approval_status)
    ).all()
    out: Dict[int, Dict[str, int]] = {}
    for sid, st, cnt in rows:
        out.setdefault(sid, {})[st] = cnt
    return out


def _to_summary(
    imp: WhatsAppImport,
    project_name: Optional[str],
    counts: dict[str, int],
) -> WhatsAppImportSummary:
    return WhatsAppImportSummary(
        id=imp.id,
        workspace_id=imp.workspace_id,
        project_id=imp.project_id,
        project_name=project_name,
        client_id=imp.client_id,
        source_id=imp.source_id,
        title=imp.title,
        description=imp.description,
        original_filename=imp.original_filename,
        detected_format=imp.detected_format,
        date_order=imp.date_order,
        senders=_parse_senders(imp.senders_json),
        message_count=imp.message_count,
        system_message_count=imp.system_message_count,
        first_message_at=imp.first_message_at,
        last_message_at=imp.last_message_at,
        status=imp.status,
        analysis_status=imp.analysis_status,
        error_message=imp.error_message,
        pending_count=counts.get("pending", 0),
        approved_count=counts.get("approved", 0),
        dismissed_count=counts.get("dismissed", 0),
        created_at=imp.created_at,
        updated_at=imp.updated_at,
    )


def preview_whatsapp_file(
    db: Session,
    *,
    file_name: str,
    file_bytes: bytes,
    project_id: Optional[int] = None,
) -> WhatsAppPreviewResponse:
    """Parse and preview a WhatsApp export without saving it to the database."""
    parsed = whatsapp_parser.parse_whatsapp_chat(file_name=file_name, data=file_bytes)
    is_dup = False
    dup_id: Optional[int] = None
    dup_title: Optional[str] = None
    if project_id is not None:
        ws = workspace_service.get_current_workspace(db)
        existing = db.scalar(
            select(WhatsAppImport).where(
                WhatsAppImport.workspace_id == ws.id,
                WhatsAppImport.project_id == project_id,
                WhatsAppImport.content_hash == parsed.content_hash,
            )
        )
        if existing:
            is_dup = True
            dup_id = existing.id
            dup_title = existing.title

    return WhatsAppPreviewResponse(
        original_filename=parsed.original_filename,
        detected_format=parsed.detected_format,
        date_order=parsed.date_order,
        senders=parsed.senders,
        message_count=parsed.message_count,
        system_message_count=parsed.system_message_count,
        first_timestamp=parsed.first_timestamp,
        last_timestamp=parsed.last_timestamp,
        content_hash=parsed.content_hash,
        is_duplicate_in_project=is_dup,
        duplicate_import_id=dup_id,
        duplicate_import_title=dup_title,
        sample_messages=[
            WhatsAppPreviewMessage(
                seq=m.seq,
                sender=m.sender,
                timestamp_raw=m.timestamp_raw,
                date_label=m.date_label,
                time_label=m.time_label,
                content=m.content,
                is_system_message=m.is_system_message,
                is_media_omitted=m.is_media_omitted,
            )
            for m in parsed.messages[:30]
        ],
        warnings=parsed.warnings,
    )


def import_whatsapp_file(
    db: Session,
    *,
    project_id: int,
    file_name: str,
    file_bytes: bytes,
    title: Optional[str] = None,
    description: Optional[str] = None,
    analyze: bool = True,
    http_client: Optional[httpx.Client] = None,
) -> WhatsAppImportDetail:
    """Parse, deduplicate, persist original chat + parsed messages, and optionally run AI analysis."""
    ws = workspace_service.get_current_workspace(db)
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            workspace_service.project_workspace_filter(Project, ws.id),
        )
    )
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    parsed = whatsapp_parser.parse_whatsapp_chat(file_name=file_name, data=file_bytes)

    dup = db.scalar(
        select(WhatsAppImport).where(
            WhatsAppImport.workspace_id == ws.id,
            WhatsAppImport.project_id == project.id,
            WhatsAppImport.content_hash == parsed.content_hash,
        )
    )
    if dup is not None:
        raise FileExistsError(
            f"This WhatsApp conversation has already been imported into '{project.name}' as '{dup.title}'."
        )

    clean_title = (
        (title or "").strip()
        or f"WhatsApp Chat ({', '.join(parsed.senders[:2])})"
        if parsed.senders
        else parsed.original_filename
    )

    source = Source(
        project_id=project.id,
        client_id=project.client_id,
        title=clean_title[:200],
        source_type="whatsapp_chat",
        participants=", ".join(parsed.senders)[:500] if parsed.senders else None,
        raw_content=parsed.normalized_text,
        original_content=parsed.original_content,
        external_ref=f"whatsapp:{parsed.content_hash[:24]}",
        file_name=parsed.original_filename[:255],
        file_format="whatsapp_txt",
        content_hash=parsed.content_hash,
        speakers_json=json.dumps(parsed.senders) if parsed.senders else None,
    )
    db.add(source)
    db.flush()

    imp = WhatsAppImport(
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        source_id=source.id,
        title=clean_title[:250],
        description=(description or "").strip() or None,
        original_filename=parsed.original_filename[:255],
        content_hash=parsed.content_hash,
        detected_format=parsed.detected_format,
        date_order=parsed.date_order,
        senders_json=json.dumps(parsed.senders) if parsed.senders else None,
        message_count=parsed.message_count,
        system_message_count=parsed.system_message_count,
        first_message_at=parsed.first_message_at,
        last_message_at=parsed.last_message_at,
        original_content=parsed.original_content,
        status="imported",
    )
    db.add(imp)
    db.flush()

    for m in parsed.messages:
        db.add(
            WhatsAppMessage(
                import_id=imp.id,
                seq=m.seq,
                sender=m.sender[:180] if m.sender else None,
                timestamp_raw=m.timestamp_raw[:80],
                date_label=m.date_label[:40],
                time_label=m.time_label[:40],
                sent_at=m.sent_at,
                content=m.content,
                is_system_message=m.is_system_message,
                is_media_omitted=m.is_media_omitted,
                line_number=m.line_number,
            )
        )

    project.updated_at = utc_now()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type="whatsapp_chat",
        entity_id=imp.id,
        action="imported",
        summary=(
            f"Imported WhatsApp chat '{imp.title}' "
            f"({parsed.message_count} messages, {len(parsed.senders)} sender(s))."
        ),
    )
    db.commit()
    db.refresh(imp)

    analysis: Optional[AnalysisResultSummary] = None
    if analyze:
        analysis = analyze_whatsapp_import(db, imp.id, http_client=http_client)

    detail = get_whatsapp_import_detail(db, imp.id)
    detail.analysis = analysis
    return detail


def analyze_whatsapp_import(
    db: Session,
    import_id: int,
    *,
    http_client: Optional[httpx.Client] = None,
) -> AnalysisResultSummary:
    ws = workspace_service.get_current_workspace(db)
    imp = db.scalar(
        select(WhatsAppImport).where(
            WhatsAppImport.id == import_id,
            WhatsAppImport.workspace_id == ws.id,
        )
    )
    if not imp or not imp.source_id:
        raise ValueError(f"WhatsApp import {import_id} not found.")

    imp.status = "analyzing"
    imp.error_message = None
    imp.updated_at = utc_now()
    db.commit()

    analysis = intelligence_service.extract_intelligence_for_source(
        db, imp.source_id, mode="whatsapp", http_client=http_client
    )
    imp.analysis_status = analysis.status
    imp.status = "failed" if analysis.status == "failed" else "completed"
    imp.error_message = analysis.message if analysis.status == "failed" else None
    imp.updated_at = utc_now()
    db.commit()

    # Always run scope-change & conflict detection (works with Gemini OR heuristic fallback!)
    intelligence_service.detect_changes_for_project(
        db, imp.project_id, focus_source_id=imp.source_id, http_client=http_client
    )
    return analysis


def list_whatsapp_imports(
    db: Session,
    project_id: Optional[int] = None,
) -> List[WhatsAppImportSummary]:
    ws = workspace_service.get_current_workspace(db)
    stmt = (
        select(WhatsAppImport, Project.name)
        .join(Project, WhatsAppImport.project_id == Project.id)
        .where(WhatsAppImport.workspace_id == ws.id)
        .order_by(WhatsAppImport.created_at.desc(), WhatsAppImport.id.desc())
    )
    if project_id is not None:
        stmt = stmt.where(WhatsAppImport.project_id == project_id)
    rows = db.execute(stmt).all()
    if not rows:
        return []
    sids = [r[0].source_id for r in rows if r[0].source_id is not None]
    counts_map = _get_suggestion_counts(db, sids)
    return [
        _to_summary(imp, pname, counts_map.get(imp.source_id or -1, {}))
        for imp, pname in rows
    ]


def get_whatsapp_import_detail(db: Session, import_id: int) -> WhatsAppImportDetail:
    ws = workspace_service.get_current_workspace(db)
    imp = db.scalar(
        select(WhatsAppImport)
        .options(selectinload(WhatsAppImport.messages))
        .where(
            WhatsAppImport.id == import_id,
            WhatsAppImport.workspace_id == ws.id,
        )
    )
    if not imp:
        raise ValueError(f"WhatsApp import {import_id} not found.")
    project = db.get(Project, imp.project_id)

    suggestions: List[TranscriptSuggestionResponse] = []
    counts: Dict[str, int] = {}
    alert_count = 0
    if imp.source_id is not None:
        sug_rows = list(
            db.scalars(
                select(TranscriptSuggestion)
                .where(TranscriptSuggestion.source_id == imp.source_id)
                .order_by(TranscriptSuggestion.id.asc())
            ).all()
        )
        for s in sug_rows:
            counts[s.approval_status] = counts.get(s.approval_status, 0) + 1
        suggestions = [TranscriptSuggestionResponse.model_validate(s) for s in sug_rows]
        alert_count = (
            db.scalar(
                select(func.count(CommunicationChangeAlert.id)).where(
                    CommunicationChangeAlert.new_source_id == imp.source_id
                )
            )
            or 0
        )

    summary = _to_summary(imp, project.name if project else None, counts)
    return WhatsAppImportDetail(
        **summary.model_dump(),
        original_content=imp.original_content,
        messages=[WhatsAppMessageResponse.model_validate(m) for m in imp.messages],
        suggestions=suggestions,
        alert_count=alert_count,
    )


def delete_whatsapp_import(db: Session, import_id: int) -> None:
    ws = workspace_service.get_current_workspace(db)
    imp = db.scalar(
        select(WhatsAppImport).where(
            WhatsAppImport.id == import_id,
            WhatsAppImport.workspace_id == ws.id,
        )
    )
    if not imp:
        raise ValueError(f"WhatsApp import {import_id} not found.")
    title = imp.title
    pid = imp.project_id
    cid = imp.client_id
    db.delete(imp)
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=pid,
        client_id=cid,
        entity_type="whatsapp_chat",
        entity_id=import_id,
        action="deleted",
        summary=f"Deleted WhatsApp import '{title}'.",
    )
    db.commit()
