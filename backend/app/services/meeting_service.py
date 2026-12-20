import json
from typing import List, Optional

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.base import utc_now
from app.models.client import Client
from app.models.meeting import Meeting
from app.models.project import Project
from app.schemas.meeting import MeetingCreate, MeetingResponse, MeetingUpdate
from app.services import google_meet_service, workspace_service


def _parse_attendees(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(x).strip() for x in parsed if str(x).strip()]
    except Exception:
        pass
    return []


def _to_response(m: Meeting) -> MeetingResponse:
    return MeetingResponse(
        id=m.id,
        workspace_id=m.workspace_id,
        client_id=m.client_id,
        client_name=m.client.name if m.client else None,
        project_id=m.project_id,
        project_name=m.project.name if m.project else None,
        source_id=m.source_id,
        title=m.title,
        description=m.description,
        start_time=m.start_time,
        end_time=m.end_time,
        timezone=m.timezone,
        attendees=_parse_attendees(m.attendees_json),
        calendar_event_id=m.calendar_event_id,
        calendar_html_link=m.calendar_html_link,
        meet_link=m.meet_link,
        meeting_code=m.meeting_code,
        conference_status=m.conference_status,
        status=m.status,
        transcription_status=m.transcription_status,
        duration_seconds=m.duration_seconds,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


def _get_loaded_meeting(db: Session, meeting_id: int, workspace_id: int) -> Meeting:
    m = db.scalar(
        select(Meeting)
        .options(selectinload(Meeting.client), selectinload(Meeting.project))
        .where(Meeting.id == meeting_id, Meeting.workspace_id == workspace_id)
    )
    if not m:
        raise ValueError(f"Meeting {meeting_id} not found.")
    return m


def list_meetings(
    db: Session,
    *,
    project_id: Optional[int] = None,
    client_id: Optional[int] = None,
    status: Optional[str] = None,
) -> List[MeetingResponse]:
    ws = workspace_service.get_current_workspace(db)
    stmt = (
        select(Meeting)
        .options(selectinload(Meeting.client), selectinload(Meeting.project))
        .where(Meeting.workspace_id == ws.id)
        .order_by(Meeting.start_time.desc(), Meeting.id.desc())
    )
    if project_id is not None:
        stmt = stmt.where(Meeting.project_id == project_id)
    if client_id is not None:
        stmt = stmt.where(Meeting.client_id == client_id)
    if status and status != "all":
        stmt = stmt.where(Meeting.status == status)

    rows = list(db.scalars(stmt).all())
    return [_to_response(m) for m in rows]


def get_meeting(db: Session, meeting_id: int) -> MeetingResponse:
    ws = workspace_service.get_current_workspace(db)
    return _to_response(_get_loaded_meeting(db, meeting_id, ws.id))


def schedule_meeting(
    db: Session,
    payload: MeetingCreate,
    http_client: Optional[httpx.Client] = None,
    sleep_fn=None,
) -> MeetingResponse:
    ws = workspace_service.get_current_workspace(db)
    project = db.scalar(
        select(Project).where(
            Project.id == payload.project_id,
            (Project.workspace_id == ws.id) | (Project.workspace_id.is_(None)),
        )
    )
    if not project:
        raise ValueError(f"Project {payload.project_id} not found.")

    resolved_client_id = payload.client_id if payload.client_id is not None else project.client_id
    if resolved_client_id is None:
        raise ValueError(
            "Every meeting must be associated with a client and project. "
            "Please select a client or link one to this project first."
        )
    client = db.scalar(
        select(Client).where(
            Client.id == resolved_client_id, Client.workspace_id == ws.id
        )
    )
    if not client:
        raise ValueError(f"Client {resolved_client_id} not found.")

    if payload.end_time <= payload.start_time:
        raise ValueError("Meeting end time must be after start time.")

    clean_attendees = [a.strip() for a in payload.attendees if a and a.strip()]
    cal_data = {
        "calendar_event_id": None,
        "calendar_html_link": None,
        "meet_link": None,
        "meeting_code": None,
        "conference_status": "none",
    }

    if payload.generate_meet_link:
        kwargs = {
            "title": payload.title,
            "description": payload.description,
            "start_time": payload.start_time,
            "end_time": payload.end_time,
            "timezone_str": payload.timezone,
            "attendees": clean_attendees,
            "http_client": http_client,
        }
        if sleep_fn is not None:
            kwargs["sleep_fn"] = sleep_fn
        cal_data = google_meet_service.create_calendar_meet_event(db, **kwargs)

    meeting = Meeting(
        workspace_id=ws.id,
        client_id=client.id,
        project_id=project.id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        start_time=payload.start_time,
        end_time=payload.end_time,
        timezone=payload.timezone.strip() or "UTC",
        attendees_json=json.dumps(clean_attendees) if clean_attendees else None,
        calendar_event_id=cal_data["calendar_event_id"],
        calendar_html_link=cal_data["calendar_html_link"],
        meet_link=cal_data["meet_link"],
        meeting_code=cal_data["meeting_code"],
        conference_status=cal_data["conference_status"],
        status="scheduled",
        transcription_status="not_started",
    )
    db.add(meeting)
    db.flush()

    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=client.id,
        entity_type="meeting",
        entity_id=meeting.id,
        action="scheduled",
        summary=(
            f"Scheduled meeting '{meeting.title}' for {client.name}"
            f"{' (Google Meet ready)' if meeting.meet_link else ' (Meet link pending)' if meeting.conference_status == 'pending' else ''}."
        ),
    )
    db.commit()
    return _to_response(_get_loaded_meeting(db, meeting.id, ws.id))


