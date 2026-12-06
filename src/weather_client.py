"""Open-Meteo geocoding and historical weather API client with caching."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import requests

from src.cache import DiskCache
from src.config import (
    GEOCODING_API_URL,
    HISTORICAL_API_URL,
    MAX_DATE_RANGE_DAYS,
    REQUEST_TIMEOUT_SECONDS,
)
from src.exceptions import GeocodingError, ValidationError, WeatherAPIError


@dataclass(frozen=True)
class CityLocation:
    """Resolved geographic metadata for a city."""

    query: str
    name: str
    latitude: float
    longitude: float
    country: str
    admin1: str = ""
    timezone: str = "auto"

    @property
    def display_name(self) -> str:
        parts = [self.name]
        if self.admin1 and self.admin1.lower() != self.name.lower():
            parts.append(self.admin1)
        if self.country:
            parts.append(self.country)
        return ", ".join(parts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "name": self.name,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "country": self.country,
            "admin1": self.admin1,
            "timezone": self.timezone,
            "display_name": self.display_name,
        }


def validate_date_range(start_str: str, end_str: str) -> tuple[date, date]:
    """Validate and parse YYYY-MM-DD start and end dates."""
    if not start_str or not end_str:
        raise ValidationError("Both start date and end date are required.")

    try:
        start_dt = datetime.strptime(start_str.strip(), "%Y-%m-%d").date()
        end_dt = datetime.strptime(end_str.strip(), "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValidationError("Dates must be in YYYY-MM-DD format.") from exc

    if start_dt > end_dt:
        raise ValidationError("Start date cannot be after end date.")

    today = date.today()
    if start_dt > today or end_dt > today:
        raise ValidationError("Historical weather dates cannot be in the future.")

    if (end_dt - start_dt).days > MAX_DATE_RANGE_DAYS:
        raise ValidationError(f"Date range cannot exceed {MAX_DATE_RANGE_DAYS} days.")

    return start_dt, end_dt


class OpenMeteoClient:
    """Client for Open-Meteo Geocoding and Historical Archive APIs."""

    def __init__(
        self,
        session: requests.Session | None = None,
        cache: DiskCache | None = None,
        timeout: int = REQUEST_TIMEOUT_SECONDS,
    ) -> None:
        self.session = session or requests.Session()
        self.cache = cache if cache is not None else DiskCache()
        self.timeout = timeout

    def _get_json(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        """Execute HTTP GET and decode JSON with uniform error handling."""
        try:
            response = self.session.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()
            payload = response.json()
        except requests.exceptions.Timeout as exc:
            raise WeatherAPIError("The weather service timed out. Please try again.") from exc
        except requests.exceptions.ConnectionError as exc:
            raise WeatherAPIError("Network error while connecting to Open-Meteo API.") from exc
        except requests.exceptions.HTTPError as exc:
            detail = ""
            try:
                err_json = exc.response.json()
                detail = err_json.get("reason", "")
            except Exception:
                detail = exc.response.text[:200] if exc.response is not None else ""
            status = exc.response.status_code if exc.response is not None else "HTTP"
            raise WeatherAPIError(f"Open-Meteo API error ({status}): {detail or str(exc)}") from exc
        except ValueError as exc:
            raise WeatherAPIError("Received invalid JSON response from Open-Meteo API.") from exc

        if isinstance(payload, dict) and payload.get("error"):
            reason = payload.get("reason", "Unknown API error")
            raise WeatherAPIError(f"Open-Meteo error: {reason}")

        return payload

    def geocode_city(self, city_query: str) -> CityLocation:
        """Resolve a city name (optionally 'City, State, Country') to coordinates."""
        cleaned = (city_query or "").strip()
        if not cleaned:
            raise ValidationError("Please enter a city name.")

        cache_params = {"query": cleaned.lower()}
        cached = self.cache.get("geocode", cache_params)
        if cached:
            return CityLocation(
                query=cached["query"],
                name=cached["name"],
                latitude=cached["latitude"],
                longitude=cached["longitude"],
                country=cached.get("country", ""),
                admin1=cached.get("admin1", ""),
                timezone=cached.get("timezone", "auto"),
            )

        parts = [p.strip() for p in cleaned.split(",") if p.strip()]
        primary_name = parts[0]
        hints = [h.lower() for h in parts[1:]]

        data = self._get_json(
            GEOCODING_API_URL,
            {"name": primary_name, "count": 10, "language": "en", "format": "json"},
        )
        results = data.get("results") or []

        if not results and len(parts) > 1:
            data = self._get_json(
                GEOCODING_API_URL,
                {"name": cleaned, "count": 10, "language": "en", "format": "json"},
            )
            results = data.get("results") or []

        if not results:
            raise GeocodingError(f"No matching location found for '{cleaned}'.")

        best = self._select_best_candidate(results, hints)
        location = CityLocation(
            query=cleaned,
            name=best.get("name", primary_name),
            latitude=float(best["latitude"]),
            longitude=float(best["longitude"]),
            country=best.get("country", ""),
            admin1=best.get("admin1", ""),
            timezone=best.get("timezone", "auto"),
        )
        self.cache.set("geocode", cache_params, location.to_dict())
        return location

    @staticmethod
    def _select_best_candidate(results: list[dict[str, Any]], hints: list[str]) -> dict[str, Any]:
        """Rank geocoding candidates by state/country hints and population."""
        if not hints:
            return results[0]

        def score(item: dict[str, Any]) -> tuple[int, int]:
            haystack = " ".join(
                str(item.get(k, "")).lower()
                for k in ("name", "admin1", "admin2", "country", "country_code")
            )
            hint_matches = sum(1 for hint in hints if hint in haystack)
            population = int(item.get("population") or 0)
            return (hint_matches, population)

        return max(results, key=score)

    def fetch_historical_weather(
        self,
        location: CityLocation,
        start_date: str,
        end_date: str,
    ) -> tuple[list[dict[str, Any]], bool]:
        """
        Fetch daily historical weather records for a resolved location.

        Returns (records, from_cache).
        """
        start_dt, end_dt = validate_date_range(start_date, end_date)
        cache_params = {
            "lat": round(location.latitude, 4),
            "lon": round(location.longitude, 4),
            "start": start_dt.isoformat(),
            "end": end_dt.isoformat(),
        }
        cached = self.cache.get("weather", cache_params)
        if cached is not None:
            return cached, True

        base_params = {
            "latitude": location.latitude,
            "longitude": location.longitude,
            "start_date": start_dt.isoformat(),
            "end_date": end_dt.isoformat(),
            "timezone": location.timezone or "auto",
        }

        daily_vars = (
            "temperature_2m_max,"
            "temperature_2m_min,"
            "temperature_2m_mean,"
            "relative_humidity_2m_mean,"
            "precipitation_sum"
        )
        try:
            payload = self._get_json(HISTORICAL_API_URL, {**base_params, "daily": daily_vars})
            records = self._extract_daily_records(payload)
        except WeatherAPIError:
            # Fallback: compute daily mean relative humidity from hourly data if daily humidity isn't accepted.
            fallback_params = {
                **base_params,
                "daily": "temperature_2m_max,temperature_2m_min,temperature_2m_mean,precipitation_sum",
                "hourly": "relative_humidity_2m",
            }
            payload = self._get_json(HISTORICAL_API_URL, fallback_params)
            records = self._extract_daily_records(payload)

        if not records:
            raise WeatherAPIError(
                f"No historical weather data returned for {location.display_name} "
                f"between {start_dt.isoformat()} and {end_dt.isoformat()}."
            )

        self.cache.set("weather", cache_params, records)
        return records, False

    @staticmethod
    def _extract_daily_records(payload: dict[str, Any]) -> list[dict[str, Any]]:
        """Normalize Open-Meteo daily (and optional hourly humidity) payload into row dicts."""
        daily = payload.get("daily") or {}
        dates = daily.get("time") or []
        if not dates:
            return []

        temp_max = daily.get("temperature_2m_max") or [None] * len(dates)
        temp_min = daily.get("temperature_2m_min") or [None] * len(dates)
        temp_mean = daily.get("temperature_2m_mean") or [None] * len(dates)
        precip = daily.get("precipitation_sum") or [None] * len(dates)
        humidity = daily.get("relative_humidity_2m_mean")

        if humidity is None:
            humidity = OpenMeteoClient._aggregate_hourly_humidity(payload, dates)

        records: list[dict[str, Any]] = []
        for idx, day_str in enumerate(dates):
            records.append(
                {
                    "date": day_str,
                    "temp_max_c": temp_max[idx] if idx < len(temp_max) else None,
                    "temp_min_c": temp_min[idx] if idx < len(temp_min) else None,
                    "temp_mean_c": temp_mean[idx] if idx < len(temp_mean) else None,
                    "humidity_pct": humidity[idx] if idx < len(humidity) else None,
                    "precipitation_mm": precip[idx] if idx < len(precip) else None,
                }
            )
        return records

    @staticmethod
    def _aggregate_hourly_humidity(payload: dict[str, Any], dates: list[str]) -> list[float | None]:
        """Aggregate hourly relative humidity into daily means aligned with daily dates."""
        hourly = payload.get("hourly") or {}
        hourly_times = hourly.get("time") or []
        hourly_rh = hourly.get("relative_humidity_2m") or []

        buckets: dict[str, list[float]] = {}
        for ts, val in zip(hourly_times, hourly_rh):
            if val is None or not isinstance(ts, str) or len(ts) < 10:
                continue
            day_key = ts[:10]
            buckets.setdefault(day_key, []).append(float(val))

        result: list[float | None] = []
        for d in dates:
            vals = buckets.get(d)
            result.append(round(sum(vals) / len(vals), 2) if vals else None)
        return result
