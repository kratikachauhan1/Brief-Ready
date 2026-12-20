from datetime import date
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db.base import utc_now
from app.models.client import Client
from app.models.project import Project
from app.models.project_management import (
    ActivityEvent,
    ClientFeedback,
    Commitment,
    Milestone,
    ProjectLink,
    Task,
)
from app.models.requirement import Requirement
from app.models.workspace import User, Workspace, WorkspaceMember
from app.schemas.pm import (
    ClientCreate,
    ClientDetail,
    ClientFeedbackCreate,
    ClientFeedbackResponse,
    ClientFeedbackUpdate,
    ClientProjectItem,
    ClientRequirementSummary,
    ClientSummary,
    ClientUpdate,
    CommitmentCreate,
    CommitmentUpdate,
    MilestoneCreate,
    MilestoneResponse,
    MilestoneUpdate,
    ProjectLinkCreate,
    ProjectLinkUpdate,
    TaskCreate,
    TaskResponse,
    TaskUpdate,
    WorkspaceResponse,
    WorkspaceUpdate,
)
from app.services import workspace_service

COMPLETED_PROJECT_STATUSES = {"completed", "cancelled"}
ACTIVE_FEEDBACK_STATUSES = {"new_feedback", "under_review", "changes_required", "waiting_for_client"}


def _get_workspace_project(db: Session, project_id: int, workspace_id: int) -> Project:
    project = db.scalar(
        select(Project).where(
            Project.id == project_id,
            (Project.workspace_id == workspace_id) | (Project.workspace_id.is_(None)),
        )
    )
    if not project:
        raise ValueError(f"Project {project_id} not found.")
    return project


def _get_workspace_client(db: Session, client_id: int, workspace_id: int) -> Client:
    client = db.scalar(
        select(Client).where(Client.id == client_id, Client.workspace_id == workspace_id)
    )
    if not client:
        raise ValueError(f"Client {client_id} not found.")
    return client


# --- Workspace ---


def get_workspace_response(db: Session) -> WorkspaceResponse:
    ws = workspace_service.get_current_workspace(db)
    ws_loaded = db.scalar(
        select(Workspace)
        .options(selectinload(Workspace.members).selectinload(WorkspaceMember.user))
        .where(Workspace.id == ws.id)
    )
    assert ws_loaded is not None
    return WorkspaceResponse.model_validate(ws_loaded)


def update_workspace(db: Session, payload: WorkspaceUpdate) -> WorkspaceResponse:
    ws = workspace_service.get_current_workspace(db)
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if isinstance(v, str):
            v = v.strip()
        setattr(ws, k, v)
    ws.updated_at = utc_now()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        entity_type="workspace",
        entity_id=ws.id,
        action="updated",
        summary=f"Updated workspace settings ({ws.name}, {ws.workspace_type}).",
    )
    db.commit()
    return get_workspace_response(db)


# --- Clients ---


def list_clients(db: Session, search: Optional[str] = None) -> List[ClientSummary]:
    ws = workspace_service.get_current_workspace(db)
    stmt = select(Client).where(Client.workspace_id == ws.id).order_by(Client.name.asc())
    if search and search.strip():
        pat = f"%{search.strip()}%"
        stmt = stmt.where(
            Client.name.ilike(pat)
            | Client.company_name.ilike(pat)
            | Client.email.ilike(pat)
        )
    clients = list(db.scalars(stmt).all())
    if not clients:
        return []

    client_ids = [c.id for c in clients]
    proj_rows = db.execute(
        select(Project.client_id, Project.status, func.count(Project.id))
        .where(Project.client_id.in_(client_ids))
        .group_by(Project.client_id, Project.status)
    ).all()
    total_by_client: dict[int, int] = {}
    active_by_client: dict[int, int] = {}
    for cid, st, cnt in proj_rows:
        if cid is None:
            continue
        total_by_client[cid] = total_by_client.get(cid, 0) + cnt
        if st not in COMPLETED_PROJECT_STATUSES:
            active_by_client[cid] = active_by_client.get(cid, 0) + cnt

    fb_rows = db.execute(
        select(Project.client_id, func.count(ClientFeedback.id))
        .join(ClientFeedback, ClientFeedback.project_id == Project.id)
        .where(
            Project.client_id.in_(client_ids),
            ClientFeedback.status.in_(ACTIVE_FEEDBACK_STATUSES),
        )
        .group_by(Project.client_id)
    ).all()
    fb_by_client = {cid: cnt for cid, cnt in fb_rows if cid is not None}

    result: List[ClientSummary] = []
    for c in clients:
        summary = ClientSummary.model_validate(c)
        summary.project_count = total_by_client.get(c.id, 0)
        summary.active_project_count = active_by_client.get(c.id, 0)
        summary.pending_feedback_count = fb_by_client.get(c.id, 0)
        result.append(summary)
    return result


