"""
Minimal local config loader. Reads a .env file (KEY=VALUE per line) from the
project root if present, without requiring an extra dependency. Real secrets
(like the Google Places API key) live only in that local, untracked file or
in an actual environment variable — never hardcoded in source.
"""

import os
from typing import Optional

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ENV_PATH = os.path.join(_PROJECT_ROOT, ".env")
_loaded = False


def _load_env_file() -> None:
    global _loaded
    if _loaded or not os.path.exists(_ENV_PATH):
        _loaded = True
        return
    with open(_ENV_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    _loaded = True


def get_places_api_key() -> str:
    """Returns the Google Places API key, or "" if not configured."""
    _load_env_file()
    return os.environ.get("GOOGLE_PLACES_API_KEY", "").strip()


def get_yelp_api_key() -> str:
    """Returns the Yelp Fusion API key, or "" if not configured."""
    _load_env_file()
    return os.environ.get("YELP_API_KEY", "").strip()


def get_obscura_path() -> Optional[str]:
    """
    Returns the path to the local obscura.exe (stealth headless browser)
    binary if it has been downloaded into bin/obscura/, else None. Used as a
    fallback fetcher for pages that reject plain HTTP requests — never
    invents data, just reaches pages a simple client can't.
    """
    candidate = os.path.join(_PROJECT_ROOT, "bin", "obscura", "obscura.exe")
    return candidate if os.path.exists(candidate) else None
