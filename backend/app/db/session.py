from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.base import Base

is_sqlite = settings.database_url.startswith("sqlite")
if is_sqlite and ":memory:" not in settings.database_url:
    raw_sqlite_path = settings.database_url.split("sqlite:///", 1)[-1].split("?", 1)[0]
    if raw_sqlite_path:
        db_parent = Path(raw_sqlite_path).parent
        if str(db_parent) not in {"", "."}:
            db_parent.mkdir(parents=True, exist_ok=True)
connect_args = {"check_same_thread": False} if is_sqlite else {}

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    pool_pre_ping=not is_sqlite,
    future=True,
)


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    if is_sqlite:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    future=True,
)


def _ensure_sqlite_columns() -> None:
    """Add new columns to existing SQLite tables without dropping user data."""
    if not is_sqlite:
        return

    migrations = {
        "projects": {
            "checklist_json": "TEXT",
        },
        "requirements": {
            "source_id": "INTEGER REFERENCES sources(id) ON DELETE SET NULL",
            "confidence_score": "FLOAT",
            "explanation": "TEXT",
            "actor_type": "VARCHAR(50) NOT NULL DEFAULT 'client_request'",
            "polarity": "VARCHAR(50) NOT NULL DEFAULT 'requirement'",
            "checklist_field": "VARCHAR(120)",
            "previous_statement": "TEXT",
            "conflict_resolution_note": "TEXT",
            "conflict_resolved": "BOOLEAN NOT NULL DEFAULT 0",
            "approval_status": "VARCHAR(40) NOT NULL DEFAULT 'pending'",
        },
        "evidence_references": {
            "is_verified": "BOOLEAN NOT NULL DEFAULT 0",
        },
        "transcript_suggestions": {
            "classification": "VARCHAR(40) NOT NULL DEFAULT 'unspecified'",
            "source_date_label": "VARCHAR(80)",
            "edited_by_user": "BOOLEAN NOT NULL DEFAULT 0",
            "linked_task_id": "INTEGER REFERENCES tasks(id) ON DELETE SET NULL",
        },
        "tasks": {
            "origin_type": "VARCHAR(50)",
            "origin_quote": "TEXT",
            "origin_speaker": "VARCHAR(150)",
            "origin_timestamp": "VARCHAR(80)",
            "why_created": "TEXT",
        },
    }

    inspector = inspect(engine)
    with engine.begin() as conn:
        for table_name, columns in migrations.items():
            if not inspector.has_table(table_name):
                continue
            existing = {col["name"] for col in inspector.get_columns(table_name)}
            for col_name, col_ddl in columns.items():
                if col_name not in existing:
                    conn.execute(
                        text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_ddl}")
                    )


def init_db() -> None:
    """Create database tables and apply lightweight column migrations."""
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_columns()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
