"""Integration tests for Flask routes and CLI argument handling."""

from __future__ import annotations

from unittest.mock import patch

import app as flask_app
from src.analyzer import process_and_analyze
from src.service import WeatherReportBundle
from src.visualizer import generate_plotly_charts
from src.weather_client import CityLocation


def _make_sample_bundle() -> WeatherReportBundle:
    loc = CityLocation("Kharagpur, West Bengal, India", "Kharagpur", 22.346, 87.232, "India", "West Bengal", "Asia/Kolkata")
    records = [
        {"date": "2025-01-01", "temp_max_c": 26.0, "temp_min_c": 14.0, "temp_mean_c": 20.0, "humidity_pct": 60.0, "precipitation_mm": 0.0},
        {"date": "2025-01-02", "temp_max_c": 27.0, "temp_min_c": 15.0, "temp_mean_c": 21.0, "humidity_pct": 66.0, "precipitation_mm": 3.5},
    ]
    analysis = process_and_analyze(records, loc.display_name)
    return WeatherReportBundle(
        location=loc,
        analysis=analysis,
        from_cache=False,
        plotly_charts=generate_plotly_charts(analysis, loc.display_name),
        comparison_results={loc.display_name: analysis},
        comparison_rows=[],
    )


def test_flask_index_and_health() -> None:
    client = flask_app.app.test_client()
    assert client.get("/health").status_code == 200
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Historical Weather Data Analysis" in resp.data


def test_flask_analyze_and_downloads() -> None:
    client = flask_app.app.test_client()
    bundle = _make_sample_bundle()

    with patch.object(flask_app.service, "run_analysis", return_value=bundle):
        res = client.post(
            "/api/analyze",
            json={"city": "Kharagpur, West Bengal, India", "start_date": "2025-01-01", "end_date": "2025-01-02"},
        )
        assert res.status_code == 200
        data = res.get_json()
        assert data["summary"]["avg_temperature_c"] == 20.5

        pdf_res = client.get("/api/report/pdf?city=Kharagpur&start_date=2025-01-01&end_date=2025-01-02")
        assert pdf_res.status_code == 200
        assert pdf_res.data.startswith(b"%PDF-")

        csv_res = client.get("/api/report/csv?city=Kharagpur&start_date=2025-01-01&end_date=2025-01-02")
        assert csv_res.status_code == 200
        assert b"temp_max_c" in csv_res.data


def test_parse_compare_cities_supports_multiple_inputs() -> None:
    parsed = flask_app._parse_compare_cities(["Kolkata, West Bengal, India; New Delhi, India", "Mumbai, India", "kolkata, west bengal, india"])
    assert parsed == ["Kolkata, West Bengal, India", "New Delhi, India", "Mumbai, India"]


def test_flask_analyze_passes_multiple_compare_cities() -> None:
    client = flask_app.app.test_client()
    bundle = _make_sample_bundle()

    with patch.object(flask_app.service, "run_analysis", return_value=bundle) as mock_run:
        res = client.post(
            "/api/analyze",
            json={
                "city": "Kharagpur, West Bengal, India",
                "start_date": "2025-01-01",
                "end_date": "2025-01-02",
                "compare_cities": ["Kolkata, West Bengal, India", "New Delhi, India", "Mumbai, Maharashtra, India"],
            },
        )
        assert res.status_code == 200
        _, kwargs = mock_run.call_args
        assert kwargs["compare_cities"] == [
            "Kolkata, West Bengal, India",
            "New Delhi, India",
            "Mumbai, Maharashtra, India",
        ]
