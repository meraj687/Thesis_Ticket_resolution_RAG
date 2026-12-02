"""
PDF Report Generator

Builds the enterprise recommendation report offered as a download from the
dashboard.

Two things this module is careful about:

* Every string is escaped before it reaches ReportLab's Paragraph, which
  parses its input as mini-XML. Unescaped SAP text such as
  "Vendor & customer replication <SM59> failed" would otherwise raise a
  paraparser error and no report would be produced.
* Every recommendation field is read with .get(), so a partial or rejected
  recommendation still produces a valid PDF.
"""

from __future__ import annotations

import datetime
from pathlib import Path
from typing import Any, Iterable
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.paths import REPORTS_DIR
from app.services.response_normalizer import split_citation

DEFAULT_FILENAME = "SAP_MDG_AI_Recommendation_Report.pdf"

HEADER_BLUE = colors.HexColor("#0A6ED1")
LIGHT_ROW = colors.HexColor("#F4F7FB")
BORDER = colors.HexColor("#D5DDE7")


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _text(value: Any, fallback: str = "-") -> str:
    """Escape a value for ReportLab, with a placeholder for empty values."""
    if value is None:
        return fallback
    text = str(value).strip()
    if not text:
        return fallback
    return escape(text)


def _cited(value: Any, evidence_count: int) -> str:
    """Render a statement with its evidence marker as a cross-reference.

    The model emits "... (EVIDENCE 2)". Printing that verbatim in a report
    leaks prompt scaffolding and tells the reader nothing, because nothing on
    the page defines what EVIDENCE 2 is. This converts it to a bracketed
    reference keyed to the numbered rows of the Knowledge Base Evidence table,
    and drops any marker pointing outside that table.
    """
    statement, index = split_citation(str(value))
    text = _text(statement)

    if index is None or not (1 <= index <= evidence_count):
        return text

    return f'{text} <font color="#0A6ED1" size="8">[E{index}]</font>'


def _as_list(value: Any) -> list[str]:
    """Normalise a field that may be a list, a string, or None."""
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    text = str(value).strip()
    return [text] if text else []


def _pct(value: Any, default: float = 0.0) -> float:
    if isinstance(value, str):
        value = value.replace("%", "").strip()
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if 0.0 < number <= 1.0:
        number *= 100.0
    return max(0.0, min(number, 100.0))


def _seconds(value: Any) -> str:
    """Match the dashboard's duration format exactly."""
    try:
        return f"{float(value):.2f} sec"
    except (TypeError, ValueError):
        return "-"


def _kv_table(rows: Iterable[tuple[str, Any]]) -> Table:
    data = [[_text(key), _text(value)] for key, value in rows]
    table = Table(data, colWidths=[150, 300])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_ROW),
                ("GRID", (0, 0), (-1, -1), 0.6, BORDER),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table


# ---------------------------------------------------------------------------
# main entry point
# ---------------------------------------------------------------------------


