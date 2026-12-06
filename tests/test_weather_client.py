"""Unit tests for OpenMeteoClient, geocoding, validation, error handling, and caching."""

from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import MagicMock

import pytest
import requests

from src.cache import DiskCache
from src.exceptions import GeocodingError, ValidationError, WeatherAPIError
from src.weather_client import CityLocation, OpenMeteoClient, validate_date_range


def test_validate_date_range_valid() -> None:
    start, end = validate_date_range("2025-01-01", "2025-01-10")
    assert start == date(2025, 1, 1)
    assert end == date(2025, 1, 10)


def test_validate_date_range_rejects_inverted_and_future() -> None:
    with pytest.raises(ValidationError):
        validate_date_range("2025-01-15", "2025-01-01")

    future = (date.today() + timedelta(days=5)).isoformat()
    with pytest.raises(ValidationError):
        validate_date_range("2025-01-01", future)

    with pytest.raises(ValidationError):
        validate_date_range("01-01-2025", "2025-01-10")


def test_geocode_city_handles_state_and_country_hints(tmp_path) -> None:
    mock_session = MagicMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "results": [
            {
                "name": "Kharagpur",
                "latitude": 25.1,
                "longitude": 86.5,
                "country": "India",
                "admin1": "Bihar",
                "population": 10000,
                "timezone": "Asia/Kolkata",
            },
            {
                "name": "Kharagpur",
                "latitude": 22.346,
                "longitude": 87.232,
                "country": "India",
                "admin1": "West Bengal",
                "population": 207604,
                "timezone": "Asia/Kolkata",
            },
        ]
    }
    mock_session.get.return_value = mock_resp

    client = OpenMeteoClient(session=mock_session, cache=DiskCache(cache_dir=tmp_path))
    loc = client.geocode_city("Kharagpur, West Bengal, India")

    assert loc.name == "Kharagpur"
    assert loc.admin1 == "West Bengal"
    assert loc.latitude == pytest.approx(22.346)

    # Second call should be served from cache without calling session.get again
    loc2 = client.geocode_city("Kharagpur, West Bengal, India")
    assert loc2 == loc
    assert mock_session.get.call_count == 1


def test_geocode_city_not_found_raises_error(tmp_path) -> None:
    mock_session = MagicMock()
    mock_resp = MagicMock()
    mock_resp.json.return_value = {}
    mock_session.get.return_value = mock_resp

    client = OpenMeteoClient(session=mock_session, cache=DiskCache(cache_dir=tmp_path))
    with pytest.raises(GeocodingError):
        client.geocode_city("NoSuchCityAnywhere")


def test_fetch_historical_weather_fallback_to_hourly_humidity(tmp_path) -> None:
    mock_session = MagicMock()

    bad_resp = MagicMock()
    http_err = requests.exceptions.HTTPError("400 Bad Request")
    bad_resp.status_code = 400
    bad_resp.json.return_value = {"reason": "Unknown daily variable"}
    http_err.response = bad_resp

    first_call = MagicMock()
    first_call.raise_for_status.side_effect = http_err

    fallback_call = MagicMock()
    fallback_call.json.return_value = {
        "daily": {
            "time": ["2025-01-01", "2025-01-02"],
            "temperature_2m_max": [26.0, 27.0],
            "temperature_2m_min": [14.0, 15.0],
            "temperature_2m_mean": [20.0, 21.0],
            "precipitation_sum": [0.0, 3.4],
        },
        "hourly": {
            "time": ["2025-01-01T00:00", "2025-01-01T12:00", "2025-01-02T00:00", "2025-01-02T12:00"],
            "relative_humidity_2m": [60.0, 40.0, 80.0, 70.0],
        },
    }

    mock_session.get.side_effect = [first_call, fallback_call]

    client = OpenMeteoClient(session=mock_session, cache=DiskCache(cache_dir=tmp_path))
    loc = CityLocation("Kharagpur", "Kharagpur", 22.346, 87.232, "India", "West Bengal", "Asia/Kolkata")
    records, from_cache = client.fetch_historical_weather(loc, "2025-01-01", "2025-01-02")

    assert from_cache is False
    assert len(records) == 2
    assert records[0]["humidity_pct"] == pytest.approx(50.0)
    assert records[1]["humidity_pct"] == pytest.approx(75.0)

    # Second fetch hits cache
    cached_records, from_cache2 = client.fetch_historical_weather(loc, "2025-01-01", "2025-01-02")
    assert from_cache2 is True
    assert cached_records == records


def test_fetch_weather_network_timeout_raises_weather_api_error(tmp_path) -> None:
    mock_session = MagicMock()
    mock_session.get.side_effect = requests.exceptions.Timeout("timed out")
    client = OpenMeteoClient(session=mock_session, cache=DiskCache(cache_dir=tmp_path))
    loc = CityLocation("Kolkata", "Kolkata", 22.57, 88.36, "India", "West Bengal", "Asia/Kolkata")

    with pytest.raises(WeatherAPIError):
        client.fetch_historical_weather(loc, "2025-01-01", "2025-01-05")
