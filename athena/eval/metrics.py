"""Metrics helpers: baseline (no compression) vs compressed comparison."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Comparison:
    baseline_median_latency_ms: float
    compressed_median_latency_ms: float
    latency_reduction_pct: float
    baseline_avg_tokens: float
    compressed_avg_tokens: float
    token_reduction_pct: float


def compare(baseline: dict, compressed: dict) -> Comparison:
    b_lat = baseline.get("median_latency_ms", 0)
    c_lat = compressed.get("median_latency_ms", 0)
    lat_red = (b_lat - c_lat) / b_lat * 100 if b_lat else 0
    b_tok = baseline.get("avg_tokens_per_turn", 0)
    c_tok = compressed.get("avg_tokens_per_turn", 0)
    tok_red = (b_tok - c_tok) / b_tok * 100 if b_tok else 0
    return Comparison(
        baseline_median_latency_ms=b_lat,
        compressed_median_latency_ms=c_lat,
        latency_reduction_pct=round(lat_red, 2),
        baseline_avg_tokens=b_tok,
        compressed_avg_tokens=c_tok,
        token_reduction_pct=round(tok_red, 2),
    )