def get_client_detail(db: Session, client_id: int) -> ClientDetail:
    ws = workspace_service.get_current_workspace(db)
    client = _get_workspace_client(db, client_id, ws.id)

    projects = list(
        db.scalars(
            select(Project)
            .where(Project.client_id == client.id, Project.workspace_id == ws.id)
            .order_by(Project.updated_at.desc())
        ).all()
    )
    proj_ids = [p.id for p in projects]
    proj_names = {p.id: p.name for p in projects}

    task_totals: dict[int, int] = {}
    task_done: dict[int, int] = {}
    feedback_responses: List[ClientFeedbackResponse] = []
    req_summaries: List[ClientRequirementSummary] = []

    if proj_ids:
        t_rows = db.execute(
            select(Task.project_id, Task.status, func.count(Task.id))
            .where(Task.project_id.in_(proj_ids))
            .group_by(Task.project_id, Task.status)
        ).all()
        for pid, st, cnt in t_rows:
            task_totals[pid] = task_totals.get(pid, 0) + cnt
            if st == "completed":
                task_done[pid] = task_done.get(pid, 0) + cnt

        fb_rows = list(
            db.scalars(
                select(ClientFeedback)
                .where(ClientFeedback.project_id.in_(proj_ids))
                .order_by(ClientFeedback.date_received.desc(), ClientFeedback.id.desc())
            ).all()
        )
        for fb in fb_rows:
            item = ClientFeedbackResponse.model_validate(fb)
            item.project_name = proj_names.get(fb.project_id)
            feedback_responses.append(item)

        req_rows = list(
            db.scalars(
                select(Requirement)
                .where(Requirement.project_id.in_(proj_ids))
                .order_by(Requirement.updated_at.desc())
                .limit(50)
            ).all()
        )
        req_summaries = [
            ClientRequirementSummary(
                id=r.id,
                project_id=r.project_id,
                project_name=proj_names.get(r.project_id, ""),
                code=r.code,
                title=r.title,
                status=r.status,
                approval_status=r.approval_status,
            )
            for r in req_rows
        ]

    links = list(
        db.scalars(
            select(ProjectLink)
            .where(
                ProjectLink.workspace_id == ws.id,
                (ProjectLink.client_id == client.id)
                | (ProjectLink.project_id.in_(proj_ids) if proj_ids else False),
            )
            .order_by(ProjectLink.created_at.desc())
        ).all()
    )
    activities = list(
        db.scalars(
            select(ActivityEvent)
            .where(
                ActivityEvent.workspace_id == ws.id,
                (ActivityEvent.client_id == client.id)
                | (ActivityEvent.project_id.in_(proj_ids) if proj_ids else False),
            )
            .order_by(ActivityEvent.created_at.desc(), ActivityEvent.id.desc())
            .limit(40)
        ).all()
    )

    detail = ClientDetail.model_validate(client)
    detail.project_count = len(projects)
    detail.active_project_count = sum(
        1 for p in projects if p.status not in COMPLETED_PROJECT_STATUSES
    )
    detail.pending_feedback_count = sum(
        1 for fb in feedback_responses if fb.status in ACTIVE_FEEDBACK_STATUSES
    )
    detail.projects = [
        ClientProjectItem(
            id=p.id,
            name=p.name,
            project_type=p.project_type,
            status=p.status,
            priority=p.priority,
            target_end_date=p.target_end_date,
            budget=p.budget,
            currency=p.currency,
            task_count=task_totals.get(p.id, 0),
            completed_task_count=task_done.get(p.id, 0),
            updated_at=p.updated_at,
        )
        for p in projects
    ]
    detail.links = [line for line in links]  # type: ignore[assignment]
    detail.feedback_items = feedback_responses
    detail.requirements = req_summaries
    detail.activity_events = activities  # type: ignore[assignment]
    return detail


