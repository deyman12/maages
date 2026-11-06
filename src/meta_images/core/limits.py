"""Explicit resource limits for download and archive flows.

Every limit is an integer of bytes/items/urls and may be overridden via
the MAAGES_* environment variables so an operator can tighten (or, up to
the hard floor below, loosen) a bound without a code change.
"""

import os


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
MAX_TOTAL_BYTES = _env_int("MAAGES_MAX_TOTAL_BYTES", 500 * 1024 * 1024,
                           1024 * 1024)

# Download concurrency bounds
MAX_WORKERS = _env_int("MAAGES_MAX_WORKERS", 32, 1)

# Network bounds (shared with core.netguard)
MAX_REDIRECTS = _env_int("MAAGES_MAX_REDIRECTS", 5, 0)
TIMEOUT_SECONDS = _env_int("MAAGES_TIMEOUT_SECONDS", 30, 1)
