"""
NLP component extraction from free-form listing text.

Strategy (in priority order):
  1. Regex patterns  — high-confidence model-number detection
  2. Alias exact match — normalised substring search
  3. Fuzzy match (rapidfuzz) — catches typos and missing spaces

RAM/Storage have a dedicated capacity+type regex that runs before everything
else and produces generic capacity-based component IDs (e.g. ram_16gb_ddr4).

The matcher deduplicates by category so at most ONE GPU / CPU / each
storage+RAM tier can be returned per listing.  When multiple candidates
match, the one with the highest confidence wins.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from rapidfuzz import fuzz

from .components_db import ALL_COMPONENTS, COMPONENT_BY_ID, Component, ComponentCategory

# ---------------------------------------------------------------------------
# Text normalisation
# ---------------------------------------------------------------------------

def _normalise(text: str) -> str:
    """Lowercase, strip accents, collapse whitespace, keep alphanumerics + dot."""
    text = text.lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    # replace common separators with spaces, but keep "." for m.2
    text = re.sub(r"[_\-/\\|,;:!?()[\]{}'\"]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _compact(text: str) -> str:
    """Remove ALL whitespace — used to match 'rtx3080' style."""
    return re.sub(r"\s+", "", text)


# ---------------------------------------------------------------------------
# Match result
# ---------------------------------------------------------------------------

@dataclass
class ComponentMatch:
    component: Component
    confidence: float          # 0.0–1.0
    matched_text: str          # snippet that triggered the match
    match_method: str          # "regex" | "alias" | "fuzzy"


# ---------------------------------------------------------------------------
# RAM and Storage capacity extraction (runs first, highest priority)
# ---------------------------------------------------------------------------

# Matches patterns like "16GB DDR4", "32 gb ddr5", "1TB NVMe", "512GB SSD", "2TB HDD"
_CAPACITY_PATTERNS: List[Tuple[str, str]] = [
    # NVMe / M.2 — check before generic SSD
    (r"\b(\d+)\s*(tb|gb)\s*(?:nvme|m\.?2)\b",  "nvme"),
    (r"\b(\d+)\s*(tb|gb)\s*ssd\b",              "ssd"),
    (r"\b(\d+)\s*(tb|gb)\s*hdd\b",              "hdd"),
    (r"\b(\d+)\s*(tb|gb)\s*ddr([45])\b",                    "ddr"),
    # "32GB RAM DDR5" — DDR type after the word ram/minne
    (r"\b(\d+)\s*(gb)\s*(?:ram|minne)\s*ddr([45])\b",      "ddr"),
    # Generic RAM: "16GB RAM" or "16GB minne" (Swedish for memory)
    (r"\b(\d+)\s*(gb)\s*(?:ram|minne)\b",                   "ram_generic"),
]

# SEK-to-component-ID lookup maps for capacity-based components
def _resolve_storage_id(size_gb: int, kind: str) -> Optional[str]:
    if kind == "nvme":
        table = {256: "ssd_nvme_256", 512: "ssd_nvme_512",
                 1024: "ssd_nvme_1tb", 2048: "ssd_nvme_2tb", 4096: "ssd_nvme_4tb"}
    elif kind == "ssd":
        table = {256: "ssd_sata_256", 512: "ssd_sata_512",
                 1024: "ssd_sata_1tb", 2048: "ssd_sata_2tb", 4096: "ssd_sata_4tb"}
    elif kind == "hdd":
        table = {500: "hdd_500gb", 512: "hdd_500gb",
                 1024: "hdd_1tb", 2048: "hdd_2tb",
                 4096: "hdd_4tb", 8192: "hdd_8tb"}
    else:
        return None
    # Find closest
    keys = sorted(table.keys())
    for k in keys:
        if size_gb <= k * 1.1:
            return table[k]
    return table[keys[-1]]


def _resolve_ram_id(size_gb: int, ddr_gen: Optional[int]) -> Optional[str]:
    if ddr_gen == 5:
        table = {8: "ram_8gb_ddr5", 16: "ram_16gb_ddr5",
                 32: "ram_32gb_ddr5", 64: "ram_64gb_ddr5"}
    elif ddr_gen == 4:
        table = {8: "ram_8gb_ddr4", 16: "ram_16gb_ddr4",
                 32: "ram_32gb_ddr4", 64: "ram_64gb_ddr4"}
    else:
        table = {8: "ram_8gb", 16: "ram_16gb",
                 32: "ram_32gb", 64: "ram_64gb"}
    keys = sorted(table.keys())
    for k in keys:
        if size_gb <= k * 1.1:
            return table[k]
    return table[keys[-1]]


def _extract_capacity_components(norm_text: str) -> List[ComponentMatch]:
    results: List[ComponentMatch] = []
    seen_ids: set[str] = set()

    def _to_gb(amount: int, unit: str) -> int:
        return amount * 1024 if unit == "tb" else amount

    for pattern, kind in _CAPACITY_PATTERNS:
        for m in re.finditer(pattern, norm_text, re.IGNORECASE):
            amount = int(m.group(1))
            unit = m.group(2).lower()
            size_gb = _to_gb(amount, unit)

            if kind == "ddr":
                ddr_gen = int(m.group(3))
                comp_id = _resolve_ram_id(size_gb, ddr_gen)
            elif kind == "ram_generic":
                comp_id = _resolve_ram_id(size_gb, None)
            else:
                comp_id = _resolve_storage_id(size_gb, kind)

            if comp_id and comp_id not in seen_ids:
                comp = COMPONENT_BY_ID.get(comp_id)
                if comp:
                    results.append(ComponentMatch(
                        component=comp,
                        confidence=0.95,
                        matched_text=m.group(0),
                        match_method="capacity_regex",
                    ))
                    seen_ids.add(comp_id)

    return results


# ---------------------------------------------------------------------------
# Regex / alias / fuzzy matching for CPU & GPU
# ---------------------------------------------------------------------------

# Components we'll try regex + alias + fuzzy on (skip RAM/Storage — handled above)
_MATCH_COMPONENTS = [c for c in ALL_COMPONENTS
                     if c.category in (ComponentCategory.CPU, ComponentCategory.GPU)]

# Compile all regex patterns once
_COMPILED: List[Tuple[Component, List[re.Pattern]]] = [
    (c, [re.compile(p, re.IGNORECASE) for p in c.patterns])
    for c in _MATCH_COMPONENTS
]

FUZZY_THRESHOLD = 82  # rapidfuzz score 0–100; tune upward to reduce false positives


def _sliding_ngrams(tokens: List[str], n: int) -> List[str]:
    return [" ".join(tokens[i:i+n]) for i in range(len(tokens) - n + 1)]


def _match_cpu_gpu(norm_text: str, compact_text: str) -> List[ComponentMatch]:
    """
    Run regex → alias → fuzzy matching for CPU/GPU components.
    Returns at most one match per component (highest confidence).
    """
    candidate_map: Dict[str, ComponentMatch] = {}  # component_id → best match

    def _record(comp: Component, conf: float, text: str, method: str) -> None:
        existing = candidate_map.get(comp.id)
        if existing is None or conf > existing.confidence:
            candidate_map[comp.id] = ComponentMatch(comp, conf, text, method)

    # --- Pass 1: regex ---
    for comp, compiled_pats in _COMPILED:
        for pat in compiled_pats:
            m = pat.search(norm_text) or pat.search(compact_text)
            if m:
                _record(comp, 0.98, m.group(0), "regex")
                break  # one pattern match is enough

    # --- Pass 2: alias exact substring ---
    for comp in _MATCH_COMPONENTS:
        if comp.id in candidate_map:
            continue
        for alias in comp.aliases:
            if alias in norm_text or alias in compact_text:
                _record(comp, 0.90, alias, "alias")
                break

    # --- Pass 3: fuzzy over sliding ngrams ---
    tokens = norm_text.split()
    for comp in _MATCH_COMPONENTS:
        if comp.id in candidate_map:
            continue
        best_score = 0
        best_text = ""
        # Try 1-4 token windows against each alias
        for n in range(1, 5):
            for ngram in _sliding_ngrams(tokens, n):
                for alias in comp.aliases:
                    score = fuzz.ratio(ngram, alias)
                    if score > best_score:
                        best_score = score
                        best_text = ngram
        if best_score >= FUZZY_THRESHOLD:
            _record(comp, best_score / 100.0 * 0.85, best_text, "fuzzy")

    return list(candidate_map.values())


# ---------------------------------------------------------------------------
# Deduplication: keep highest-confidence match per category slot
# For GPU and CPU, keep only ONE (the highest-confidence) per category.
# For RAM and Storage, keep the best per (category, tier) — allow one RAM
# entry and one Storage entry, since a machine typically has one of each.
# ---------------------------------------------------------------------------

def _deduplicate(matches: List[ComponentMatch]) -> List[ComponentMatch]:
    by_category: Dict[ComponentCategory, List[ComponentMatch]] = {}
    for m in matches:
        by_category.setdefault(m.component.category, []).append(m)

    result: List[ComponentMatch] = []

    for cat, cat_matches in by_category.items():
        if cat in (ComponentCategory.GPU, ComponentCategory.CPU):
            # Keep the single best match
            best = max(cat_matches, key=lambda x: x.confidence)
            result.append(best)
        else:
            # RAM / Storage: keep the best match only (avoid duplicates from
            # capacity_regex + alias both firing for the same capacity)
            seen_ids: set[str] = set()
            sorted_matches = sorted(cat_matches, key=lambda x: -x.confidence)
            for m in sorted_matches:
                if m.component.id not in seen_ids:
                    result.append(m)
                    seen_ids.add(m.component.id)

    return result


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_components(title: str, description: str) -> List[ComponentMatch]:
    """
    Extract PC components from a listing's title + description.
    Returns a deduplicated list sorted by category then confidence.
    """
    combined = f"{title} {description}"
    norm = _normalise(combined)
    compact = _compact(norm)

    capacity_matches = _extract_capacity_components(norm)
    cpu_gpu_matches = _match_cpu_gpu(norm, compact)

    all_matches = capacity_matches + cpu_gpu_matches
    deduped = _deduplicate(all_matches)

    return sorted(deduped, key=lambda x: (x.component.category.value, -x.confidence))
