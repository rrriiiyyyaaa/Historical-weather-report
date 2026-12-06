"""Application configuration constants and defaults."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = BASE_DIR / ".cache"
OUTPUT_DIR = BASE_DIR / "outputs"
SAMPLES_DIR = BASE_DIR / "samples"

GEOCODING_API_URL = "https://geocoding-api.open-meteo.com/v1/search"
HISTORICAL_API_URL = "https://archive-api.open-meteo.com/v1/archive"

REQUEST_TIMEOUT_SECONDS = 20
CACHE_TTL_SECONDS = 60 * 60 * 24  # 24 hours
MAX_DATE_RANGE_DAYS = 366 * 3  # Up to 3 years per query

PRESET_CITIES = [
    "Kharagpur, West Bengal, India",
    "Kolkata, West Bengal, India",
    "New Delhi, India",
    "Mumbai, Maharashtra, India",
    "Bengaluru, Karnataka, India",
    "Chennai, Tamil Nadu, India",
]
