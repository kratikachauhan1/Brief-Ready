from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.brief import ProjectBrief
from app.models.client import Client
from app.models.evidence import EvidenceReference
from app.models.live import TranscriptChunk
from app.models.meeting import Meeting
from app.models.project import Project
from app.models.project_management import (
    ActivityEvent,
    ClientFeedback,
    Commitment,
    Milestone,
    ProjectLink,
    Task,
)
from app.models.question import ClientQuestion
from app.models.requirement import Requirement
from app.models.source import Source
from app.models.transcript_suggestion import TranscriptSuggestion
from app.services import workspace_service


def _hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def seed_if_empty(db: Session) -> dict:
    """Seed realistic starter workspace records ONLY on a fresh empty installation.

    Never deletes, modifies, or overwrites existing client or project data.
    """
    _, ws = workspace_service.ensure_default_user_and_workspace(db)
    client_count = (
        db.scalar(select(func.count(Client.id)).where(Client.workspace_id == ws.id)) or 0
    )
    project_count = (
        db.scalar(
            select(func.count(Project.id)).where(
                workspace_service.project_workspace_filter(Project, ws.id)
            )
        )
        or 0
    )
    if client_count > 0 or project_count > 0:
        return {"seeded": False, "reason": "workspace_already_has_data"}
    result = seed_sample_records(db, workspace_id=ws.id)
    return {"seeded": True, **result}


