"""Centralized configuration: resource limits and API deployment settings.

Every limit is an integer of bytes/items/urls and may be overridden via
the MAAGES_* environment variables so an operator can tighten (or, up to
the hard floor below, loosen) a bound without a code change.
"""

import os
from pathlib import Path


def _env_int(name: str, default: int, minimum: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return max(minimum, value)


# Per-request batch bounds (API + relay ZIP)
MAX_URLS_PER_REQUEST = _env_int("MAAGES_MAX_URLS_PER_REQUEST", 50, 1)
MAX_IMAGES_PER_POST = _env_int("MAAGES_MAX_IMAGES_PER_POST", 100, 1)
MAX_IMAGES_PER_BATCH = _env_int("MAAGES_MAX_IMAGES_PER_BATCH", 500, 1)
MAX_ZIP_ENTRIES = _env_int("MAAGES_MAX_ZIP_ENTRIES", 600, 1)

# Byte bounds
MAX_IMAGE_BYTES = _env_int("MAAGES_MAX_IMAGE_BYTES", 25 * 1024 * 1024, 1024)
MAX_TOTAL_BYTES = _env_int("MAAGES_MAX_TOTAL_BYTES", 500 * 1024 * 1024, 1024 * 1024)

# Download concurrency bounds
MAX_WORKERS = _env_int("MAAGES_MAX_WORKERS", 32, 1)

# Network bounds (shared with the HTTP transport layer)
MAX_REDIRECTS = _env_int("MAAGES_MAX_REDIRECTS", 5, 0)
TIMEOUT_SECONDS = _env_int("MAAGES_TIMEOUT_SECONDS", 30, 1)

# ---- HTTP API deployment configuration ----
# MAAGES_CORS_ORIGINS  comma-separated allowlist; default "*" so the
#                      static Pages build can reach a local server.
#                      Set an explicit allowlist in production.
# MAAGES_WEB_DIST      directory of the built SPA (web/dist by default);
#                      when absent, "/" serves a JSON hint instead.

DEFAULT_DIST_DIR = Path(__file__).resolve().parents[2] / "web" / "dist"


def cors_origins(env=None) -> list[str]:
    env = os.environ if env is None else env
    raw = env.get("MAAGES_CORS_ORIGINS", "*")
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins or ["*"]


def dist_dir(env=None) -> Path:
    env = os.environ if env is None else env
    override = env.get("MAAGES_WEB_DIST", "").strip()
    return Path(override) if override else DEFAULT_DIST_DIR
