"""Command-line interface for historical weather analysis and PDF report generation."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.cache import DiskCache
from src.exceptions import WeatherAppError
from src.service import WeatherReportService
from src.weather_client import OpenMeteoClient


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Analyze historical weather data and generate a PDF report using Open-Meteo.",
    )
    parser.add_argument(
        "--city",
        required=True,
        help='Target city name (e.g., "Kharagpur, West Bengal, India" or "Kolkata, West Bengal, India").',
    )
    parser.add_argument(
        "--start",
        required=True,
        help="Start date in YYYY-MM-DD format.",
    )
    parser.add_argument(
        "--end",
        required=True,
        help="End date in YYYY-MM-DD format.",
    )
    parser.add_argument(
        "--compare",
        nargs="*",
        default=[],
        help="Optional list of additional cities to compare against.",
    )
    parser.add_argument(
        "--out-dir",
        default="outputs",
        help="Output directory for PDF report, CSV data, and chart PNGs (default: outputs).",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Disable reading from existing cache for this run.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    cache = DiskCache(ttl_seconds=0 if args.no_cache else 60 * 60 * 24)
    if args.no_cache:
        cache.clear()

    service = WeatherReportService(client=OpenMeteoClient(cache=cache))

    try:
        result = service.generate_files(
            city=args.city,
            start_date=args.start,
            end_date=args.end,
            output_dir=Path(args.out_dir),
            compare_cities=args.compare,
        )
    except WeatherAppError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    bundle = result["bundle"]
    s = bundle.analysis.summary
    print(f"\n=== Weather Analysis: {bundle.location.display_name} ===")
    print(f"Period          : {s['start_date']} to {s['end_date']} ({s['days_analyzed']} days)")
    print(f"Avg Temperature : {s['avg_temperature_c']:.2f} °C ({s['temp_trend_label']})")
    print(f"Max / Min Temp  : {s['max_temperature_c']:.2f} °C / {s['min_temperature_c']:.2f} °C")
    print(f"Avg Humidity    : {s['avg_humidity_pct']:.2f} %")
    print(f"Total Rainfall  : {s['total_rainfall_mm']:.2f} mm (Max daily: {s['max_daily_rainfall_mm']:.2f} mm)")
    print("\nObservations:")
    for obs in bundle.analysis.observations:
        print(f"  - {obs}")

    print("\nGenerated Files:")
    print(f"  PDF Report : {result['pdf_path']}")
    print(f"  CSV Export : {result['csv_path']}")
    for name, path in result["chart_paths"].items():
        print(f"  Chart ({name}): {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