def create_client(db: Session, payload: ClientCreate) -> ClientSummary:
    ws = workspace_service.get_current_workspace(db)
    client = Client(
        workspace_id=ws.id,
        name=payload.name.strip(),
        company_name=payload.company_name.strip() if payload.company_name else None,
        email=payload.email.strip() if payload.email else None,
        phone=payload.phone.strip() if payload.phone else None,
        website=payload.website.strip() if payload.website else None,
        company_info=payload.company_info.strip() if payload.company_info else None,
        contact_info=payload.contact_info.strip() if payload.contact_info else None,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(client)
    db.flush()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        client_id=client.id,
        entity_type="client",
        entity_id=client.id,
        action="created",
        summary=f"Added client '{client.name}'.",
    )
    db.commit()
    db.refresh(client)
    return ClientSummary.model_validate(client)


def update_client(db: Session, client_id: int, payload: ClientUpdate) -> ClientSummary:
    ws = workspace_service.get_current_workspace(db)
    client = _get_workspace_client(db, client_id, ws.id)
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if isinstance(v, str):
            v = v.strip() or None
        if k == "name" and not v:
            continue
        setattr(client, k, v)
    client.updated_at = utc_now()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        client_id=client.id,
        entity_type="client",
        entity_id=client.id,
        action="updated",
        summary=f"Updated client profile '{client.name}'.",
    )
    db.commit()
    db.refresh(client)
    return ClientSummary.model_validate(client)


def delete_client(db: Session, client_id: int) -> None:
    ws = workspace_service.get_current_workspace(db)
    client = _get_workspace_client(db, client_id, ws.id)
    name = client.name
    db.delete(client)
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        entity_type="client",
        entity_id=client_id,
        action="deleted",
        summary=f"Deleted client '{name}'.",
    )
    db.commit()


def create_client_link(
    db: Session, client_id: int, payload: ProjectLinkCreate
) -> ProjectLink:
    ws = workspace_service.get_current_workspace(db)
    client = _get_workspace_client(db, client_id, ws.id)
    link = ProjectLink(
        workspace_id=ws.id,
        client_id=client.id,
        project_id=None,
        title=payload.title.strip(),
        url=payload.url.strip(),
        link_type=payload.link_type,
        description=payload.description.strip() if payload.description else None,
    )
    db.add(link)
    db.flush()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        client_id=client.id,
        entity_type="link",
        entity_id=link.id,
        action="created",
        summary=f"Added link '{link.title}' to client '{client.name}'.",
    )
    db.commit()
    db.refresh(link)
    return link


# --- Milestones ---


def list_milestones(db: Session, project_id: int) -> List[MilestoneResponse]:
    ws = workspace_service.get_current_workspace(db)
    _get_workspace_project(db, project_id, ws.id)
    milestones = list(
        db.scalars(
            select(Milestone)
            .where(Milestone.project_id == project_id)
            .order_by(Milestone.position.asc(), Milestone.due_date.asc(), Milestone.id.asc())
        ).all()
    )
    if not milestones:
        return []

    rows = db.execute(
        select(Task.milestone_id, Task.status, func.count(Task.id))
        .where(Task.project_id == project_id, Task.milestone_id.is_not(None))
        .group_by(Task.milestone_id, Task.status)
    ).all()
    totals: dict[int, int] = {}
    done: dict[int, int] = {}
    for mid, st, cnt in rows:
        totals[mid] = totals.get(mid, 0) + cnt
        if st == "completed":
            done[mid] = done.get(mid, 0) + cnt

    out: List[MilestoneResponse] = []
    for m in milestones:
        resp = MilestoneResponse.model_validate(m)
        resp.task_count = totals.get(m.id, 0)
        resp.completed_task_count = done.get(m.id, 0)
        out.append(resp)
    return out


