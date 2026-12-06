"""Matplotlib/Seaborn static chart generation (for PDF) and Plotly JSON specs (for web dashboard)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")

from matplotlib.backends.backend_agg import FigureCanvasAgg
import matplotlib.dates as mdates
from matplotlib.figure import Figure
import seaborn as sns

from src.analyzer import WeatherAnalysisResult

sns.set_theme(style="whitegrid", context="notebook")

PALETTE = {
    "tmax": "#D64550",
    "tmin": "#1F77B4",
    "tmean": "#2A9D8F",
    "rain": "#2B6CB0",
    "rain_cum": "#1A365D",
    "humidity": "#6B46C1",
    "humidity_avg": "#DD6B20",
}


def _configure_date_axis(ax: Any) -> None:
    locator = mdates.AutoDateLocator(minticks=4, maxticks=10)
    formatter = mdates.ConciseDateFormatter(locator)
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(formatter)


def _save_figure(fig: Figure, path: Path, dpi: int = 130, bbox_inches: str | None = None) -> None:
    """Render and save a Matplotlib Figure without touching global pyplot state."""
    FigureCanvasAgg(fig)
    fig.savefig(path, dpi=dpi, bbox_inches=bbox_inches)


def generate_matplotlib_charts(
    analysis: WeatherAnalysisResult,
    city_name: str,
    output_dir: Path | str,
    comparison_results: dict[str, WeatherAnalysisResult] | None = None,
) -> dict[str, Path]:
    """Generate the three mandatory charts (plus optional city comparison) as PNG files."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    df = analysis.dataframe
    date_span = f"{analysis.summary['start_date']} to {analysis.summary['end_date']}"

    chart_paths: dict[str, Path] = {}

    # 1. Daily Temperature Trends (Max, Min, Mean)
    fig = Figure(figsize=(8.4, 3.9), dpi=130)
    ax = fig.add_subplot(111)
    ax.fill_between(
        df["date"],
        df["temp_min_c"],
        df["temp_max_c"],
        color="#A0C4FF",
        alpha=0.25,
        label="Daily Temp Range",
    )
    ax.plot(df["date"], df["temp_max_c"], color=PALETTE["tmax"], linewidth=2.0, marker="o", markersize=3, label="Max Temp (°C)")
    ax.plot(df["date"], df["temp_mean_c"], color=PALETTE["tmean"], linewidth=1.8, linestyle="--", label="Mean Temp (°C)")
    ax.plot(df["date"], df["temp_min_c"], color=PALETTE["tmin"], linewidth=2.0, marker="o", markersize=3, label="Min Temp (°C)")
    ax.set_title(f"Daily Temperature Trends — {city_name} ({date_span})", fontsize=11.5, fontweight="bold", pad=10)
    ax.set_xlabel("Date", fontsize=9.5)
    ax.set_ylabel("Temperature (°C)", fontsize=9.5)
    _configure_date_axis(ax)
    ax.legend(loc="best", frameon=True, fontsize=8.5)
    ax.grid(True, linestyle=":", alpha=0.6)
    fig.tight_layout()
    temp_path = out_path / "daily_temperature_trends.png"
    _save_figure(fig, temp_path)
    chart_paths["temperature"] = temp_path

    # 2. Daily Rainfall Distribution (Bars + Cumulative Curve)
    fig = Figure(figsize=(8.4, 3.9), dpi=130)
    ax1 = fig.add_subplot(111)
    bar_width = 0.75 if len(df) <= 60 else 0.9
    ax1.bar(df["date"], df["precipitation_mm"], width=bar_width, color=PALETTE["rain"], alpha=0.82, label="Daily Rainfall (mm)")
    ax1.set_title(f"Daily Rainfall Distribution — {city_name} ({date_span})", fontsize=11.5, fontweight="bold", pad=10)
    ax1.set_xlabel("Date", fontsize=9.5)
    ax1.set_ylabel("Daily Precipitation (mm)", fontsize=9.5, color=PALETTE["rain"])
    ax1.tick_params(axis="y", labelcolor=PALETTE["rain"])
    ax1.set_ylim(bottom=0)
    _configure_date_axis(ax1)
    ax1.grid(True, linestyle=":", alpha=0.6)

    ax2 = ax1.twinx()
    ax2.plot(
        df["date"],
        df["cumulative_rainfall_mm"],
        color=PALETTE["rain_cum"],
        linewidth=2.0,
        linestyle="-",
        label="Cumulative Rainfall (mm)",
    )
    ax2.set_ylabel("Cumulative Rainfall (mm)", fontsize=9.5, color=PALETTE["rain_cum"])
    ax2.tick_params(axis="y", labelcolor=PALETTE["rain_cum"])
    ax2.set_ylim(bottom=0)
    ax2.grid(False)

    handles1, labels1 = ax1.get_legend_handles_labels()
    handles2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(handles1 + handles2, labels1 + labels2, loc="upper left", frameon=True, fontsize=8.5)
    fig.tight_layout()
    rain_path = out_path / "daily_rainfall_distribution.png"
    _save_figure(fig, rain_path)
    chart_paths["rainfall"] = rain_path

    # 3. Daily Humidity Variation
    fig = Figure(figsize=(8.4, 3.9), dpi=130)
    ax = fig.add_subplot(111)
    ax.plot(df["date"], df["humidity_pct"], color=PALETTE["humidity"], linewidth=2.1, marker="o", markersize=3, label="Daily Mean Humidity (%)")
    ax.fill_between(df["date"], df["humidity_pct"], alpha=0.16, color=PALETTE["humidity"])
    avg_hum = analysis.summary["avg_humidity_pct"]
    ax.axhline(
        avg_hum,
        color=PALETTE["humidity_avg"],
        linestyle="--",
        linewidth=1.6,
        label=f"Period Average ({avg_hum:.1f}%)",
    )
    ax.set_title(f"Daily Relative Humidity Variation — {city_name} ({date_span})", fontsize=11.5, fontweight="bold", pad=10)
    ax.set_xlabel("Date", fontsize=9.5)
    ax.set_ylabel("Relative Humidity (%)", fontsize=9.5)
    ax.set_ylim(0, 105)
    _configure_date_axis(ax)
    ax.legend(loc="best", frameon=True, fontsize=8.5)
    ax.grid(True, linestyle=":", alpha=0.6)
    fig.tight_layout()
    hum_path = out_path / "daily_humidity_variation.png"
    _save_figure(fig, hum_path)
    chart_paths["humidity"] = hum_path

    # 4. Optional Multi-City Comparison Chart
    if comparison_results and len(comparison_results) > 1:
        fig = Figure(figsize=(9.2, 3.8), dpi=130)
        ax_t = fig.add_subplot(121)
        ax_r = fig.add_subplot(122)
        colors = sns.color_palette("tab10", n_colors=len(comparison_results))

        city_names = []
        total_rain = []
        for idx, (c_name, c_res) in enumerate(comparison_results.items()):
            c_df = c_res.dataframe
            short_label = c_name.split(",")[0]
            city_names.append(short_label)
            total_rain.append(c_res.summary["total_rainfall_mm"])
            ax_t.plot(c_df["date"], c_df["temp_mean_c"], linewidth=2.0, color=colors[idx], label=short_label)

        ax_t.set_title("Mean Temperature Comparison (°C)", fontsize=10.5, fontweight="bold")
        ax_t.set_xlabel("Date", fontsize=9)
        ax_t.set_ylabel("Mean Temp (°C)", fontsize=9)
        _configure_date_axis(ax_t)
        ax_t.legend(loc="best", frameon=True, fontsize=8.5)
        ax_t.grid(True, linestyle=":", alpha=0.6)

        bars = ax_r.bar(city_names, total_rain, color=colors[: len(city_names)], alpha=0.88, width=0.5)
        ax_r.set_title("Total Rainfall Comparison (mm)", fontsize=10.5, fontweight="bold")
        ax_r.set_xlabel("City", fontsize=9)
        ax_r.set_ylabel("Total Precipitation (mm)", fontsize=9)
        if len(city_names) > 2:
            ax_r.tick_params(axis="x", rotation=15)
        ax_r.grid(True, axis="y", linestyle=":", alpha=0.6)
        for bar in bars:
            height = bar.get_height()
            ax_r.annotate(
                f"{height:.1f}",
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8.5,
            )

        fig.suptitle(f"Multi-City Weather Comparison ({date_span})", fontsize=12, fontweight="bold", y=1.02)
        fig.tight_layout()
        cmp_path = out_path / "multi_city_comparison.png"
        _save_figure(fig, cmp_path, bbox_inches="tight")
        chart_paths["comparison"] = cmp_path

    return chart_paths