def seed_sample_records(db: Session, *, workspace_id: int | None = None) -> dict:
    """Insert realistic freelancer/agency records idempotently (skips existing client names)."""
    if workspace_id is None:
        _, ws = workspace_service.ensure_default_user_and_workspace(db)
        workspace_id = ws.id

    today = date.today()
    now_dt = datetime.now(timezone.utc)

    def _get_or_create_client(**kwargs) -> tuple[Client, bool]:
        existing = db.scalar(
            select(Client).where(
                Client.workspace_id == workspace_id,
                Client.name == kwargs["name"],
            )
        )
        if existing:
            return existing, False
        row = Client(workspace_id=workspace_id, **kwargs)
        db.add(row)
        db.flush()
        return row, True

    c_northstar, created_ns = _get_or_create_client(
        name="Northstar Health Labs",
        company_name="Northstar Health Labs",
        email="maya.patel@northstarhealth.example",
        phone="+1 (415) 555-0142",
        website="https://northstarhealth.example",
        company_info="Digital diagnostics startup offering clinician-reviewed home wellness kits.",
        contact_info="Primary: Maya Patel (VP of Product). Secondary: Dr. Owen Brooks.",
        notes="Prefers weekly Thursday progress reviews and accessible mobile-first copy.",
        created_at=now_dt - timedelta(days=18),
        updated_at=now_dt - timedelta(days=1),
    )
    c_velour, created_vl = _get_or_create_client(
        name="Velour Commerce",
        company_name="Velour Commerce",
        email="carlos.mendez@velourcommerce.example",
        phone="+1 (312) 555-0198",
        website="https://velourcommerce.example",
        company_info="Direct-to-consumer modular furniture brand with 18k monthly shoppers.",
        contact_info="Primary: Carlos Mendez (Head of Digital).",
        notes="Peak seasonal campaign launch targeted for Q1 2027.",
        created_at=now_dt - timedelta(days=14),
        updated_at=now_dt - timedelta(days=2),
    )
    c_civic, created_cv = _get_or_create_client(
        name="CivicPulse Analytics",
        company_name="CivicPulse Analytics",
        email="hannah.chen@civicpulse.example",
        phone="+1 (646) 555-0174",
        website="https://civicpulse.example",
        company_info="B2B civic analytics platform for city transit and sustainability teams.",
        contact_info="Primary: Hannah Chen (Operations Director).",
        notes="Requires WCAG AA contrast compliance and board-ready PDF exports.",
        created_at=now_dt - timedelta(days=10),
        updated_at=now_dt - timedelta(days=1),
    )

    if not (created_ns or created_vl or created_cv):
        return {"clients_added": 0, "projects_added": 0, "reason": "already_seeded"}

    # --- 5 Projects across the 3 Clients ---
    p_patient_portal = Project(
        workspace_id=workspace_id,
        client_id=c_northstar.id,
        name="Patient Portal Redesign",
        project_type="UI/UX Redesign",
        description=(
            "Redesign of the lab results portal, appointment rescheduling, and "
            "clinician follow-up messaging for mobile-first patients."
        ),
        status="in_progress",
        priority="high",
        start_date=today - timedelta(days=14),
        target_end_date=today + timedelta(days=22),
        budget=Decimal("18500.00"),
        currency="USD",
        checklist_json=json.dumps(
            [
                {"key": "brand_assets", "label": "Brand & design system received", "completed": True},
                {"key": "user_flows", "label": "Core patient flows confirmed", "completed": True},
                {"key": "compliance_copy", "label": "Legal/HIPAA disclaimer approved", "completed": False},
                {"key": "mobile_breakpoints", "label": "Mobile & tablet breakpoints signed off", "completed": True},
            ]
        ),
        created_at=now_dt - timedelta(days=14),
        updated_at=now_dt - timedelta(hours=5),
    )
    p_onboarding_app = Project(
        workspace_id=workspace_id,
        client_id=c_northstar.id,
        name="Clinician Onboarding Flow",
        project_type="Web Application",
        description=(
            "Self-serve onboarding portal allowing partner clinics to verify licenses, "
            "upload W-9 forms, and provision test-kit API keys."
        ),
        status="planning",
        priority="medium",
        start_date=today - timedelta(days=4),
        target_end_date=today + timedelta(days=42),
        budget=Decimal("12000.00"),
        currency="USD",
        created_at=now_dt - timedelta(days=4),
        updated_at=now_dt - timedelta(days=1),
    )
    p_storefront = Project(
        workspace_id=workspace_id,
        client_id=c_velour.id,
        name="Modular Sofa Configurator",
        project_type="E-commerce",
        description=(
            "Interactive product page with fabric swatch switching, bundle pricing, "
            "and ZIP-based delivery window estimates."
        ),
        status="in_review",
        priority="urgent",
        start_date=today - timedelta(days=20),
        target_end_date=today + timedelta(days=9),
        budget=Decimal("24000.00"),
        currency="USD",
        created_at=now_dt - timedelta(days=20),
        updated_at=now_dt - timedelta(hours=9),
    )
    p_checkout_opt = Project(
        workspace_id=workspace_id,
        client_id=c_velour.id,
        name="Mobile Checkout Optimization",
        project_type="Conversion Optimization",
        description=(
            "Streamline cart-to-confirmation flow to reduce mobile abandonment and "
            "add express wallet checkout."
        ),
        status="waiting_for_client",
        priority="medium",
        start_date=today - timedelta(days=8),
        target_end_date=today + timedelta(days=19),
        budget=Decimal("8500.00"),
        currency="USD",
        created_at=now_dt - timedelta(days=8),
        updated_at=now_dt - timedelta(days=2),
    )
    p_transit_dash = Project(
        workspace_id=workspace_id,
        client_id=c_civic.id,
        name="Transit KPI Dashboard",
        project_type="Analytics Dashboard",
        description=(
            "Executive reporting workspace for municipal planners with delay breakdowns, "
            "route reliability heatmaps, and scheduled PDF briefings."
        ),
        status="in_progress",
        priority="high",
        start_date=today - timedelta(days=12),
        target_end_date=today + timedelta(days=30),
        budget=Decimal("21000.00"),
        currency="USD",
        created_at=now_dt - timedelta(days=12),
        updated_at=now_dt - timedelta(hours=11),
    )
    db.add_all([p_patient_portal, p_onboarding_app, p_storefront, p_checkout_opt, p_transit_dash])
    db.flush()

    # --- Project Briefs ---
    db.add_all(
        [
            ProjectBrief(
                project_id=p_patient_portal.id,
                project_overview=(
                    "Redesign Northstar's patient results portal to make lab biomarkers "
                    "clear on mobile devices, reduce support tickets around PDF downloads, "
                    "and streamline follow-up consult booking."
                ),
                client_objectives=(
                    "• Increase mobile lab-report completion rate by 30%\n"
                    "• Reduce 'how do I read my results?' support messages\n"
                    "• Maintain WCAG 2.1 AA contrast across biomarker status cards"
                ),
                delivery_timeline=(
                    "Discovery complete · Wireframes signed off · High-fidelity UI in review · "
                    f"Developer handoff {(today + timedelta(days=22)).isoformat()}."
                ),
                additional_notes="Review pending extraction suggestions from the Discovery Review meeting.",
                approval_status="draft",
            ),
            ProjectBrief(
                project_id=p_storefront.id,
                project_overview=(
                    "Upgrade Velour's flagship sofa product page with interactive module "
                    "selection, real-time fabric pricing, and ZIP-based delivery windows."
                ),
                client_objectives=(
                    "• Lift product-page add-to-cart rate ahead of Q1 campaign\n"
                    "• Support 12 fabric swatches with crisp mobile zoom\n"
                    "• Keep Largest Contentful Paint under 2.4s on 4G"
                ),
                delivery_timeline=f"Staging review complete · Launch target {(today + timedelta(days=9)).isoformat()}.",
                additional_notes="Remaining 4 seasonal fabric photos arriving mid-January.",
                approval_status="approved",
                approved_by="Carlos Mendez",
                approved_at=now_dt - timedelta(days=2),
            ),
            ProjectBrief(
                project_id=p_transit_dash.id,
                project_overview=(
                    "Deliver an accessible executive dashboard for city transit planners "
                    "combining on-time performance, route anomalies, and board-ready exports."
                ),
                client_objectives=(
                    "• Replace weekly manual spreadsheets with one live dashboard\n"
                    "• Enable filtered CSV and landscape PDF snapshot downloads\n"
                    "• Pass agency WCAG AA audit before pilot launch"
                ),
                delivery_timeline=f"API schema locked · Pilot review {(today + timedelta(days=20)).isoformat()}.",
                additional_notes="Read-only view included for steering committee briefings.",
                approval_status="draft",
            ),
        ]
    )

    # --- Transcripts & Sources ---
    portal_transcript = "\n".join(
        [
            "[00:00:12] Maya Patel (Client): Thanks for jumping on the Patient Portal walkthrough. Our biggest complaint right now is that patients can't understand biomarker ranges on their phones.",
            "[00:00:48] Workspace Owner (You): Agreed. We proposed color-coded range bars paired with plain-English tooltips and a downloadable summary PDF.",
            "[00:01:25] Maya Patel (Client): Love that. Let's make sure the summary PDF also includes a Spanish translation toggle before launch — 22% of our patients prefer Spanish.",
            "[00:02:10] Workspace Owner (You): Good catch. Adding a Spanish language toggle to the patient summary PDF will be straightforward once legal approves the translated disclaimer copy.",
            "[00:02:49] Maya Patel (Client): I'll send the approved English and Spanish disclaimer copy by next Friday. Also, we must require two-factor SMS verification before revealing sensitive lab PDFs.",
            "[00:03:34] Workspace Owner (You): Got it — SMS 2FA gate on lab PDF downloads is high priority. I'll update the auth wireframe and share it Thursday.",
            "[00:04:08] Maya Patel (Client): Earlier we mentioned email magic links only. Dr. Brooks now prefers SMS 2FA plus optional authenticator app support, so let's flag that conflict for final sign-off.",
            "[00:05:10] Maya Patel (Client): Please include a 'Book 15-min review' button right beneath any flagged result. Quick question — what's the fallback if our clinic calendar API is down?",
        ]
    )
    storefront_transcript = "\n".join(
        [
            "[00:00:18] Carlos Mendez (Client): The configurator preview looks sharp. Mobile shoppers need a sticky bottom bar showing total bundle price and estimated delivery week.",
            "[00:00:54] Workspace Owner (You): Easy win. We'll pin the total price, savings badge, and Add Bundle CTA at the bottom on viewports under 768px.",
            "[00:01:36] Carlos Mendez (Client): Also confirm that swapping to velvet swatches increases the lead time badge from 2 weeks to 5 weeks automatically.",
            "[00:02:12] Workspace Owner (You): Confirmed — we'll map lead_time_weeks directly from the Shopify metafield so merchandising never edits code.",
            "[00:02:45] Carlos Mendez (Client): Decision made: we'll launch with 8 core fabrics first and roll out the remaining 4 seasonal fabrics in mid-January.",
        ]
    )
    transit_transcript = "\n".join(
        [
            "[00:00:22] Hannah Chen (Client): The route reliability heatmap is clear. Council members asked for a one-click executive PDF briefing exported in landscape mode.",
            "[00:01:05] Workspace Owner (You): We can generate a landscape PDF with KPI tiles, top 5 delayed corridors, and the active date filter in the header.",
            "[00:01:48] Hannah Chen (Client): Please commit to delivering the PDF export prototype before our steering committee review.",
        ]
    )

    s_portal = Source(
        project_id=p_patient_portal.id,
        client_id=c_northstar.id,
        title="Discovery & Auth Review Call",
        source_type="manual_transcript",
        participants="Maya Patel (Client), Workspace Owner (You)",
        raw_content=portal_transcript,
        original_content=portal_transcript,
        external_ref="seed-source:portal-discovery",
        meeting_title="Patient Portal Discovery & Auth Review",
        meeting_date=today - timedelta(days=2),
        meeting_ref="meet-portal-discovery",
        file_name="portal_discovery_call.txt",
        file_format="txt",
        content_hash=_hash_text(portal_transcript),
        speakers_json=json.dumps(["Maya Patel (Client)", "Workspace Owner (You)"]),
        created_at=now_dt - timedelta(days=2),
    )
    s_storefront = Source(
        project_id=p_storefront.id,
        client_id=c_velour.id,
        title="Configurator Beta Sign-Off",
        source_type="manual_transcript",
        participants="Carlos Mendez (Client), Workspace Owner (You)",
        raw_content=storefront_transcript,
        original_content=storefront_transcript,
        external_ref="seed-source:storefront-beta",
        meeting_title="Modular Sofa Configurator Beta Review",
        meeting_date=today - timedelta(days=3),
        meeting_ref="meet-storefront-beta",
        file_name="storefront_beta_review.txt",
        file_format="txt",
        content_hash=_hash_text(storefront_transcript),
        speakers_json=json.dumps(["Carlos Mendez (Client)", "Workspace Owner (You)"]),
        created_at=now_dt - timedelta(days=3),
    )
    s_transit = Source(
        project_id=p_transit_dash.id,
        client_id=c_civic.id,
        title="City Council Reporting Sync",
        source_type="manual_transcript",
        participants="Hannah Chen (Client), Workspace Owner (You)",
        raw_content=transit_transcript,
        original_content=transit_transcript,
        external_ref="seed-source:transit-sync",
        meeting_title="Transit KPI Reporting Sync",
        meeting_date=today - timedelta(days=1),
        meeting_ref="meet-transit-sync",
        file_name="transit_reporting_sync.txt",
        file_format="txt",
        content_hash=_hash_text(transit_transcript),
        speakers_json=json.dumps(["Hannah Chen (Client)", "Workspace Owner (You)"]),
        created_at=now_dt - timedelta(days=1),
    )
    db.add_all([s_portal, s_storefront, s_transit])
    db.flush()

    # --- Meetings (3 completed with transcripts + 1 upcoming) ---
    m_portal = Meeting(
        workspace_id=workspace_id,
        client_id=c_northstar.id,
        project_id=p_patient_portal.id,
        source_id=s_portal.id,
        title="Patient Portal Discovery & Auth Review",
        description="Reviewed biomarker range bars, multilingual PDF export, and SMS 2FA flow.",
        start_time=now_dt - timedelta(days=2),
        end_time=now_dt - timedelta(days=2) + timedelta(minutes=32),
        timezone="UTC",
        attendees_json=json.dumps(["maya.patel@northstarhealth.example"]),
        meeting_code="prt-disc-rev",
        conference_status="none",
        status="completed",
        transcription_status="completed",
        duration_seconds=1920,
        stt_provider="faster-whisper",
        started_at=now_dt - timedelta(days=2),
        ended_at=now_dt - timedelta(days=2) + timedelta(minutes=32),
    )
    m_storefront = Meeting(
        workspace_id=workspace_id,
        client_id=c_velour.id,
        project_id=p_storefront.id,
        source_id=s_storefront.id,
        title="Modular Sofa Configurator Beta Review",
        description="Launch scope sign-off, swatch lead-time metafield mapping, and mobile sticky bar.",
        start_time=now_dt - timedelta(days=3),
        end_time=now_dt - timedelta(days=3) + timedelta(minutes=25),
        timezone="UTC",
        attendees_json=json.dumps(["carlos.mendez@velourcommerce.example"]),
        meeting_code="vel-beta-rev",
        conference_status="none",
        status="completed",
        transcription_status="completed",
        duration_seconds=1500,
        stt_provider="faster-whisper",
        started_at=now_dt - timedelta(days=3),
        ended_at=now_dt - timedelta(days=3) + timedelta(minutes=25),
    )
    m_transit = Meeting(
        workspace_id=workspace_id,
        client_id=c_civic.id,
        project_id=p_transit_dash.id,
        source_id=s_transit.id,
        title="Transit KPI Reporting Sync",
        description="Landscape executive PDF export requirements ahead of steering committee review.",
        start_time=now_dt - timedelta(days=1),
        end_time=now_dt - timedelta(days=1) + timedelta(minutes=18),
        timezone="UTC",
        attendees_json=json.dumps(["hannah.chen@civicpulse.example"]),
        meeting_code="civ-kpi-sync",
        conference_status="none",
        status="completed",
        transcription_status="completed",
        duration_seconds=1080,
        stt_provider="faster-whisper",
        started_at=now_dt - timedelta(days=1),
        ended_at=now_dt - timedelta(days=1) + timedelta(minutes=18),
    )
    m_upcoming = Meeting(
        workspace_id=workspace_id,
        client_id=c_northstar.id,
        project_id=p_onboarding_app.id,
        source_id=None,
        title="Clinician Onboarding Kickoff",
        description="Confirm license verification fields, W-9 storage rules, and API provisioning flow.",
        start_time=now_dt + timedelta(days=3, hours=2),
        end_time=now_dt + timedelta(days=3, hours=2, minutes=45),
        timezone="UTC",
        attendees_json=json.dumps(["maya.patel@northstarhealth.example", "owen.brooks@northstarhealth.example"]),
        meeting_code="onb-kick-01",
        conference_status="none",
        status="scheduled",
        transcription_status="not_started",
        stt_provider="faster-whisper",
    )
    db.add_all([m_portal, m_storefront, m_transit, m_upcoming])
    db.flush()

    def _add_chunks(meeting: Meeting, raw: str) -> None:
        for idx, line in enumerate(raw.splitlines(), start=1):
            ts_part, rest = line.split("] ", 1)
            parts = [int(x) for x in ts_part.lstrip("[").split(":")]
            start_ms = (parts[0] * 3600 + parts[1] * 60 + parts[2]) * 1000
            speaker, text = rest.split(": ", 1)
            db.add(
                TranscriptChunk(
                    workspace_id=workspace_id,
                    meeting_id=meeting.id,
                    seq=idx,
                    channel=1 if "(You)" in speaker else 0,
                    speaker=speaker,
                    text=text,
                    start_ms=start_ms,
                    end_ms=start_ms + 22000,
                    is_final=True,
                    confidence=0.95,
                    provider="faster-whisper",
                )
            )

    _add_chunks(m_portal, portal_transcript)
    _add_chunks(m_storefront, storefront_transcript)
    _add_chunks(m_transit, transit_transcript)

    # --- Requirements (STATED, CONFLICT, MISSING) ---
    req_biomarker = Requirement(
        project_id=p_patient_portal.id,
        source_id=s_portal.id,
        code="REQ-101",
        title="Color-coded biomarker range bars with tooltips",
        description="Display each lab result with a mobile-friendly horizontal range bar and plain-English explanation tooltip.",
        category="functional",
        priority="high",
        status="STATED",
        confidence_score=0.95,
        explanation="Confirmed during the Discovery Review walkthrough.",
        approval_status="approved",
        is_missing_info=False,
        has_conflict=False,
    )
    req_auth_conflict = Requirement(
        project_id=p_patient_portal.id,
        source_id=s_portal.id,
        code="REQ-102",
        title="Lab PDF access authentication method",
        description="Protect sensitive lab PDF downloads with stronger second-factor verification instead of email magic links alone.",
        category="security",
        priority="urgent",
        status="CONFLICT",
        confidence_score=0.89,
        explanation="Earlier kickoff mentioned email magic links only; Dr. Brooks now requests SMS 2FA plus optional authenticator app support.",
        previous_statement="Email magic links only for returning patients.",
        conflict_resolved=False,
        approval_status="pending",
        is_missing_info=False,
        has_conflict=True,
    )
    req_fallback_missing = Requirement(
        project_id=p_patient_portal.id,
        source_id=s_portal.id,
        code="REQ-103",
        title="Clinic calendar outage fallback behavior",
        description="Define what patients see if the external booking calendar API times out while scheduling a review.",
        category="technical",
        priority="medium",
        status="MISSING",
        confidence_score=0.82,
        explanation="Open question raised during review; fallback behavior is not yet defined.",
        approval_status="pending",
        is_missing_info=True,
        has_conflict=False,
    )
    req_sticky_bar = Requirement(
        project_id=p_storefront.id,
        source_id=s_storefront.id,
        code="REQ-201",
        title="Sticky mobile bundle pricing bar",
        description="Pin total bundle price, savings badge, and Add-to-Cart CTA at bottom of screen on viewports under 768px.",
        category="ui_ux",
        priority="high",
        status="STATED",
        confidence_score=0.97,
        approval_status="approved",
    )
    req_landscape_pdf = Requirement(
        project_id=p_transit_dash.id,
        source_id=s_transit.id,
        code="REQ-301",
        title="One-click landscape executive PDF export",
        description="Generate board-ready landscape PDF snapshots containing KPI tiles, top 5 delayed corridors, and active filters.",
        category="reporting",
        priority="high",
        status="STATED",
        confidence_score=0.94,
        approval_status="approved",
    )
    db.add_all([req_biomarker, req_auth_conflict, req_fallback_missing, req_sticky_bar, req_landscape_pdf])
    db.flush()

    db.add_all(
        [
            EvidenceReference(
                requirement_id=req_biomarker.id,
                source_id=s_portal.id,
                excerpt="We proposed color-coded range bars paired with plain-English tooltips and a downloadable summary PDF.",
                speaker="Workspace Owner (You)",
                timestamp_label="00:00:48",
                is_verified=True,
            ),
            EvidenceReference(
                requirement_id=req_auth_conflict.id,
                source_id=s_portal.id,
                excerpt="Earlier we mentioned email magic links only. Dr. Brooks now prefers SMS 2FA plus optional authenticator app support",
                speaker="Maya Patel (Client)",
                timestamp_label="00:04:08",
                is_verified=True,
            ),
            EvidenceReference(
                requirement_id=req_sticky_bar.id,
                source_id=s_storefront.id,
                excerpt="Mobile shoppers need a sticky bottom bar showing total bundle price and estimated delivery week.",
                speaker="Carlos Mendez (Client)",
                timestamp_label="00:00:18",
                is_verified=True,
            ),
            EvidenceReference(
                requirement_id=req_landscape_pdf.id,
                source_id=s_transit.id,
                excerpt="Council members asked for a one-click executive PDF briefing exported in landscape mode.",
                speaker="Hannah Chen (Client)",
                timestamp_label="00:00:22",
                is_verified=True,
            ),
        ]
    )

    # --- Open Client Questions ---
    db.add_all(
        [
            ClientQuestion(
                project_id=p_patient_portal.id,
                requirement_id=req_fallback_missing.id,
                question_text="If the clinic calendar API is unavailable, should we show a callback request form or a retry banner?",
                rationale="Prevents broken booking CTAs for patients viewing flagged biomarker results.",
                status="open",
            ),
            ClientQuestion(
                project_id=p_patient_portal.id,
                requirement_id=req_auth_conflict.id,
                question_text="Should authenticator apps be optional in Phase 1 while SMS 2FA is required?",
                rationale="Resolves conflicting auth guidance before final wireframe sign-off.",
                status="open",
            ),
        ]
    )

    # --- Milestones ---
    ms_portal_ui = Milestone(
        workspace_id=workspace_id,
        project_id=p_patient_portal.id,
        title="High-Fidelity Patient Portal UI",
        description="Complete mobile-first Figma screens for results, tooltips, and consult booking.",
        due_date=today + timedelta(days=7),
        status="in_progress",
        position=1,
    )
    ms_portal_handoff = Milestone(
        workspace_id=workspace_id,
        project_id=p_patient_portal.id,
        title="Security QA & Developer Handoff",
        description="Finalize 2FA flow specs, translated copy, and responsive QA checklist.",
        due_date=today + timedelta(days=20),
        status="not_started",
        position=2,
    )
    ms_velour_launch = Milestone(
        workspace_id=workspace_id,
        project_id=p_storefront.id,
        title="Q1 Campaign Storefront Launch",
        description="Deploy 8 core fabrics, dynamic lead-time badges, and sticky mobile CTA.",
        due_date=today + timedelta(days=9),
        status="in_progress",
        position=1,
    )
    ms_transit_pilot = Milestone(
        workspace_id=workspace_id,
        project_id=p_transit_dash.id,
        title="Steering Committee Pilot Review",
        description="Present reliability heatmap and landscape PDF export to transit leads.",
        due_date=today + timedelta(days=18),
        status="in_progress",
        position=1,
    )
    db.add_all([ms_portal_ui, ms_portal_handoff, ms_velour_launch, ms_transit_pilot])
    db.flush()

    # --- Tasks across statuses ---
    db.add_all(
        [
            Task(
                workspace_id=workspace_id,
                project_id=p_patient_portal.id,
                milestone_id=ms_portal_ui.id,
                source_id=s_portal.id,
                title="Design biomarker range bar component",
                description="Include normal, borderline, and out-of-range WCAG AA states.",
                status="completed",
                priority="high",
                due_date=today - timedelta(days=1),
                completed_at=now_dt - timedelta(days=1),
                position=1,
            ),
            Task(
                workspace_id=workspace_id,
                project_id=p_patient_portal.id,
                milestone_id=ms_portal_ui.id,
                source_id=s_portal.id,
                title="Update auth wireframe with SMS 2FA step",
                description="Add phone verification step before sensitive PDF download.",
                status="in_progress",
                priority="urgent",
                due_date=today + timedelta(days=2),
                position=2,
            ),
            Task(
                workspace_id=workspace_id,
                project_id=p_patient_portal.id,
                milestone_id=ms_portal_handoff.id,
                title="Review Spanish legal disclaimers from Maya",
                description="Pending client legal copy.",
                status="waiting_for_client",
                priority="medium",
                due_date=today + timedelta(days=5),
                position=3,
            ),
            Task(
                workspace_id=workspace_id,
                project_id=p_storefront.id,
                milestone_id=ms_velour_launch.id,
                source_id=s_storefront.id,
                title="Implement sticky mobile bundle bar (<768px)",
                description="Display live bundle price, savings badge, and Add-to-Cart CTA.",
                status="in_review",
                priority="urgent",
                due_date=today + timedelta(days=4),
                position=1,
            ),
            Task(
                workspace_id=workspace_id,
                project_id=p_transit_dash.id,
                milestone_id=ms_transit_pilot.id,
                source_id=s_transit.id,
                title="Build landscape PDF snapshot generator",
                description="Export active filter header, KPI cards, and top 5 delayed corridors.",
                status="in_progress",
                priority="high",
                due_date=today + timedelta(days=12),
                position=1,
            ),
            Task(
                workspace_id=workspace_id,
                project_id=p_onboarding_app.id,
                title="Draft clinic license verification schema",
                description="Capture NPI number, state license document, and review state.",
                status="not_started",
                priority="medium",
                due_date=today + timedelta(days=14),
                position=1,
            ),
            Task(
                workspace_id=workspace_id,
                project_id=p_checkout_opt.id,
                title="Audit mobile cart drop-off funnel events",
                description="Compare express wallet vs card entry abandonment on iOS Safari.",
                status="waiting_for_client",
                priority="medium",
                due_date=today - timedelta(days=2),
                position=1,
            ),
        ]
    )

    # --- Client Feedback ---
    db.add_all(
        [
            ClientFeedback(
                workspace_id=workspace_id,
                project_id=p_patient_portal.id,
                source_id=s_portal.id,
                deliverable="Biomarker Summary Mockup v2",
                description="Color-coded range bars are easy to scan. Add plain-English tooltips for cholesterol terms.",
                date_received=today - timedelta(days=2),
                status="changes_required",
                response_notes="Adding interactive info popovers in v3 mockup.",
                action_required=True,
                approval_status="changes_requested",
            ),
            ClientFeedback(
                workspace_id=workspace_id,
                project_id=p_storefront.id,
                source_id=s_storefront.id,
                deliverable="Configurator Desktop Preview",
                description="Desktop configurator approved — fast and crisp on Chrome and Safari.",
                date_received=today - timedelta(days=3),
                status="approved",
                response_notes="Proceeding to mobile sticky bar QA.",
                action_required=False,
                approval_status="approved",
            ),
            ClientFeedback(
                workspace_id=workspace_id,
                project_id=p_transit_dash.id,
                deliverable="Route Reliability Heatmap",
                description="Strong visual clarity. Council members requested a one-click landscape PDF briefing.",
                date_received=today - timedelta(days=1),
                status="under_review",
                action_required=True,
                approval_status="pending",
            ),
        ]
    )

    # --- Decisions & Commitments ---
    db.add_all(
        [
            Commitment(
                workspace_id=workspace_id,
                project_id=p_storefront.id,
                source_id=s_storefront.id,
                kind="decision",
                party="shared",
                title="Launch with 8 core fabrics first; add 4 seasonal fabrics mid-January",
                description="Keeps Q1 launch on schedule while studio photography wraps up.",
                due_date=today + timedelta(days=9),
                status="open",
            ),
            Commitment(
                workspace_id=workspace_id,
                project_id=p_patient_portal.id,
                source_id=s_portal.id,
                kind="commitment",
                party="client",
                title="Send approved English & Spanish disclaimer copy",
                description="Maya Patel committed to delivering legal-reviewed copy for summary PDFs.",
                due_date=today + timedelta(days=5),
                status="open",
            ),
            Commitment(
                workspace_id=workspace_id,
                project_id=p_transit_dash.id,
                source_id=s_transit.id,
                kind="commitment",
                party="freelancer",
                title="Deliver landscape PDF export prototype before steering review",
                description="Include KPI tiles, top 5 delayed corridors, and active date range.",
                due_date=today + timedelta(days=18),
                status="open",
            ),
        ]
    )

    # --- Reference Links ---
    db.add_all(
        [
            ProjectLink(
                workspace_id=workspace_id,
                project_id=p_patient_portal.id,
                client_id=c_northstar.id,
                title="Figma — Patient Portal Redesign v2",
                url="https://www.figma.com/community",
                link_type="design",
                description="Wireframes and high-fidelity mobile result cards.",
            ),
            ProjectLink(
                workspace_id=workspace_id,
                project_id=p_storefront.id,
                client_id=c_velour.id,
                title="Velour Staging Preview",
                url="https://example.com/velour-staging",
                link_type="reference",
                description="Staging URL for Q1 configurator QA.",
            ),
        ]
    )

    # --- Transcript AI Extraction Suggestions (Pending + Approved) ---
    db.add_all(
        [
            TranscriptSuggestion(
                workspace_id=workspace_id,
                project_id=p_patient_portal.id,
                source_id=s_portal.id,
                suggestion_type="requirement",
                title="Spanish language toggle for patient summary PDF",
                description="Allow patients to switch the downloadable lab summary PDF between English and Spanish before launch.",
                priority="high",
                owner_party="freelancer",
                exact_quotation="Let's make sure the summary PDF also includes a Spanish translation toggle before launch — 22% of our patients prefer Spanish.",
                speaker="Maya Patel (Client)",
                timestamp_label="00:01:25",
                is_verified=True,
                confidence_score=0.96,
                rationale="Explicitly requested launch requirement affecting PDF layout and legal copy.",
                approval_status="pending",
            ),
            TranscriptSuggestion(
                workspace_id=workspace_id,
                project_id=p_patient_portal.id,
                source_id=s_portal.id,
                suggestion_type="requirement",
                title="SMS 2FA gate before revealing sensitive lab PDFs",
                description="Require SMS two-factor verification before patients download sensitive lab PDFs.",
                priority="urgent",
                owner_party="freelancer",
                exact_quotation="we must require two-factor SMS verification before revealing sensitive lab PDFs.",
                speaker="Maya Patel (Client)",
                timestamp_label="00:02:49",
                is_verified=True,
                confidence_score=0.94,
                rationale="Security requirement overriding prior email-only magic link assumption.",
                approval_status="pending",
            ),
            TranscriptSuggestion(
                workspace_id=workspace_id,
                project_id=p_patient_portal.id,
                source_id=s_portal.id,
                suggestion_type="action_item",
                title="Add 'Book 15-min review' CTA beneath flagged results",
                description="Place a direct consultation booking button beneath any out-of-range biomarker card.",
                priority="medium",
                owner_party="freelancer",
                due_date_text="Next design sprint",
                exact_quotation="Please include a 'Book 15-min review' button right beneath any flagged result.",
                speaker="Maya Patel (Client)",
                timestamp_label="00:05:10",
                is_verified=True,
                confidence_score=0.91,
                rationale="Direct client request from the discovery call.",
                approval_status="pending",
            ),
            TranscriptSuggestion(
                workspace_id=workspace_id,
                project_id=p_patient_portal.id,
                source_id=s_portal.id,
                suggestion_type="decision",
                title="Color-coded range bars with plain-English tooltips",
                description="Confirmed approach for presenting mobile lab biomarkers.",
                priority="high",
                owner_party="shared",
                exact_quotation="We proposed color-coded range bars paired with plain-English tooltips",
                speaker="Workspace Owner (You)",
                timestamp_label="00:00:48",
                is_verified=True,
                confidence_score=0.95,
                rationale="Synced into project requirements (REQ-101).",
                approval_status="approved",
                applied_entity_type="requirement",
                applied_entity_id=req_biomarker.id,
                reviewed_at=now_dt - timedelta(days=1),
            ),
            TranscriptSuggestion(
                workspace_id=workspace_id,
                project_id=p_storefront.id,
                source_id=s_storefront.id,
                suggestion_type="requirement",
                title="Auto-map velvet swatch lead time from Shopify metafield",
                description="Update lead time badge from 2 weeks to 5 weeks dynamically using lead_time_weeks metafield.",
                priority="high",
                owner_party="freelancer",
                exact_quotation="we'll map lead_time_weeks directly from the Shopify metafield so merchandising never edits code.",
                speaker="Workspace Owner (You)",
                timestamp_label="00:02:12",
                is_verified=True,
                confidence_score=0.93,
                rationale="Eliminates manual merchandising edits for seasonal launches.",
                approval_status="pending",
            ),
            TranscriptSuggestion(
                workspace_id=workspace_id,
                project_id=p_transit_dash.id,
                source_id=s_transit.id,
                suggestion_type="deadline",
                title="Deliver PDF export prototype before steering committee review",
                description="Complete working landscape PDF export prototype for council presentation.",
                priority="high",
                owner_party="freelancer",
                due_date_text=(today + timedelta(days=18)).isoformat(),
                exact_quotation="Please commit to delivering the PDF export prototype before our steering committee review.",
                speaker="Hannah Chen (Client)",
                timestamp_label="00:01:48",
                is_verified=True,
                confidence_score=0.95,
                rationale="Explicit commitment stated in reporting sync.",
                approval_status="pending",
            ),
        ]
    )

    # --- Activity Events ---
    db.add_all(
        [
            ActivityEvent(
                workspace_id=workspace_id,
                project_id=p_patient_portal.id,
                client_id=c_northstar.id,
                entity_type="meeting",
                entity_id=m_portal.id,
                action="transcript_ready",
                summary="Transcript saved for Patient Portal Discovery & Auth Review (3 suggestions pending review).",
                actor_name="Workspace Owner",
                created_at=now_dt - timedelta(hours=6),
            ),
            ActivityEvent(
                workspace_id=workspace_id,
                project_id=p_storefront.id,
                client_id=c_velour.id,
                entity_type="brief",
                entity_id=p_storefront.id,
                action="approved",
                summary="Project brief approved by Carlos Mendez.",
                actor_name="Carlos Mendez",
                created_at=now_dt - timedelta(days=2),
            ),
            ActivityEvent(
                workspace_id=workspace_id,
                project_id=p_transit_dash.id,
                client_id=c_civic.id,
                entity_type="requirement",
                entity_id=req_landscape_pdf.id,
                action="created",
                summary="Added requirement REQ-301: One-click landscape executive PDF export.",
                actor_name="Workspace Owner",
                created_at=now_dt - timedelta(days=1),
            ),
        ]
    )

    db.commit()
    return {
        "clients_added": 3,
        "projects_added": 5,
        "meetings_added": 4,
        "pending_suggestions_added": 5,
    }
