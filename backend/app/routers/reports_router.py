import io
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, Query, Response
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session, joinedload

from ..auth import require_permission
from ..database import get_db
from ..iso27001_data import EDITION
from ..models import (
    AssessmentItem,
    CorrectiveAction,
    EvidenceItem,
    EvidenceMapping,
    EvidenceVersion,
    InternalAudit,
    Nonconformity,
    Organization,
    RiskItem,
    RiskTreatmentAction,
    StandardItem,
    User,
)
from .dashboard_router import compute_dashboard_data

router = APIRouter(prefix="/api/reports", tags=["Reports & Exports"])

ReportType = Literal[
    "gap_assessment",
    "risk_register",
    "soa",
    "evidence_index",
    "audit_report",
    "management_review",
]
ExportFormat = Literal["pdf", "xlsx"]

DISCLAIMER = (
    "IMPORTANT DISCLAIMER: This report reflects internal ISMS readiness assessment and audit-preparation "
    "data only. A readiness score or status in this tool does NOT constitute formal ISO/IEC 27001 certification."
)


def _gather_report_rows(report_type: ReportType, org_id: int, db: Session):
    org = db.query(Organization).filter(Organization.id == org_id).first()
    org_name = org.name if org else "Organisation"

    if report_type == "gap_assessment":
        title = "ISO/IEC 27001:2022 Gap Assessment Report"
        headers = ["Code", "Type", "Theme", "Title", "Applicability", "Status", "Owner", "Rationale / Notes"]
        recs = (
            db.query(AssessmentItem)
            .join(StandardItem, AssessmentItem.standard_item_id == StandardItem.id)
            .options(joinedload(AssessmentItem.standard_item), joinedload(AssessmentItem.owner))
            .filter(AssessmentItem.organization_id == org_id)
            .order_by(StandardItem.sort_order.asc())
            .all()
        )
        rows = []
        for r in recs:
            s = r.standard_item
            note = r.rationale or r.implementation_notes or ""
            rows.append([
                s.code,
                s.item_type,
                s.theme,
                s.title,
                r.applicability,
                r.status,
                r.owner.full_name if r.owner else "Unassigned",
                note[:220],
            ])
        return title, org_name, headers, rows

    if report_type == "soa":
        title = "Statement of Applicability (SoA) — ISO/IEC 27001:2022"
        headers = ["Code", "Theme", "Control Title", "Applicability", "Status", "Justification / Rationale", "Evidence Count"]
        recs = (
            db.query(AssessmentItem)
            .join(StandardItem, AssessmentItem.standard_item_id == StandardItem.id)
            .options(joinedload(AssessmentItem.standard_item))
            .filter(AssessmentItem.organization_id == org_id, StandardItem.item_type == "control")
            .order_by(StandardItem.sort_order.asc())
            .all()
        )
        ev_map = {}
        for (aid,) in (
            db.query(EvidenceMapping.assessment_item_id)
            .join(AssessmentItem, EvidenceMapping.assessment_item_id == AssessmentItem.id)
            .filter(AssessmentItem.organization_id == org_id)
            .all()
        ):
            ev_map[aid] = ev_map.get(aid, 0) + 1
        rows = []
        for r in recs:
            s = r.standard_item
            rows.append([
                s.code,
                s.theme,
                s.title,
                "Excluded" if (r.applicability == "excluded" or r.status == "not_applicable") else "Included",
                r.status,
                (r.rationale or "Required by risk assessment / baseline")[:220],
                str(ev_map.get(r.id, 0)),
            ])
        return title, org_name, headers, rows

    if report_type == "risk_register":
        title = "Risk Register & Residual Risk Acceptance Report"
        headers = ["Code", "Risk Title", "Asset", "L x I", "Rating", "Decision", "Owner", "Residual Risk", "Approver"]
        risks = (
            db.query(RiskItem)
            .options(
                joinedload(RiskItem.risk_owner),
                joinedload(RiskItem.residual_approver),
                joinedload(RiskItem.treatments).joinedload(RiskTreatmentAction.owner),
            )
            .filter(RiskItem.organization_id == org_id)
            .order_by(RiskItem.risk_score.desc())
            .all()
        )
        rows = []
        for r in risks:
            res_txt = (
                f"{r.residual_score} ({r.residual_rating}) - Accepted"
                if r.residual_accepted
                else "Pending"
            )
            rows.append([
                r.risk_code,
                r.title,
                r.asset,
                f"{r.likelihood} x {r.impact} = {r.risk_score}",
                r.risk_rating,
                r.treatment_decision,
                r.risk_owner.full_name if r.risk_owner else "Unassigned",
                res_txt,
                r.residual_approver.full_name if r.residual_approver else "—",
            ])
        return title, org_name, headers, rows

    if report_type == "evidence_index":
        title = "Evidence Index & Version History"
        headers = ["Evidence Title", "Mapped Clauses/Controls", "Versions", "Latest File/Link", "Collection Date", "Review Status"]
        evs = (
            db.query(EvidenceItem)
            .options(
                joinedload(EvidenceItem.versions),
                joinedload(EvidenceItem.mappings)
                .joinedload(EvidenceMapping.assessment_item)
                .joinedload(AssessmentItem.standard_item),
            )
            .filter(EvidenceItem.organization_id == org_id)
            .order_by(EvidenceItem.id.asc())
            .all()
        )
        rows = []
        for ev in evs:
            codes = ", ".join(
                m.assessment_item.standard_item.code
                for m in ev.mappings
                if m.assessment_item and m.assessment_item.standard_item
            )
            latest = max(ev.versions, key=lambda v: v.version_number, default=None)
            latest_label = (
                f"v{latest.version_number}: {latest.original_filename or latest.external_link}"
                if latest
                else "—"
            )
            rows.append([
                ev.title,
                codes or "Unmapped",
                str(len(ev.versions)),
                latest_label,
                str(ev.collection_date or ""),
                ev.review_status,
            ])
        return title, org_name, headers, rows

    if report_type == "audit_report":
        title = "Internal Audit & Nonconformity / Corrective Action Report"
        headers = ["NC Code", "Clause/Control", "Severity", "Nonconformity Title", "Root Cause", "Status", "Owner", "CA Verified"]
        ncs = (
            db.query(Nonconformity)
            .options(joinedload(Nonconformity.owner), joinedload(Nonconformity.corrective_actions))
            .filter(Nonconformity.organization_id == org_id)
            .order_by(Nonconformity.id.asc())
            .all()
        )
        rows = []
        for nc in ncs:
            verified_count = sum(1 for ca in nc.corrective_actions if ca.effectiveness_verified)
            rows.append([
                nc.nc_code,
                nc.clause_or_control_code or "—",
                nc.severity,
                nc.title,
                (nc.root_cause or "Pending")[:160],
                nc.status,
                nc.owner.full_name if nc.owner else "Unassigned",
                f"{verified_count}/{len(nc.corrective_actions)}",
            ])
        return title, org_name, headers, rows

    # management_review
    title = "Management Review Readiness Summary"
    dash = compute_dashboard_data(org_id, db)
    headers = ["Metric", "Value", "Details"]
    rows = [
        ["Organisation", org_name, f"Standard: {EDITION}"],
        ["Overall Readiness Score", f"{dash['readiness_pct']}%", f"Across {dash['applicable_total']} applicable clauses & controls (readiness only, not certification)"],
        ["Clauses 4-10 Readiness", f"{dash['clauses_readiness_pct']}%", "Governance, Leadership, Planning, Support, Operation, Performance, Improvement"],
        ["Annex A Controls Readiness", f"{dash['controls_readiness_pct']}%", "93 Annex A controls (Organisational, People, Physical, Technological)"],
        ["Status Breakdown", str(dash["status_counts"]), "Compliant / Partially Compliant / Non-Compliant / Not Applicable / Not Yet Assessed"],
        ["Risk Register Summary", f"{dash['risk_summary']['total']} risks", f"Accepted residual: {dash['risk_summary']['accepted_residual']} | Dist: {dash['risk_summary']['distribution']}"],
        ["Internal Audits & NCs", f"{dash['audit_summary']['audits_total']} audits", f"Open NCs: {dash['audit_summary']['nonconformities_open']} | Closed NCs: {dash['audit_summary']['nonconformities_closed']}"],
        ["Overdue Actions", str(dash["overdue_count"]), "Overdue CAPAs, risk treatments, nonconformities, or policy reviews"],
    ]
    return title, org_name, headers, rows


