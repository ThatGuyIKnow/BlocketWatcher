"""
Gotify notification client and alert-decision logic.

Two alert types:
  • price_alert   — fired when a NEW listing has price ≤ threshold % of estimate
  • speed_alert   — fired when a listing is CONFIRMED SOLD faster than threshold z-score

Both check credibility before firing so seed-only estimates don't spam the user.
"""

from __future__ import annotations

from typing import List, Optional

import httpx
from rich.console import Console

from .config import settings
from .sell_speed import SellSpeedScore
from .nlp_matcher import ComponentMatch

console = Console()


# ---------------------------------------------------------------------------
# Low-level Gotify send
# ---------------------------------------------------------------------------

def _send(title: str, message: str, priority: int) -> bool:
    """
    POST a message to Gotify.  Returns True on success.
    Silently returns False (with a console warning) on any error.
    """
    cfg = settings.gotify
    if not cfg.enabled:
        return False

    url = cfg.url.rstrip("/") + "/message"
    try:
        resp = httpx.post(
            url,
            headers={"Authorization": f"Bearer {cfg.token}"},
            json={"title": title, "message": message, "priority": priority},
            timeout=10,
        )
        resp.raise_for_status()
        return True
    except httpx.HTTPStatusError as exc:
        console.print(f"[yellow]Gotify HTTP {exc.response.status_code}: {exc.response.text[:120]}[/yellow]")
    except Exception as exc:
        console.print(f"[yellow]Gotify send failed: {exc}[/yellow]")
    return False


# ---------------------------------------------------------------------------
# Alert logic
# ---------------------------------------------------------------------------

def maybe_price_alert(
    title: str,
    price: float,
    url: str,
    location: str,
    estimated: float,
    deal_ratio: float,
    confidence: float,
    matches: List[ComponentMatch],
) -> bool:
    """
    Fire a Gotify price alert if thresholds are met.
    Returns True if a notification was sent.
    """
    t = settings.thresholds
    cfg = settings.gotify

    if not cfg.enabled:
        return False
    if t.combined_only:
        return False  # wait for the combined check after sell confirmation
    if price < t.min_price_sek:
        return False
    if deal_ratio > t.price_ratio:
        return False
    if confidence < t.min_price_credibility:
        return False

    discount_pct = round((1 - deal_ratio) * 100)
    components_str = ", ".join(m.component.name for m in matches) or "unknown components"

    msg_lines = [
        f"Price: {price:,.0f} kr  (est. {estimated:,.0f} kr — {discount_pct}% below estimate)",
        f"Components: {components_str}",
        f"Confidence: {confidence:.0%}  |  Location: {location}",
        url,
    ]

    notif_title = f"Deal: {title[:60]}"
    return _send(notif_title, "\n".join(msg_lines), priority=cfg.priority_deal)


def maybe_speed_alert(
    title: str,
    price: Optional[float],
    url: str,
    speed: SellSpeedScore,
) -> bool:
    """
    Fire a Gotify sell-speed alert if thresholds are met.
    Returns True if a notification was sent.
    """
    t = settings.thresholds
    cfg = settings.gotify

    if not cfg.enabled:
        return False
    if t.combined_only:
        return False
    if speed.z_score < t.sell_speed_z:
        return False
    if speed.credibility < t.min_speed_credibility:
        return False

    h = speed.hours
    h_str = f"{h:.1f}h" if h < 48 else f"{h/24:.1f}d"
    avg_str = (f"{speed.long_avg_hours:.1f}h" if speed.long_avg_hours < 48
               else f"{speed.long_avg_hours/24:.1f}d")

    msg_lines = [
        f"Sold in {h_str} (90-day avg: {avg_str}, z = {speed.z_score:+.2f})",
        f"{speed.label}",
    ]
    if speed.seasonal_note:
        msg_lines.append(speed.seasonal_note)
    if price:
        msg_lines.append(f"Was listed at: {price:,.0f} kr")
    msg_lines.append(url)

    notif_title = f"Fast sale: {title[:55]}"
    return _send(notif_title, "\n".join(msg_lines), priority=cfg.priority_normal)


def maybe_combined_alert(
    title: str,
    price: float,
    url: str,
    location: str,
    estimated: float,
    deal_ratio: float,
    price_confidence: float,
    matches: List[ComponentMatch],
    speed: SellSpeedScore,
) -> bool:
    """
    Fire when BOTH price AND sell-speed thresholds are met (used when
    combined_only = true in settings).
    """
    t = settings.thresholds
    cfg = settings.gotify

    if not cfg.enabled:
        return False
    if deal_ratio > t.price_ratio:
        return False
    if speed.z_score < t.sell_speed_z:
        return False
    if price_confidence < t.min_price_credibility:
        return False
    if speed.credibility < t.min_speed_credibility:
        return False
    if price < t.min_price_sek:
        return False

    discount_pct = round((1 - deal_ratio) * 100)
    h = speed.hours
    h_str = f"{h:.1f}h" if h < 48 else f"{h/24:.1f}d"
    components_str = ", ".join(m.component.name for m in matches) or "?"

    msg_lines = [
        f"Price: {price:,.0f} kr  ({discount_pct}% below est. {estimated:,.0f} kr)",
        f"Sold in: {h_str}  (z = {speed.z_score:+.2f} — {speed.label})",
        f"Components: {components_str}",
        f"Location: {location}",
        url,
    ]

    notif_title = f"Hot deal: {title[:55]}"
    return _send(notif_title, "\n".join(msg_lines), priority=cfg.priority_deal)
