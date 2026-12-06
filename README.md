# Historical Weather Data Analysis & Automated PDF Report Generation

A Python 3.12 application that retrieves historical weather data from the free **Open-Meteo Historical Weather & Geocoding APIs**, cleans and statistically analyzes the records with **Pandas** and **NumPy**, renders interactive **Plotly** charts in a **Flask** dashboard alongside high-DPI **Matplotlib/Seaborn** visualizations, and automatically generates formatted **PDF** reports (via **ReportLab**) and **CSV** exports.

## Features

### Core Requirements
- **City Selection & Geocoding**: Supports any city worldwide (e.g., `Kharagpur, West Bengal, India`, `Kolkata, West Bengal, India`) using Open-Meteo's Geocoding API with state/country hint matching.
- **Date Range Selection & Validation**: Interactive date pickers and CLI arguments with strict validation (`YYYY-MM-DD`, non-inverted range, non-future dates).
- **Historical Meteorological Parameters**:
  - Maximum, minimum, and mean daily temperature (`°C`)
  - Daily relative humidity (`%`, with automatic hourly-to-daily fallback aggregation)
  - Daily precipitation / rainfall (`mm`)
- **Data Cleaning & Statistical Analysis**:
  - Deduplication by date and missing-value handling (derivation, linear interpolation, precipitation zero-fill)
  - Average, maximum, and minimum temperatures (with occurrence dates & diurnal range)
  - Average, minimum, and maximum relative humidity
  - Total rainfall, maximum daily rainfall, rainy vs. dry days
  - Linear regression temperature trend detection and automated observations
- **Visualizations**:
  1. Daily temperature trends (max, mean, min with range band)
  2. Daily rainfall distribution (daily bars + cumulative rainfall curve)
  3. Daily relative humidity variation (with period average reference line)
- **Automated PDF Report**: Multi-section ReportLab PDF containing selected city, coordinates, date range, report generation timestamp, summary statistics table, multi-city comparison, brief observations, and embedded charts.

### Bonus Features Implemented
- **Interactive Flask Web Dashboard** (`app.py`) with Plotly charts and one-click PDF & CSV downloads
- **Command-Line Interface** (`cli.py`) for headless/scripted report generation
- **Multi-City Weather Comparison** (side-by-side summary table and comparison charts)
- **Rectangular CSV Export** of cleaned daily meteorological records (single or multi-city) with report metadata
- **Disk-Based TTL Caching** (`.cache/`) to avoid redundant Open-Meteo API calls
- **Unit & Integration Test Suite** (`pytest`)
- **Docker Support** (`Dockerfile`)

---

## Project Structure

```text
flexnfab-weather-report/
├── app.py                     # Flask web application & REST API
├── cli.py                     # Command-line interface
├── requirements.txt           # Python dependencies
├── Dockerfile                 # Container image definition
├── README.md                  # Setup and usage documentation
├── src/
│   ├── analyzer.py            # Pandas/NumPy cleaning, statistics & trend detection
│   ├── cache.py               # Disk JSON cache with TTL
│   ├── config.py              # Constants and preset cities
│   ├── exceptions.py          # Custom validation & API exceptions
│   ├── pdf_report.py          # ReportLab automated PDF builder
│   ├── service.py             # End-to-end orchestration service
│   ├── visualizer.py          # Matplotlib/Seaborn PNGs + Plotly JSON charts
│   └── weather_client.py      # Open-Meteo Geocoding & Archive API client
├── templates/
│   └── index.html             # Flask dashboard UI
├── static/
│   ├── css/style.css          # Dashboard styling
│   └── js/app.js              # Interactive frontend logic
├── tests/                     # Pytest test suite
└── samples/                   # Sample generated PDF report and CSV export
```

---

## Quick Start

**Python 3.12 only:** Install Python 3.12 for a local setup. Other Python
versions may fail to install or load the required packages. If you do not want
to install Python 3.12, use Docker instead.

Detailed guides: [Local setup](getting_started.md) |
[Docker setup](getting_started_docker.md).

### Run locally

Create a virtual environment, install dependencies, and start the dashboard.

**Windows (PowerShell):**

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r requirements.txt
.\.venv312\Scripts\python.exe app.py
```

**macOS / Linux:**

```bash
python3.12 -m venv .venv312
./.venv312/bin/python -m pip install -r requirements.txt
./.venv312/bin/python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). Analyze a city and date
range to view the dashboard and download a PDF report or CSV. The app needs
internet access to retrieve weather data from Open-Meteo.

### Run with Docker

Start Docker Desktop first on Windows or macOS (`docker desktop start`), or
ensure Docker Engine is running on Linux. Then build and launch the app:

```bash
docker build -t flexnfab-weather-report .
docker run --rm -d --name flexnfab-weather-report -p 5000:5000 flexnfab-weather-report
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). Stop the container with
`docker stop flexnfab-weather-report`. See the
[Docker guide](getting_started_docker.md) for engine checks and troubleshooting.

### CLI and tests

Run these with the project's Python 3.12 virtual environment:

```text
Windows:     .\.venv312\Scripts\python.exe cli.py --city "Kharagpur, West Bengal, India" --start 2026-11-25 --end 2026-12-05 --compare "Kolkata, West Bengal, India" "margao" --out-dir outputs
macOS/Linux: ./.venv312/bin/python cli.py --city "Kharagpur, West Bengal, India" --start 2026-11-25 --end 2026-12-05 --compare "Kolkata, West Bengal, India" "margao" --out-dir outputs
```

This writes the PDF report, processed CSV file, and PNG charts into `outputs/`.
To run the tests, use the same environment's Python:

```text
Windows:     .\.venv312\Scripts\python.exe -m pytest -v
macOS/Linux: ./.venv312/bin/python -m pytest -v
```

---

## Sample Deliverables

- `samples/weather_report_kharagpur_2026-11-25_to_2026-12-05.pdf` — Sample automated PDF report generated for **Kharagpur, West Bengal, India** (`2026-11-25` to `2026-12-05`), compared with **Kolkata, West Bengal, India** and **Margao**
- `samples/weather_data_kharagpur_2026-11-25_to_2026-12-05.csv` — Sample rectangular CSV export containing daily processed weather records (for **Kharagpur**, **Kolkata**, and **Margao**) and report metadata for `2026-11-25` to `2026-12-05`
