"""
Tests for the NLP component matcher.
Run with: python test_nlp.py
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from rich.console import Console
from rich.table import Table
from rich import box

console = Console()


@dataclass
class Case:
    description: str
    title: str
    body: str
    expected_ids: List[str]    # component IDs we must find
    forbidden_ids: List[str]   # component IDs that must NOT appear
    price: Optional[float] = None


CASES: List[Case] = [
    # --- Normal well-formatted listings ---
    Case(
        description="Clean listing with RTX 3080, i7-12700K, 32GB DDR4, 1TB NVMe",
        title="Gaming PC till salu",
        body="Säljer min gaming-dator. NVIDIA RTX 3080, Intel Core i7-12700K, 32GB DDR4 RAM, 1TB NVMe SSD.",
        expected_ids=["gpu_rtx_3080", "cpu_i7_12700k", "ram_32gb_ddr4", "ssd_nvme_1tb"],
        forbidden_ids=["gpu_rtx_3070", "gpu_rtx_4080"],
        price=18000,
    ),
    Case(
        description="AMD build",
        title="Kraftfull dator Ryzen 7 5800X",
        body="Ryzen 7 5800X, RX 6700 XT, 16GB DDR4, 512GB SSD",
        expected_ids=["cpu_r7_5800x", "gpu_rx_6700xt", "ram_16gb_ddr4", "ssd_sata_512"],
        forbidden_ids=[],
        price=12000,
    ),
    # --- Typos and no-spaces ---
    Case(
        description="No spaces in model numbers (rtx3090, i912900k)",
        title="Speldator",
        body="rtx3090 grafikkort, prossesor i9-12900k, 32gb ram ddr5, 2tb nvme",
        expected_ids=["gpu_rtx_3090", "cpu_i9_12900k", "ram_32gb_ddr5", "ssd_nvme_2tb"],
        forbidden_ids=[],
        price=25000,
    ),
    Case(
        description="Swedish spellings, 'grfikkort', 'minne'",
        title="Snabb spelator",
        body="grfikkort rtx 3070 ti, prossesor i7 13700k, 16 gb ddr4 minne, 1tb ssd",
        expected_ids=["gpu_rtx_3070ti", "cpu_i7_13700k", "ram_16gb_ddr4", "ssd_sata_1tb"],
        forbidden_ids=["gpu_rtx_3070"],
        price=14000,
    ),
    Case(
        description="AMD Ryzen abbreviations (r5 5600x)",
        title="Budget gaming PC",
        body="r5 5600x cpu, rx 6600 xt gpu, 16gb ram, 512 nvme",
        expected_ids=["cpu_r5_5600x", "gpu_rx_6600xt", "ram_16gb"],
        forbidden_ids=["cpu_r5_5600"],
        price=8000,
    ),
    Case(
        description="High-end build RTX 4090 + i9-14900K",
        title="Extremt kraftfull PC",
        body="RTX 4090, Core i9-14900K, 64GB DDR5, 2TB NVMe SSD",
        expected_ids=["gpu_rtx_4090", "cpu_i9_14900k", "ram_64gb_ddr5", "ssd_nvme_2tb"],
        forbidden_ids=[],
        price=50000,
    ),
    Case(
        description="Old build GTX 1080 Ti + i7-9700K",
        title="Äldre gaming PC",
        body="GTX 1080 Ti, i7-9700K, 16GB DDR4, 1TB HDD",
        expected_ids=["gpu_gtx_1080ti", "cpu_i7_9700k", "ram_16gb_ddr4", "hdd_1tb"],
        forbidden_ids=["gpu_gtx_1080"],
        price=5000,
    ),
    Case(
        description="Compact text, no spaces around numbers",
        title="Dator säljes",
        body="rx6800xt 3700x 32gbram 1tbssd",
        expected_ids=["gpu_rx_6800xt", "cpu_r7_3700x"],
        forbidden_ids=[],
        price=10000,
    ),
    Case(
        description="Only storage mentioned",
        title="Enhet med lagring",
        body="Har 2TB HDD och 512GB SSD",
        expected_ids=["hdd_2tb", "ssd_sata_512"],
        forbidden_ids=[],
        price=500,
    ),
    Case(
        description="Misspelled 'Ryzen' as 'Ryzen5'",
        title="Budget dator",
        body="Ryzen5 5600 processor, 16gb ddr4 minne, gtx1660 super grafikkort, 256gb ssd",
        expected_ids=["cpu_r5_5600", "ram_16gb_ddr4", "gpu_gtx_1660s", "ssd_sata_256"],
        forbidden_ids=[],
        price=6000,
    ),
]


def run_tests() -> None:
    from blocket_watcher.nlp_matcher import extract_components
    from blocket_watcher.stats_tracker import StatsTracker
    from blocket_watcher.database import init_db

    init_db()
    tracker = StatsTracker()

    total = 0
    passed = 0

    for case in CASES:
        total += 1
        matches = extract_components(case.title, case.body)
        found_ids = {m.component.id for m in matches}

        missing   = [i for i in case.expected_ids if i not in found_ids]
        wrongly   = [i for i in case.forbidden_ids if i in found_ids]
        ok = not missing and not wrongly

        if ok:
            passed += 1

        # Compute price estimate
        estimated = tracker.estimate_listing_price(matches)
        if case.price and estimated:
            ratio = case.price / estimated
            deal = tracker.deal_label(ratio)
        else:
            ratio = None
            deal = "N/A"

        status = "[bold green]PASS[/bold green]" if ok else "[bold red]FAIL[/bold red]"
        console.print(f"\n{status}  {case.description}")

        tbl = Table(box=box.SIMPLE_HEAVY, show_header=True,
                    header_style="bold magenta", padding=(0, 1))
        tbl.add_column("Component", style="white")
        tbl.add_column("Category", style="dim")
        tbl.add_column("Confidence", justify="right")
        tbl.add_column("Method", style="dim")
        tbl.add_column("Matched", style="dim")
        tbl.add_column("Est. Value", justify="right", style="yellow")

        for m in sorted(matches, key=lambda x: x.component.category.value):
            mark = "[green]✓[/green]" if m.component.id in case.expected_ids else (
                   "[red]![/red]" if m.component.id in case.forbidden_ids else " ")
            tbl.add_row(
                f"{mark} {m.component.name}",
                m.component.category.value,
                f"{m.confidence:.0%}",
                m.match_method,
                m.matched_text[:30],
                f"{tracker.get_price(m.component.id):,.0f} kr",
            )
        console.print(tbl)

        if estimated:
            price_str = f"{case.price:,.0f} kr" if case.price else "N/A"
            ratio_str = f"{ratio:.2f}" if ratio else "N/A"
            console.print(
                f"  Price: [cyan]{price_str}[/cyan]  "
                f"Est: [yellow]{estimated:,.0f} kr[/yellow]  "
                f"Ratio: {ratio_str}  [{deal}]"
            )

        if missing:
            console.print(f"  [red]Missing:   {missing}[/red]")
        if wrongly:
            console.print(f"  [red]Wrongly found: {wrongly}[/red]")

    console.rule()
    colour = "green" if passed == total else "yellow"
    console.print(f"[{colour}]{passed}/{total} tests passed[/{colour}]")


if __name__ == "__main__":
    run_tests()