def create_milestone(
    db: Session, project_id: int, payload: MilestoneCreate
) -> MilestoneResponse:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    m = Milestone(
        workspace_id=ws.id,
        project_id=project.id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        due_date=payload.due_date,
        status=payload.status,
        position=payload.position,
        completed_at=utc_now() if payload.status == "completed" else None,
    )
    db.add(m)
    db.flush()
    project.updated_at = utc_now()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type="milestone",
        entity_id=m.id,
        action="created",
        summary=f"Created milestone '{m.title}'.",
    )
    db.commit()
    db.refresh(m)
    return MilestoneResponse.model_validate(m)


def update_milestone(
    db: Session, project_id: int, milestone_id: int, payload: MilestoneUpdate
) -> MilestoneResponse:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    m = db.scalar(
        select(Milestone).where(
            Milestone.id == milestone_id, Milestone.project_id == project.id
        )
    )
    if not m:
        raise ValueError(f"Milestone {milestone_id} not found.")

    prev_status = m.status
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if isinstance(v, str):
            v = v.strip()
        setattr(m, k, v)
    if m.status == "completed" and prev_status != "completed":
        m.completed_at = utc_now()
    elif m.status != "completed":
        m.completed_at = None
    m.updated_at = utc_now()
    project.updated_at = utc_now()

    summary = (
        f"Milestone '{m.title}' status changed from {prev_status} to {m.status}."
        if m.status != prev_status
        else f"Updated milestone '{m.title}'."
    )
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type="milestone",
        entity_id=m.id,
        action="status_changed" if m.status != prev_status else "updated",
        summary=summary,
    )
    db.commit()
    db.refresh(m)
    resp = MilestoneResponse.model_validate(m)
    resp.task_count = (
        db.scalar(select(func.count(Task.id)).where(Task.milestone_id == m.id)) or 0
    )
    resp.completed_task_count = (
        db.scalar(
            select(func.count(Task.id)).where(
                Task.milestone_id == m.id, Task.status == "completed"
            )
        )
        or 0
    )
    return resp


def delete_milestone(db: Session, project_id: int, milestone_id: int) -> None:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    m = db.scalar(
        select(Milestone).where(
            Milestone.id == milestone_id, Milestone.project_id == project.id
        )
    )
    if not m:
        raise ValueError(f"Milestone {milestone_id} not found.")
    title = m.title
    db.delete(m)
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type="milestone",
        entity_id=milestone_id,
        action="deleted",
        summary=f"Deleted milestone '{title}'.",
    )
    db.commit()


# --- Tasks ---


def _build_task_responses(db: Session, tasks: List[Task]) -> List[TaskResponse]:
    if not tasks:
        return []
    today = date.today()
    proj_ids = {t.project_id for t in tasks}
    ms_ids = {t.milestone_id for t in tasks if t.milestone_id is not None}
    user_ids = {t.assignee_id for t in tasks if t.assignee_id is not None}

    proj_rows = db.execute(
        select(Project.id, Project.name, Client.name)
        .outerjoin(Client, Project.client_id == Client.id)
        .where(Project.id.in_(proj_ids))
    ).all()
    proj_map = {pid: (pname, cname) for pid, pname, cname in proj_rows}

    ms_map: dict[int, str] = {}
    if ms_ids:
        ms_map = dict(
            db.execute(
                select(Milestone.id, Milestone.title).where(Milestone.id.in_(ms_ids))
            ).all()
        )

    user_map: dict[int, str] = {}
    if user_ids:
        user_map = dict(
            db.execute(
                select(User.id, User.full_name).where(User.id.in_(user_ids))
            ).all()
        )

    out: List[TaskResponse] = []
    for t in tasks:
        pname, cname = proj_map.get(t.project_id, (None, None))
        resp = TaskResponse.model_validate(t)
        resp.project_name = pname
        resp.client_name = cname
        resp.milestone_title = ms_map.get(t.milestone_id) if t.milestone_id else None
        resp.assignee_name = user_map.get(t.assignee_id) if t.assignee_id else None
        resp.is_overdue = bool(
            t.due_date is not None and t.due_date < today and t.status != "completed"
        )
        out.append(resp)
    return out