def _render_xlsx(title: str, org_name: str, headers: list[str], rows: list[list[str]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Report"

    ws.append([title])
    ws["A1"].font = Font(bold=True, size=14, color="0F172A")
    ws.append([f"Organisation: {org_name} | Edition: {EDITION} | Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"])
    ws.append([DISCLAIMER])
    ws["A3"].font = Font(italic=True, color="92400E")
    ws.append([])

    ws.append(headers)
    header_row_idx = ws.max_row
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=header_row_idx, column=col_idx)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(wrap_text=True, vertical="top")

    for r in rows:
        ws.append([str(c) for c in r])
        for col_idx in range(1, len(headers) + 1):
            ws.cell(row=ws.max_row, column=col_idx).alignment = Alignment(wrap_text=True, vertical="top")
    if not rows:
        ws.append(["No records found."])

    for col in ws.columns:
        col_letter = col[0].column_letter
        ws.column_dimensions[col_letter].width = 24

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _render_pdf(title: str, org_name: str, headers: list[str], rows: list[list[str]]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=24,
        rightMargin=24,
        topMargin=24,
        bottomMargin=24,
    )
    styles = getSampleStyleSheet()
    cell_style = ParagraphStyle("cell", parent=styles["Normal"], fontSize=8, leading=10)
    head_style = ParagraphStyle("head", parent=styles["Normal"], fontSize=8.5, leading=10, textColor=colors.white, fontName="Helvetica-Bold")
    disc_style = ParagraphStyle("disc", parent=styles["Normal"], fontSize=8.5, leading=11, textColor=colors.HexColor("#92400E"))

    story = [
        Paragraph(f"<b>{title}</b>", styles["Title"]),
        Paragraph(
            f"Organisation: <b>{org_name}</b> | Standard: <b>{EDITION}</b> | Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            styles["Normal"],
        ),
        Spacer(1, 6),
        Paragraph(DISCLAIMER, disc_style),
        Spacer(1, 12),
    ]

    table_data = [[Paragraph(h, head_style) for h in headers]]
    for row in rows:
        table_data.append([Paragraph(str(val).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), cell_style) for val in row])

    if len(table_data) == 1:
        table_data.append([Paragraph("No records found.", cell_style)] + [Paragraph("", cell_style)] * (len(headers) - 1))

    page_w = landscape(A4)[0] - 48
    col_widths = [page_w / len(headers)] * len(headers)

    t = Table(table_data, colWidths=col_widths, repeatRows=1)
    t.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    story.append(t)
    doc.build(story)
    return buf.getvalue()


@router.get("/export")
def export_report(
    report_type: ReportType = Query(...),
    format: ExportFormat = Query(default="pdf"),
    current_user: User = Depends(require_permission("reports:export")),
    db: Session = Depends(get_db),
):
    title, org_name, headers, rows = _gather_report_rows(report_type, current_user.organization_id, db)
    filename = f"{report_type}_{datetime.now(timezone.utc).strftime('%Y%m%d')}.{format}"

    if format == "xlsx":
        content = _render_xlsx(title, org_name, headers, rows)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        content = _render_pdf(title, org_name, headers, rows)
        media_type = "application/pdf"

    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
