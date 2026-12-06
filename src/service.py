"""High-level orchestration service for weather fetching, analysis, charting, CSV, and PDF output."""

from __future__ import annotations

import io
import re
import tempfile
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from src.analyzer import WeatherAnalysisResult, compare_cities_summary, process_and_analyze
from src.config import OUTPUT_DIR
from src.pdf_report import build_pdf_report
from src.visualizer import generate_matplotlib_charts, generate_plotly_charts
from src.weather_client import CityLocation, OpenMeteoClient, validate_date_range


def slugify_filename(text: str) -> str:
    """Convert city name into a filesystem-safe lowercase ASCII slug."""
    normalized = unicodedata.normalize("NFKD", text.strip())
    ascii_text = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", ascii_text.lower()).strip("_")
    return cleaned or "weather"


@dataclass
class WeatherReportBundle:
    """Complete result bundle returned by the weather analysis pipeline."""

    location: CityLocation
    analysis: WeatherAnalysisResult
    from_cache: bool
    plotly_charts: dict[str, Any]
    comparison_results: dict[str, WeatherAnalysisResult]
    comparison_rows: list[dict[str, Any]]


class WeatherReportService:
    """Coordinates Open-Meteo fetching, statistical analysis, visualizations, CSV, and PDF exports."""

    def __init__(self, client: OpenMeteoClient | None = None) -> None:
        self.client = client or OpenMeteoClient()
        self._pdf_cache: dict[tuple[str, str, str, tuple[str, ...]], bytes] = {}

    def run_analysis(
        self,
        city: str,
        start_date: str,
        end_date: str,
        compare_cities: list[str] | None = None,
        include_plotly: bool = True,
    ) -> WeatherReportBundle:
        """Fetch weather data, clean & analyze it, and build interactive charts."""
        validate_date_range(start_date, end_date)
        primary_loc = self.client.geocode_city(city)
        raw_records, from_cache = self.client.fetch_historical_weather(primary_loc, start_date, end_date)
        primary_analysis = process_and_analyze(raw_records, primary_loc.display_name)

        comparison_results: dict[str, WeatherAnalysisResult] = {
            primary_loc.display_name: primary_analysis
        }

        if compare_cities:
            for extra_city in compare_cities:
                extra_clean = (extra_city or "").strip()
                if not extra_clean:
                    continue
                extra_loc = self.client.geocode_city(extra_clean)
                if extra_loc.display_name in comparison_results:
                    continue
                extra_records, _ = self.client.fetch_historical_weather(extra_loc, start_date, end_date)
                comparison_results[extra_loc.display_name] = process_and_analyze(
                    extra_records, extra_loc.display_name
                )

        comparison_rows = compare_cities_summary(comparison_results) if len(comparison_results) > 1 else []
        plotly_charts = (
            generate_plotly_charts(
                primary_analysis,
                primary_loc.display_name,
                comparison_results=comparison_results if len(comparison_results) > 1 else None,
            )
            if include_plotly
            else {}
        )

        return WeatherReportBundle(
            location=primary_loc,
            analysis=primary_analysis,
            from_cache=from_cache,
            plotly_charts=plotly_charts,
            comparison_results=comparison_results,
            comparison_rows=comparison_rows,
        )

    def export_csv_bytes(self, bundle: WeatherReportBundle) -> bytes:
        """Serialize cleaned weather dataframe to UTF-8 CSV bytes."""
        df = bundle.analysis.dataframe.copy()
        df["date"] = df["date"].dt.strftime("%Y-%m-%d")
        df.insert(0, "city", bundle.location.display_name)
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        return buf.getvalue().encode("utf-8")

    def export_pdf_bytes(self, bundle: WeatherReportBundle) -> bytes:
        """Render charts + PDF report into temporary storage and return cached PDF bytes."""
        cache_key = (
            bundle.location.display_name,
            bundle.analysis.summary["start_date"],
            bundle.analysis.summary["end_date"],
            tuple(sorted(bundle.comparison_results.keys())),
        )
        cached_pdf = self._pdf_cache.get(cache_key)
        if cached_pdf is not None:
            return cached_pdf

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            charts = generate_matplotlib_charts(
                bundle.analysis,
                bundle.location.display_name,
                tmp_path / "charts",
                comparison_results=bundle.comparison_results if len(bundle.comparison_results) > 1 else None,
            )
            pdf_file = build_pdf_report(
                output_path=tmp_path / "report.pdf",
                location=bundle.location,
                analysis=bundle.analysis,
                chart_paths=charts,
                comparison_rows=bundle.comparison_rows,
                generated_at=datetime.now(),
            )
            pdf_bytes = pdf_file.read_bytes()

        if len(self._pdf_cache) >= 20:
            self._pdf_cache.pop(next(iter(self._pdf_cache)))
        self._pdf_cache[cache_key] = pdf_bytes
        return pdf_bytes

    def generate_files(
        self,
        city: str,
        start_date: str,
        end_date: str,
        output_dir: Path | str = OUTPUT_DIR,
        compare_cities: list[str] | None = None,
    ) -> dict[str, Any]:
        """Run full pipeline and write PDF, CSV, and chart PNGs to disk (used by CLI and sample generation)."""
        out_path = Path(output_dir)
        charts_dir = out_path / "charts"
        out_path.mkdir(parents=True, exist_ok=True)

        bundle = self.run_analysis(city, start_date, end_date, compare_cities=compare_cities)
        slug = slugify_filename(bundle.location.name)
        tag = f"{slug}_{bundle.analysis.summary['start_date']}_to_{bundle.analysis.summary['end_date']}"

        charts = generate_matplotlib_charts(
            bundle.analysis,
            bundle.location.display_name,
            charts_dir,
            comparison_results=bundle.comparison_results if len(bundle.comparison_results) > 1 else None,
        )

        pdf_path = build_pdf_report(
            output_path=out_path / f"weather_report_{tag}.pdf",
            location=bundle.location,
            analysis=bundle.analysis,
            chart_paths=charts,
            comparison_rows=bundle.comparison_rows,
            generated_at=datetime.now(),
        )

        csv_path = out_path / f"weather_data_{tag}.csv"
        csv_path.write_bytes(self.export_csv_bytes(bundle))

        return {
            "bundle": bundle,
            "pdf_path": pdf_path,
            "csv_path": csv_path,
            "chart_paths": charts,
        }
