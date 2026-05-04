"""
SQLite persistence layer.

Tables:
  listings            — each processed Blocket ad
  listing_components  — detected components per listing
  component_prices    — running EMA estimate per component (persisted between runs)
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Configurable via DB_PATH env var (set in Docker to a mounted volume path)
DB_PATH = Path(os.environ.get("DB_PATH", Path(__file__).parent.parent / "blocket_watcher.db"))


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db() -> None:
    with _conn() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS listings (
            id                  TEXT PRIMARY KEY,
            title               TEXT,
            description         TEXT,
            price_sek           REAL,
            url                 TEXT,
            location            TEXT,
            listed_at           TEXT,
            first_seen          TEXT,
            last_seen_at        TEXT,
            sold_at             TEXT,
            time_to_sell_hours  REAL,
            sell_speed_z        REAL,
            estimated_price     REAL,
            deal_ratio          REAL,
            component_ids       TEXT
        );

        CREATE TABLE IF NOT EXISTS listing_components (
            listing_id      TEXT REFERENCES listings(id),
            component_id    TEXT NOT NULL,
            confidence      REAL,
            match_method    TEXT,
            matched_text    TEXT,
            PRIMARY KEY (listing_id, component_id)
        );

        CREATE TABLE IF NOT EXISTS component_prices (
            component_id    TEXT PRIMARY KEY,
            current_price   REAL NOT NULL,
            sample_count    INTEGER NOT NULL DEFAULT 0,
            last_updated    TEXT
        );
        """)
        # Migrate existing databases — ADD COLUMN is idempotent via try/except
        _migrate(conn)


def _migrate(conn: sqlite3.Connection) -> None:
    new_cols = [
        ("last_seen_at",       "TEXT"),
        ("sold_at",            "TEXT"),
        ("time_to_sell_hours", "REAL"),
        ("sell_speed_z",       "REAL"),
    ]
    for col, typ in new_cols:
        try:
            conn.execute(f"ALTER TABLE listings ADD COLUMN {col} {typ}")
        except sqlite3.OperationalError:
            pass  # column already exists


# ---------------------------------------------------------------------------
# Listings
# ---------------------------------------------------------------------------

def listing_exists(listing_id: str) -> bool:
    with _conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM listings WHERE id = ?", (listing_id,)
        ).fetchone()
        return row is not None


def save_listing(
    listing_id: str,
    title: str,
    description: str,
    price_sek: Optional[float],
    url: str,
    location: str,
    listed_at: str,
    estimated_price: Optional[float],
    deal_ratio: Optional[float],
    component_ids: List[str],
) -> None:
    now = datetime.utcnow().isoformat()
    with _conn() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO listings
              (id, title, description, price_sek, url, location,
               listed_at, first_seen, last_seen_at,
               estimated_price, deal_ratio, component_ids)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            listing_id, title, description, price_sek, url, location,
            listed_at, now, now,
            estimated_price, deal_ratio,
            json.dumps(component_ids),
        ))


def save_listing_components(
    listing_id: str,
    components: List[Tuple[str, float, str, str]],  # (id, confidence, method, text)
) -> None:
    with _conn() as conn:
        conn.executemany("""
            INSERT OR REPLACE INTO listing_components
              (listing_id, component_id, confidence, match_method, matched_text)
            VALUES (?,?,?,?,?)
        """, [(listing_id, cid, conf, method, text)
              for cid, conf, method, text in components])


# ---------------------------------------------------------------------------
# Component prices
# ---------------------------------------------------------------------------

def get_component_price(component_id: str) -> Optional[float]:
    with _conn() as conn:
        row = conn.execute(
            "SELECT current_price FROM component_prices WHERE component_id = ?",
            (component_id,),
        ).fetchone()
        return float(row["current_price"]) if row else None


def get_all_component_data() -> Dict[str, tuple[float, int]]:
    """Returns {component_id: (current_price, sample_count)}."""
    with _conn() as conn:
        rows = conn.execute(
            "SELECT component_id, current_price, sample_count FROM component_prices"
        ).fetchall()
        return {r["component_id"]: (float(r["current_price"]), int(r["sample_count"]))
                for r in rows}


