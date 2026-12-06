"""Lightweight disk-based JSON cache to avoid repeated API requests."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from src.config import CACHE_DIR, CACHE_TTL_SECONDS


class DiskCache:
    """Thread-safe-enough file-backed JSON cache with TTL expiration."""

    def __init__(self, cache_dir: Path | str = CACHE_DIR, ttl_seconds: int = CACHE_TTL_SECONDS) -> None:
        self.cache_dir = Path(cache_dir)
        self.ttl_seconds = ttl_seconds
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _make_key(namespace: str, params: dict[str, Any]) -> str:
        serialized = json.dumps({"ns": namespace, "params": params}, sort_keys=True, default=str)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def _entry_path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def get(self, namespace: str, params: dict[str, Any]) -> Any | None:
        """Return cached payload if present and unexpired, otherwise None."""
        key = self._make_key(namespace, params)
        path = self._entry_path(key)
        if not path.exists():
            return None

        try:
            with path.open("r", encoding="utf-8") as fh:
                wrapper = json.load(fh)
        except (OSError, json.JSONDecodeError):
            return None

        timestamp = wrapper.get("created_at", 0)
        if self.ttl_seconds > 0 and (time.time() - timestamp) > self.ttl_seconds:
            path.unlink(missing_ok=True)
            return None

        return wrapper.get("payload")

    def set(self, namespace: str, params: dict[str, Any], payload: Any) -> None:
        """Persist payload to cache with current timestamp."""
        key = self._make_key(namespace, params)
        path = self._entry_path(key)
        tmp_path = self.cache_dir / f"{key}.tmp"
        wrapper = {"created_at": time.time(), "payload": payload}
        try:
            with tmp_path.open("w", encoding="utf-8") as fh:
                json.dump(wrapper, fh)
            tmp_path.replace(path)
        except OSError:
            tmp_path.unlink(missing_ok=True)

    def clear(self) -> int:
        """Delete all cache entries and return number of files removed."""
        removed = 0
        for file_path in self.cache_dir.glob("*.json"):
            file_path.unlink(missing_ok=True)
            removed += 1
        return removed