def list_tasks(
    db: Session,
    *,
    project_id: Optional[int] = None,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    assignee_id: Optional[int] = None,
    due_before: Optional[date] = None,
    overdue: bool = False,
    search: Optional[str] = None,
) -> List[TaskResponse]:
    ws = workspace_service.get_current_workspace(db)
    stmt = select(Task).where(Task.workspace_id == ws.id)
    if project_id is not None:
        stmt = stmt.where(Task.project_id == project_id)
    if status and status != "all":
        stmt = stmt.where(Task.status == status)
    if priority and priority != "all":
        stmt = stmt.where(Task.priority == priority)
    if assignee_id is not None:
        stmt = stmt.where(Task.assignee_id == assignee_id)
    if due_before is not None:
        stmt = stmt.where(Task.due_date.is_not(None), Task.due_date <= due_before)
    if overdue:
        stmt = stmt.where(
            Task.due_date.is_not(None),
            Task.due_date < date.today(),
            Task.status != "completed",
        )
    if search and search.strip():
        pat = f"%{search.strip()}%"
        stmt = stmt.where(Task.title.ilike(pat) | Task.description.ilike(pat))

    stmt = stmt.order_by(
        Task.position.asc(),
        Task.due_date.asc().nullslast(),
        Task.id.desc(),
    )
    tasks = list(db.scalars(stmt).all())
    return _build_task_responses(db, tasks)


def create_task(
    db: Session, project_id: int, payload: TaskCreate
) -> TaskResponse:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    user = workspace_service.get_current_user(db)

    if payload.milestone_id is not None:
        ms = db.scalar(
            select(Milestone).where(
                Milestone.id == payload.milestone_id,
                Milestone.project_id == project.id,
            )
        )
        if not ms:
            raise ValueError(f"Milestone {payload.milestone_id} not found in project.")

    task = Task(
        workspace_id=ws.id,
        project_id=project.id,
        milestone_id=payload.milestone_id,
        assignee_id=payload.assignee_id if payload.assignee_id is not None else user.id,
        source_id=payload.source_id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        status=payload.status,
        priority=payload.priority,
        due_date=payload.due_date,
        notes=payload.notes.strip() if payload.notes else None,
        position=payload.position,
        completed_at=utc_now() if payload.status == "completed" else None,
    )
    db.add(task)
    db.flush()
    project.updated_at = utc_now()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type="task",
        entity_id=task.id,
        action="created",
        summary=f"Created task '{task.title}'.",
    )
    db.commit()
    db.refresh(task)
    return _build_task_responses(db, [task])[0]


def update_task(
    db: Session,
    task_id: int,
    payload: TaskUpdate,
    project_id: Optional[int] = None,
) -> TaskResponse:
    ws = workspace_service.get_current_workspace(db)
    stmt = select(Task).where(Task.id == task_id, Task.workspace_id == ws.id)
    if project_id is not None:
        stmt = stmt.where(Task.project_id == project_id)
    task = db.scalar(stmt)
    if not task:
        raise ValueError(f"Task {task_id} not found.")

    prev_status = task.status
    updates = payload.model_dump(exclude_unset=True)
    if "milestone_id" in updates and updates["milestone_id"] is not None:
        ms = db.scalar(
            select(Milestone).where(
                Milestone.id == updates["milestone_id"],
                Milestone.project_id == task.project_id,
            )
        )
        if not ms:
            raise ValueError(f"Milestone {updates['milestone_id']} not found in project.")

    for k, v in updates.items():
        if isinstance(v, str):
            v = v.strip()
        setattr(task, k, v)

    if task.status == "completed" and prev_status != "completed":
        task.completed_at = utc_now()
    elif task.status != "completed":
        task.completed_at = None
    task.updated_at = utc_now()

    project = db.get(Project, task.project_id)
    if project:
        project.updated_at = utc_now()

    summary = (
        f"Task '{task.title}' moved from {prev_status.replace('_', ' ')} to {task.status.replace('_', ' ')}."
        if task.status != prev_status
        else f"Updated task '{task.title}'."
    )
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=task.project_id,
        client_id=project.client_id if project else None,
        entity_type="task",
        entity_id=task.id,
        action="status_changed" if task.status != prev_status else "updated",
        summary=summary,
    )
    db.commit()
    db.refresh(task)
    return _build_task_responses(db, [task])[0]


