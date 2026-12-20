import json
from typing import Dict, List, Optional

from fpdf import FPDF
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.base import utc_now
from app.models.approval import Approval
from app.models.brief import ProjectBrief
from app.models.project import Project
from app.models.question import ClientQuestion
from app.models.requirement import Requirement
from app.models.requirement_history import RequirementHistory
from app.schemas.review import (
    BriefEvidenceItem,
    ChecklistCoverageItem,
    ClientQuestionCreateRequest,
    ClientQuestionUpdateRequest,
    ConflictResolutionRequest,
    ProjectBriefApprovalRequest,
    ProjectBriefResponse,
    ProjectBriefUpdateRequest,
    ProjectChecklistResponse,
    ProjectChecklistUpdateRequest,
    RequirementApprovalRequest,
    RequirementUpdateRequest,
)
from app.services import ai_extraction, workspace_service

QUESTION_TEMPLATES: Dict[str, str] = {
    "Authentication": "Which authentication methods are required (e.g., email/password, OTP, Google SSO, guest checkout)?",
    "Product catalogue": "How many products/SKUs are expected, and do products have variants (size, color, bundles)?",
    "Categories": "What category hierarchy and filtering attributes are needed for the storefront?",
    "Search": "What search capabilities are required (keyword search, filters, sorting, autocomplete)?",
    "Shopping cart": "Should the shopping cart support guest persistence, promo codes, or saved wishlists?",
    "Checkout": "Is a single-page or multi-step checkout preferred, and what guest/address fields are required?",
    "Payment gateway": "Which payment gateway is required (e.g., Stripe, Razorpay, PayPal, COD)?",
    "Shipping": "Is shipping integration required, and how should shipping rates/carriers be calculated?",
    "Order management": "What order lifecycle statuses, tracking notifications, and return/refund flows are needed?",
    "Admin dashboard": "What metrics, reports, and role permissions are required in the admin dashboard?",
    "Product management": "Will admins manage products via UI only, or is bulk CSV/ERP import required?",
    "Security": "Are there specific security or compliance requirements (PCI-DSS, GDPR, rate limiting, 2FA)?",
    "Responsive design": "What design style does the client prefer, and which mobile/tablet breakpoints are priority?",
    "Budget": "What is the approved budget range or ceiling for this project?",
    "Delivery timeline": "What is the target launch date or milestone delivery timeline?",
}


def _get_requirement_or_404(
    db: Session, project_id: int, requirement_id: int
) -> Requirement:
    stmt = (
        select(Requirement)
        .options(
            selectinload(Requirement.evidence_references),
            selectinload(Requirement.history_entries),
        )
        .where(Requirement.id == requirement_id, Requirement.project_id == project_id)
    )
    req = db.scalar(stmt)
    if not req:
        raise ValueError(f"Requirement {requirement_id} not found for project {project_id}.")
    return req


def update_requirement(
    db: Session,
    project_id: int,
    requirement_id: int,
    payload: RequirementUpdateRequest,
) -> Requirement:
    req = _get_requirement_or_404(db, project_id, requirement_id)
    updates = payload.model_dump(exclude_unset=True)
    note = updates.pop("note", None)
    changed_by = updates.pop("changed_by", "reviewer")

    prev_status = req.status
    prev_description = req.description

    for field_name, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(req, field_name, value)

    if req.description != prev_description and not req.previous_statement:
        req.previous_statement = prev_description

    req.is_missing_info = req.status in ("MISSING", "UNCLEAR")
    req.has_conflict = req.status == "CONFLICT" and not req.conflict_resolved
    req.updated_at = utc_now()

    db.add(
        RequirementHistory(
            requirement_id=req.id,
            change_type="manual_edit",
            previous_status=prev_status,
            new_status=req.status,
            previous_description=prev_description,
            new_description=req.description,
            note=note or "Requirement updated during review.",
            changed_by=changed_by,
        )
    )

    project = db.get(Project, project_id)
    if project:
        project.updated_at = utc_now()
        if project.workspace_id:
            workspace_service.log_activity(
                db,
                workspace_id=project.workspace_id,
                project_id=project.id,
                client_id=project.client_id,
                entity_type="requirement",
                entity_id=req.id,
                action="updated",
                summary=f"Updated requirement '{req.title}' ({prev_status} -> {req.status}).",
                actor_name=changed_by,
            )

    db.commit()
    return _get_requirement_or_404(db, project_id, requirement_id)


