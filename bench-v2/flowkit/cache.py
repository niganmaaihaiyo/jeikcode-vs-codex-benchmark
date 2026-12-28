"""Content-addressed result caching for flowkit nodes."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from flowkit.errors import CacheError


def compute_cache_key(
    handler: str,
    params: dict[str, Any],
    inputs: dict[str, Any],
    namespace: str = "default",
) -> str:
    """Compute a deterministic SHA-256 cache key for a node invocation."""
    payload = {
        "namespace": namespace,
        "handler": handler,
        "params": params,
        "inputs": inputs,
    }
    try:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    except TypeError as exc:
        raise CacheError(f"Unable to serialize cache key payload: {exc}") from exc
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class MemoryCache:
    """Simple TTL-aware in-memory cache."""

    def __init__(self, default_ttl_s: float | None = None):
        self.default_ttl_s = default_ttl_s
        self._entries: dict[str, tuple[Any, float | None]] = {}
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> tuple[bool, Any]:
        entry = self._entries.get(key)
        if entry is None:
            self.misses += 1
            return False, None
        value, expires_at = entry
        if expires_at is not None and time.monotonic() > expires_at:
            del self._entries[key]
            self.misses += 1
            return False, None
        self.hits += 1
        return True, value

    def set(self, key: str, value: Any, ttl_s: float | None = None) -> None:
        effective_ttl = self.default_ttl_s if ttl_s is None else ttl_s
        expires_at = (time.monotonic() + effective_ttl) if effective_ttl is not None else None
        self._entries[key] = (value, expires_at)

    def invalidate(self, key: str) -> bool:
        return self._entries.pop(key, None) is not None

    def clear(self) -> None:
        self._entries.clear()
        self.hits = 0
        self.misses = 0

    def __len__(self) -> int:
        return len(self._entries)


class FileCache:
    """JSON-backed persistent result cache."""

    def __init__(self, cache_dir: str | Path, default_ttl_s: float | None = None):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.default_ttl_s = default_ttl_s
        self.hits = 0
        self.misses = 0

    def _entry_path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def get(self, key: str) -> tuple[bool, Any]:
        path = self._entry_path(key)
        if not path.exists():
            self.misses += 1
            return False, None
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CacheError(f"Corrupted cache file {path}: {exc}") from exc
        expires_at = raw.get("expires_at")
        if expires_at is not None and time.time() > expires_at:
            path.unlink(missing_ok=True)
            self.misses += 1
            return False, None
        self.hits += 1
        return True, raw.get("value")

    def set(self, key: str, value: Any, ttl_s: float | None = None) -> None:
        effective_ttl = self.default_ttl_s if ttl_s is None else ttl_s
        expires_at = (time.time() + effective_ttl) if effective_ttl is not None else None
        payload = {"expires_at": expires_at, "value": value}
        try:
            self._entry_path(key).write_text(json.dumps(payload), encoding="utf-8")
        except (OSError, TypeError) as exc:
            raise CacheError(f"Failed to write cache entry {key}: {exc}") from exc

    def clear(self) -> None:
        for f in self.cache_dir.glob("*.json"):
            f.unlink(missing_ok=True)
        self.hits = 0
        self.misses = 0
