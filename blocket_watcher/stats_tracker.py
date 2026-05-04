"""
Running price statistics for individual PC components.

ESTIMATION MODEL
----------------
We cannot observe individual component prices directly — a listing has one
price for everything in it.  We use two mechanisms together:

1. Proportional EMA (learning signal)
   When a listing has actual price P and detected components C1…Cn:
     ratio    = P / sum(ema[ci])
     ema[ci]  = ema[ci] * (1 - α + α * ratio)     α = EMA_ALPHA
   This nudges every detected component proportionally toward what the
   listing implies.  Outlier ratios are ignored.

2. Bayesian credibility blending (confidence)
   Raw EMA values are unreliable when based on few observations.  We blend
   the learned EMA with the hard-coded base (seed) price:
     Z = n / (n + K)                               K = CREDIBILITY_K
     effective_price = Z * ema + (1 - Z) * base_price

   Z is the "credibility" (0 → trust only seed, 1 → trust only learned):
     n=0  → Z=0.00  (pure seed)
     n=5  → Z=0.25
     n=15 → Z=0.50
     n=30 → Z=0.67
     n=60 → Z=0.80

   The listing's overall confidence is the average Z of its components.
   The deal label is suppressed / qualified when confidence is low.
"""

from __future__ import annotations

from typing import Dict, List, NamedTuple, Optional, Tuple

from .components_db import ALL_COMPONENTS, COMPONENT_BY_ID
from .database import get_all_component_data, upsert_component_price
from .nlp_matcher import ComponentMatch

EMA_ALPHA      = 0.05   # adaptation rate per observation
CREDIBILITY_K  = 15     # samples needed to reach 50 % credibility
MIN_EXPECTED   = 500.0  # SEK — skip listings where estimate is implausibly low
MAX_RATIO      = 5.0    # ignore listings where actual >> estimated (outlier)
MIN_RATIO      = 0.05   # ignore listings where actual << estimated (outlier)


class ComponentEstimate(NamedTuple):
    ema_price:     float   # raw learned price
    base_price:    float   # hard-coded seed
    samples:       int     # how many listings contributed to ema_price
    credibility:   float   # Z = samples / (samples + K),  0..1
    effective_price: float # blended = Z*ema + (1-Z)*base


class ListingEstimate(NamedTuple):
    total:       float   # sum of effective_price for all matched components
    confidence:  float   # mean credibility across matched components, 0..1


class StatsTracker:

    def __init__(self) -> None:
        db = get_all_component_data()   # {id: (price, count)}
        self._ema:     Dict[str, float] = {}
        self._samples: Dict[str, int]   = {}

        for comp in ALL_COMPONENTS:
            price, count = db.get(comp.id, (comp.base_price, 0))
            self._ema[comp.id]     = price
            self._samples[comp.id] = count

    # ------------------------------------------------------------------
    # Per-component accessors
    # ------------------------------------------------------------------

    def component_estimate(self, component_id: str) -> ComponentEstimate:
        comp = COMPONENT_BY_ID.get(component_id)
        base  = comp.base_price if comp else 0.0
        ema   = self._ema.get(component_id, base)
        n     = self._samples.get(component_id, 0)
        Z     = n / (n + CREDIBILITY_K)
        return ComponentEstimate(
            ema_price      = ema,
            base_price     = base,
            samples        = n,
            credibility    = Z,
            effective_price= Z * ema + (1 - Z) * base,
        )

    def get_price(self, component_id: str) -> float:
        """Effective (blended) price — what we actually use for estimates."""
        return self.component_estimate(component_id).effective_price

    # ------------------------------------------------------------------
    # Listing-level estimation
    # ------------------------------------------------------------------

    def estimate_listing(self, matches: List[ComponentMatch]) -> Optional[ListingEstimate]:
        if not matches:
            return None
        estimates = [self.component_estimate(m.component.id) for m in matches]
        total = sum(e.effective_price for e in estimates)
        if total <= 0:
            return None
        confidence = sum(e.credibility for e in estimates) / len(estimates)
        return ListingEstimate(total=total, confidence=confidence)

    # kept for backwards compat with scraper
    def estimate_listing_price(self, matches: List[ComponentMatch]) -> Optional[float]:
        est = self.estimate_listing(matches)
        return est.total if est else None

    # ------------------------------------------------------------------
    # EMA update
    # ------------------------------------------------------------------

    def update_from_listing(
        self,
        matches: List[ComponentMatch],
        actual_price: float,
    ) -> Tuple[Optional[float], Optional[float], Optional[float]]:
        """
        Update EMA prices from a new listing.
        Returns (estimated_price, deal_ratio, confidence).
        """
        listing_est = self.estimate_listing(matches)
        if listing_est is None or listing_est.total < MIN_EXPECTED:
            return (listing_est.total if listing_est else None), None, None

        ratio = actual_price / listing_est.total
        confidence = listing_est.confidence

        if ratio < MIN_RATIO or ratio > MAX_RATIO:
            return listing_est.total, ratio, confidence  # outlier — skip update

        for m in matches:
            cid       = m.component.id
            old_ema   = self._ema.get(cid, COMPONENT_BY_ID[cid].base_price)
            new_ema   = old_ema * (1 - EMA_ALPHA + EMA_ALPHA * ratio)
            self._ema[cid]     = new_ema
            self._samples[cid] = self._samples.get(cid, 0) + 1
            upsert_component_price(cid, new_ema)

        return listing_est.total, ratio, confidence

    # ------------------------------------------------------------------
    # Deal labelling — factors in confidence
    # ------------------------------------------------------------------

    def deal_label(
        self,
        ratio: Optional[float],
        confidence: Optional[float] = None,
    ) -> str:
        if ratio is None:
            return "unknown"

        # Confidence qualifier
        conf = confidence if confidence is not None else 1.0
        if conf < 0.20:
            qual = " [low confidence]"
        elif conf < 0.50:
            qual = " [uncertain]"
        else:
            qual = ""

        if ratio <= 0.50:
            return f"EXCEPTIONAL DEAL{qual}"
        if ratio <= 0.70:
            return f"GREAT DEAL{qual}"
        if ratio <= 0.85:
            return f"GOOD DEAL{qual}"
        if ratio <= 1.15:
            return f"fair price{qual}"
        if ratio <= 1.40:
            return f"slightly overpriced{qual}"
        return f"overpriced{qual}"
