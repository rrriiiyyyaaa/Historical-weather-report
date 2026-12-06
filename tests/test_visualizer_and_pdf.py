"""Unit tests for chart generation and PDF report rendering."""

from __future__ import annotations

from src.analyzer import compare_cities_summary, process_and_analyze
from src.pdf_report import build_pdf_report
from src.visualizer import generate_matplotlib_charts, generate_plotly_charts
from src.weather_client import CityLocation


def test_charts_and_pdf_generation(tmp_path) -> None:
    records = [
        {"date": "2025-01-01", "temp_max_c": 26.5, "temp_min_c": 14.2, "temp_mean_c": 20.1, "humidity_pct": 62.0, "precipitation_mm": 0.0},
        {"date": "2025-01-02", "temp_max_c": 27.2, "temp_min_c": 15.1, "temp_mean_c": 21.0, "humidity_pct": 68.0, "precipitation_mm": 2.4},
        {"date": "2025-01-03", "temp_max_c": 25.8, "temp_min_c": 14.9, "temp_mean_c": 19.8, "humidity_pct": 74.0, "precipitation_mm": 8.6},
    ]
    analysis = process_and_analyze(records, "Kharagpur, West Bengal, India")
    comparison = {"Kharagpur, West Bengal, India": analysis}

    charts = generate_matplotlib_charts(analysis, "Kharagpur, West Bengal, India", tmp_path / "charts")
    assert set(charts.keys()) == {"temperature", "rainfall", "humidity"}
    for path in charts.values():
        assert path.exists()
        assert path.stat().st_size > 1000

    plotly_charts = generate_plotly_charts(analysis, "Kharagpur, West Bengal, India")
    assert "temperature" in plotly_charts and "rainfall" in plotly_charts and "humidity" in plotly_charts

    loc = CityLocation("Kharagpur, West Bengal, India", "Kharagpur", 22.346, 87.232, "India", "West Bengal", "Asia/Kolkata")
    pdf_path = build_pdf_report(
        output_path=tmp_path / "report.pdf",
        location=loc,
        analysis=analysis,
        chart_paths=charts,
        comparison_rows=compare_cities_summary(comparison),
    )
    assert pdf_path.exists()
    assert pdf_path.read_bytes().startswith(b"%PDF-")


def test_multi_city_comparison_three_cities(tmp_path) -> None:
    r1 = process_and_analyze(
        [
            {"date": "2025-01-01", "temp_max_c": 26.0, "temp_min_c": 14.0, "temp_mean_c": 20.0, "humidity_pct": 62.0, "precipitation_mm": 0.0},
            {"date": "2025-01-02", "temp_max_c": 27.0, "temp_min_c": 15.0, "temp_mean_c": 21.0, "humidity_pct": 65.0, "precipitation_mm": 2.0},
        ],
        "Kharagpur, West Bengal, India",
    )
    r2 = process_and_analyze(
        [
            {"date": "2025-01-01", "temp_max_c": 28.0, "temp_min_c": 16.0, "temp_mean_c": 22.0, "humidity_pct": 70.0, "precipitation_mm": 5.0},
            {"date": "2025-01-02", "temp_max_c": 28.5, "temp_min_c": 17.0, "temp_mean_c": 22.5, "humidity_pct": 72.0, "precipitation_mm": 1.0},
        ],
        "Kolkata, West Bengal, India",
    )
    r3 = process_and_analyze(
        [
            {"date": "2025-01-01", "temp_max_c": 20.0, "temp_min_c": 8.0, "temp_mean_c": 14.0, "humidity_pct": 55.0, "precipitation_mm": 0.0},
            {"date": "2025-01-02", "temp_max_c": 21.0, "temp_min_c": 9.0, "temp_mean_c": 15.0, "humidity_pct": 52.0, "precipitation_mm": 0.0},
        ],
        "New Delhi, India",
    )
    comparison = {
        "Kharagpur, West Bengal, India": r1,
        "Kolkata, West Bengal, India": r2,
        "New Delhi, India": r3,
    }

    charts = generate_matplotlib_charts(r1, "Kharagpur, West Bengal, India", tmp_path / "charts", comparison_results=comparison)
    assert "comparison" in charts and charts["comparison"].exists()

    plotly_charts = generate_plotly_charts(r1, "Kharagpur, West Bengal, India", comparison_results=comparison)
    assert len(plotly_charts["comparison"]["data"]) == 3
    assert len(plotly_charts["comparison_rainfall"]["data"][0]["x"]) == 3


def test_pdf_renders_unicode_city_names(tmp_path) -> None:
    records = [
        {"date": "2026-11-01", "temp_max_c": 28.7, "temp_min_c": 22.2, "temp_mean_c": 24.7, "humidity_pct": 90.0, "precipitation_mm": 2.2},
        {"date": "2026-11-02", "temp_max_c": 29.0, "temp_min_c": 21.8, "temp_mean_c": 25.1, "humidity_pct": 85.0, "precipitation_mm": 0.0},
    ]
    city_unicode = "Chāībāsa, Jharkhand, India"
    analysis = process_and_analyze(records, city_unicode)
    charts = generate_matplotlib_charts(analysis, city_unicode, tmp_path / "charts")
    loc = CityLocation("Chaibasa", "Chāībāsa", 22.5504, 85.8025, "India", "Jharkhand", "Asia/Kolkata")

    pdf_path = build_pdf_report(
        output_path=tmp_path / "chaibasa.pdf",
        location=loc,
        analysis=analysis,
        chart_paths=charts,
    )
    raw_pdf = pdf_path.read_bytes()
    assert raw_pdf.startswith(b"%PDF-")
    # Embedded DejaVuSans TrueType font should be present in the PDF stream
    assert b"DejaVuSans" in raw_pdf
