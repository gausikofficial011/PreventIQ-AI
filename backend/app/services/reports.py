"""Report generator producing real PDF (ReportLab), CSV, XLSX (OpenPyXL), and JSON exports."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import REPORTS_DIR


def _build_pdf_bytes(title: str, report_code: str, report_type: str, payload: dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=title,
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0F1D32")
    cyan = colors.HexColor("#00A8CC")
    muted = colors.HexColor("#4B5B73")
    light_bg = colors.HexColor("#F2F6FB")

    h_title = ParagraphStyle("HTitle", parent=styles["Title"], textColor=navy, fontSize=20, spaceAfter=4, alignment=0)
    h_sub = ParagraphStyle("HSub", parent=styles["Normal"], textColor=cyan, fontSize=9.5, spaceAfter=12)
    h_sec = ParagraphStyle("HSec", parent=styles["Heading2"], textColor=navy, fontSize=12.5, spaceBefore=12, spaceAfter=6)
    body = ParagraphStyle("Body", parent=styles["Normal"], textColor=colors.HexColor("#1E293B"), fontSize=9, leading=13)

    story: list[Any] = [
        Paragraph("PREVENTIQ AI", ParagraphStyle("Brand", parent=styles["Normal"], textColor=cyan, fontSize=9, spaceAfter=2)),
        Paragraph(title, h_title),
        Paragraph(
            f"Report ID: {report_code}  |  Type: {report_type.replace('_', ' ').title()}  |  Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            h_sub,
        ),
    ]

    # Banner if demo data
    if payload.get("is_demo"):
        banner = Table([[Paragraph("<b>DEMONSTRATION DATA — NOT REAL EQUIPMENT MEASUREMENTS</b>", ParagraphStyle("Warn", parent=body, textColor=colors.HexColor("#92400E")))]], colWidths=[7.1 * inch])
        banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3C7")), ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#F59E0B")), ("PADDING", (0, 0), (-1, -1), 8)]))
        story.extend([banner, Spacer(1, 10)])

    # Metadata summary table
    meta_rows = [["Field", "Value"]]
    for k in ("equipment_code", "equipment_name", "location", "analysis_id", "time_range", "dataset_reference", "model_name", "model_version", "data_trust_score", "status"):
        if payload.get(k) is not None:
            meta_rows.append([k.replace("_", " ").title(), str(payload[k])])
    if len(meta_rows) > 1:
        t = Table(meta_rows, colWidths=[2.3 * inch, 4.8 * inch])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), navy),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_bg]),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        story.extend([Paragraph("Executive Metadata", h_sec), t])

    # Key findings / metrics table
    if isinstance(payload.get("summary_metrics"), dict):
        story.append(Paragraph("Key Analytical Outputs", h_sec))
        rows = [["Metric", "Value"]]
        for k, v in payload["summary_metrics"].items():
            rows.append([str(k).replace("_", " ").title(), str(v)])
        mt = Table(rows, colWidths=[3.0 * inch, 4.1 * inch])
        mt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_bg]),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(mt)

    # Hypotheses table
    hyps = payload.get("hypotheses")
    if isinstance(hyps, list) and hyps:
        story.append(Paragraph("Fault Hypotheses & Uncertainty", h_sec))
        hrows = [["Hypothesis", "Bayesian Post.", "ML Prob.", "Evidence", "Recommended Verification"]]
        for h in hyps[:6]:
            hrows.append([
                Paragraph(str(h.get("title", "")), body),
                f"{float(h.get('bayesian_posterior') or 0) * 100:.1f}%",
                f"{float(h.get('model_probability') or 0) * 100:.1f}%" if h.get("model_probability") is not None else "N/A",
                str(h.get("evidence_strength", "")),
                Paragraph(str(h.get("recommended_verification", ""))[:120], body),
            ])
        ht = Table(hrows, colWidths=[1.6 * inch, 0.85 * inch, 0.7 * inch, 0.75 * inch, 3.2 * inch])
        ht.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), navy),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 7.8),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_bg]),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(ht)

    # Assumptions, limitations & next steps
    for section_key, label in [
        ("recommended_next_steps", "Recommended Next Steps (Human Approval Required)"),
        ("assumptions", "Assumptions"),
        ("limitations", "Known Limitations & Disclaimers"),
    ]:
        items = payload.get(section_key)
        if isinstance(items, list) and items:
            story.append(Paragraph(label, h_sec))
            for item in items:
                story.append(Paragraph(f"• {item}", body))

    story.append(Spacer(1, 14))
    story.append(Paragraph(
        "Generated by PREVENTIQ AI — From Equipment Failure to Intelligent Prevention. "
        "All suspected faults require qualified technician verification prior to maintenance intervention.",
        ParagraphStyle("Footer", parent=styles["Normal"], textColor=muted, fontSize=7.5),
    ))
    doc.build(story)
    return buf.getvalue()


def _flatten_rows(payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if isinstance(payload.get("table_rows"), list) and payload["table_rows"]:
        return payload["table_rows"]
    for k, v in payload.items():
        if isinstance(v, (str, int, float, bool)) or v is None:
            rows.append({"section": "metadata", "field": k, "value": v})
        elif isinstance(v, dict):
            for sk, sv in v.items():
                rows.append({"section": k, "field": sk, "value": json.dumps(sv) if isinstance(sv, (dict, list)) else sv})
        elif isinstance(v, list):
            for idx, item in enumerate(v):
                rows.append({"section": k, "field": f"item_{idx + 1}", "value": json.dumps(item) if isinstance(item, (dict, list)) else item})
    return rows


def export_report_file(
    report_code: str,
    title: str,
    report_type: str,
    export_format: str,
    payload: dict[str, Any],
) -> tuple[Path, str]:
    """Generate and persist report artifact inside private reports directory."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    safe_code = "".join(c for c in report_code if c.isalnum() or c in "-_")
    fmt = export_format.lower()

    if fmt == "pdf":
        out_path = REPORTS_DIR / f"{safe_code}.pdf"
        out_path.write_bytes(_build_pdf_bytes(title, report_code, report_type, payload))
        return out_path, "application/pdf"

    rows = _flatten_rows(payload)
    if fmt == "csv":
        out_path = REPORTS_DIR / f"{safe_code}.csv"
        with out_path.open("w", newline="", encoding="utf-8") as f:
            fieldnames = list(rows[0].keys()) if rows else ["section", "field", "value"]
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in rows:
                writer.writerow(r)
        return out_path, "text/csv"

    if fmt == "xlsx":
        out_path = REPORTS_DIR / f"{safe_code}.xlsx"
        wb = Workbook()
        ws = wb.active
        ws.title = "Report"
        fieldnames = list(rows[0].keys()) if rows else ["section", "field", "value"]
        ws.append(fieldnames)
        for r in rows:
            ws.append([str(r.get(k, "")) if r.get(k) is not None else "" for k in fieldnames])
        wb.save(out_path)
        return out_path, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    # Default JSON
    out_path = REPORTS_DIR / f"{safe_code}.json"
    out_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return out_path, "application/json"
