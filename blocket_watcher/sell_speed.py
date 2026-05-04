"""
Sell-speed tracking with seasonal awareness.

APPROACH
--------
We cannot know a listing's "true" sell time in real-time, only that it was
still active at last_seen_at and inactive when we next checked.  The recorded
time_to_sell_hours is therefore an *upper bound* with error ±poll_interval.

Two rolling windows give us both a stable baseline and seasonal context:

  Long window  (LONG_DAYS  = 90)  — overall baseline for z-score
  Short window (SHORT_DAYS = 14)  — captures the current seasonal pace

Z-score:
  z = (long_avg − actual_hours) / long_std

  Positive → sold faster than the 90-day average  (hot listing)
  Negative → sold slower

Seasonal context:
  seasonal_ratio = long_avg / short_avg
  > 1.2  → things are selling faster right now than the 90-day baseline
            (e.g. holiday season, product drop)
  < 0.83 → things are selling slower right now

Crucially, z-scores are always relative to the long window.  If everything
is selling fast due to holidays, a listing that sold at the holiday pace still
gets z≈0.  Only a listing that sold faster *even for the current season* earns
a high positive z.  This is what the user asked for.

Credibility:
  Same Bayesian formula as component prices — Z = n / (n + K).
  With few sold listings the z-score is unreliable and the label reflects this.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple

from .database import get_sell_times_in_window

LONG_DAYS    = 90
SHORT_DAYS   = 14
CREDIBILITY_K = 10   # samples for 50 % credibility on sell-speed stats


@dataclass
class SellSpeedScore:
    hours:             float          # actual time to sell
    z_score:           float          # positive = faster than long-term avg
    long_avg_hours:    float          # 90-day baseline mean
    long_std_hours:    float          # 90-day baseline std
    short_avg_hours:   Optional[float]  # 14-day seasonal mean (None if < 3 samples)
    long_samples:      int            # how many observations in long window
    credibility:       float          # 0..1
    seasonal_note:     Optional[str]  # human-readable season description
    label:             str            # e.g. "sold very fast", "average pace"

    @property
    def is_reliable(self) -> bool:
        return self.credibility >= 0.30


class SellSpeedTracker:
    """In-memory rolling-window sell-speed tracker, loaded from the DB."""

    def __init__(self) -> None:
        now = datetime.now(timezone.utc)
        long_cutoff  = (now - timedelta(days=LONG_DAYS)).isoformat()
        self._long:  List[Tuple[float, datetime]] = []
        self._short: List[Tuple[float, datetime]] = []

        for hours, sold_at_str in get_sell_times_in_window(long_cutoff):
            sold_at = _parse_dt(sold_at_str)
            self._long.append((hours, sold_at))
            if sold_at >= now - timedelta(days=SHORT_DAYS):
                self._short.append((hours, sold_at))

    # ------------------------------------------------------------------

    def add_sold(self, hours: float, sold_at: datetime) -> None:
        """Incorporate a newly confirmed sold listing."""
        now = datetime.now(timezone.utc)
        # Expire old entries
        long_cutoff  = now - timedelta(days=LONG_DAYS)
        short_cutoff = now - timedelta(days=SHORT_DAYS)
        self._long  = [(h, d) for h, d in self._long  if d >= long_cutoff]
        self._short = [(h, d) for h, d in self._short if d >= short_cutoff]
        # Add new
        self._long.append((hours, sold_at))
        if sold_at >= short_cutoff:
            self._short.append((hours, sold_at))

    def score(self, hours: float) -> SellSpeedScore:
        long_times  = [h for h, _ in self._long]
        short_times = [h for h, _ in self._short]

        long_n  = len(long_times)
        short_n = len(short_times)

        long_avg  = statistics.mean(long_times)  if long_n  >= 1 else 0.0
        long_std  = statistics.stdev(long_times) if long_n  >= 2 else (long_avg * 0.5 or 1.0)
        long_std  = max(long_std, 0.1)

        short_avg: Optional[float] = (
            statistics.mean(short_times) if short_n >= 3 else None
        )

        # Credibility
        credibility = long_n / (long_n + CREDIBILITY_K)

        # Z-score (only meaningful with ≥ 2 long-window samples)
        z = (long_avg - hours) / long_std if long_n >= 2 else 0.0

        # Seasonal note
        seasonal_note: Optional[str] = None
        if long_n >= 10 and short_avg is not None:
            ratio = long_avg / short_avg
            if ratio > 1.20:
                pct = round((ratio - 1) * 100)
                seasonal_note = (
                    f"currently selling {pct}% faster than 90-day avg"
                    f" ({_season_guess(datetime.now(timezone.utc))})"
                )
            elif ratio < 0.83:
                pct = round((1 - ratio) * 100)
                seasonal_note = f"currently selling {pct}% slower than 90-day avg"

        return SellSpeedScore(
            hours=hours,
            z_score=z,
            long_avg_hours=long_avg,
            long_std_hours=long_std,
            short_avg_hours=short_avg,
            long_samples=long_n,
            credibility=credibility,
            seasonal_note=seasonal_note,
            label=_label(z, credibility),
        )

    def seasonal_context(self) -> Optional[str]:
        """One-line summary of the current seasonal pace vs. 90-day baseline."""
        if not self._long or not self._short:
            return None
        long_avg  = statistics.mean(h for h, _ in self._long)
        short_avg = statistics.mean(h for h, _ in self._short)
        if short_avg <= 0:
            return None
        ratio = long_avg / short_avg
        if ratio > 1.20:
            return f"season is HOT — listings selling {(ratio-1)*100:.0f}% faster than 90-day avg"
        if ratio < 0.83:
            return f"season is slow — listings selling {(1-ratio)*100:.0f}% slower than 90-day avg"
        return "season is normal (within ±20 % of 90-day avg)"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_dt(s: str) -> datetime:
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _season_guess(dt: datetime) -> str:
    """Very rough heuristic label for the time of year."""
    m = dt.month
    if m == 12 or m == 1:
        return "holiday season"
    if m in (11,):
        return "Black Friday / pre-holiday"
    if 6 <= m <= 8:
        return "summer"
    return "current period"


def _label(z: float, credibility: float) -> str:
    qual = " [low confidence]" if credibility < 0.20 else (
           " [uncertain]"      if credibility < 0.40 else "")
    if z >  2.0: return f"sold very fast{qual}"
    if z >  1.0: return f"sold quickly{qual}"
    if z >  0.0: return f"slightly above average pace{qual}"
    if z > -1.0: return f"average pace{qual}"
    if z > -2.0: return f"slightly slow{qual}"
    return f"sold slowly{qual}"