def generate_pdf(
    recommendation: dict | None,
    ticket: str,
    similar_incidents: list | None,
    response_time: Any,
    filename: str | Path = DEFAULT_FILENAME,
) -> str:
    """Build the PDF report and return its path as a string."""

    recommendation = recommendation or {}
    similar_incidents = similar_incidents or []

    path = Path(filename)
    if not path.is_absolute():
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        path = REPORTS_DIR / path.name

    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        title="SAP MDG AI Recommendation Report",
        author="SAP MDG Intelligent Support Assistant",
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        alignment=TA_CENTER,
        fontSize=18,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        alignment=TA_CENTER,
        fontSize=9.5,
        textColor=colors.HexColor("#54657D"),
    )
    heading = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=12.5,
        textColor=HEADER_BLUE,
        spaceBefore=14,
        spaceAfter=6,
    )
    body = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=10,
        leading=15,
    )
    bullet = ParagraphStyle(
        "Bullet",
        parent=body,
        leftIndent=12,
        spaceAfter=3,
    )
    cell = ParagraphStyle("Cell", parent=body, fontSize=8.5, leading=11)
    caption = ParagraphStyle(
        "Caption",
        parent=body,
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#54657D"),
    )

    story: list = []

    # ---- header ----------------------------------------------------------
    story.append(
        Paragraph("SAP MDG Intelligent Support Assistant", title_style)
    )
    story.append(
        Paragraph("AI Recommendation Report", subtitle_style)
    )
    story.append(
        Paragraph(
            _text(
                datetime.datetime.now().strftime("Generated %d %B %Y at %H:%M")
            ),
            subtitle_style,
        )
    )
    story.append(Spacer(1, 0.3 * inch))

    # ---- submitted ticket ------------------------------------------------
    story.append(Paragraph("Submitted Ticket", heading))
    story.append(Paragraph(_text(ticket, "(empty)"), body))

    # ---- analysis overview -----------------------------------------------
    confidence = _pct(recommendation.get("confidence", 0))

    story.append(Paragraph("AI Analysis Overview", heading))
    story.append(
        _kv_table(
            [
                ("Confidence", f"{confidence:.0f}%"),
                ("Confidence Level", recommendation.get("confidence_level", "Unknown")),
                ("Embedding Model", recommendation.get("embedding_model", "all-MiniLM-L6-v2")),
                ("Vector Database", "FAISS (cosine similarity)"),
                ("Language Model", recommendation.get("llm", "Llama 3.2")),
                ("Retrieved Records", len(similar_incidents)),
                ("Response Time", _seconds(response_time)),
            ]
        )
    )

    # ---- issue summary ---------------------------------------------------
    story.append(Paragraph("Issue Summary", heading))
    story.append(
        Paragraph(
            _text(recommendation.get("issue_summary"), "No summary available."),
            body,
        )
    )

    # ---- root causes -----------------------------------------------------
    evidence_count = len(similar_incidents)

    story.append(Paragraph("Possible Root Causes", heading))
    causes = _as_list(recommendation.get("root_cause"))
    if causes:
        for item in causes:
            story.append(
                Paragraph(f"&bull; {_cited(item, evidence_count)}", bullet)
            )
    else:
        story.append(Paragraph("No root causes were identified.", body))

    # ---- diagnostic steps ------------------------------------------------
    story.append(Paragraph("Diagnostic Steps", heading))
    steps = _as_list(recommendation.get("diagnostic_steps"))
    if steps:
        for index, item in enumerate(steps, start=1):
            story.append(
                Paragraph(f"{index}. {_cited(item, evidence_count)}", bullet)
            )
    else:
        story.append(Paragraph("No diagnostic steps were returned.", body))

    # ---- resolution ------------------------------------------------------
    story.append(Paragraph("Recommended Resolution", heading))
    resolutions = _as_list(recommendation.get("recommended_resolution"))
    if resolutions:
        for index, item in enumerate(resolutions, start=1):
            story.append(
                Paragraph(f"{index}. {_cited(item, evidence_count)}", bullet)
            )

    # legend, so the bracketed references above mean something to the reader
    if evidence_count:
        story.append(Spacer(1, 0.10 * inch))
        story.append(
            Paragraph(
                "[E<i>n</i>] refers to the correspondingly numbered record in "
                "the Knowledge Base Evidence table below. Statements without a "
                "reference were drawn from the retrieved records as a whole.",
                caption,
            )
        )
    else:
        story.append(Paragraph("No resolution was returned.", body))

    # ---- business context ------------------------------------------------
    story.append(Paragraph("Business Context", heading))
    story.append(
        _kv_table(
            [
                ("Responsible Department", recommendation.get("responsible_department")),
                ("Resolver Role", recommendation.get("resolver_role")),
                ("Support Team", recommendation.get("support_team")),
                ("Business Impact", recommendation.get("business_impact")),
            ]
        )
    )

    # ---- knowledge base evidence ----------------------------------------
    story.append(Paragraph("Knowledge Base Evidence", heading))

    if similar_incidents:
        header = [
            Paragraph("<b>Ref</b>", cell),
            Paragraph("<b>Issue</b>", cell),
            Paragraph("<b>Business Object</b>", cell),
            Paragraph("<b>Module</b>", cell),
            Paragraph("<b>Similarity</b>", cell),
        ]
        rows = [header]

        for index, incident in enumerate(similar_incidents, start=1):
            rows.append(
                [
                    Paragraph(f"<b>E{index}</b>", cell),
                    Paragraph(_text(incident.get("issue")), cell),
                    Paragraph(_text(incident.get("business_object")), cell),
                    Paragraph(_text(incident.get("module")), cell),
                    Paragraph(f'{_pct(incident.get("similarity")):.2f}%', cell),
                ]
            )

        evidence = Table(rows, colWidths=[22, 230, 95, 65, 60], repeatRows=1)
        evidence.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), HEADER_BLUE),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.6, BORDER),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_ROW]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(evidence)
    else:
        story.append(Paragraph("No comparable incidents were retrieved.", body))

    # ---- reasoning -------------------------------------------------------
    reasoning = recommendation.get("reasoning")
    if reasoning:
        story.append(Paragraph("Retrieval and Grounding Trace", heading))
        for line in str(reasoning).split("\n\n"):
            if line.strip():
                story.append(Paragraph(_text(line), body))
                story.append(Spacer(1, 0.06 * inch))

    # ---- footer ----------------------------------------------------------
    story.append(Spacer(1, 0.4 * inch))
    story.append(
        Paragraph(
            "Generated by the SAP MDG Intelligent Support Assistant<br/>"
            "Master Thesis 2026 &bull; MSc Artificial Intelligence<br/>"
            "IU International University &bull; Mohammad Aryaan",
            subtitle_style,
        )
    )

    doc.build(story)

    return str(path)
