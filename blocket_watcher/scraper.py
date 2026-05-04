"""
Blocket polling loop.

Calls BlocketAPI.search("dator") on a configurable interval, processes new
listings (including a per-ad detail fetch for the description), and logs
results via Rich.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box

from blocket_api import BlocketAPI, Category, SortOrder
from blocket_api.ad_parser import RecommerceAd

from .database import (
    init_db,
    listing_exists,
    save_listing,
    save_listing_components,
    get_listing_count,
    get_best_deals,
    bulk_update_last_seen,
    get_active_listings_for_check,
    mark_listing_sold,
)
from .nlp_matcher import extract_components
from .stats_tracker import StatsTracker
from .sell_speed import SellSpeedTracker, SellSpeedScore
from .notifier import maybe_price_alert, maybe_speed_alert, maybe_combined_alert
from .config import settings

console = Console()


# ---------------------------------------------------------------------------
# Parse search-result ad dicts (from resp['docs'])
# ---------------------------------------------------------------------------

def _extract_ads(response: Dict[str, Any]) -> List[Dict[str, Any]]:
    return response.get("docs", [])


def _ad_id(ad: Dict[str, Any]) -> Optional[str]:
    # Prefer string 'id'; 'ad_id' is also present as int
    val = ad.get("id") or ad.get("ad_id")
    return str(val) if val is not None else None


def _parse_search_price(ad: Dict[str, Any]) -> Optional[float]:
    price = ad.get("price")
    if isinstance(price, dict):
        amt = price.get("amount")
        if amt is not None:
            return float(amt)
    if isinstance(price, (int, float)):
        return float(price)
    return None


def _ad_url(ad: Dict[str, Any]) -> str:
    url = ad.get("canonical_url") or ad.get("ad_link") or ""
    if url:
        return url
    ad_id = _ad_id(ad)
    return f"https://www.blocket.se/recommerce/forsale/item/{ad_id}" if ad_id else ""


def _ad_location(ad: Dict[str, Any]) -> str:
    loc = ad.get("location", "")
    return str(loc) if loc else ""


def _ad_timestamp_ms(ad: Dict[str, Any]) -> str:
    ts = ad.get("timestamp")
    if ts:
        try:
            dt = datetime.fromtimestamp(int(ts) / 1000, tz=timezone.utc)
            return dt.isoformat()
        except (ValueError, OSError):
            pass
    return datetime.utcnow().isoformat()


# ---------------------------------------------------------------------------
# Fetch full ad description via get_ad()
# ---------------------------------------------------------------------------

def _fetch_ad_data(ad_id: str) -> Optional[dict]:
    """Fetch and return itemData for a single ad; None on failure."""
    try:
        api = BlocketAPI()
        recommerce_ad = RecommerceAd(id=int(ad_id))
        data = api.get_ad(recommerce_ad)
        return (
            data
            .get("loaderData", {})
            .get("item-recommerce", {})
            .get("itemData", {})
        )
    except Exception as exc:
        console.print(f"[dim]Could not fetch ad {ad_id}: {exc}[/dim]")
        return None


def _fetch_description(ad_id: str) -> str:
    item_data = _fetch_ad_data(ad_id)
    if not item_data:
        return ""
    desc = item_data.get("description", "")
    return str(desc).strip() if desc else ""


def _check_inactive(ad_id: str) -> Optional[bool]:
    """Returns True if the ad is inactive (sold/removed), False if still active, None on error."""
    item_data = _fetch_ad_data(ad_id)
    if item_data is None:
        return None
    return bool(item_data.get("meta", {}).get("isInactive", False))


# ---------------------------------------------------------------------------
# Single listing processor
# ---------------------------------------------------------------------------

def process_listing(
    ad: Dict[str, Any],
    tracker: StatsTracker,
    fetch_description: bool = True,
    verbose: bool = False,
) -> None:
    ad_id = _ad_id(ad)
    if not ad_id:
        return
    if listing_exists(ad_id):
        return

    title = str(ad.get("heading", "") or "").strip()
    price = _parse_search_price(ad)
    url = _ad_url(ad)
    location = _ad_location(ad)
    listed_at = _ad_timestamp_ms(ad)

    description = ""
    if fetch_description:
        description = _fetch_description(ad_id)

    matches = extract_components(title, description)

    estimated: Optional[float] = None
    deal_ratio: Optional[float] = None
    confidence: Optional[float] = None
    if price and price > 0 and matches:
        estimated, deal_ratio, confidence = tracker.update_from_listing(matches, price)
    elif matches:
        listing_est = tracker.estimate_listing(matches)
        if listing_est:
            estimated, confidence = listing_est.total, listing_est.confidence

    component_ids = [m.component.id for m in matches]
    save_listing(
        ad_id, title, description, price, url, location, listed_at,
        estimated, deal_ratio, component_ids,
    )
    save_listing_components(
        ad_id,
        [(m.component.id, m.confidence, m.match_method, m.matched_text)
         for m in matches],
    )

    _print_listing(title, price, url, location, matches, estimated, deal_ratio, confidence, tracker)

    # Gotify price alert
    if (price and estimated and deal_ratio is not None and confidence is not None
            and not settings.thresholds.combined_only):
        sent = maybe_price_alert(
            title, price, url, location,
            estimated, deal_ratio, confidence, matches,
        )
        if sent:
            console.print("[dim]  → Gotify price alert sent[/dim]")


# ---------------------------------------------------------------------------
# Rich output
# ---------------------------------------------------------------------------

def _print_listing(
    title: str,
    price: Optional[float],
    url: str,
    location: str,
    matches,
    estimated: Optional[float],
    deal_ratio: Optional[float],
    confidence: Optional[float],
    tracker: StatsTracker,
) -> None:
    deal = tracker.deal_label(deal_ratio, confidence)

    if deal_ratio is not None and deal_ratio <= 0.70:
        border = "bright_green"
    elif deal_ratio is not None and deal_ratio <= 0.85:
        border = "green"
    elif deal_ratio is not None and deal_ratio >= 1.40:
        border = "red"
    else:
        border = "blue"

    price_str = f"{price:,.0f} kr" if price else "N/A"
    est_str   = f"{estimated:,.0f} kr" if estimated else "N/A"
    conf_str  = f"  conf {confidence:.0%}" if confidence is not None else ""

    ratio_str = ""
    if deal_ratio is not None:
        ratio_str = f"  |  ratio {deal_ratio:.2f}{conf_str}  [{deal}]"

    header = f"[bold]{title[:80]}[/bold]\n"
    header += f"[dim]{location}[/dim]  {url}\n"
    header += f"Price: [cyan]{price_str}[/cyan]  |  Est: [yellow]{est_str}[/yellow]{ratio_str}"

    if matches:
        tbl = Table(box=box.SIMPLE_HEAVY, show_header=True,
                    header_style="bold magenta", padding=(0, 1))
        tbl.add_column("Component", style="white")
        tbl.add_column("Cat", style="dim")
        tbl.add_column("Eff. Value", justify="right", style="yellow")
        tbl.add_column("Credibility", justify="right", style="cyan")
        tbl.add_column("Samples", justify="right", style="dim")
        tbl.add_column("NLP conf", justify="right")
        tbl.add_column("Method", style="dim")

        for m in matches:
            ce = tracker.component_estimate(m.component.id)
            tbl.add_row(
                m.component.name,
                m.component.category.value,
                f"{ce.effective_price:,.0f} kr",
                f"{ce.credibility:.0%}",
                str(ce.samples),
                f"{m.confidence:.0%}",
                m.match_method,
            )

        console.print(Panel(header, border_style=border))
        console.print(tbl)
    else:
        console.print(Panel(
            header + "\n[dim]No components identified[/dim]",
            border_style="dim",
        ))

    console.print()


def _print_sold(row, speed: SellSpeedScore) -> None:
    """Print a notification when a listing is confirmed sold."""
    title = (row["title"] or "")[:70]
    price_str = f"{row['price_sek']:,.0f} kr" if row["price_sek"] else "N/A"
    hours = speed.hours
    h_str = f"{hours:.1f}h" if hours < 48 else f"{hours/24:.1f}d"

    # Colour based on z-score
    if speed.z_score > 2.0:
        colour = "bright_green"
    elif speed.z_score > 1.0:
        colour = "green"
    elif speed.z_score < -2.0:
        colour = "red"
    else:
        colour = "dim"

    lines = [
        f"[bold]SOLD:[/bold] {title}",
        f"Price: [cyan]{price_str}[/cyan]  |  Sold in: [yellow]{h_str}[/yellow]"
        f"  |  z = {speed.z_score:+.2f}  [{speed.label}]",
    ]
    if speed.long_samples >= 2:
        avg_str = (f"{speed.long_avg_hours:.1f}h"
                   if speed.long_avg_hours < 48
                   else f"{speed.long_avg_hours/24:.1f}d")
        lines.append(
            f"[dim]90-day avg: {avg_str}  |  "
            f"credibility: {speed.credibility:.0%}  |  "
            f"samples: {speed.long_samples}[/dim]"
        )
    if speed.seasonal_note:
        lines.append(f"[italic dim]{speed.seasonal_note}[/italic dim]")

    console.print(Panel("\n".join(lines), border_style=colour))
    console.print()


# ---------------------------------------------------------------------------
# Sold-listing check
# ---------------------------------------------------------------------------

def _check_sold_listings(
    speed_tracker: SellSpeedTracker,
    poll_interval_s: int,
    max_check: int = 30,
) -> int:
    """
    Find listings not seen for ≥ 2 poll cycles, verify via get_ad(), and
    mark confirmed-inactive ones as sold.  Returns the number of sold confirmations.
    """
    from datetime import datetime, timedelta, timezone

    threshold_s = max(2 * poll_interval_s, 3600)
    cutoff = (
        datetime.now(timezone.utc) - timedelta(seconds=threshold_s)
    ).isoformat()

    stale = get_active_listings_for_check(cutoff, limit=max_check)
    if not stale:
        return 0

    sold_count = 0
    for row in stale:
        inactive = _check_inactive(row["id"])
        if inactive is None:
            continue  # network error — skip
        if not inactive:
            # Still active; bump last_seen_at so we don't keep re-checking
            bulk_update_last_seen([row["id"]], datetime.now(timezone.utc).isoformat())
            continue

        # Confirmed sold
        now_utc = datetime.now(timezone.utc)
        sold_at_iso = now_utc.isoformat()

        # Compute time to sell from the listing's original posted timestamp
        listed_iso = row["listed_at"] or row["first_seen"]
        try:
            listed_dt = datetime.fromisoformat(listed_iso)
            if listed_dt.tzinfo is None:
                listed_dt = listed_dt.replace(tzinfo=timezone.utc)
            hours = (now_utc - listed_dt).total_seconds() / 3600
        except (TypeError, ValueError):
            hours = 0.0

        score = speed_tracker.score(hours)
        mark_listing_sold(row["id"], sold_at_iso, hours, score.z_score)
        speed_tracker.add_sold(hours, now_utc)

        _print_sold(row, score)

        price    = row["price_sek"]
        url      = row["url"] or ""
        title_s  = row["title"] or ""

        if settings.thresholds.combined_only:
            # Need both price and speed data stored on the row
            deal_ratio = None
            estimated  = None
            price_conf = None
            # Re-read from DB to get deal_ratio / estimated_price
            from .database import _conn
            with _conn() as c:
                r2 = c.execute(
                    "SELECT deal_ratio, estimated_price FROM listings WHERE id=?",
                    (row["id"],),
                ).fetchone()
                if r2:
                    deal_ratio = r2["deal_ratio"]
                    estimated  = r2["estimated_price"]
            # We don't persist confidence; check NLP match data instead
            from .database import _conn as _c2
            with _c2() as c:
                n_comps = c.execute(
                    "SELECT COUNT(*) AS n FROM listing_components WHERE listing_id=?",
                    (row["id"],),
                ).fetchone()["n"]
            price_conf = 0.5 if n_comps > 0 else 0.0  # rough fallback

            if (deal_ratio is not None and estimated is not None
                    and price is not None):
                maybe_combined_alert(
                    title_s, price, url, row["location"] or "",
                    estimated, deal_ratio, price_conf, [], score,
                )
        else:
            sent = maybe_speed_alert(title_s, price, url, score)
            if sent:
                console.print("[dim]  → Gotify speed alert sent[/dim]")

        sold_count += 1

    return sold_count


# ---------------------------------------------------------------------------
# Poll loop
# ---------------------------------------------------------------------------

def run(
    poll_interval: int = 300,
    pages: int = 3,
    query: str = "dator",
    verbose: bool = False,
    once: bool = False,
    no_description: bool = False,
    max_sold_check: int = 30,
) -> None:
    init_db()
    tracker = StatsTracker()
    speed_tracker = SellSpeedTracker()
    api = BlocketAPI()

    ctx = speed_tracker.seasonal_context()

    console.rule("[bold blue]BlocketWatcher started")
    console.print(
        f"  Query: [cyan]{query}[/cyan]  |  "
        f"Pages: [cyan]{pages}[/cyan]  |  "
        f"Interval: [cyan]{poll_interval}s[/cyan]  |  "
        f"Fetch descriptions: [cyan]{not no_description}[/cyan]"
    )
    if ctx:
        console.print(f"  Sell speed: [italic]{ctx}[/italic]")
    console.print(f"  DB: [dim]{get_listing_count()} listings already stored[/dim]\n")

    iteration = 0
    while True:
        iteration += 1
        now_str = datetime.now().strftime("%H:%M:%S")
        console.rule(f"[dim]Poll #{iteration} at {now_str}")

        seen_ids: List[str] = []
        new_count = 0

        for page in range(1, pages + 1):
            try:
                resp = api.search(
                    query,
                    page=page,
                    sort_order=SortOrder.PUBLISHED_DESC,
                    category=Category.ELEKTRONIK_OCH_VITVAROR,
                )
            except Exception as exc:
                console.print(f"[red]API error on page {page}: {exc}[/red]")
                continue

            ads = _extract_ads(resp)
            if not ads:
                break

            for ad in ads:
                ad_id = _ad_id(ad)
                if not ad_id:
                    continue
                seen_ids.append(ad_id)
                if not listing_exists(ad_id):
                    process_listing(
                        ad, tracker,
                        fetch_description=not no_description,
                        verbose=verbose,
                    )
                    new_count += 1

        # Update last_seen_at for all listings that appeared in this poll
        if seen_ids:
            now_iso = datetime.now(timezone.utc).isoformat()
            bulk_update_last_seen(seen_ids, now_iso)

        # Check whether any previously-seen listings have been sold
        sold_count = _check_sold_listings(speed_tracker, poll_interval, max_sold_check)

        if new_count == 0 and sold_count == 0:
            console.print("[dim]No new or sold listings found.[/dim]\n")

        if once:
            break

        console.print(f"[dim]Sleeping {poll_interval}s…[/dim]\n")
        time.sleep(poll_interval)

        console.print(f"[dim]Sleeping {poll_interval}s…[/dim]\n")
        time.sleep(poll_interval)
