"""
FaceAttend - Report Generator
Exports attendance data to CSV, Excel, and PDF.
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import List, Dict

import pandas as pd

logger = logging.getLogger(__name__)

REPORTS_DIR = Path(__file__).parent / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def export_csv(records: List[Dict], filename: str = None) -> str:
    """Export records list to CSV. Returns file path."""
    if not filename:
        filename = f"attendance_{_timestamp()}.csv"
    path = REPORTS_DIR / filename
    df = pd.DataFrame(records)
    df.to_csv(path, index=False)
    logger.info("CSV exported: %s", path)
    return str(path)


def export_excel(records: List[Dict], title: str = "Attendance Report",
                 filename: str = None) -> str:
    """Export records to formatted Excel. Returns file path."""
    if not filename:
        filename = f"attendance_{_timestamp()}.xlsx"
    path = REPORTS_DIR / filename

    df = pd.DataFrame(records)
    with pd.ExcelWriter(str(path), engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Attendance")
        ws = writer.sheets["Attendance"]

        # Auto-size columns
        for col in ws.columns:
            max_len = max((len(str(cell.value or "")) for cell in col), default=0)
            ws.column_dimensions[col[0].column_letter].width = max(12, min(max_len + 2, 50))

        # Header styling
        from openpyxl.styles import PatternFill, Font, Alignment
        header_fill = PatternFill("solid", fgColor="1E3A5F")
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = Font(color="FFFFFF", bold=True)
            cell.alignment = Alignment(horizontal="center")

    logger.info("Excel exported: %s", path)
    return str(path)


def export_pdf(records: List[Dict], title: str = "Attendance Report",
               subtitle: str = "", filename: str = None) -> str:
    """Export records to PDF using ReportLab. Returns file path."""
    try:
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib import colors
        from reportlab.lib.units import cm
        from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                        Paragraph, Spacer)
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.enums import TA_CENTER, TA_LEFT
    except ImportError:
        logger.error("reportlab not installed")
        return ""

    if not filename:
        filename = f"attendance_{_timestamp()}.pdf"
    path = REPORTS_DIR / filename

    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4),
                             leftMargin=1.5*cm, rightMargin=1.5*cm,
                             topMargin=2*cm, bottomMargin=1.5*cm)

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("Title", parent=styles["Heading1"],
                                 alignment=TA_CENTER, fontSize=18,
                                 textColor=colors.HexColor("#1E3A5F"), spaceAfter=6)
    sub_style = ParagraphStyle("Sub", parent=styles["Normal"],
                               alignment=TA_CENTER, fontSize=11,
                               textColor=colors.HexColor("#555555"), spaceAfter=16)
    meta_style = ParagraphStyle("Meta", parent=styles["Normal"],
                                fontSize=9, textColor=colors.HexColor("#888888"),
                                spaceAfter=12)

    story = [
        Paragraph("FaceAttend", title_style),
        Paragraph(title, ParagraphStyle("T2", parent=styles["Heading2"],
                                         alignment=TA_CENTER, fontSize=14,
                                         textColor=colors.HexColor("#2C5F8A"), spaceAfter=4)),
    ]
    if subtitle:
        story.append(Paragraph(subtitle, sub_style))
    story.append(Paragraph(
        f"Generated: {datetime.now().strftime('%d %b %Y, %H:%M')}  |  "
        f"Total Records: {len(records)}", meta_style))
    story.append(Spacer(1, 0.3*cm))

    if not records:
        story.append(Paragraph("No records found.", styles["Normal"]))
    else:
        df = pd.DataFrame(records)
        cols = list(df.columns)
        data = [cols] + df.values.tolist()

        # Status color mapping
        STATUS_COLORS = {
            "Present": colors.HexColor("#D4EDDA"),
            "Absent":  colors.HexColor("#F8D7DA"),
            "Late":    colors.HexColor("#FFF3CD"),
        }

        col_widths = [max(80, min(200, 14 * len(str(c)))) for c in cols]

        tbl = Table(data, colWidths=col_widths, repeatRows=1)
        style_cmds = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
            ("TEXTCOLOR",  (0, 0), (-1, 0), colors.white),
            ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE",   (0, 0), (-1, 0), 9),
            ("ALIGN",      (0, 0), (-1, -1), "CENTER"),
            ("VALIGN",     (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, colors.HexColor("#F5F8FC")]),
            ("GRID",       (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
            ("FONTSIZE",   (0, 1), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]

        # Color status cells
        status_col = None
        for i, c in enumerate(cols):
            if c.lower() == "status":
                status_col = i
                break
        if status_col is not None:
            for row_idx, row in enumerate(data[1:], start=1):
                status_val = str(row[status_col])
                bg = STATUS_COLORS.get(status_val, colors.white)
                style_cmds.append(
                    ("BACKGROUND", (status_col, row_idx), (status_col, row_idx), bg)
                )

        tbl.setStyle(TableStyle(style_cmds))
        story.append(tbl)

    doc.build(story)
    logger.info("PDF exported: %s", path)
    return str(path)
