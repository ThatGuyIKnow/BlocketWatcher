#!/usr/bin/env python3
"""
BlocketWatcher — entry point.

Usage:
  python main.py                     # continuous polling (5-min interval)
  python main.py --once              # single poll then exit
  python main.py --interval 120      # poll every 2 minutes
  python main.py --pages 5           # fetch 5 pages per poll
  python main.py --query "gaming pc" # different search term
  python main.py --inspect           # dump raw API response and exit
  python main.py --stats             # print component price estimates and top deals
"""

import argparse
import json
import sys

from rich.console import Console
from rich.table import Table
from rich import box

console = Console()


def cmd_run(args: argparse.Namespace) -> None:
    from blocket_watcher.scraper import run
    run(
        poll_interval=args.interval,
        pages=args.pages,
        query=args.query,
        verbose=args.verbose,
        once=args.once,
        no_description=getattr(args, "no_description", False),
    )


def cmd_inspect(args: argparse.Namespace) -> None:
    """Dump raw API response to understand the data structure."""
    from blocket_api import BlocketAPI, Category, SortOrder
    api = BlocketAPI()
    console.print("[bold]Fetching one page to inspect response structure…[/bold]\n")
    try:
        resp = api.search(args.query, page=1, sort_order=SortOrder.PUBLISHED_DESC,
                          category=Category.ELEKTRONIK_OCH_VITVAROR)
    except Exception as exc:
        console.print(f"[red]Error: {exc}[/red]")
        sys.exit(1)

    console.print("[bold]Top-level keys:[/bold]", list(resp.keys()))

    # Find the ads list
    ads = None
    for key in ("data", "ads", "items", "results"):
        if key in resp and isinstance(resp[key], list):
            ads = resp[key]
            console.print(f"[bold]Ads list found under key:[/bold] '{key}'")
            break

    if ads:
        console.print(f"[bold]Number of ads:[/bold] {len(ads)}")
        if ads:
            console.print(f"\n[bold]First ad keys:[/bold] {list(ads[0].keys())}")
            console.print("\n[bold]First ad (full JSON):[/bold]")
            console.print(json.dumps(ads[0], indent=2, ensure_ascii=False, default=str))
    else:
        console.print("[yellow]No ads list found. Full response:[/yellow]")
        console.print(json.dumps(resp, indent=2, ensure_ascii=False, default=str))


def cmd_stats(args: argparse.Namespace) -> None:
    """Print current component price estimates and best deals from DB."""
    from blocket_watcher.database import init_db, get_best_deals, get_listing_count, get_all_component_data
    from blocket_watcher.components_db import COMPONENT_BY_ID, ComponentCategory
    from blocket_watcher.stats_tracker import CREDIBILITY_K

    init_db()
    db_data = get_all_component_data()   # {id: (ema_price, sample_count)}

    for cat in ComponentCategory:
        tbl = Table(
            title=f"{cat.value} — Price Estimates (SEK)",
            box=box.SIMPLE_HEAVY,
            show_header=True,
            header_style="bold magenta",
        )
        tbl.add_column("Component",      style="white")
        tbl.add_column("Eff. Price",     justify="right", style="yellow")
        tbl.add_column("EMA",            justify="right", style="dim")
        tbl.add_column("Seed",           justify="right", style="dim")
        tbl.add_column("Samples",        justify="right")
        tbl.add_column("Credibility",    justify="right", style="cyan")

        comps = [c for c in COMPONENT_BY_ID.values() if c.category == cat]
        comps.sort(key=lambda c: -c.base_price)

        for comp in comps:
            ema, n = db_data.get(comp.id, (comp.base_price, 0))
            Z = n / (n + CREDIBILITY_K)
            eff = Z * ema + (1 - Z) * comp.base_price
            cred_color = "green" if Z >= 0.5 else "yellow" if Z >= 0.2 else "red"
            tbl.add_row(
                comp.name,
                f"{eff:,.0f}",
                f"{ema:,.0f}",
                f"{comp.base_price:,.0f}",
                str(n),
                f"[{cred_color}]{Z:.0%}[/{cred_color}]",
            )
        console.print(tbl)
        console.print()

    # Sell speed summary
    from blocket_watcher.sell_speed import SellSpeedTracker, LONG_DAYS, SHORT_DAYS
    from blocket_watcher.database import get_recent_sold_listings

    speed_tracker = SellSpeedTracker()
    ctx = speed_tracker.seasonal_context()

    sold_rows = get_recent_sold_listings(limit=15)
    if sold_rows:
        console.print("[bold]Sell Speed — Recent Confirmed Sales[/bold]")
        if ctx:
            console.print(f"  [italic]{ctx}[/italic]")

        stbl = Table(box=box.SIMPLE_HEAVY, header_style="bold cyan")
        stbl.add_column("Title")
        stbl.add_column("Price", justify="right", style="cyan")
        stbl.add_column("Time to sell", justify="right", style="yellow")
        stbl.add_column("z-score", justify="right")
        stbl.add_column("Label", style="dim")
        for row in sold_rows:
            h = row["time_to_sell_hours"]
            h_str = (f"{h:.1f}h" if h is not None and h < 48
                     else f"{h/24:.1f}d" if h is not None else "N/A")
            z = row["sell_speed_z"]
            z_str  = f"{z:+.2f}" if z is not None else "N/A"
            score  = speed_tracker.score(h) if h is not None else None
            label  = score.label if score else "N/A"
            stbl.add_row(
                (row["title"] or "")[:45],
                f"{row['price_sek']:,.0f} kr" if row["price_sek"] else "N/A",
                h_str,
                z_str,
                label,
            )
        console.print(stbl)
        console.print()

    # Top deals
    deals = get_best_deals(limit=10)
    if deals:
        console.print("[bold]Top Deals (lowest price ratio)[/bold]")
        dtbl = Table(box=box.SIMPLE_HEAVY, header_style="bold green")
        dtbl.add_column("Title")
        dtbl.add_column("Actual",    justify="right", style="cyan")
        dtbl.add_column("Estimated", justify="right", style="yellow")
        dtbl.add_column("Ratio",     justify="right", style="bright_green")
        dtbl.add_column("Sold in",   justify="right")
        dtbl.add_column("Speed z",   justify="right")
        for row in deals:
            h = row["time_to_sell_hours"]
            h_str = (f"{h:.1f}h" if h is not None and h < 48
                     else f"{h/24:.1f}d" if h is not None else "—")
            z = row["sell_speed_z"]
            z_str = f"{z:+.2f}" if z is not None else "—"
            dtbl.add_row(
                (row["title"] or "")[:45],
                f"{row['price_sek']:,.0f} kr" if row["price_sek"] else "N/A",
                f"{row['estimated_price']:,.0f} kr" if row["estimated_price"] else "N/A",
                f"{row['deal_ratio']:.2f}",
                h_str,
                z_str,
            )
        console.print(dtbl)

    console.print(f"\n[dim]Total listings in DB: {get_listing_count()}[/dim]")


