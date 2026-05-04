"""
Loads configuration from two sources in priority order:
  1. Environment variables  (highest — used in Docker)
  2. settings.toml          (local development fallback)
  3. Hard-coded defaults    (lowest)

Environment variable names mirror the TOML structure with the section
name as a prefix:
  GOTIFY_URL, GOTIFY_TOKEN, GOTIFY_PRIORITY_NORMAL, GOTIFY_PRIORITY_DEAL
  THRESHOLD_PRICE_RATIO, THRESHOLD_MIN_PRICE_CREDIBILITY,
  THRESHOLD_MIN_PRICE_SEK, THRESHOLD_SELL_SPEED_Z,
  THRESHOLD_MIN_SPEED_CREDIBILITY, THRESHOLD_COMBINED_ONLY
  POLL_INTERVAL_SECONDS, POLL_PAGES, SEARCH_QUERY
  DB_PATH
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

SETTINGS_PATH = Path(__file__).parent.parent / "settings.toml"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _e(key: str, default: str = "") -> str:
    """Return env var or empty string."""
    return os.environ.get(key, default)


def _ef(key: str, default: float) -> float:
    raw = os.environ.get(key)
    return float(raw) if raw is not None else default


def _ei(key: str, default: int) -> int:
    raw = os.environ.get(key)
    return int(raw) if raw is not None else default


def _eb(key: str, default: bool) -> bool:
    raw = os.environ.get(key)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes")


# ---------------------------------------------------------------------------
# Settings dataclasses
# ---------------------------------------------------------------------------

@dataclass
class GotifySettings:
    url:             str = ""
    token:           str = ""
    priority_normal: int = 5
    priority_deal:   int = 8

    @property
    def enabled(self) -> bool:
        return bool(self.url.strip()) and bool(self.token.strip())


@dataclass
class ThresholdSettings:
    price_ratio:           float = 0.75
    min_price_credibility: float = 0.25
    min_price_sek:         float = 1000.0
    sell_speed_z:          float = 1.5
    min_speed_credibility: float = 0.30
    combined_only:         bool  = False


@dataclass
class PollSettings:
    interval_seconds: int = 1800    # 30 min default (sensible for long-running Docker)
    pages:            int = 3
    query:            str = "dator"


@dataclass
class Settings:
    gotify:     GotifySettings    = field(default_factory=GotifySettings)
    thresholds: ThresholdSettings = field(default_factory=ThresholdSettings)
    poll:       PollSettings      = field(default_factory=PollSettings)
    db_path:    str               = ""   # resolved in _load()


# ---------------------------------------------------------------------------
# Loader
# ---------------------------------------------------------------------------

def _load() -> Settings:
    # 1. Read TOML (if present) as base layer
    toml: dict = {}
    if SETTINGS_PATH.exists():
        with open(SETTINGS_PATH, "rb") as fh:
            toml = tomllib.load(fh)

    g = toml.get("gotify", {})
    t = toml.get("thresholds", {})
    p = toml.get("poll", {})

    # 2. Build each section — env vars win over TOML
    gotify = GotifySettings(
        url             = _e("GOTIFY_URL",             g.get("url",             "")),
        token           = _e("GOTIFY_TOKEN",           g.get("token",           "")),
        priority_normal = _ei("GOTIFY_PRIORITY_NORMAL",int(g.get("priority_normal", 5))),
        priority_deal   = _ei("GOTIFY_PRIORITY_DEAL",  int(g.get("priority_deal",   8))),
    )

    thresholds = ThresholdSettings(
        price_ratio           = _ef("THRESHOLD_PRICE_RATIO",           float(t.get("price_ratio",           0.75))),
        min_price_credibility = _ef("THRESHOLD_MIN_PRICE_CREDIBILITY", float(t.get("min_price_credibility", 0.25))),
        min_price_sek         = _ef("THRESHOLD_MIN_PRICE_SEK",         float(t.get("min_price_sek",         1000))),
        sell_speed_z          = _ef("THRESHOLD_SELL_SPEED_Z",          float(t.get("sell_speed_z",          1.5))),
        min_speed_credibility = _ef("THRESHOLD_MIN_SPEED_CREDIBILITY", float(t.get("min_speed_credibility", 0.30))),
        combined_only         = _eb("THRESHOLD_COMBINED_ONLY",         bool( t.get("combined_only",         False))),
    )

    poll = PollSettings(
        interval_seconds = _ei("POLL_INTERVAL_SECONDS", int(p.get("interval_seconds", 1800))),
        pages            = _ei("POLL_PAGES",             int(p.get("pages",            3))),
        query            = _e( "SEARCH_QUERY",               p.get("query",            "dator")),
    )

    _default_db = str(Path(__file__).parent.parent / "blocket_watcher.db")
    db_path = _e("DB_PATH", _default_db)

    return Settings(gotify=gotify, thresholds=thresholds, poll=poll, db_path=db_path)


# Module-level singleton
settings = _load()


def reload() -> None:
    """Re-read config at runtime (e.g. after editing settings.toml)."""
    global settings
    settings = _load()