def generate_plotly_charts(
    analysis: WeatherAnalysisResult,
    city_name: str,
    comparison_results: dict[str, WeatherAnalysisResult] | None = None,
) -> dict[str, Any]:
    """Generate interactive Plotly chart JSON dictionaries for the Flask dashboard."""
    df = analysis.dataframe
    dates = df["date"].dt.strftime("%Y-%m-%d").tolist()
    date_span = f"{analysis.summary['start_date']} to {analysis.summary['end_date']}"

    base_legend = {
        "orientation": "h",
        "yanchor": "bottom",
        "y": 1.02,
        "xanchor": "left",
        "x": 0,
        "font": {"color": "#E2E8F0"},
    }
    dark_axis_common = {
        "gridcolor": "rgba(255, 255, 255, 0.10)",
        "zerolinecolor": "rgba(255, 255, 255, 0.16)",
        "tickfont": {"color": "#CBD5E1"},
        "title": {"font": {"color": "#E2E8F0"}},
    }
    base_layout = {
        "paper_bgcolor": "rgba(0, 0, 0, 0)",
        "plot_bgcolor": "rgba(255, 255, 255, 0.03)",
        "font": {"color": "#F1F5F9", "family": "Inter, Segoe UI, sans-serif"},
        "hovermode": "x unified",
        "hoverlabel": {"bgcolor": "rgba(15, 23, 42, 0.92)", "font": {"color": "#F8FAFC"}},
        "autosize": True,
        "height": 400,
    }

    # 1. Temperature figure
    temp_fig = {
        "data": [
            {
                "type": "scatter",
                "x": dates,
                "y": df["temp_max_c"].tolist(),
                "name": "Max Temp (°C)",
                "mode": "lines+markers",
                "line": {"color": "#FF7B72", "width": 2.4},
                "marker": {"size": 5},
            },
            {
                "type": "scatter",
                "x": dates,
                "y": df["temp_min_c"].tolist(),
                "name": "Min Temp (°C)",
                "mode": "lines+markers",
                "line": {"color": "#60A5FA", "width": 2.4},
                "marker": {"size": 5},
                "fill": "tonexty",
                "fillcolor": "rgba(96, 165, 250, 0.14)",
            },
            {
                "type": "scatter",
                "x": dates,
                "y": df["temp_mean_c"].tolist(),
                "name": "Mean Temp (°C)",
                "mode": "lines",
                "line": {"color": "#34D399", "width": 2.2, "dash": "dash"},
            },
        ],
        "layout": {
            **base_layout,
            "title": {"text": f"Daily Temperature Trends — {city_name} ({date_span})", "y": 0.96, "font": {"size": 15, "color": "#F8FAFC"}},
            "xaxis": {**dark_axis_common, "title": {"text": "Date", "font": {"color": "#E2E8F0"}}},
            "yaxis": {**dark_axis_common, "title": {"text": "Temperature (°C)", "font": {"color": "#E2E8F0"}}},
            "legend": base_legend,
            "margin": {"l": 60, "r": 30, "t": 85, "b": 50},
        },
    }

    # 2. Rainfall figure
    rain_fig = {
        "data": [
            {
                "type": "bar",
                "x": dates,
                "y": df["precipitation_mm"].tolist(),
                "name": "Daily Rainfall (mm)",
                "marker": {"color": "#38BDF8"},
                "opacity": 0.85,
            },
            {
                "type": "scatter",
                "x": dates,
                "y": df["cumulative_rainfall_mm"].tolist(),
                "name": "Cumulative Rainfall (mm)",
                "mode": "lines",
                "yaxis": "y2",
                "line": {"color": "#FBBF24", "width": 2.5},
            },
        ],
        "layout": {
            **base_layout,
            "title": {"text": f"Daily Rainfall Distribution — {city_name} ({date_span})", "y": 0.96, "font": {"size": 15, "color": "#F8FAFC"}},
            "xaxis": {**dark_axis_common, "title": {"text": "Date", "font": {"color": "#E2E8F0"}}},
            "yaxis": {**dark_axis_common, "title": {"text": "Daily Precipitation (mm)", "font": {"color": "#E2E8F0"}}, "rangemode": "tozero"},
            "yaxis2": {
                **dark_axis_common,
                "title": {"text": "Cumulative (mm)", "font": {"color": "#FBBF24"}},
                "overlaying": "y",
                "side": "right",
                "rangemode": "tozero",
                "showgrid": False,
            },
            "legend": base_legend,
            "margin": {"l": 60, "r": 65, "t": 85, "b": 50},
        },
    }

    # 3. Humidity figure
    avg_hum = analysis.summary["avg_humidity_pct"]
    hum_fig = {
        "data": [
            {
                "type": "scatter",
                "x": dates,
                "y": df["humidity_pct"].tolist(),
                "name": "Relative Humidity (%)",
                "mode": "lines+markers",
                "line": {"color": "#C084FC", "width": 2.4},
                "fill": "tozeroy",
                "fillcolor": "rgba(192, 132, 252, 0.16)",
            },
            {
                "type": "scatter",
                "x": dates,
                "y": [avg_hum] * len(dates),
                "name": f"Period Avg ({avg_hum:.1f}%)",
                "mode": "lines",
                "line": {"color": "#F59E0B", "width": 2.0, "dash": "dash"},
            },
        ],
        "layout": {
            **base_layout,
            "title": {"text": f"Daily Humidity Variation — {city_name} ({date_span})", "y": 0.96, "font": {"size": 15, "color": "#F8FAFC"}},
            "xaxis": {**dark_axis_common, "title": {"text": "Date", "font": {"color": "#E2E8F0"}}},
            "yaxis": {**dark_axis_common, "title": {"text": "Relative Humidity (%)", "font": {"color": "#E2E8F0"}}, "range": [0, 105]},
            "legend": base_legend,
            "margin": {"l": 60, "r": 30, "t": 85, "b": 50},
        },
    }

    charts: dict[str, Any] = {
        "temperature": temp_fig,
        "rainfall": rain_fig,
        "humidity": hum_fig,
    }

    if comparison_results and len(comparison_results) > 1:
        cmp_traces = []
        rain_cities = []
        rain_totals = []
        cmp_colors = ["#38BDF8", "#FBBF24", "#34D399", "#F472B6", "#A78BFA", "#FB923C"]
        for idx, (c_name, c_res) in enumerate(comparison_results.items()):
            c_df = c_res.dataframe
            short_name = c_name.split(",")[0]
            rain_cities.append(short_name)
            rain_totals.append(c_res.summary["total_rainfall_mm"])
            cmp_traces.append(
                {
                    "type": "scatter",
                    "x": c_df["date"].dt.strftime("%Y-%m-%d").tolist(),
                    "y": c_df["temp_mean_c"].tolist(),
                    "name": short_name,
                    "mode": "lines+markers",
                    "line": {"color": cmp_colors[idx % len(cmp_colors)], "width": 2.3},
                    "marker": {"size": 4},
                }
            )
        charts["comparison"] = {
            "data": cmp_traces,
            "layout": {
                **base_layout,
                "title": {"text": f"Mean Temperature Comparison ({date_span})", "y": 0.96, "font": {"size": 15, "color": "#F8FAFC"}},
                "xaxis": {**dark_axis_common, "title": {"text": "Date", "font": {"color": "#E2E8F0"}}},
                "yaxis": {**dark_axis_common, "title": {"text": "Mean Temperature (°C)", "font": {"color": "#E2E8F0"}}},
                "legend": base_legend,
                "margin": {"l": 60, "r": 30, "t": 85, "b": 50},
            },
        }
        charts["comparison_rainfall"] = {
            "data": [
                {
                    "type": "bar",
                    "x": rain_cities,
                    "y": rain_totals,
                    "name": "Total Rainfall (mm)",
                    "marker": {"color": [cmp_colors[i % len(cmp_colors)] for i in range(len(rain_cities))]},
                    "text": [f"{val:.1f} mm" for val in rain_totals],
                    "textposition": "auto",
                    "textfont": {"color": "#F8FAFC"},
                }
            ],
            "layout": {
                **base_layout,
                "title": {"text": f"Total Rainfall Comparison ({date_span})", "y": 0.96, "font": {"size": 15, "color": "#F8FAFC"}},
                "xaxis": {**dark_axis_common, "title": {"text": "City", "font": {"color": "#E2E8F0"}}},
                "yaxis": {**dark_axis_common, "title": {"text": "Total Precipitation (mm)", "font": {"color": "#E2E8F0"}}, "rangemode": "tozero"},
                "margin": {"l": 60, "r": 30, "t": 75, "b": 50},
            },
        }

    return charts
