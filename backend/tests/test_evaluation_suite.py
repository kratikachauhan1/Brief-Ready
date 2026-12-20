import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.oauth_token import GoogleOAuthToken
from app.services import ai_extraction, google_meet_service


@pytest.fixture()
def eval_env(tmp_path: Path):
    db_file = tmp_path / "test_eval.db"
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
        yield TestingSessionLocal, test_client
    app.dependency_overrides.clear()
    engine.dispose()


# 16 labelled evaluation examples covering normal, vague, exclusions, negations,
# contradictions, corrections, Hinglish, multi-speaker, developer commitments,
# and unsupported AI claims.
LABELLED_EVAL_CASES = [
    pytest.param(
        "eval_01_normal_auth",
        "Client: Users must sign up and log in using email and password.",
        {
            "requirement_id": "REQ-E01",
            "title": "Email/Password Authentication",
            "description": "Users must register and log in with email and password.",
            "category": "security",
            "priority": "high",
            "status": "STATED",
            "confidence_score": 0.96,
            "explanation": "Explicit authentication requirement.",
            "actor_type": "client_request",
            "polarity": "requirement",
            "checklist_field": "Authentication",
            "exact_quotation": "Users must sign up and log in using email and password.",
            "speaker": "Client",
        },
        True,
        id="eval_01_normal_auth",
    ),
    pytest.param(
        "eval_02_normal_cart",
        "Client: Customers should be able to add items to a shopping cart and adjust quantities.",
        {
            "requirement_id": "REQ-E02",
            "title": "Shopping Cart Quantity Controls",
            "description": "Customers can add items to shopping cart and adjust quantities.",
            "category": "functional",
            "priority": "high",
            "status": "STATED",
            "confidence_score": 0.95,
            "explanation": "Explicitly stated cart behavior.",
            "actor_type": "client_request",
            "polarity": "requirement",
            "checklist_field": "Shopping cart",
            "exact_quotation": "Customers should be able to add items to a shopping cart and adjust quantities.",
            "speaker": "Client",
        },
        True,
        id="eval_02_normal_cart",
    ),
    pytest.param(
        "eval_03_vague_design",
        "Client: Make the website look modern and clean.",
        {
            "requirement_id": "REQ-E03",
            "title": "Modern and Clean Visual Design",
            "description": "Website should look modern and clean without concrete design specs.",
            "category": "non_functional",
            "priority": "medium",
            "status": "UNCLEAR",
            "confidence_score": 0.74,
            "explanation": "Subjective aesthetic terms lack measurable guidelines.",
            "actor_type": "client_request",
            "polarity": "requirement",
            "checklist_field": "Responsive design",
            "exact_quotation": "Make the website look modern and clean.",
            "speaker": "Client",
        },
        True,
        id="eval_03_vague_design",
    ),
    pytest.param(
        "eval_04_vague_fast_search",
        "Client: Search should be super fast.",
        {
            "requirement_id": "REQ-E04",
            "title": "Fast Product Search",
            "description": "Search performance expectation is vague with no latency target.",
            "category": "non_functional",
            "priority": "medium",
            "status": "UNCLEAR",
            "confidence_score": 0.7,
            "explanation": "'Super fast' is undefined.",
            "actor_type": "client_request",
            "polarity": "requirement",
            "checklist_field": "Search",
            "exact_quotation": "Search should be super fast.",
            "speaker": "Client",
        },
        True,
        id="eval_04_vague_fast_search",
    ),
    pytest.param(
        "eval_05_explicit_exclusion",
        "Client: Exclude multi-vendor marketplace features from phase 1.",
        {
            "requirement_id": "REQ-E05",
            "title": "Exclude Multi-Vendor Marketplace",
            "description": "Do not build multi-vendor marketplace features in phase 1.",
            "category": "scope_exclusion",
            "priority": "high",
            "status": "STATED",
            "confidence_score": 0.94,
            "explanation": "Explicit scope exclusion.",
            "actor_type": "client_request",
            "polarity": "exclusion",
            "exact_quotation": "Exclude multi-vendor marketplace features from phase 1.",
            "speaker": "Client",
        },
        True,
        id="eval_05_explicit_exclusion",
    ),
    pytest.param(
        "eval_06_negation_no_guest_checkout",
        "Client: We do NOT want guest checkout; users must register before buying.",
        {
            "requirement_id": "REQ-E06",
            "title": "Disallow Guest Checkout",
            "description": "Guest checkout is negated; registration is mandatory.",
            "category": "scope_exclusion",
            "priority": "high",
            "status": "STATED",
            "confidence_score": 0.95,
            "explanation": "Explicit negation of guest checkout.",
            "actor_type": "client_request",
            "polarity": "negation",
            "checklist_field": "Checkout",
            "exact_quotation": "We do NOT want guest checkout; users must register before buying.",
            "speaker": "Client",
        },
        True,
        id="eval_06_negation_no_guest_checkout",
    ),
    pytest.param(
        "eval_07_contradiction_payment",
        "Client A: Use Stripe only. Client B: Actually we only accept Cash on Delivery, no online cards.",
        {
            "requirement_id": "REQ-E07",
            "title": "Conflicting Payment Methods",
            "description": "Client A requested Stripe only while Client B insisted on COD only.",
            "category": "integration",
            "priority": "high",
            "status": "CONFLICT",
            "confidence_score": 0.9,
            "explanation": "Direct contradiction between two stakeholders.",
            "actor_type": "client_request",
            "polarity": "requirement",
            "checklist_field": "Payment gateway",
            "previous_statement": "Use Stripe only.",
            "exact_quotation": "Actually we only accept Cash on Delivery, no online cards.",
            "speaker": "Client B",
        },
        True,
        id="eval_07_contradiction_payment",
    ),
    pytest.param(
        "eval_08_correction_timeline",
        "Client: Launch in 4 weeks. Wait, correction: launch in 8 weeks after QA.",
        {
            "requirement_id": "REQ-E08",
            "title": "Updated 8-Week Delivery Timeline",
            "description": "Target launch updated to 8 weeks after QA.",
            "category": "constraint",
            "priority": "high",
            "status": "STATED",
            "confidence_score": 0.92,
            "explanation": "Later correction supersedes earlier 4-week estimate.",
            "actor_type": "shared_constraint",
            "polarity": "correction",
            "checklist_field": "Delivery timeline",
            "previous_statement": "Launch in 4 weeks.",
            "exact_quotation": "Wait, correction: launch in 8 weeks after QA.",
            "speaker": "Client",
        },
        True,
        id="eval_08_correction_timeline",
    ),
    pytest.param(
        "eval_09_hinglish_cod_and_cart",
        "Rahul: Hume ek simple checkout chahiye aur Cash on Delivery option bhi hona chahiye.",
        {
            "requirement_id": "REQ-E09",
            "title": "Simple Checkout with Cash on Delivery",
            "description": "Provide a simple checkout flow supporting Cash on Delivery.",
            "category": "functional",
            "priority": "high",
            "status": "STATED",
            "confidence_score": 0.89,
            "explanation": "Hinglish request clearly specifies checkout and COD.",
            "actor_type": "client_request",
            "polarity": "requirement",
            "checklist_field": "Checkout",
            "exact_quotation": "Hume ek simple checkout chahiye aur Cash on Delivery option bhi hona chahiye.",
            "speaker": "Rahul",
        },
        True,
        id="eval_09_hinglish_cod_and_cart",
    ),
    pytest.param(
        "eval_10_hinglish_vague_budget",
        "Priya: Budget abhi final nahi hai, baad mein dekhenge.",
        {
            "requirement_id": "REQ-E10",
            "title": "Undefined Project Budget",
            "description": "Budget is not finalized yet and deferred.",
            "category": "constraint",
            "priority": "medium",
            "status": "UNCLEAR",
            "confidence_score": 0.87,
            "explanation": "Hinglish statement defers budget decision.",
            "actor_type": "client_request",
            "polarity": "requirement",
            "checklist_field": "Budget",
            "exact_quotation": "Budget abhi final nahi hai, baad mein dekhenge.",
            "speaker": "Priya",
        },
        True,
        id="eval_10_hinglish_vague_budget",
    ),
    pytest.param(
        "eval_11_multispeaker_timestamp",
        "[00:12:40] Ananya (PM): Admin dashboard needs daily order export.",
        {
            "requirement_id": "REQ-E11",
            "title": "Admin Daily Order Export",
            "description": "Admin dashboard must allow exporting daily orders.",
            "category": "functional",
            "priority": "medium",
            "status": "STATED",
            "confidence_score": 0.93,
            "explanation": "Multi-speaker transcript with timestamp.",
            "actor_type": "client_request",
            "polarity": "requirement",
            "checklist_field": "Admin dashboard",
            "exact_quotation": "Admin dashboard needs daily order export.",
            "speaker": "Ananya (PM)",
            "timestamp": "00:12:40",
        },
        True,
        id="eval_11_multispeaker_timestamp",
    ),
    pytest.param(
        "eval_12_developer_commitment",
        "[00:15:00] Dev Lead: We will deploy automated backups and SSL certificates.",
        {
            "requirement_id": "REQ-E12",
            "title": "Automated Backups and SSL Commitment",
            "description": "Development team committed to automated backups and SSL.",
            "category": "security",
            "priority": "high",
            "status": "STATED",
            "confidence_score": 0.91,
            "explanation": "Developer commitment separated from client requests.",
            "actor_type": "developer_commitment",
            "polarity": "requirement",
            "checklist_field": "Security",
            "exact_quotation": "We will deploy automated backups and SSL certificates.",
            "speaker": "Dev Lead",
            "timestamp": "00:15:00",
        },
        True,
        id="eval_12_developer_commitment",
    ),
    pytest.param(
        "eval_13_missing_checklist_field",
        "Client: We only discussed product catalogue today.",
        {
            "requirement_id": "REQ-E13",
            "title": "Missing Shipping Integration Details",
            "description": "Shipping rules and carrier integrations were not mentioned.",
            "category": "integration",
            "priority": "medium",
            "status": "MISSING",
            "confidence_score": 0.88,
            "explanation": "Absent from source despite E-commerce checklist.",
            "actor_type": "unspecified",
            "polarity": "requirement",
            "checklist_field": "Shipping",
            "exact_quotation": None,
        },
        True,
        id="eval_13_missing_checklist_field",
    ),
    pytest.param(
        "eval_14_unsupported_ai_claim",
        "Client: We need basic product categories.",
        {
            "requirement_id": "REQ-E14",
            "title": "Hallucinated Blockchain Loyalty",
            "description": "Client wants blockchain NFT loyalty points.",
            "category": "functional",
            "priority": "low",
            "status": "STATED",
            "confidence_score": 0.55,
            "explanation": "Unsupported AI claim test.",
            "actor_type": "client_request",
            "polarity": "requirement",
            "exact_quotation": "We definitely want NFT loyalty tokens on Solana.",
        },
        False,  # Must be flagged as unverified!
        id="eval_14_unsupported_ai_claim",
    ),
    pytest.param(
        "eval_15_product_management_stated",
        "Client: Store managers must be able to add, edit, and archive products.",
        {
            "requirement_id": "REQ-E15",
            "title": "Product Management CRUD",
            "description": "Managers can add, edit, and archive products.",
            "category": "functional",
            "priority": "high",
            "status": "STATED",
            "confidence_score": 0.96,
            "explanation": "Explicit product management requirement.",
            "actor_type": "client_request",
            "polarity": "requirement",
            "checklist_field": "Product management",
            "exact_quotation": "Store managers must be able to add, edit, and archive products.",
            "speaker": "Client",
        },
        True,
        id="eval_15_product_management_stated",
    ),
    pytest.param(
        "eval_16_order_management_stated",
        "Client: Track orders from placed to shipped to delivered.",
        {
            "requirement_id": "REQ-E16",
            "title": "Order Lifecycle Tracking",
            "description": "Track orders across placed, shipped, and delivered states.",
            "category": "functional",
            "priority": "high",
            "status": "STATED",
            "confidence_score": 0.94,
            "explanation": "Explicit order management requirement.",
            "actor_type": "client_request",
            "polarity": "requirement",
            "checklist_field": "Order management",
            "exact_quotation": "Track orders from placed to shipped to delivered.",
            "speaker": "Client",
        },
        True,
        id="eval_16_order_management_stated",
    ),
]


