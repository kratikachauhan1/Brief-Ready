import json
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.project import Project
from app.models.requirement import Requirement
from app.models.requirement_history import RequirementHistory
from app.models.source import Source
from app.services import ai_extraction


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "pm_test.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)

    def _override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc, TestingSession
    app.dependency_overrides.clear()
    engine.dispose()


def test_workspace_client_project_and_full_pm_crud(client):
    tc, _ = client

    # 1. Default workspace & owner exist automatically without login
    ws_resp = tc.get("/api/workspace")
    assert ws_resp.status_code == 200
    ws = ws_resp.json()
    assert ws["slug"] == "personal"
    assert ws["workspace_type"] == "individual"
    assert len(ws["members"]) == 1
    assert ws["members"][0]["role"] == "owner"

    ws_upd = tc.patch("/api/workspace", json={"name": "Studio Brief", "workspace_type": "agency"})
    assert ws_upd.status_code == 200
    assert ws_upd.json()["name"] == "Studio Brief"
    assert ws_upd.json()["workspace_type"] == "agency"

    # 2. Client CRUD & client links
    c_resp = tc.post(
        "/api/clients",
        json={
            "name": "Maya Sharma",
            "company_name": "Northstar Studio",
            "email": "maya@northstar.test",
            "phone": "+91 98000 00000",
            "website": "https://northstar.test",
            "notes": "Prefers async Friday updates.",
        },
    )
    assert c_resp.status_code == 201
    client_id = c_resp.json()["id"]

    cl_link = tc.post(
        f"/api/clients/{client_id}/links",
        json={
            "title": "Brand Guidelines",
            "url": "https://figma.com/file/abc",
            "link_type": "design",
        },
    )
    assert cl_link.status_code == 201

    # 3. Multiple projects under the same client with PM fields
    today = date.today()
    p1 = tc.post(
        "/api/projects",
        json={
            "name": "Website Redesign",
            "project_type": "UI/UX Redesign",
            "client_id": client_id,
            "status": "in_progress",
            "priority": "high",
            "start_date": str(today - timedelta(days=5)),
            "target_end_date": str(today + timedelta(days=20)),
            "budget": "4500.00",
            "currency": "USD",
            "description": "Homepage and mobile layout revamp.",
        },
    )
    assert p1.status_code == 201
    p1_id = p1.json()["id"]
    assert p1.json()["client_name"] == "Maya Sharma"
    assert p1.json()["status"] == "in_progress"
    assert p1.json()["priority"] == "high"

    p2 = tc.post(
        "/api/projects",
        json={
            "name": "Brand Refresh",
            "project_type": "Other",
            "client_id": client_id,
            "status": "planning",
            "priority": "medium",
        },
    )
    assert p2.status_code == 201

    # Filter projects by client_id and status
    filtered = tc.get(f"/api/projects?client_id={client_id}&status=in_progress")
    assert filtered.status_code == 200
    assert [p["id"] for p in filtered.json()] == [p1_id]

    # 4. Milestones
    ms = tc.post(
        f"/api/projects/{p1_id}/milestones",
        json={
            "title": "Wireframes Sign-Off",
            "description": "Desktop and mobile wireframes.",
            "due_date": str(today + timedelta(days=7)),
            "status": "in_progress",
        },
    )
    assert ms.status_code == 201
    ms_id = ms.json()["id"]

    # 5. Tasks (project-level and workspace-wide, including overdue detection)
    t_overdue = tc.post(
        f"/api/projects/{p1_id}/tasks",
        json={
            "title": "Finalize hero copy",
            "milestone_id": ms_id,
            "status": "in_progress",
            "priority": "urgent",
            "due_date": str(today - timedelta(days=2)),
        },
    )
    assert t_overdue.status_code == 201
    assert t_overdue.json()["is_overdue"] is True
    assert t_overdue.json()["milestone_title"] == "Wireframes Sign-Off"

    t_done = tc.post(
        "/api/tasks",
        json={
            "project_id": p1_id,
            "title": "Audit existing pages",
            "milestone_id": ms_id,
            "status": "completed",
            "priority": "low",
        },
    )
    assert t_done.status_code == 201
    assert t_done.json()["completed_at"] is not None

    overdue_list = tc.get("/api/tasks?overdue=true")
    assert overdue_list.status_code == 200
    assert len(overdue_list.json()) == 1
    assert overdue_list.json()[0]["title"] == "Finalize hero copy"

    # Update task status to completed -> clears overdue
    t_upd = tc.patch(f"/api/tasks/{t_overdue.json()['id']}", json={"status": "completed"})
    assert t_upd.status_code == 200
    assert t_upd.json()["is_overdue"] is False

    # Milestone task counts reflect both completed tasks
    ms_list = tc.get(f"/api/projects/{p1_id}/milestones").json()
    assert ms_list[0]["task_count"] == 2
    assert ms_list[0]["completed_task_count"] == 2

    # 6. Client feedback & approval workflow
    fb = tc.post(
        f"/api/projects/{p1_id}/feedback",
        json={
            "deliverable": "Homepage Mockup v1",
            "description": "Make the hero CTA stronger on mobile.",
            "status": "changes_required",
            "action_required": True,
        },
    )
    assert fb.status_code == 201
    fb_id = fb.json()["id"]

    fb_upd = tc.patch(
        f"/api/projects/{p1_id}/feedback/{fb_id}",
        json={"status": "approved", "response_notes": "Updated CTA contrast and size."},
    )
    assert fb_upd.status_code == 200
    assert fb_upd.json()["approval_status"] == "approved"
    assert fb_upd.json()["action_required"] is False

    # 7. Decisions & Commitments
    cm = tc.post(
        f"/api/projects/{p1_id}/commitments",
        json={
            "kind": "commitment",
            "party": "freelancer",
            "title": "Deliver revised Figma link by Friday",
            "due_date": str(today + timedelta(days=3)),
        },
    )
    assert cm.status_code == 201
    dec = tc.post(
        f"/api/projects/{p1_id}/commitments",
        json={
            "kind": "decision",
            "party": "shared",
            "title": "Use Tailwind CSS for responsive grid",
        },
    )
    assert dec.status_code == 201
    assert len(tc.get(f"/api/projects/{p1_id}/commitments").json()) == 2

    # 8. Project Documents & Links
    lk = tc.post(
        f"/api/projects/{p1_id}/links",
        json={
            "title": "GitHub Repo",
            "url": "https://github.com/northstar/web",
            "link_type": "repo",
        },
    )
    assert lk.status_code == 201

    # 9. Unified Client Detail & Project Activity History
    c_detail = tc.get(f"/api/clients/{client_id}")
    assert c_detail.status_code == 200
    cd = c_detail.json()
    assert cd["project_count"] == 2
    assert len(cd["feedback_items"]) == 1
    assert len(cd["links"]) == 2  # client link + project link
    assert len(cd["activity_events"]) >= 5

    activity = tc.get(f"/api/projects/{p1_id}/activity")
    assert activity.status_code == 200
    entity_types = {e["entity_type"] for e in activity.json()}
    assert {"project", "milestone", "task", "feedback", "commitment", "decision", "link"}.issubset(
        entity_types
    )


