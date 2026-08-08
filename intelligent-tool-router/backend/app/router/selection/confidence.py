"""Confidence calibration — turn raw retrieval scores into calibrated confidence.

Replaces the three hard-coded confidence constants (0.62/0.8/0.93) with a
monotonic logistic map fitted OFFLINE over the benchmark score distribution
(see ``harness/fit_calibrator.py``). The fitted params live in the committed
``calibrator.json`` and are loaded once at init — no runtime training.

Confidence is PRESENTATIONAL: it never changes which tools are selected, only
the score attached to them and the ranked-candidate spread (the 98%/74%/32%
story). Pure stdlib (math only) so the core stays dependency-free.
"""
from __future__ import annotations

import json
import math
import os
from typing import Dict, Optional

_ARTIFACT = os.path.join(os.path.dirname(__file__), "calibrator.json")

_DEFAULT: Dict[str, float] = {
    "midpoint": 0.45,     # raw score mapped to the middle of the confidence band
    "scale": 0.12,        # logistic steepness (smaller = sharper)
    "floor": 0.30,        # min reported confidence
    "ceil": 0.985,        # max reported confidence
    "margin_boost": 0.05,  # bonus when the winner clearly beats the runner-up
}


class ConfidenceCalibrator:
    def __init__(self, params: Optional[Dict[str, float]] = None) -> None:
        self.p: Dict[str, float] = params or self._load()

    @staticmethod
    def _load() -> Dict[str, float]:
        try:
            with open(_ARTIFACT) as fh:
                return {**_DEFAULT, **json.load(fh)}
        except Exception:
            return dict(_DEFAULT)

    def confidence(self, raw_score: float, margin: float = 0.0) -> float:
        p = self.p
        z = (raw_score - p["midpoint"]) / max(1e-6, p["scale"])
        base = p["floor"] + (p["ceil"] - p["floor"]) / (1.0 + math.exp(-z))
        base += p["margin_boost"] * min(1.0, max(0.0, margin) * 4.0)
        return round(min(p["ceil"], max(p["floor"], base)), 4)

    # convenience anchors for picks that carry no retrieval score
    @property
    def high_anchor(self) -> float:
        return self.p["midpoint"] + 3.0 * self.p["scale"]

    @property
    def mid_anchor(self) -> float:
        return self.p["midpoint"]