def refresh_meeting_link(
    db: Session,
    meeting_id: int,
    http_client: Optional[httpx.Client] = None,
) -> MeetingResponse:
    ws = workspace_service.get_current_workspace(db)
    meeting = _get_loaded_meeting(db, meeting_id, ws.id)
    if not meeting.calendar_event_id:
        raise ValueError("This meeting does not have a linked Google Calendar event.")

    data = google_meet_service.refresh_calendar_meet_link(
        db, meeting.calendar_event_id, http_client=http_client
    )
    meeting.meet_link = data["meet_link"] or meeting.meet_link
    meeting.meeting_code = data["meeting_code"] or meeting.meeting_code
    meeting.calendar_html_link = data["calendar_html_link"] or meeting.calendar_html_link
    meeting.conference_status = data["conference_status"]
    meeting.updated_at = utc_now()
    db.commit()
    return _to_response(_get_loaded_meeting(db, meeting.id, ws.id))


def update_meeting(db: Session, meeting_id: int, payload: MeetingUpdate) -> MeetingResponse:
    ws = workspace_service.get_current_workspace(db)
    meeting = _get_loaded_meeting(db, meeting_id, ws.id)
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if isinstance(v, str):
            v = v.strip()
        setattr(meeting, k, v)
    meeting.updated_at = utc_now()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=meeting.project_id,
        client_id=meeting.client_id,
        entity_type="meeting",
        entity_id=meeting.id,
        action="updated",
        summary=f"Updated meeting '{meeting.title}' ({meeting.status}).",
    )
    db.commit()
    return _to_response(_get_loaded_meeting(db, meeting.id, ws.id))


def delete_meeting(db: Session, meeting_id: int) -> None:
    ws = workspace_service.get_current_workspace(db)
    meeting = _get_loaded_meeting(db, meeting_id, ws.id)
    title = meeting.title
    pid = meeting.project_id
    cid = meeting.client_id
    db.delete(meeting)
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=pid,
        client_id=cid,
        entity_type="meeting",
        entity_id=meeting_id,
        action="deleted",
        summary=f"Deleted meeting '{title}'.",
    )
    db.commit()