def cmd_test_gotify(_args) -> None:
    """Send a test notification to verify Gotify config."""
    from blocket_watcher.config import settings
    from blocket_watcher.notifier import _send

    cfg = settings.gotify
    t   = settings.thresholds

    console.print("[bold]Gotify configuration[/bold]")
    console.print(f"  URL:    {cfg.url or '[dim]not set[/dim]'}")
    console.print(f"  Token:  {'*' * min(len(cfg.token), 8) + '…' if cfg.token else '[dim]not set[/dim]'}")
    console.print(f"  Enabled: {'[green]yes[/green]' if cfg.enabled else '[red]no[/red]'}")
    console.print()
    console.print("[bold]Alert thresholds[/bold]")
    console.print(f"  Price ratio       ≤ {t.price_ratio:.0%}  "
                  f"(notify when actual ≤ {t.price_ratio*100:.0f}% of estimate, "
                  f"i.e. ≥ {(1-t.price_ratio)*100:.0f}% discount)")
    console.print(f"  Min price conf    ≥ {t.min_price_credibility:.0%}")
    console.print(f"  Min listing price ≥ {t.min_price_sek:,.0f} kr")
    console.print(f"  Sell-speed z      ≥ {t.sell_speed_z:+.1f}")
    console.print(f"  Min speed conf    ≥ {t.min_speed_credibility:.0%}")
    console.print(f"  Combined-only:     {t.combined_only}")
    console.print()

    if not cfg.enabled:
        console.print("[yellow]Gotify is disabled — set url and token in settings.toml[/yellow]")
        return

    console.print("Sending test notification…")
    ok = _send(
        title    = "BlocketWatcher test",
        message  = "If you see this, Gotify is configured correctly.",
        priority = cfg.priority_normal,
    )
    if ok:
        console.print("[green]Test notification sent successfully.[/green]")
    else:
        console.print("[red]Failed to send — check URL/token and that your Gotify server is reachable.[/red]")


def main() -> None:
    from blocket_watcher.config import settings as cfg

    parser = argparse.ArgumentParser(
        prog="blocket_watcher",
        description="Monitor Blocket for computer deals",
    )
    sub = parser.add_subparsers(dest="cmd")

    run_p = sub.add_parser("run", help="Start the watcher (default)")
    run_p.add_argument("--interval", type=int, default=cfg.poll.interval_seconds,
                       help="Poll interval in seconds (env: POLL_INTERVAL_SECONDS)")
    run_p.add_argument("--pages",    type=int, default=cfg.poll.pages,
                       help="Pages per poll (env: POLL_PAGES)")
    run_p.add_argument("--query",    default=cfg.poll.query,
                       help="Search query (env: SEARCH_QUERY)")
    run_p.add_argument("--once",           action="store_true",   help="Single poll then exit")
    run_p.add_argument("--no-description", action="store_true",   help="Skip per-ad description fetch (faster)")
    run_p.add_argument("--verbose",        action="store_true")

    ins_p = sub.add_parser("inspect", help="Dump raw API response")
    ins_p.add_argument("--query", default="dator")

    sub.add_parser("stats",        help="Print component estimates, sell speed, and top deals")
    sub.add_parser("test-gotify",  help="Verify Gotify settings and send a test notification")

    # Allow bare `python main.py` to mean `python main.py run`
    args = parser.parse_args()
    if args.cmd is None:
        args = parser.parse_args(["run"])

    if args.cmd == "inspect":
        cmd_inspect(args)
    elif args.cmd == "stats":
        cmd_stats(args)
    elif args.cmd == "test-gotify":
        cmd_test_gotify(args)
    else:
        try:
            cmd_run(args)
        except KeyboardInterrupt:
            console.print("\n[dim]Stopped.[/dim]")


if __name__ == "__main__":
    main()
