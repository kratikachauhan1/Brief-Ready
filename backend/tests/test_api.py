from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.services import ai_extraction


@pytest.fixture()
def client(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(ai_extraction, "settings", replace(settings, gemini_api_key=""))
    db_file = tmp_path / "test_briefready.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _set_fk_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=engine, future=True
    )
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


def test_health_check(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["service"] == "BriefReady API"


def test_empty_dashboard_stats_are_zero(client: TestClient):
    res = client.get("/api/dashboard/stats")
    assert res.status_code == 200
    assert res.json() == {
        "total_projects": 0,
        "total_sources": 0,
        "requirements_extracted": 0,
        "missing_information": 0,
        "conflicts_detected": 0,
        "pending_approvals": 0,
    }


def test_project_crud_and_sources(client: TestClient):
    create_payload = {
        "name": "Acme Redesign",
        "project_type": "Web Application",
        "description": "Redesign customer onboarding portal",
        "initial_conversation": "Client: We need SSO login and mobile-friendly onboarding.",
        "conversation_title": "Discovery Call #1",
        "participants": "Client PM, Lead Engineer",
    }
    created = client.post("/api/projects", json=create_payload)
    assert created.status_code == 201
    project = created.json()
    project_id = project["id"]
    assert project["name"] == "Acme Redesign"
    assert project["status"] == "source_added"
    assert len(project["sources"]) == 1
    assert project["sources"][0]["title"] == "Discovery Call #1"
    assert project["requirements"] == []
    assert project["approvals"] == []

    # List projects
    listed = client.get("/api/projects")
    assert listed.status_code == 200
    items = listed.json()
    assert len(items) == 1
    assert items[0]["source_count"] == 1
    assert items[0]["requirement_count"] == 0

    # Add second source conversation
    src_res = client.post(
        f"/api/projects/{project_id}/sources",
        json={
            "title": "Follow-up Email",
            "source_type": "email_thread",
            "participants": "Client Sponsor",
            "raw_content": "Please support CSV export for onboarding reports.",
        },
    )
    assert src_res.status_code == 201
    assert src_res.json()["source_type"] == "email_thread"

    # Fetch project detail
    detail = client.get(f"/api/projects/{project_id}")
    assert detail.status_code == 200
    assert len(detail.json()["sources"]) == 2

    # Filter projects
    filtered = client.get("/api/projects", params={"search": "Acme"})
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1

    filtered_none = client.get("/api/projects", params={"search": "Nonexistent"})
    assert filtered_none.status_code == 200
    assert len(filtered_none.json()) == 0

    # Stats reflect real records (no fake AI counts)
    stats = client.get("/api/dashboard/stats").json()
    assert stats["total_projects"] == 1
    assert stats["total_sources"] == 2
    assert stats["requirements_extracted"] == 0
    assert stats["missing_information"] == 0
    assert stats["conflicts_detected"] == 0

    # Update project
    upd = client.patch(f"/api/projects/{project_id}", json={"status": "in_review"})
    assert upd.status_code == 200
    assert upd.json()["status"] == "in_review"

    # Delete project cascades
    deleted = client.delete(f"/api/projects/{project_id}")
    assert deleted.status_code == 200
    assert client.get(f"/api/projects/{project_id}").status_code == 404
    assert client.get("/api/dashboard/stats").json()["total_projects"] == 0


def test_not_found_errors(client: TestClient):
    assert client.get("/api/projects/999").status_code == 404
    assert client.get("/api/projects/999/sources").status_code == 404
    assert (
        client.post(
            "/api/projects/999/sources",
            json={"title": "Test", "raw_content": "Hello"},
        ).status_code
        == 404
    )
    assert client.delete("/api/projects/999").status_code == 404
