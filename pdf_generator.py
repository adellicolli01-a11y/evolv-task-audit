"""
PDF Generator — Branded Evolv AI Task Audit Report

Uses reportlab to generate a professional PDF from scoring results.
"""

from pathlib import Path
from datetime import date
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT

# Brand colors
DARK_BG = colors.HexColor("#0D0D0D")
ACCENT = colors.HexColor("#F97316")
LIGHT_TEXT = colors.HexColor("#F5F5F5")
MUTED = colors.HexColor("#888888")
GREEN = colors.HexColor("#22C55E")
YELLOW = colors.HexColor("#EAB308")
RED = colors.HexColor("#EF4444")
WHITE_SCORE = colors.HexColor("#9CA3AF")
CARD_BG = colors.HexColor("#1A1A1A")

SCORE_LABELS = {
    "green": "Fully Automatable",
    "yellow": "Partially Automatable",
    "red": "Not Yet",
    "white": "Human-Only",
}

PRIORITY_LABELS = {
    "quick_win": "Quick Win",
    "strategic": "Strategic",
    "nice_to_have": "Nice-to-Have",
    "backlog": "Backlog",
}


def generate_pdf(session_id: str, prospect: dict, scores: dict, output_dir: Path) -> Path:
    """
    Generate the Task Audit PDF report.

    Args:
        session_id: Unique session identifier (used for filename)
        prospect: dict with name, business_name, email
        scores: dict from interview_engine.score_interview()
        output_dir: Directory to save PDF

    Returns:
        Path to the generated PDF file
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = output_dir / f"task-audit-{session_id}.pdf"

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )

    story = []

    # ── Styles ──────────────────────────────────────────────────────────────
    h1 = ParagraphStyle("h1", fontSize=28, textColor=LIGHT_TEXT, spaceAfter=4,
                        fontName="Helvetica-Bold", alignment=TA_LEFT)
    h2 = ParagraphStyle("h2", fontSize=16, textColor=ACCENT, spaceAfter=6,
                        fontName="Helvetica-Bold", spaceBefore=14)
    body = ParagraphStyle("body", fontSize=10, textColor=LIGHT_TEXT, spaceAfter=4,
                          fontName="Helvetica", leading=16)
    muted_style = ParagraphStyle("muted_style", fontSize=9, textColor=MUTED, spaceAfter=2,
                                 fontName="Helvetica")
    score_big = ParagraphStyle("score_big", fontSize=72, textColor=ACCENT,
                               fontName="Helvetica-Bold", alignment=TA_CENTER)
    score_label = ParagraphStyle("score_label", fontSize=14, textColor=MUTED,
                                 fontName="Helvetica", alignment=TA_CENTER)

    # ── Header ───────────────────────────────────────────────────────────────
    story.append(Paragraph("EVOLV AI", ParagraphStyle(
        "brand", fontSize=11, textColor=ACCENT, fontName="Helvetica-Bold",
        spaceAfter=2
    )))
    story.append(Paragraph("Task Automation Report", ParagraphStyle(
        "subtitle", fontSize=11, textColor=MUTED, fontName="Helvetica", spaceAfter=16
    )))
    story.append(HRFlowable(width="100%", thickness=1, color=ACCENT, spaceAfter=20))

    # ── Prospect Info ─────────────────────────────────────────────────────────
    story.append(Paragraph(prospect["name"], h1))
    story.append(Paragraph(prospect["business_name"], ParagraphStyle(
        "biz", fontSize=14, textColor=MUTED, fontName="Helvetica", spaceAfter=4
    )))
    story.append(Paragraph(f"Generated {date.today().strftime('%B %d, %Y')}", muted_style))
    story.append(Spacer(1, 20))

    # ── Big Score ─────────────────────────────────────────────────────────────
    pct = scores.get("task_automation_pct", 0)
    story.append(Paragraph(f"{pct}%", score_big))
    story.append(Paragraph("of your recurring tasks could be automated with AI", score_label))
    story.append(Spacer(1, 8))

    # Score breakdown mini-table
    breakdown_data = [
        [f"Green: {scores.get('green_count', 0)} Fully Auto",
         f"Yellow: {scores.get('yellow_count', 0)} Partial",
         f"Red: {scores.get('red_count', 0)} Not Yet",
         f"White: {scores.get('white_count', 0)} Human-Only"]
    ]
    breakdown_table = Table(breakdown_data, colWidths=["25%", "25%", "25%", "25%"])
    breakdown_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (-1, -1), MUTED),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
    ]))
    story.append(breakdown_table)
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=0.5, color=MUTED, spaceAfter=16))

    # ── Quick Wins ────────────────────────────────────────────────────────────
    quick_wins = scores.get("quick_wins", [])
    if quick_wins:
        story.append(Paragraph("Your Quick Wins - Start Here", h2))
        story.append(Paragraph(
            "These are your highest-impact, easiest-to-automate tasks. "
            "Each one you cross off moves your Task Automation % up.",
            ParagraphStyle("body_muted", fontSize=10, textColor=MUTED,
                           fontName="Helvetica", spaceAfter=10, leading=15)
        ))
        for i, win in enumerate(quick_wins[:5], 1):
            story.append(Paragraph(f"  {i}.  {win}", body))
        story.append(Spacer(1, 12))

    # ── Full Task Table ───────────────────────────────────────────────────────
    story.append(Paragraph("Your Full Task Audit", h2))

    tasks = scores.get("tasks", [])
    if tasks:
        table_data = [["Task", "Area", "Freq", "Time", "Score", "Priority"]]
        for t in tasks:
            table_data.append([
                Paragraph(t.get("task", ""), ParagraphStyle(
                    "cell", fontSize=8, textColor=LIGHT_TEXT, fontName="Helvetica")),
                Paragraph(t.get("area", ""), ParagraphStyle(
                    "cell_muted", fontSize=8, textColor=MUTED, fontName="Helvetica")),
                t.get("frequency", ""),
                t.get("time_estimate", ""),
                SCORE_LABELS.get(t.get("score", "white"), ""),
                PRIORITY_LABELS.get(t.get("priority", "backlog"), ""),
            ])

        col_widths = [65 * mm, 38 * mm, 18 * mm, 18 * mm, 32 * mm, 22 * mm]
        task_table = Table(table_data, colWidths=col_widths, repeatRows=1)
        task_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), CARD_BG),
            ("TEXTCOLOR", (0, 0), (-1, 0), ACCENT),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 8),
            ("ALIGN", (0, 0), (-1, 0), "LEFT"),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("TOPPADDING", (0, 0), (-1, 0), 6),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 8),
            ("TEXTCOLOR", (1, 1), (-1, -1), MUTED),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [DARK_BG, CARD_BG]),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 1), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("GRID", (0, 0), (-1, -1), 0.3, MUTED),
        ]))
        story.append(task_table)
        story.append(Spacer(1, 20))

    # ── What's Next ───────────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=0.5, color=MUTED, spaceAfter=16))
    story.append(Paragraph("What This Means for You", h2))
    story.append(Paragraph(
        f"Your Task Automation % is <b>{pct}%</b>. That means {pct}% of your recurring work "
        "could be handed off to AI — every point you move that number up is real time back "
        "in your week.",
        ParagraphStyle("body_lt", fontSize=10, textColor=LIGHT_TEXT,
                       fontName="Helvetica", spaceAfter=10, leading=16)
    ))
    story.append(Paragraph(
        "An AI Operating System (AIOS) makes this a reality — not someday, but in days. "
        "It's a layer of intelligence wrapped around your entire business: your data, "
        "your meetings, your emails, your content, your pipeline — all automated and "
        "synthesized so you can step away without anything falling apart.",
        ParagraphStyle("body_lt2", fontSize=10, textColor=MUTED,
                       fontName="Helvetica", spaceAfter=14, leading=16)
    ))

    # CTA Box
    cta_data = [[
        Paragraph(
            "Book Your Free AI Strategy Call\n\n"
            "We'll map the highest-ROI automations for your specific business "
            "and show you exactly what's possible.\n\n"
            "cal.com/evolv.one/ai-strategy-analysis-intro",
            ParagraphStyle("cta", fontSize=11, textColor=LIGHT_TEXT,
                           fontName="Helvetica-Bold", leading=18)
        )
    ]]
    cta_table = Table(cta_data, colWidths=["100%"])
    cta_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CARD_BG),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (-1, -1), 14),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
        ("LINEABOVE", (0, 0), (-1, 0), 2, ACCENT),
    ]))
    story.append(cta_table)
    story.append(Spacer(1, 16))

    # ── Footer ────────────────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=0.5, color=MUTED, spaceAfter=8))
    story.append(Paragraph(
        "Evolv AI - AI systems and automations for small businesses  |  evolv.one",
        ParagraphStyle("footer", fontSize=8, textColor=MUTED,
                       fontName="Helvetica", alignment=TA_CENTER)
    ))

    # ── Build with dark background ────────────────────────────────────────────
    def _bg(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(DARK_BG)
        canvas.rect(0, 0, A4[0], A4[1], fill=1, stroke=0)
        canvas.restoreState()

    doc.build(story, onFirstPage=_bg, onLaterPages=_bg)
    return pdf_path