def delete_task(db: Session, task_id: int, project_id: Optional[int] = None) -> None:
    ws = workspace_service.get_current_workspace(db)
    stmt = select(Task).where(Task.id == task_id, Task.workspace_id == ws.id)
    if project_id is not None:
        stmt = stmt.where(Task.project_id == project_id)
    task = db.scalar(stmt)
    if not task:
        raise ValueError(f"Task {task_id} not found.")
    pid = task.project_id
    title = task.title
    project = db.get(Project, pid)
    db.delete(task)
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=pid,
        client_id=project.client_id if project else None,
        entity_type="task",
        entity_id=task_id,
        action="deleted",
        summary=f"Deleted task '{title}'.",
    )
    db.commit()


# --- Client Feedback ---


def list_feedback(db: Session, project_id: int) -> List[ClientFeedbackResponse]:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    rows = list(
        db.scalars(
            select(ClientFeedback)
            .where(ClientFeedback.project_id == project.id)
            .order_by(ClientFeedback.date_received.desc(), ClientFeedback.id.desc())
        ).all()
    )
    out = []
    for row in rows:
        item = ClientFeedbackResponse.model_validate(row)
        item.project_name = project.name
        out.append(item)
    return out


def create_feedback(
    db: Session, project_id: int, payload: ClientFeedbackCreate
) -> ClientFeedbackResponse:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    fb = ClientFeedback(
        workspace_id=ws.id,
        project_id=project.id,
        deliverable=payload.deliverable.strip() if payload.deliverable else None,
        description=payload.description.strip(),
        date_received=payload.date_received or date.today(),
        status=payload.status,
        response_notes=payload.response_notes.strip() if payload.response_notes else None,
        action_required=payload.action_required,
        approval_status=payload.approval_status,
        source_id=payload.source_id,
    )
    db.add(fb)
    db.flush()
    project.updated_at = utc_now()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type="feedback",
        entity_id=fb.id,
        action="created",
        summary=f"Recorded client feedback{f' on {fb.deliverable}' if fb.deliverable else ''}.",
    )
    db.commit()
    db.refresh(fb)
    item = ClientFeedbackResponse.model_validate(fb)
    item.project_name = project.name
    return item


def update_feedback(
    db: Session,
    project_id: int,
    feedback_id: int,
    payload: ClientFeedbackUpdate,
) -> ClientFeedbackResponse:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    fb = db.scalar(
        select(ClientFeedback).where(
            ClientFeedback.id == feedback_id, ClientFeedback.project_id == project.id
        )
    )
    if not fb:
        raise ValueError(f"Feedback {feedback_id} not found.")
    prev_status = fb.status
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if isinstance(v, str):
            v = v.strip()
        setattr(fb, k, v)
    if fb.status == "approved":
        fb.approval_status = "approved"
        fb.action_required = False
    elif fb.status == "resolved":
        fb.action_required = False
    fb.updated_at = utc_now()
    project.updated_at = utc_now()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type="feedback",
        entity_id=fb.id,
        action="status_changed" if fb.status != prev_status else "updated",
        summary=f"Updated client feedback status ({fb.status.replace('_', ' ')}).",
    )
    db.commit()
    db.refresh(fb)
    item = ClientFeedbackResponse.model_validate(fb)
    item.project_name = project.name
    return item


def delete_feedback(db: Session, project_id: int, feedback_id: int) -> None:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    fb = db.scalar(
        select(ClientFeedback).where(
            ClientFeedback.id == feedback_id, ClientFeedback.project_id == project.id
        )
    )
    if not fb:
        raise ValueError(f"Feedback {feedback_id} not found.")
    db.delete(fb)
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type="feedback",
        entity_id=feedback_id,
        action="deleted",
        summary="Removed client feedback entry.",
    )
    db.commit()


# --- Commitments & Decisions ---


def list_commitments(db: Session, project_id: int) -> List[Commitment]:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    return list(
        db.scalars(
            select(Commitment)
            .where(Commitment.project_id == project.id)
            .order_by(Commitment.created_at.desc(), Commitment.id.desc())
        ).all()
    )


