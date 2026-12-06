"""Automated PDF weather analysis report generation using ReportLab."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
import unicodedata
from xml.sax.saxutils import escape

import matplotlib
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.analyzer import WeatherAnalysisResult
from src.weather_client import CityLocation

PRIMARY_NAVY = colors.HexColor("#1B365D")
ACCENT_BLUE = colors.HexColor("#2B6CB0")
LIGHT_BG = colors.HexColor("#F4F7FA")
BORDER_GRAY = colors.HexColor("#CBD5E1")
TEXT_DARK = colors.HexColor("#1E293B")
TEXT_MUTED = colors.HexColor("#475569")


def _register_unicode_fonts() -> tuple[str, str, str, bool]:
    """Register Matplotlib's bundled DejaVuSans TTF family for full Unicode PDF rendering."""
    ttf_dir = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    regular = ttf_dir / "DejaVuSans.ttf"
    bold = ttf_dir / "DejaVuSans-Bold.ttf"
    italic = ttf_dir / "DejaVuSans-Oblique.ttf"

    if not (regular.exists() and bold.exists() and italic.exists()):
        return ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique", False)

    if "DejaVuSans" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("DejaVuSans", str(regular)))
        pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", str(bold)))
        pdfmetrics.registerFont(TTFont("DejaVuSans-Oblique", str(italic)))
        pdfmetrics.registerFontFamily(
            "DejaVuSans",
            normal="DejaVuSans",
            bold="DejaVuSans-Bold",
            italic="DejaVuSans-Oblique",
            boldItalic="DejaVuSans-Bold",
        )

    return ("DejaVuSans", "DejaVuSans-Bold", "DejaVuSans-Oblique", True)


# Pre-warm font registration once at import time so first PDF export is faster.
_UNICODE_FONT_TUPLE = _register_unicode_fonts()


def _pdf_safe_text(text: str, unicode_enabled: bool) -> str:
    """Fold extended Unicode diacritics only if falling back to Latin-1 Type1 fonts."""
    if unicode_enabled:
        return text
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def _draw_page_chrome(canvas: Any, doc: Any) -> None:
    """Render subtle header rule and page number footer on every page."""
    canvas.saveState()
    page_num = canvas.getPageNumber()
    width, height = A4

    canvas.setStrokeColor(BORDER_GRAY)
    canvas.setLineWidth(0.6)
    canvas.line(0.65 * inch, 0.55 * inch, width - 0.65 * inch, 0.55 * inch)

    footer_font = "DejaVuSans" if "DejaVuSans" in pdfmetrics.getRegisteredFontNames() else "Helvetica"
    canvas.setFont(footer_font, 8)
    canvas.setFillColor(TEXT_MUTED)
    canvas.drawString(0.65 * inch, 0.38 * inch, "Historical Weather Data Analysis Report • Open-Meteo Archive")
    canvas.drawRightString(width - 0.65 * inch, 0.38 * inch, f"Page {page_num}")
    canvas.restoreState()