def test_duplicate_source_external_ref_prevented(client):
    tc, _ = client
    p = tc.post("/api/projects", json={"name": "Meet Test", "project_type": "Other"}).json()
    pid = p["id"]

    first = tc.post(
        f"/api/projects/{pid}/sources",
        json={
            "title": "Discovery Call",
            "source_type": "google_meet",
            "raw_content": "Client wants login.",
            "external_ref": "conferenceRecords/abc-123",
            "analyze": False,
        },
    )
    assert first.status_code == 201

    dup = tc.post(
        f"/api/projects/{pid}/sources",
        json={
            "title": "Discovery Call Duplicate",
            "source_type": "google_meet",
            "raw_content": "Client wants login.",
            "external_ref": "conferenceRecords/abc-123",
            "analyze": False,
        },
    )
    assert dup.status_code == 409

    # Manual conversations with NULL external_ref remain unrestricted
    m1 = tc.post(
        f"/api/projects/{pid}/sources",
        json={"title": "Note 1", "raw_content": "First note", "analyze": False},
    )
    m2 = tc.post(
        f"/api/projects/{pid}/sources",
        json={"title": "Note 2", "raw_content": "Second note", "analyze": False},
    )
    assert m1.status_code == 201 and m2.status_code == 201


def test_ai_reanalysis_preserves_approvals_and_history(client, monkeypatch):
    _, SessionLocal = client
    db = SessionLocal()

    proj = Project(name="Ecom", project_type="E-commerce", status="planning")
    db.add(proj)
    db.flush()
    src = Source(
        project_id=proj.id,
        title="Kickoff",
        source_type="manual_conversation",
        raw_content="Client: We need Razorpay checkout and mobile responsive pages.",
    )
    db.add(src)
    db.flush()
    req = Requirement(
        project_id=proj.id,
        source_id=src.id,
        code="REQ-001",
        title="Payment gateway",
        description="Support Razorpay checkout.",
        status="STATED",
        approval_status="approved",
    )
    db.add(req)
    db.flush()
    db.add(
        RequirementHistory(
            requirement_id=req.id,
            change_type="approval_decision",
            previous_status="pending",
            new_status="approved",
            previous_description="Support Razorpay checkout.",
            new_description="Support Razorpay checkout.",
            note="Approved by client lead",
            changed_by="Maya",
        )
    )
    db.commit()

    def _mock_post(*args, **kwargs):
        payload = {
            "requirements": [
                {
                    "requirement_id": "REQ-001",
                    "title": "Payment gateway",
                    "description": "Support Stripe and Razorpay checkout.",
                    "category": "integration",
                    "priority": "high",
                    "status": "CONFLICT",
                    "confidence_score": 0.9,
                    "explanation": "Re-analysis proposed change.",
                    "actor_type": "client_request",
                    "polarity": "requirement",
                    "checklist_field": "Payment gateway",
                    "exact_quotation": "Razorpay checkout",
                },
                {
                    "requirement_id": "REQ-002",
                    "title": "Responsive design",
                    "description": "Mobile responsive pages required.",
                    "category": "functional",
                    "priority": "medium",
                    "status": "STATED",
                    "confidence_score": 0.95,
                    "explanation": "Explicitly stated.",
                    "actor_type": "client_request",
                    "polarity": "requirement",
                    "checklist_field": "Responsive design",
                    "exact_quotation": "mobile responsive pages",
                },
            ]
        }
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]},
        )

    from dataclasses import replace

    monkeypatch.setattr(ai_extraction, "settings", replace(settings, gemini_api_key="test-key"))
    monkeypatch.setattr(httpx.Client, "post", _mock_post)

    # Trigger re-analysis
    summary = ai_extraction.analyze_source(db, proj.id, src.id)
    assert summary.status == "completed"
    assert summary.extracted_count == 2

    db.expire_all()
    refreshed_req = db.get(Requirement, req.id)
    assert refreshed_req is not None
    # Human-approved description and status MUST be preserved!
    assert refreshed_req.approval_status == "approved"
    assert refreshed_req.description == "Support Razorpay checkout."
    # Original history + new ai_reanalysis_proposal must both exist!
    change_types = {h.change_type for h in refreshed_req.history_entries}
    assert "approval_decision" in change_types
    assert "ai_reanalysis_proposal" in change_types
    db.close()