def create_commitment(
    db: Session, project_id: int, payload: CommitmentCreate
) -> Commitment:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    c = Commitment(
        workspace_id=ws.id,
        project_id=project.id,
        kind=payload.kind,
        party=payload.party,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        due_date=payload.due_date,
        status=payload.status,
        source_id=payload.source_id,
        requirement_id=payload.requirement_id,
    )
    db.add(c)
    db.flush()
    project.updated_at = utc_now()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type=c.kind,
        entity_id=c.id,
        action="created",
        summary=f"Logged {c.kind} ({c.party}): '{c.title}'.",
    )
    db.commit()
    db.refresh(c)
    return c


def update_commitment(
    db: Session, project_id: int, commitment_id: int, payload: CommitmentUpdate
) -> Commitment:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    c = db.scalar(
        select(Commitment).where(
            Commitment.id == commitment_id, Commitment.project_id == project.id
        )
    )
    if not c:
        raise ValueError(f"Commitment {commitment_id} not found.")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if isinstance(v, str):
            v = v.strip()
        setattr(c, k, v)
    c.updated_at = utc_now()
    project.updated_at = utc_now()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type=c.kind,
        entity_id=c.id,
        action="updated",
        summary=f"Updated {c.kind} '{c.title}' ({c.status}).",
    )
    db.commit()
    db.refresh(c)
    return c


def delete_commitment(db: Session, project_id: int, commitment_id: int) -> None:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    c = db.scalar(
        select(Commitment).where(
            Commitment.id == commitment_id, Commitment.project_id == project.id
        )
    )
    if not c:
        raise ValueError(f"Commitment {commitment_id} not found.")
    title = c.title
    kind = c.kind
    db.delete(c)
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type=kind,
        entity_id=commitment_id,
        action="deleted",
        summary=f"Deleted {kind} '{title}'.",
    )
    db.commit()


# --- Project Documents & Links ---


def list_project_links(db: Session, project_id: int) -> List[ProjectLink]:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    return list(
        db.scalars(
            select(ProjectLink)
            .where(ProjectLink.project_id == project.id)
            .order_by(ProjectLink.created_at.desc(), ProjectLink.id.desc())
        ).all()
    )


def create_project_link(
    db: Session, project_id: int, payload: ProjectLinkCreate
) -> ProjectLink:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    link = ProjectLink(
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        title=payload.title.strip(),
        url=payload.url.strip(),
        link_type=payload.link_type,
        description=payload.description.strip() if payload.description else None,
    )
    db.add(link)
    db.flush()
    project.updated_at = utc_now()
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=project.id,
        client_id=project.client_id,
        entity_type="link",
        entity_id=link.id,
        action="created",
        summary=f"Added {link.link_type} link '{link.title}'.",
    )
    db.commit()
    db.refresh(link)
    return link


def update_project_link(
    db: Session, project_id: int, link_id: int, payload: ProjectLinkUpdate
) -> ProjectLink:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    link = db.scalar(
        select(ProjectLink).where(
            ProjectLink.id == link_id, ProjectLink.project_id == project.id
        )
    )
    if not link:
        raise ValueError(f"Link {link_id} not found.")
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        if isinstance(v, str):
            v = v.strip()
        setattr(link, k, v)
    db.commit()
    db.refresh(link)
    return link


def delete_project_link(db: Session, link_id: int) -> None:
    ws = workspace_service.get_current_workspace(db)
    link = db.scalar(
        select(ProjectLink).where(
            ProjectLink.id == link_id, ProjectLink.workspace_id == ws.id
        )
    )
    if not link:
        raise ValueError(f"Link {link_id} not found.")
    title = link.title
    pid = link.project_id
    cid = link.client_id
    db.delete(link)
    workspace_service.log_activity(
        db,
        workspace_id=ws.id,
        project_id=pid,
        client_id=cid,
        entity_type="link",
        entity_id=link_id,
        action="deleted",
        summary=f"Deleted link '{title}'.",
    )
    db.commit()


# --- Project Activity History ---


def list_project_activity(
    db: Session, project_id: int, limit: int = 100
) -> List[ActivityEvent]:
    ws = workspace_service.get_current_workspace(db)
    project = _get_workspace_project(db, project_id, ws.id)
    return list(
        db.scalars(
            select(ActivityEvent)
            .where(ActivityEvent.project_id == project.id)
            .order_by(ActivityEvent.created_at.desc(), ActivityEvent.id.desc())
            .limit(limit)
        ).all()
    )