def resolve_conflict(
    db: Session,
    project_id: int,
    requirement_id: int,
    payload: ConflictResolutionRequest,
) -> Requirement:
    req = _get_requirement_or_404(db, project_id, requirement_id)
    prev_status = req.status
    prev_description = req.description

    if not req.previous_statement:
        req.previous_statement = prev_description

    req.description = payload.resolved_description.strip()
    req.conflict_resolution_note = payload.resolution_note.strip()
    req.conflict_resolved = True
    req.status = payload.new_status
    req.has_conflict = False
    req.is_missing_info = req.status in ("MISSING", "UNCLEAR")
    req.updated_at = utc_now()

    db.add(
        RequirementHistory(
            requirement_id=req.id,
            change_type="conflict_resolved",
            previous_status=prev_status,
            new_status=req.status,
            previous_description=prev_description,
            new_description=req.description,
            note=payload.resolution_note.strip(),
            changed_by=payload.resolved_by.strip() or "reviewer",
        )
    )

    project = db.get(Project, project_id)
    if project and project.workspace_id:
        workspace_service.log_activity(
            db,
            workspace_id=project.workspace_id,
            project_id=project.id,
            client_id=project.client_id,
            entity_type="requirement",
            entity_id=req.id,
            action="conflict_resolved",
            summary=f"Resolved conflict on requirement '{req.title}' ({payload.new_status}).",
            actor_name=payload.resolved_by.strip() or "reviewer",
        )
    db.commit()
    return _get_requirement_or_404(db, project_id, requirement_id)

def approve_requirement(
    db: Session,
    project_id: int,
    requirement_id: int,
    payload: RequirementApprovalRequest,
) -> Requirement:
    req = _get_requirement_or_404(db, project_id, requirement_id)
    prev_approval = req.approval_status
    req.approval_status = payload.decision
    req.updated_at = utc_now()

    db.add(
        Approval(
            project_id=project_id,
            requirement_id=req.id,
            reviewer_name=payload.reviewer_name.strip(),
            decision=payload.decision,
            comment=payload.comment.strip() if payload.comment else None,
        )
    )
    db.add(
        RequirementHistory(
            requirement_id=req.id,
            change_type="approval_decision",
            previous_status=prev_approval,
            new_status=payload.decision,
            previous_description=req.description,
            new_description=req.description,
            note=payload.comment.strip() if payload.comment else f"Marked {payload.decision}.",
            changed_by=payload.reviewer_name.strip(),
        )
    )

    project = db.get(Project, project_id)
    if project and project.workspace_id:
        workspace_service.log_activity(
            db,
            workspace_id=project.workspace_id,
            project_id=project.id,
            client_id=project.client_id,
            entity_type="requirement",
            entity_id=req.id,
            action="approval_decision",
            summary=f"Requirement '{req.title}' marked {payload.decision}.",
            actor_name=payload.reviewer_name.strip(),
        )
    db.commit()
    return _get_requirement_or_404(db, project_id, requirement_id)


