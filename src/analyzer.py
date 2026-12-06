"""Data cleaning, statistical analysis, and trend identification using Pandas and NumPy."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from src.exceptions import DataProcessingError


@dataclass
class WeatherAnalysisResult:
    """Structured container for cleaned data, summary statistics, and insights."""

    dataframe: pd.DataFrame
    summary: dict[str, Any]
    data_quality: dict[str, int]
    observations: list[str]


def process_and_analyze(records: list[dict[str, Any]], city_display_name: str) -> WeatherAnalysisResult:
    """
    Clean raw daily weather records and compute required statistics and trends.

    Handles duplicate dates and missing values, calculates temperature, humidity,
    and rainfall statistics, and identifies basic weather patterns.
    """
    if not records:
        raise DataProcessingError("No weather records available for analysis.")

    df = pd.DataFrame(records)
    expected_cols = ["date", "temp_max_c", "temp_min_c", "temp_mean_c", "humidity_pct", "precipitation_mm"]
    for col in expected_cols:
        if col not in df.columns:
            df[col] = np.nan

    raw_row_count = len(df)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    invalid_dates_dropped = int(df["date"].isna().sum())
    df = df.dropna(subset=["date"])

    duplicates_removed = int(df.duplicated(subset=["date"]).sum())
    df = df.drop_duplicates(subset=["date"], keep="first").sort_values("date").reset_index(drop=True)

    numeric_cols = ["temp_max_c", "temp_min_c", "temp_mean_c", "humidity_pct", "precipitation_mm"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    missing_before_clean = int(df[numeric_cols].isna().sum().sum())

    # If mean temperature is missing while max/min are present, derive it before interpolation.
    both_bounds = df["temp_mean_c"].isna() & df["temp_max_c"].notna() & df["temp_min_c"].notna()
    df.loc[both_bounds, "temp_mean_c"] = (df.loc[both_bounds, "temp_max_c"] + df.loc[both_bounds, "temp_min_c"]) / 2.0

    # Drop rows where all core meteorological metrics are missing (e.g., trailing unarchived days).
    all_metrics_missing = df[numeric_cols].isna().all(axis=1)
    unarchived_rows_dropped = int(all_metrics_missing.sum())
    df = df.loc[~all_metrics_missing].reset_index(drop=True)

    if df.empty:
        raise DataProcessingError(
            f"All fetched records for {city_display_name} contained missing meteorological values."
        )

    # Interpolate isolated missing temperature/humidity values; fill missing precipitation with 0.0.
    for col in ["temp_max_c", "temp_min_c", "temp_mean_c", "humidity_pct"]:
        if df[col].isna().any():
            df[col] = df[col].interpolate(method="linear", limit_direction="both")
            if df[col].isna().any():
                df[col] = df[col].fillna(df[col].median())

    if df["precipitation_mm"].isna().any():
        df["precipitation_mm"] = df["precipitation_mm"].fillna(0.0)

    df["temp_range_c"] = (df["temp_max_c"] - df["temp_min_c"]).round(2)
    df["cumulative_rainfall_mm"] = df["precipitation_mm"].cumsum().round(2)

    for col in numeric_cols + ["temp_range_c"]:
        df[col] = df[col].round(2)

    summary = _compute_summary_statistics(df)
    observations = _generate_observations(df, summary, city_display_name)
    data_quality = {
        "raw_records": raw_row_count,
        "cleaned_records": len(df),
        "duplicates_removed": duplicates_removed,
        "invalid_dates_dropped": invalid_dates_dropped,
        "unarchived_rows_dropped": unarchived_rows_dropped,
        "missing_values_handled": missing_before_clean,
    }

    return WeatherAnalysisResult(
        dataframe=df,
        summary=summary,
        data_quality=data_quality,
        observations=observations,
    )


def _compute_summary_statistics(df: pd.DataFrame) -> dict[str, Any]:
    """Compute mandatory and auxiliary statistical summaries using NumPy/Pandas."""
    max_temp_idx = df["temp_max_c"].idxmax()
    min_temp_idx = df["temp_min_c"].idxmin()
    max_rain_idx = df["precipitation_mm"].idxmax()

    rainy_days = int((df["precipitation_mm"] >= 1.0).sum())
    total_days = len(df)
    dry_days = total_days - rainy_days

    # Linear regression slope (°C per day and °C over period) for temperature trend.
    temp_slope_per_day = 0.0
    if total_days >= 2:
        x = np.arange(total_days, dtype=float)
        y = df["temp_mean_c"].to_numpy(dtype=float)
        temp_slope_per_day = float(np.polyfit(x, y, 1)[0])

    temp_change_total = temp_slope_per_day * max(total_days - 1, 0)
    if temp_change_total > 1.0:
        temp_trend_label = "Warming trend"
    elif temp_change_total < -1.0:
        temp_trend_label = "Cooling trend"
    else:
        temp_trend_label = "Stable trend"

    return {
        "days_analyzed": total_days,
        "start_date": df["date"].min().strftime("%Y-%m-%d"),
        "end_date": df["date"].max().strftime("%Y-%m-%d"),
        "avg_temperature_c": round(float(df["temp_mean_c"].mean()), 2),
        "max_temperature_c": round(float(df["temp_max_c"].max()), 2),
        "max_temperature_date": df.loc[max_temp_idx, "date"].strftime("%Y-%m-%d"),
        "min_temperature_c": round(float(df["temp_min_c"].min()), 2),
        "min_temperature_date": df.loc[min_temp_idx, "date"].strftime("%Y-%m-%d"),
        "avg_diurnal_range_c": round(float(df["temp_range_c"].mean()), 2),
        "avg_humidity_pct": round(float(df["humidity_pct"].mean()), 2),
        "min_humidity_pct": round(float(df["humidity_pct"].min()), 2),
        "max_humidity_pct": round(float(df["humidity_pct"].max()), 2),
        "total_rainfall_mm": round(float(df["precipitation_mm"].sum()), 2),
        "avg_daily_rainfall_mm": round(float(df["precipitation_mm"].mean()), 2),
        "max_daily_rainfall_mm": round(float(df["precipitation_mm"].max()), 2),
        "max_rainfall_date": df.loc[max_rain_idx, "date"].strftime("%Y-%m-%d"),
        "rainy_days": rainy_days,
        "dry_days": dry_days,
        "temp_trend_label": temp_trend_label,
        "temp_trend_slope_per_day": round(temp_slope_per_day, 4),
        "temp_trend_change_c": round(temp_change_total, 2),
    }


def _generate_observations(df: pd.DataFrame, summary: dict[str, Any], city_name: str) -> list[str]:
    """Generate brief, scannable observations and conclusions."""
    observations: list[str] = [
        f"Temperature: Mean {summary['avg_temperature_c']:.1f} °C "
        f"(range {summary['min_temperature_c']:.1f}–{summary['max_temperature_c']:.1f} °C; "
        f"daily swing {summary['avg_diurnal_range_c']:.1f} °C).",
        f"Trend: {summary['temp_trend_label']} ({summary['temp_trend_change_c']:+.1f} °C "
        f"over {summary['days_analyzed']} days in {city_name.split(',')[0]}).",
    ]

    if summary["total_rainfall_mm"] > 0:
        observations.append(
            f"Rainfall: {summary['total_rainfall_mm']:.1f} mm across {summary['rainy_days']} rainy day(s); "
            f"peak {summary['max_daily_rainfall_mm']:.1f} mm on {summary['max_rainfall_date']}."
        )
    else:
        observations.append(
            f"Rainfall: Dry period with 0.0 mm recorded across all {summary['days_analyzed']} days."
        )

    humidity_level = (
        "humid" if summary["avg_humidity_pct"] >= 70
        else "moderate" if summary["avg_humidity_pct"] >= 45
        else "dry"
    )
    hum_note = (
        f"Humidity: Averaged {summary['avg_humidity_pct']:.1f}% ({humidity_level}; "
        f"range {summary['min_humidity_pct']:.0f}%–{summary['max_humidity_pct']:.0f}%)"
    )
    if df["precipitation_mm"].std() > 0 and df["humidity_pct"].std() > 0:
        corr = float(df["precipitation_mm"].corr(df["humidity_pct"]))
        if not np.isnan(corr) and abs(corr) >= 0.3:
            hum_note += f", rain correlation r = {corr:.2f}"
    observations.append(hum_note + ".")

    return observations


def compare_cities_summary(city_results: dict[str, WeatherAnalysisResult]) -> list[dict[str, Any]]:
    """Build a side-by-side summary comparison table across multiple cities."""
    rows: list[dict[str, Any]] = []
    for city_name, res in city_results.items():
        s = res.summary
        rows.append(
            {
                "city": city_name,
                "days": s["days_analyzed"],
                "avg_temp_c": s["avg_temperature_c"],
                "max_temp_c": s["max_temperature_c"],
                "min_temp_c": s["min_temperature_c"],
                "avg_humidity_pct": s["avg_humidity_pct"],
                "total_rainfall_mm": s["total_rainfall_mm"],
                "max_daily_rainfall_mm": s["max_daily_rainfall_mm"],
                "rainy_days": s["rainy_days"],
                "trend": s["temp_trend_label"],
            }
        )
    return rows