def build_pdf_report(
    output_path: Path | str,
    location: CityLocation,
    analysis: WeatherAnalysisResult,
    chart_paths: dict[str, Path],
    comparison_rows: list[dict[str, Any]] | None = None,
    generated_at: datetime | None = None,
) -> Path:
    """Create a clean, structured multi-section PDF report and return its Path."""
    pdf_path = Path(output_path)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    timestamp = generated_at or datetime.now()

    font_regular, font_bold, font_italic, unicode_ok = _register_unicode_fonts()
    city_label = _pdf_safe_text(location.display_name, unicode_ok)

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.75 * inch,
        title=f"Weather Analysis Report - {city_label}",
        author="FlexNfab Weather Analysis Application",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontName=font_bold,
        fontSize=18,
        leading=23,
        textColor=colors.white,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontName=font_regular,
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#E2E8F0"),
    )
    section_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName=font_bold,
        fontSize=12.5,
        leading=16.5,
        textColor=PRIMARY_NAVY,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyCopy",
        parent=styles["Normal"],
        fontName=font_regular,
        fontSize=9.0,
        leading=13.5,
        textColor=TEXT_DARK,
        spaceAfter=5,
    )
    caption_style = ParagraphStyle(
        "CaptionCopy",
        parent=styles["Normal"],
        fontName=font_italic,
        fontSize=8.5,
        leading=11,
        textColor=TEXT_MUTED,
        alignment=1,
        spaceAfter=10,
    )
    meta_label_style = ParagraphStyle(
        "MetaLabel",
        parent=styles["Normal"],
        fontName=font_bold,
        fontSize=8.2,
        leading=11,
        textColor=TEXT_DARK,
    )
    meta_value_style = ParagraphStyle(
        "MetaValue",
        parent=styles["Normal"],
        fontName=font_regular,
        fontSize=8.2,
        leading=11,
        textColor=TEXT_DARK,
    )

    usable_width = A4[0] - 1.3 * inch
    summary = analysis.summary

    story: list[Any] = []

    # Header banner
    banner_content = [
        [Paragraph("Historical Weather Data Analysis Report", title_style)],
        [Paragraph(f"Location: {escape(city_label)} &nbsp;|&nbsp; Period: {summary['start_date']} to {summary['end_date']}", subtitle_style)],
    ]
    banner_table = Table(banner_content, colWidths=[usable_width])
    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PRIMARY_NAVY),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (0, 0), 12),
                ("BOTTOMPADDING", (0, 1), (0, 1), 12),
                ("TOPPADDING", (0, 1), (0, 1), 2),
                ("BOTTOMPADDING", (0, 0), (0, 0), 2),
            ]
        )
    )
    story.append(banner_table)
    story.append(Spacer(1, 10))

    # Metadata box (use Paragraph cells so long city names wrap cleanly without overlapping)
    meta_rows = [
        [
            Paragraph("Selected City", meta_label_style),
            Paragraph(escape(city_label), meta_value_style),
            Paragraph("Report Generated", meta_label_style),
            Paragraph(escape(timestamp.strftime("%Y-%m-%d %H:%M:%S")), meta_value_style),
        ],
        [
            Paragraph("Coordinates", meta_label_style),
            Paragraph(escape(f"{location.latitude:.4f}°, {location.longitude:.4f}°"), meta_value_style),
            Paragraph("Date Range", meta_label_style),
            Paragraph(escape(f"{summary['start_date']} to {summary['end_date']}"), meta_value_style),
        ],
        [
            Paragraph("Days Analyzed", meta_label_style),
            Paragraph(escape(f"{summary['days_analyzed']} days"), meta_value_style),
            Paragraph("Data Source", meta_label_style),
            Paragraph("Open-Meteo Historical Archive API", meta_value_style),
        ],
    ]
    meta_table = Table(
        meta_rows,
        colWidths=[usable_width * 0.17, usable_width * 0.33, usable_width * 0.19, usable_width * 0.31],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 10))

    # Section 1: Statistical Analysis Summary
    story.append(Paragraph("1. Weather Summary &amp; Statistical Analysis", section_style))
    stats_rows = [
        ["Metric", "Value", "Context / Notes"],
        ["Average Temperature", f"{summary['avg_temperature_c']:.2f} °C", f"Trend: {summary['temp_trend_label']} ({summary['temp_trend_change_c']:+.2f} °C)"],
        ["Maximum Temperature", f"{summary['max_temperature_c']:.2f} °C", f"Recorded on {summary['max_temperature_date']}"],
        ["Minimum Temperature", f"{summary['min_temperature_c']:.2f} °C", f"Recorded on {summary['min_temperature_date']}"],
        ["Average Diurnal Range", f"{summary['avg_diurnal_range_c']:.2f} °C", "Mean daily difference (Max - Min)"],
        ["Average Relative Humidity", f"{summary['avg_humidity_pct']:.2f} %", f"Range: {summary['min_humidity_pct']:.1f}% to {summary['max_humidity_pct']:.1f}%"],
        ["Total Rainfall", f"{summary['total_rainfall_mm']:.2f} mm", f"{summary['rainy_days']} rainy days (>= 1.0 mm), {summary['dry_days']} dry days"],
        ["Maximum Daily Rainfall", f"{summary['max_daily_rainfall_mm']:.2f} mm", f"Recorded on {summary['max_rainfall_date']}"],
    ]
    stats_table = Table(stats_rows, colWidths=[usable_width * 0.30, usable_width * 0.22, usable_width * 0.48])
    stats_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), ACCENT_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), font_bold),
                ("FONTNAME", (0, 1), (0, -1), font_bold),
                ("FONTNAME", (1, 1), (-1, -1), font_regular),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(stats_table)
    story.append(Spacer(1, 8))

    # Optional multi-city comparison table
    if comparison_rows and len(comparison_rows) > 1:
        story.append(Paragraph("Multi-City Weather Comparison", section_style))
        cmp_header = ["City", "Avg Temp (°C)", "Max / Min (°C)", "Avg Humidity (%)", "Total Rain (mm)", "Trend"]
        cmp_data = [cmp_header]
        for row in comparison_rows:
            cmp_data.append(
                [
                    Paragraph(escape(_pdf_safe_text(row["city"].split(",")[0], unicode_ok)), meta_value_style),
                    f"{row['avg_temp_c']:.1f}",
                    f"{row['max_temp_c']:.1f} / {row['min_temp_c']:.1f}",
                    f"{row['avg_humidity_pct']:.1f}",
                    f"{row['total_rainfall_mm']:.1f}",
                    row["trend"],
                ]
            )
        cmp_table = Table(
            cmp_data,
            colWidths=[
                usable_width * 0.22,
                usable_width * 0.14,
                usable_width * 0.18,
                usable_width * 0.16,
                usable_width * 0.15,
                usable_width * 0.15,
            ],
        )
        cmp_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_NAVY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), font_bold),
                    ("FONTNAME", (1, 1), (-1, -1), font_regular),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                    ("ALIGN", (1, 1), (4, -1), "CENTER"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(cmp_table)
        story.append(Spacer(1, 8))

    # Section 2: Observations and Conclusions
    story.append(Paragraph("2. Brief Observations &amp; Conclusions", section_style))
    for obs in analysis.observations:
        story.append(Paragraph(f"• {escape(_pdf_safe_text(obs, unicode_ok))}", body_style))

    story.append(PageBreak())

    # Section 3: Graphical Visualizations
    story.append(Paragraph("3. Graphical Visualizations", section_style))
    chart_specs = [
        ("temperature", "Figure 1: Daily maximum, mean, and minimum temperature progression (°C)."),
        ("rainfall", "Figure 2: Daily precipitation bars and cumulative rainfall trajectory (mm)."),
        ("humidity", "Figure 3: Daily relative humidity variation (%) compared to the period average."),
        ("comparison", "Figure 4: Multi-city mean temperature and total rainfall comparison."),
    ]
    for key, caption in chart_specs:
        img_path = chart_paths.get(key)
        if img_path and Path(img_path).exists():
            img = Image(str(img_path), width=usable_width, height=usable_width * 0.45)
            img.hAlign = "CENTER"
            story.append(img)
            story.append(Paragraph(caption, caption_style))

    doc.build(story, onFirstPage=_draw_page_chrome, onLaterPages=_draw_page_chrome)
    return pdf_path