def get_project_checklist_coverage(
    db: Session, project_id: int
) -> ProjectChecklistResponse:
    project = db.scalar(
        select(Project)
        .options(selectinload(Project.requirements))
        .where(Project.id == project_id)
    )
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    configured = ai_extraction.get_project_checklist_items(
        project.project_type, project.checklist_json
    )
    coverage_items: List[ChecklistCoverageItem] = []

    for item in configured:
        field_name = item["field"]
        enabled = item["enabled"]
        required = item["required"]

        if not enabled:
            coverage_items.append(
                ChecklistCoverageItem(
                    field=field_name,
                    enabled=False,
                    required=required,
                    coverage_status="DISABLED",
                    linked_requirement_ids=[],
                )
            )
            continue

        needle = field_name.lower()
        matched_reqs = [
            req
            for req in project.requirements
            if (req.checklist_field and req.checklist_field.lower() == needle)
            or needle in req.title.lower()
            or needle in req.description.lower()
        ]

        non_missing = [r for r in matched_reqs if r.status != "MISSING"]
        if any(r.status == "CONFLICT" and not r.conflict_resolved for r in non_missing):
            cov_status = "CONFLICT"
        elif any(r.status == "STATED" for r in non_missing):
            cov_status = "COVERED"
        elif any(r.status == "UNCLEAR" for r in non_missing):
            cov_status = "UNCLEAR"
        else:
            cov_status = "MISSING"

        coverage_items.append(
            ChecklistCoverageItem(
                field=field_name,
                enabled=True,
                required=required,
                coverage_status=cov_status,
                linked_requirement_ids=[r.id for r in matched_reqs],
            )
        )

    return ProjectChecklistResponse(
        project_id=project.id,
        project_type=project.project_type,
        items=coverage_items,
    )


def update_project_checklist(
    db: Session, project_id: int, payload: ProjectChecklistUpdateRequest
) -> ProjectChecklistResponse:
    project = db.get(Project, project_id)
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    serialized = [
        {"field": item.field.strip(), "enabled": item.enabled, "required": item.required}
        for item in payload.items
        if item.field.strip()
    ]
    project.checklist_json = json.dumps(serialized)
    project.updated_at = utc_now()
    db.commit()
    return get_project_checklist_coverage(db, project_id)


def list_questions(db: Session, project_id: int) -> List[ClientQuestion]:
    project = db.get(Project, project_id)
    if not project:
        raise ValueError(f"Project {project_id} not found.")
    return list(
        db.scalars(
            select(ClientQuestion)
            .where(ClientQuestion.project_id == project_id)
            .order_by(ClientQuestion.id.asc())
        ).all()
    )


def generate_client_questions(db: Session, project_id: int) -> List[ClientQuestion]:
    project = db.scalar(
        select(Project)
        .options(selectinload(Project.requirements))
        .where(Project.id == project_id)
    )
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    existing = list_questions(db, project_id)
    existing_req_ids = {q.requirement_id for q in existing if q.requirement_id is not None}
    existing_fields = {
        q.checklist_field.lower() for q in existing if q.checklist_field
    }

    # 1. Generate focused questions for MISSING and UNCLEAR requirements
    for req in project.requirements:
        if req.status not in ("MISSING", "UNCLEAR"):
            continue
        if req.id in existing_req_ids:
            continue
        if req.checklist_field and req.checklist_field in QUESTION_TEMPLATES:
            q_text = QUESTION_TEMPLATES[req.checklist_field]
        elif req.status == "UNCLEAR":
            q_text = f"Could you clarify the exact requirements for '{req.title}'?"
        else:
            q_text = f"Is '{req.title}' in scope, and what are the specific requirements?"

        db.add(
            ClientQuestion(
                project_id=project_id,
                requirement_id=req.id,
                checklist_field=req.checklist_field,
                question_text=q_text,
                rationale=req.explanation or req.description,
                status="open",
            )
        )
        if req.checklist_field:
            existing_fields.add(req.checklist_field.lower())

    # 2. Generate questions for MISSING enabled checklist fields not yet covered
    coverage = get_project_checklist_coverage(db, project_id)
    for item in coverage.items:
        if not item.enabled or not item.required:
            continue
        if item.coverage_status != "MISSING":
            continue
        if item.field.lower() in existing_fields:
            continue

        q_text = QUESTION_TEMPLATES.get(
            item.field,
            f"What are the client's requirements and expectations for {item.field}?",
        )
        db.add(
            ClientQuestion(
                project_id=project_id,
                requirement_id=None,
                checklist_field=item.field,
                question_text=q_text,
                rationale=f"Checklist field '{item.field}' is missing from saved conversations.",
                status="open",
            )
        )
        existing_fields.add(item.field.lower())

    db.commit()
    return list_questions(db, project_id)