def test_alembic_migration_on_backup_db_preserves_all_data(tmp_path: Path):
    backup = Path(__file__).resolve().parent.parent / "briefready.db.bak"
    if not backup.exists():
        pytest.skip("briefready.db.bak not present")

    test_db = tmp_path / "mig_copy.db"
    shutil.copy2(backup, test_db)

    def _counts(db_path: Path):
        conn = sqlite3.connect(db_path)
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
            ).fetchall()
        ]
        counts = {t: conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tables}
        conn.close()
        return counts

    before = _counts(test_db)

    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{test_db.as_posix()}"
    res = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(backup.parent),
        env=env,
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stderr

    after = _counts(test_db)
    for table, count in before.items():
        assert after[table] == count, f"Row count changed for {table}: {count} -> {after[table]}"

    conn = sqlite3.connect(test_db)
    assert conn.execute("SELECT COUNT(*) FROM workspaces").fetchone()[0] >= 1
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] >= 1
    assert conn.execute("SELECT COUNT(*) FROM projects WHERE workspace_id IS NOT NULL").fetchone()[0] == before["projects"]
    assert conn.execute("SELECT COUNT(*) FROM google_oauth_tokens WHERE workspace_id IS NOT NULL").fetchone()[0] == before["google_oauth_tokens"]
    conn.close()
