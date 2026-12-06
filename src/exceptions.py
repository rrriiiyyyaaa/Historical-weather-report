"""Custom exceptions for the weather analysis application."""


class WeatherAppError(Exception):
    """Base exception for application errors."""


class ValidationError(WeatherAppError):
    """Raised when user inputs fail validation."""


class GeocodingError(WeatherAppError):
    """Raised when city geocoding fails or yields no results."""


class WeatherAPIError(WeatherAppError):
    """Raised when the upstream weather API fails or returns invalid data."""


class DataProcessingError(WeatherAppError):
    """Raised when weather data cannot be processed or analyzed."""