def create_question(
    db: Session, project_id: int, payload: ClientQuestionCreateRequest
) -> ClientQuestion:
    project = db.get(Project, project_id)
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    q = ClientQuestion(
        project_id=project_id,
        requirement_id=payload.requirement_id,
        checklist_field=payload.checklist_field.strip() if payload.checklist_field else None,
        question_text=payload.question_text.strip(),
        rationale=payload.rationale.strip() if payload.rationale else None,
        status="open",
    )
    db.add(q)
    db.commit()
    db.refresh(q)
    return q


def update_question(
    db: Session,
    project_id: int,
    question_id: int,
    payload: ClientQuestionUpdateRequest,
) -> ClientQuestion:
    q = db.scalar(
        select(ClientQuestion).where(
            ClientQuestion.id == question_id,
            ClientQuestion.project_id == project_id,
        )
    )
    if not q:
        raise ValueError(f"Question {question_id} not found for project {project_id}.")

    updates = payload.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(q, field_name, value)
    q.updated_at = utc_now()
    db.commit()
    db.refresh(q)
    return q


def delete_question(db: Session, project_id: int, question_id: int) -> None:
    q = db.scalar(
        select(ClientQuestion).where(
            ClientQuestion.id == question_id,
            ClientQuestion.project_id == project_id,
        )
    )
    if not q:
        raise ValueError(f"Question {question_id} not found for project {project_id}.")
    db.delete(q)
    db.commit()


def _ensure_brief_record(db: Session, project: Project) -> ProjectBrief:
    brief = db.scalar(
        select(ProjectBrief).where(ProjectBrief.project_id == project.id)
    )
    if brief:
        return brief

    timeline_reqs = [
        r.description
        for r in project.requirements
        if (r.checklist_field and r.checklist_field.lower() == "delivery timeline")
        or "timeline" in r.title.lower()
        or "week" in r.description.lower()
    ]
    default_timeline = (
        "; ".join(timeline_reqs)
        if timeline_reqs
        else "Not yet specified — confirm delivery timeline with client."
    )

    brief = ProjectBrief(
        project_id=project.id,
        project_overview=project.description
        or f"{project.name} ({project.project_type}) structured project brief.",
        client_objectives="Derived from client conversations and human-reviewed requirements.",
        delivery_timeline=default_timeline,
        additional_notes="",
        approval_status="draft",
    )
    db.add(brief)
    db.commit()
    db.refresh(brief)
    return brief