@pytest.mark.parametrize(
    "case_name,source_text,req_payload,expected_verified",
    LABELLED_EVAL_CASES,
)
def test_labelled_evaluation_cases(
    eval_env, monkeypatch, case_name, source_text, req_payload, expected_verified
):
    _, client = eval_env
    monkeypatch.setattr(
        ai_extraction, "settings", replace(settings, gemini_api_key="eval-key")
    )

    def mock_gemini_transport(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": json.dumps({"requirements": [req_payload]})}]
                        }
                    }
                ]
            },
        )

    real_analyze = ai_extraction.analyze_source
    monkeypatch.setattr(
        ai_extraction,
        "analyze_source",
        lambda db, project_id, source_id: real_analyze(
            db,
            project_id,
            source_id,
            http_client=httpx.Client(transport=httpx.MockTransport(mock_gemini_transport)),
        ),
    )

    res = client.post(
        "/api/projects",
        json={
            "name": f"Case {case_name}",
            "project_type": "E-commerce",
            "initial_conversation": source_text,
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert len(data["requirements"]) == 1
    saved_req = data["requirements"][0]
    assert saved_req["status"] == req_payload["status"]
    assert saved_req["approval_status"] == "pending"
    assert saved_req["evidence_references"][0]["is_verified"] is expected_verified
    if not expected_verified:
        assert "Evidence verification warning" in saved_req["explanation"]
    if req_payload.get("previous_statement"):
        assert len(saved_req["history_entries"]) >= 1


def test_eval_17_invalid_gemini_api_response_handled_gracefully(eval_env, monkeypatch):
    _, client = eval_env
    monkeypatch.setattr(
        ai_extraction, "settings", replace(settings, gemini_api_key="eval-key")
    )

    def invalid_json_transport(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": "NOT VALID JSON {{{"}]}}]},
        )

    real_analyze = ai_extraction.analyze_source
    monkeypatch.setattr(
        ai_extraction,
        "analyze_source",
        lambda db, project_id, source_id: real_analyze(
            db,
            project_id,
            source_id,
            http_client=httpx.Client(transport=httpx.MockTransport(invalid_json_transport)),
        ),
    )

    res = client.post(
        "/api/projects",
        json={
            "name": "Invalid AI Output Test",
            "project_type": "E-commerce",
            "initial_conversation": "Client: Need checkout.",
        },
    )
    assert res.status_code == 201
    data = res.json()
    # Source is still preserved even when AI output is invalid
    assert len(data["sources"]) == 1
    assert data["latest_analysis"]["status"] == "failed"
    assert "schema validation" in data["latest_analysis"]["message"]


def test_eval_18_missing_google_meet_transcript_handled_gracefully(eval_env, monkeypatch):
    SessionLocal, client = eval_env
    monkeypatch.setattr(
        google_meet_service,
        "settings",
        replace(settings, google_client_id="cid", google_client_secret="csec"),
    )

    proj = client.post(
        "/api/projects",
        json={"name": "Missing Meet Transcript", "project_type": "E-commerce"},
    ).json()

    with SessionLocal() as db:
        db.add(
            GoogleOAuthToken(
                provider="google_meet",
                account_email="pm@demo.com",
                access_token="tok",
                expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            )
        )
        db.commit()

    def empty_entries_transport(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"transcriptEntries": []})

    real_import = google_meet_service.import_meeting_transcript
    monkeypatch.setattr(
        google_meet_service,
        "import_meeting_transcript",
        lambda **kwargs: real_import(
            **kwargs,
            http_client=httpx.Client(transport=httpx.MockTransport(empty_entries_transport)),
        ),
    )

    res = client.post(
        "/api/integrations/google-meet/import",
        json={
            "project_id": proj["id"],
            "conference_record_name": "conferenceRecords/conf-empty",
            "transcript_name": "conferenceRecords/conf-empty/transcripts/tr-empty",
        },
    )
    assert res.status_code == 404
    assert "no recorded speech entries" in res.json()["detail"].lower()


def test_end_to_end_ecommerce_review_questions_brief_approval_and_pdf(eval_env, monkeypatch):
    _, client = eval_env
    monkeypatch.setattr(
        ai_extraction, "settings", replace(settings, gemini_api_key="eval-key")
    )

    conv = (
        "Client: We need email/password Authentication and a Product catalogue.\n"
        "Client: Do NOT include a mobile app.\n"
        "Client: Payment gateway could be Stripe or Razorpay, not decided yet."
    )

    fake_json = {
        "requirements": [
            {
                "requirement_id": "REQ-001",
                "title": "Email/Password Authentication",
                "description": "Support email and password login.",
                "category": "security",
                "priority": "high",
                "status": "STATED",
                "confidence_score": 0.95,
                "explanation": "Explicitly stated.",
                "actor_type": "client_request",
                "polarity": "requirement",
                "checklist_field": "Authentication",
                "exact_quotation": "We need email/password Authentication and a Product catalogue.",
            },
            {
                "requirement_id": "REQ-002",
                "title": "Exclude Mobile App",
                "description": "Do not build a native mobile app.",
                "category": "scope_exclusion",
                "priority": "medium",
                "status": "STATED",
                "confidence_score": 0.93,
                "explanation": "Explicit exclusion.",
                "actor_type": "client_request",
                "polarity": "exclusion",
                "exact_quotation": "Do NOT include a mobile app.",
            },
            {
                "requirement_id": "REQ-003",
                "title": "Payment Gateway Conflict",
                "description": "Client undecided between Stripe and Razorpay.",
                "category": "integration",
                "priority": "high",
                "status": "CONFLICT",
                "confidence_score": 0.85,
                "explanation": "Multiple options conflicting.",
                "actor_type": "client_request",
                "polarity": "requirement",
                "checklist_field": "Payment gateway",
                "exact_quotation": "Payment gateway could be Stripe or Razorpay, not decided yet.",
            },
        ]
    }

    def mock_gemini(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": json.dumps(fake_json)}]}}]},
        )

    real_analyze = ai_extraction.analyze_source
    monkeypatch.setattr(
        ai_extraction,
        "analyze_source",
        lambda db, project_id, source_id: real_analyze(
            db,
            project_id,
            source_id,
            http_client=httpx.Client(transport=httpx.MockTransport(mock_gemini)),
        ),
    )

    # 1. Create E-commerce project
    proj = client.post(
        "/api/projects",
        json={
            "name": "ShopFlow E-Commerce",
            "project_type": "E-commerce",
            "initial_conversation": conv,
        },
    ).json()
    pid = proj["id"]
    reqs = {r["code"]: r for r in proj["requirements"]}

    # 2. Check E-commerce 15-field checklist
    checklist = client.get(f"/api/projects/{pid}/checklist").json()
    assert len(checklist["items"]) == 15
    by_field = {i["field"]: i["coverage_status"] for i in checklist["items"]}
    assert by_field["Authentication"] == "COVERED"
    assert by_field["Payment gateway"] == "CONFLICT"
    assert by_field["Shipping"] == "MISSING"

    # 3. Before human approval, brief confirmed_requirements must be empty!
    brief_before = client.get(f"/api/projects/{pid}/brief").json()
    assert brief_before["confirmed_requirements"] == []

    # 4. Resolve conflict on REQ-003 (preserves history) & approve REQ-001
    resolved = client.post(
        f"/api/projects/{pid}/requirements/{reqs['REQ-003']['id']}/resolve-conflict",
        json={
            "resolved_description": "Use Stripe as primary payment gateway.",
            "resolution_note": "Client confirmed Stripe via follow-up call.",
            "new_status": "STATED",
        },
    ).json()
    assert resolved["status"] == "STATED"
    assert resolved["previous_statement"] is not None
    assert len(resolved["history_entries"]) >= 1

    approved = client.post(
        f"/api/projects/{pid}/requirements/{reqs['REQ-001']['id']}/approve",
        json={"decision": "approved", "reviewer_name": "Kratika"},
    ).json()
    assert approved["approval_status"] == "approved"

    # 5. Generate client questions for missing E-commerce checklist items
    questions = client.post(f"/api/projects/{pid}/questions/generate").json()
    assert len(questions) >= 10
    assert any("payment gateway" in q["question_text"].lower() or q["checklist_field"] == "Shipping" for q in questions)

    # 6. Update brief, approve final brief, and export PDF
    client.patch(
        f"/api/projects/{pid}/brief",
        json={"client_objectives": "Launch a fast B2C storefront."},
    )
    final_brief = client.post(
        f"/api/projects/{pid}/brief/approve",
        json={"reviewer_name": "Kratika", "decision": "approved"},
    ).json()
    assert final_brief["approval_status"] == "approved"
    assert len(final_brief["confirmed_requirements"]) == 1
    assert final_brief["confirmed_requirements"][0]["code"] == "REQ-001"
    assert len(final_brief["explicit_exclusions"]) == 1

    pdf_res = client.get(f"/api/projects/{pid}/brief/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")
