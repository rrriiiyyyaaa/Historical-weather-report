"""Unit tests for data cleaning, statistical calculations, and trend analysis."""

from __future__ import annotations

import pytest

from src.analyzer import compare_cities_summary, process_and_analyze
from src.exceptions import DataProcessingError


def test_process_and_analyze_handles_duplicates_and_missing_values() -> None:
    raw_records = [
        {"date": "2025-01-02", "temp_max_c": 28.0, "temp_min_c": 16.0, "temp_mean_c": None, "humidity_pct": None, "precipitation_mm": 4.2},
        {"date": "2025-01-01", "temp_max_c": 26.0, "temp_min_c": 14.0, "temp_mean_c": 20.0, "humidity_pct": 60.0, "precipitation_mm": 0.0},
        {"date": "2025-01-01", "temp_max_c": 26.0, "temp_min_c": 14.0, "temp_mean_c": 20.0, "humidity_pct": 60.0, "precipitation_mm": 0.0},
        {"date": "2025-01-03", "temp_max_c": 30.0, "temp_min_c": 18.0, "temp_mean_c": 24.0, "humidity_pct": 70.0, "precipitation_mm": None},
    ]

    result = process_and_analyze(raw_records, "Kharagpur, West Bengal, India")

    assert result.data_quality["raw_records"] == 4
    assert result.data_quality["cleaned_records"] == 3
    assert result.data_quality["duplicates_removed"] == 1
    assert result.data_quality["missing_values_handled"] == 3

    # Derived mean on 2025-01-02 is (28+16)/2 = 22.0; interpolated humidity is 65.0
    assert result.summary["avg_temperature_c"] == pytest.approx(22.0)
    assert result.summary["max_temperature_c"] == pytest.approx(30.0)
    assert result.summary["min_temperature_c"] == pytest.approx(14.0)
    assert result.summary["avg_humidity_pct"] == pytest.approx(65.0)
    assert result.summary["total_rainfall_mm"] == pytest.approx(4.2)
    assert result.summary["max_daily_rainfall_mm"] == pytest.approx(4.2)
    assert result.summary["temp_trend_label"] == "Warming trend"
    assert len(result.observations) >= 4


def test_process_and_analyze_empty_raises() -> None:
    with pytest.raises(DataProcessingError):
        process_and_analyze([], "Kolkata")


def test_compare_cities_summary() -> None:
    r1 = process_and_analyze(
        [{"date": "2025-01-01", "temp_max_c": 25.0, "temp_min_c": 15.0, "temp_mean_c": 20.0, "humidity_pct": 60.0, "precipitation_mm": 0.0}],
        "Kharagpur",
    )
    r2 = process_and_analyze(
        [{"date": "2025-01-01", "temp_max_c": 27.0, "temp_min_c": 17.0, "temp_mean_c": 22.0, "humidity_pct": 72.0, "precipitation_mm": 5.5}],
        "Kolkata",
    )
    rows = compare_cities_summary({"Kharagpur": r1, "Kolkata": r2})
    assert len(rows) == 2
    assert rows[0]["city"] == "Kharagpur"
    assert rows[1]["total_rainfall_mm"] == pytest.approx(5.5)