def get_project_brief(db: Session, project_id: int) -> ProjectBriefResponse:
    project = db.scalar(
        select(Project)
        .options(
            selectinload(Project.requirements).selectinload(
                Requirement.evidence_references
            ),
            selectinload(Project.requirements).selectinload(
                Requirement.history_entries
            ),
            selectinload(Project.questions),
            selectinload(Project.approvals),
        )
        .where(Project.id == project_id)
    )
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    brief = _ensure_brief_record(db, project)

    # IMPORTANT: Only human-approved requirements count as confirmed scope.
    confirmed = [
        r
        for r in project.requirements
        if r.approval_status == "approved"
        and r.status != "MISSING"
        and r.polarity != "exclusion"
    ]
    unclear = [r for r in project.requirements if r.status == "UNCLEAR"]
    missing = [r for r in project.requirements if r.status == "MISSING"]
    conflicts = [
        r
        for r in project.requirements
        if r.status == "CONFLICT" or r.has_conflict
    ]
    exclusions = [
        r
        for r in project.requirements
        if r.polarity in ("exclusion", "negation")
    ]
    commitments = [
        r
        for r in project.requirements
        if r.actor_type == "developer_commitment"
    ]
    open_questions = [q for q in project.questions if q.status == "open"]

    evidence_items: List[BriefEvidenceItem] = []
    for req in project.requirements:
        for ev in req.evidence_references:
            evidence_items.append(
                BriefEvidenceItem(
                    requirement_code=req.code,
                    requirement_title=req.title,
                    excerpt=ev.excerpt,
                    speaker=ev.speaker,
                    timestamp_label=ev.timestamp_label,
                    is_verified=ev.is_verified,
                )
            )

    return ProjectBriefResponse(
        project_id=project.id,
        project_name=project.name,
        project_type=project.project_type,
        project_overview=brief.project_overview,
        client_objectives=brief.client_objectives,
        delivery_timeline=brief.delivery_timeline,
        additional_notes=brief.additional_notes,
        approval_status=brief.approval_status,
        approved_by=brief.approved_by,
        approved_at=brief.approved_at,
        updated_at=brief.updated_at,
        confirmed_requirements=confirmed,  # type: ignore[arg-type]
        unclear_requirements=unclear,  # type: ignore[arg-type]
        missing_information=missing,  # type: ignore[arg-type]
        conflicts=conflicts,  # type: ignore[arg-type]
        explicit_exclusions=exclusions,  # type: ignore[arg-type]
        developer_commitments=commitments,  # type: ignore[arg-type]
        open_questions=open_questions,  # type: ignore[arg-type]
        evidence_references=evidence_items,
        approvals=project.approvals,  # type: ignore[arg-type]
    )


def update_project_brief(
    db: Session, project_id: int, payload: ProjectBriefUpdateRequest
) -> ProjectBriefResponse:
    project = db.scalar(
        select(Project)
        .options(selectinload(Project.requirements))
        .where(Project.id == project_id)
    )
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    brief = _ensure_brief_record(db, project)
    updates = payload.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        if isinstance(value, str):
            setattr(brief, field_name, value.strip())
    brief.updated_at = utc_now()
    if project.workspace_id:
        workspace_service.log_activity(
            db,
            workspace_id=project.workspace_id,
            project_id=project.id,
            client_id=project.client_id,
            entity_type="brief",
            entity_id=brief.id,
            action="updated",
            summary="Updated project brief content.",
        )
    db.commit()
    return get_project_brief(db, project_id)


def approve_project_brief(
    db: Session, project_id: int, payload: ProjectBriefApprovalRequest
) -> ProjectBriefResponse:
    project = db.scalar(
        select(Project)
        .options(selectinload(Project.requirements))
        .where(Project.id == project_id)
    )
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    brief = _ensure_brief_record(db, project)
    brief.approval_status = payload.decision
    if payload.decision == "approved":
        brief.approved_by = payload.reviewer_name.strip()
        brief.approved_at = utc_now()
        project.status = "approved"
    elif payload.decision == "in_review":
        project.status = "in_review"
    else:
        project.status = "draft"

    brief.updated_at = utc_now()
    project.updated_at = utc_now()

    db.add(
        Approval(
            project_id=project.id,
            requirement_id=None,
            reviewer_name=payload.reviewer_name.strip(),
            decision=payload.decision,
            comment=payload.comment.strip()
            if payload.comment
            else f"Project brief status set to {payload.decision}.",
        )
    )
    if project.workspace_id:
        workspace_service.log_activity(
            db,
            workspace_id=project.workspace_id,
            project_id=project.id,
            client_id=project.client_id,
            entity_type="brief",
            entity_id=brief.id,
            action="approval_decision",
            summary=f"Project brief marked {payload.decision} by {payload.reviewer_name.strip()}.",
            actor_name=payload.reviewer_name.strip(),
        )
    db.commit()
    return get_project_brief(db, project_id)


