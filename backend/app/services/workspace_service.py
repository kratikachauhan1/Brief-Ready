import json
import threading
from typing import Any, List, Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.project_management import ActivityEvent
from app.models.workspace import User, Workspace, WorkspaceMember

DEFAULT_USER_EMAIL = "local@briefready.app"
DEFAULT_USER_NAME = "Workspace Owner"
DEFAULT_WORKSPACE_SLUG = "personal"
DEFAULT_WORKSPACE_NAME = "Personal Workspace"

_DEFAULT_BOOTSTRAP_LOCK = threading.Lock()


def project_workspace_filter(project_model, workspace_id: int):
    """Scope project queries to the workspace while keeping legacy NULL rows accessible."""
    return (project_model.workspace_id == workspace_id) | (
        project_model.workspace_id.is_(None)
    )


def ensure_default_user_and_workspace(db: Session) -> tuple[User, Workspace]:
    """Return (and lazily create) the default local user and workspace safely under concurrency."""
    user = db.scalar(select(User).where(User.email == DEFAULT_USER_EMAIL))
    workspace = db.scalar(select(Workspace).where(Workspace.slug == DEFAULT_WORKSPACE_SLUG))

    if user and workspace:
        membership = db.scalar(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == workspace.id,
                WorkspaceMember.user_id == user.id,
            )
        )
        if membership:
            return user, workspace

    # Serialize bootstrap across concurrent requests (prevents UNIQUE constraint 500s on cold start)
    with _DEFAULT_BOOTSTRAP_LOCK:
        try:
            user = db.scalar(select(User).where(User.email == DEFAULT_USER_EMAIL))
            created = False
            if not user:
                user = User(
                    email=DEFAULT_USER_EMAIL,
                    full_name=DEFAULT_USER_NAME,
                    password_hash=None,
                    is_active=True,
                    is_local_default=True,
                )
                db.add(user)
                db.flush()
                created = True

            workspace = db.scalar(
                select(Workspace).where(Workspace.slug == DEFAULT_WORKSPACE_SLUG)
            )
            if not workspace:
                workspace = Workspace(
                    name=DEFAULT_WORKSPACE_NAME,
                    slug=DEFAULT_WORKSPACE_SLUG,
                    workspace_type="individual",
                )
                db.add(workspace)
                db.flush()
                created = True

            membership = db.scalar(
                select(WorkspaceMember).where(
                    WorkspaceMember.workspace_id == workspace.id,
                    WorkspaceMember.user_id == user.id,
                )
            )
            if not membership:
                db.add(
                    WorkspaceMember(
                        workspace_id=workspace.id,
                        user_id=user.id,
                        role="owner",
                    )
                )
                db.flush()
                created = True

            if created:
                db.commit()
                db.refresh(user)
                db.refresh(workspace)
            return user, workspace
        except IntegrityError:
            # Another worker/process won the race — roll back cleanly and re-read existing rows
            db.rollback()
            user = db.scalar(select(User).where(User.email == DEFAULT_USER_EMAIL))
            workspace = db.scalar(
                select(Workspace).where(Workspace.slug == DEFAULT_WORKSPACE_SLUG)
            )
            if not user or not workspace:
                raise
            return user, workspace


def get_current_workspace(db: Session) -> Workspace:
    """Return the active workspace."""
    _, workspace = ensure_default_user_and_workspace(db)
    return workspace


def get_current_user(db: Session) -> User:
    """Return the active local user."""
    user, _ = ensure_default_user_and_workspace(db)
    return user


def list_workspace_members(db: Session, workspace_id: int) -> List[WorkspaceMember]:
    stmt = (
        select(WorkspaceMember)
        .options(selectinload(WorkspaceMember.user))
        .where(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.id.asc())
    )
    return list(db.scalars(stmt).all())


def log_activity(
    db: Session,
    *,
    workspace_id: int,
    entity_type: str,
    action: str,
    summary: str,
    project_id: Optional[int] = None,
    client_id: Optional[int] = None,
    entity_id: Optional[int] = None,
    details: Optional[dict[str, Any]] = None,
    actor_name: str = DEFAULT_USER_NAME,
) -> ActivityEvent:
    """Append an activity event within the current DB transaction (caller commits)."""
    event = ActivityEvent(
        workspace_id=workspace_id,
        project_id=project_id,
        client_id=client_id,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        summary=summary[:500],
        details_json=json.dumps(details) if details else None,
        actor_name=actor_name[:150] or DEFAULT_USER_NAME,
    )
    db.add(event)
    return event
