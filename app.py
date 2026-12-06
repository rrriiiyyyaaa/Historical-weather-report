"""Flask web application and REST API for historical weather analysis and PDF reporting."""

from __future__ import annotations

import io
import time
from datetime import date, timedelta
from typing import Any

from flask import Flask, jsonify, render_template, request, send_file

from src.config import PRESET_CITIES
from src.exceptions import GeocodingError, ValidationError, WeatherAPIError, WeatherAppError
from src.service import WeatherReportService, slugify_filename

app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
service = WeatherReportService()


@app.after_request
def _add_no_cache_headers(response: Any) -> Any:
    """Prevent stale HTML/CSS/JS mismatches during local use."""
    if response.mimetype in ("text/html", "text/css", "application/javascript", "text/javascript"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


def _parse_compare_cities(raw_compare: Any) -> list[str]:
    if not raw_compare:
        return []
    items = raw_compare if isinstance(raw_compare, list) else [raw_compare]
    parsed: list[str] = []
    seen: set[str] = set()
    for item in items:
        for part in str(item).split(";"):
            cleaned = part.strip()
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                parsed.append(cleaned)
    return parsed


@app.route("/", methods=["GET"])
def index() -> str:
    """Render the interactive historical weather dashboard."""
    default_end = date.today() - timedelta(days=5)
    default_start = default_end - timedelta(days=29)
    return render_template(
        "index.html",
        preset_cities=PRESET_CITIES,
        default_start=default_start.isoformat(),
        default_end=default_end.isoformat(),
        asset_v=int(time.time()),
    )


@app.route("/health", methods=["GET"])
def health() -> Any:
    """Health check endpoint for container/platform probes."""
    return jsonify({"status": "ok"})


@app.route("/api/analyze", methods=["POST"])
def analyze_weather() -> Any:
    """Run historical weather fetch, statistical analysis, and return dashboard payload."""
    payload = request.get_json(silent=True) or {}
    city = str(payload.get("city", "")).strip()
    start_date = str(payload.get("start_date", "")).strip()
    end_date = str(payload.get("end_date", "")).strip()
    compare_cities = _parse_compare_cities(payload.get("compare_cities"))

    try:
        bundle = service.run_analysis(
            city=city,
            start_date=start_date,
            end_date=end_date,
            compare_cities=compare_cities,
        )
    except ValidationError as exc:
        return jsonify({"error": str(exc)}), 400
    except GeocodingError as exc:
        return jsonify({"error": str(exc)}), 404
    except WeatherAPIError as exc:
        return jsonify({"error": str(exc)}), 502
    except WeatherAppError as exc:
        return jsonify({"error": str(exc)}), 500

    df_preview = bundle.analysis.dataframe.copy()
    df_preview["date"] = df_preview["date"].dt.strftime("%Y-%m-%d")

    return jsonify(
        {
            "location": bundle.location.to_dict(),
            "summary": bundle.analysis.summary,
            "data_quality": bundle.analysis.data_quality,
            "observations": bundle.analysis.observations,
            "charts": bundle.plotly_charts,
            "comparison_rows": bundle.comparison_rows,
            "records": df_preview.to_dict(orient="records"),
            "from_cache": bundle.from_cache,
        }
    )


@app.route("/api/report/pdf", methods=["GET"])
def download_pdf_report() -> Any:
    """Generate and download the formatted PDF weather report."""
    city = request.args.get("city", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()
    compare_cities = _parse_compare_cities(request.args.get("compare_cities", ""))

    try:
        bundle = service.run_analysis(
            city=city,
            start_date=start_date,
            end_date=end_date,
            compare_cities=compare_cities,
            include_plotly=False,
        )
        pdf_bytes = service.export_pdf_bytes(bundle)
    except ValidationError as exc:
        return jsonify({"error": str(exc)}), 400
    except GeocodingError as exc:
        return jsonify({"error": str(exc)}), 404
    except WeatherAppError as exc:
        return jsonify({"error": str(exc)}), 502

    slug = slugify_filename(bundle.location.name)
    filename = f"weather_report_{slug}_{bundle.analysis.summary['start_date']}_to_{bundle.analysis.summary['end_date']}.pdf"
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )


@app.route("/api/report/csv", methods=["GET"])
def download_csv_report() -> Any:
    """Export cleaned daily weather data as a downloadable CSV file."""
    city = request.args.get("city", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    try:
        bundle = service.run_analysis(city=city, start_date=start_date, end_date=end_date, include_plotly=False)
        csv_bytes = service.export_csv_bytes(bundle)
    except ValidationError as exc:
        return jsonify({"error": str(exc)}), 400
    except GeocodingError as exc:
        return jsonify({"error": str(exc)}), 404
    except WeatherAppError as exc:
        return jsonify({"error": str(exc)}), 502

    slug = slugify_filename(bundle.location.name)
    filename = f"weather_data_{slug}_{bundle.analysis.summary['start_date']}_to_{bundle.analysis.summary['end_date']}.csv"
    return send_file(
        io.BytesIO(csv_bytes),
        mimetype="text/csv; charset=utf-8",
        as_attachment=True,
        download_name=filename,
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