def _latin1_safe(text: str) -> str:
    """Sanitize Unicode punctuation so core PDF Helvetica font renders cleanly."""
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u00a0": " ",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def export_brief_pdf(db: Session, project_id: int) -> bytes:
    brief = get_project_brief(db, project_id)

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    def heading(title: str) -> None:
        pdf.ln(3)
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(pdf.epw, 8, _latin1_safe(title), new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(203, 213, 225)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
        pdf.ln(2)

    def body_text(text: str) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(51, 65, 85)
        pdf.multi_cell(pdf.epw, 5.5, _latin1_safe(text or "None"))

    # Title banner
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(15, 23, 42)
    pdf.multi_cell(pdf.epw, 9, _latin1_safe(f"BriefReady Project Brief: {brief.project_name}"))
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(109, 40, 217)
    pdf.multi_cell(
        pdf.epw,
        6,
        _latin1_safe(
            f"Type: {brief.project_type}  |  Approval Status: {brief.approval_status.upper()}"
            + (f" (by {brief.approved_by})" if brief.approved_by else "")
        ),
    )

    heading("1. Project Overview")
    body_text(brief.project_overview)

    heading("2. Client Objectives")
    body_text(brief.client_objectives)

    heading("3. Confirmed Requirements (Human-Approved Scope)")
    if not brief.confirmed_requirements:
        body_text("No requirements have been human-approved yet.")
    else:
        for req in brief.confirmed_requirements:
            body_text(f"- [{req.code or req.id}] {req.title}: {req.description}")

    heading("4. Unclear Requirements")
    if not brief.unclear_requirements:
        body_text("None")
    else:
        for req in brief.unclear_requirements:
            body_text(f"- [{req.code or req.id}] {req.title}: {req.description}")

    heading("5. Missing Information")
    if not brief.missing_information:
        body_text("None")
    else:
        for req in brief.missing_information:
            body_text(f"- [{req.code or req.id}] {req.title}: {req.description}")

    heading("6. Conflicts")
    if not brief.conflicts:
        body_text("None")
    else:
        for req in brief.conflicts:
            body_text(f"- [{req.code or req.id}] {req.title}: {req.description}")

    heading("7. Explicit Exclusions & Negations")
    if not brief.explicit_exclusions:
        body_text("None")
    else:
        for req in brief.explicit_exclusions:
            body_text(f"- [{req.code or req.id}] {req.title}: {req.description}")

    heading("8. Developer Commitments")
    if not brief.developer_commitments:
        body_text("None")
    else:
        for req in brief.developer_commitments:
            body_text(f"- [{req.code or req.id}] {req.title}: {req.description}")

    heading("9. Delivery Timeline")
    body_text(brief.delivery_timeline)

    heading("10. Open Client Questions")
    if not brief.open_questions:
        body_text("None")
    else:
        for idx, q in enumerate(brief.open_questions, start=1):
            tag = f" [{q.checklist_field}]" if q.checklist_field else ""
            body_text(f"{idx}.{tag} {q.question_text}")

    heading("11. Evidence References")
    if not brief.evidence_references:
        body_text("None")
    else:
        for ev in brief.evidence_references:
            status_lbl = "Verified" if ev.is_verified else "Unverified"
            meta = f"{ev.speaker or 'Unknown'}" + (
                f" @ {ev.timestamp_label}" if ev.timestamp_label else ""
            )
            body_text(
                f"- [{ev.requirement_code}] ({status_lbl}, {meta}): \"{ev.excerpt}\""
            )

    if brief.additional_notes:
        heading("12. Additional Notes")
        body_text(brief.additional_notes)

    return bytes(pdf.output())