def get_all_component_prices() -> Dict[str, float]:
    return {cid: price for cid, (price, _) in get_all_component_data().items()}


def upsert_component_price(component_id: str, new_price: float) -> None:
    now = datetime.utcnow().isoformat()
    with _conn() as conn:
        conn.execute("""
            INSERT INTO component_prices (component_id, current_price, sample_count, last_updated)
            VALUES (?, ?, 1, ?)
            ON CONFLICT(component_id) DO UPDATE SET
                current_price = excluded.current_price,
                sample_count  = sample_count + 1,
                last_updated  = excluded.last_updated
        """, (component_id, new_price, now))


def get_listing_count() -> int:
    with _conn() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM listings").fetchone()
        return int(row["n"])


def get_recent_listings(limit: int = 20) -> List[sqlite3.Row]:
    with _conn() as conn:
        return conn.execute("""
            SELECT * FROM listings
            ORDER BY first_seen DESC
            LIMIT ?
        """, (limit,)).fetchall()


def get_best_deals(limit: int = 10, max_ratio: float = 0.75) -> List[sqlite3.Row]:
    with _conn() as conn:
        return conn.execute("""
            SELECT * FROM listings
            WHERE deal_ratio IS NOT NULL AND deal_ratio <= ?
              AND price_sek IS NOT NULL AND price_sek > 0
            ORDER BY deal_ratio ASC
            LIMIT ?
        """, (max_ratio, limit)).fetchall()


# ---------------------------------------------------------------------------
# Sell speed tracking
# ---------------------------------------------------------------------------

def bulk_update_last_seen(listing_ids: List[str], timestamp: str) -> None:
    """Mark a batch of known listing IDs as seen right now."""
    if not listing_ids:
        return
    placeholders = ",".join("?" * len(listing_ids))
    with _conn() as conn:
        conn.execute(
            f"UPDATE listings SET last_seen_at=? WHERE id IN ({placeholders}) AND sold_at IS NULL",
            [timestamp, *listing_ids],
        )


def get_active_listings_for_check(
    not_seen_since: str,
    limit: int = 30,
) -> List[sqlite3.Row]:
    """
    Return active listings (not yet sold) that haven't appeared in search
    results since `not_seen_since`.  Newest first so recently-listed items
    — most likely to have just sold — are checked first.
    """
    with _conn() as conn:
        return conn.execute("""
            SELECT id, title, url, listed_at, first_seen, last_seen_at, price_sek
            FROM listings
            WHERE sold_at IS NULL
              AND (
                    last_seen_at <= :ts
                 OR (last_seen_at IS NULL AND first_seen <= :ts)
              )
            ORDER BY COALESCE(listed_at, first_seen) DESC
            LIMIT :lim
        """, {"ts": not_seen_since, "lim": limit}).fetchall()


def mark_listing_sold(
    listing_id: str,
    sold_at: str,
    time_to_sell_hours: float,
    sell_speed_z: Optional[float],
) -> None:
    with _conn() as conn:
        conn.execute("""
            UPDATE listings
            SET sold_at=?, time_to_sell_hours=?, sell_speed_z=?
            WHERE id=?
        """, (sold_at, time_to_sell_hours, sell_speed_z, listing_id))


def get_sell_times_in_window(cutoff_iso: str) -> List[Tuple[float, str]]:
    """
    Return (time_to_sell_hours, sold_at) for all listings sold after cutoff.
    """
    with _conn() as conn:
        rows = conn.execute("""
            SELECT time_to_sell_hours, sold_at
            FROM listings
            WHERE sold_at IS NOT NULL
              AND time_to_sell_hours IS NOT NULL
              AND sold_at >= ?
            ORDER BY sold_at ASC
        """, (cutoff_iso,)).fetchall()
        return [(float(r["time_to_sell_hours"]), r["sold_at"]) for r in rows]


def get_recent_sold_listings(limit: int = 20) -> List[sqlite3.Row]:
    with _conn() as conn:
        return conn.execute("""
            SELECT * FROM listings
            WHERE sold_at IS NOT NULL
            ORDER BY sold_at DESC
            LIMIT ?
        """, (limit,)).fetchall()
