"""Benchmark: baseline (no compression) vs sliding-window compression."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from athena.eval.runner import EvalRunner
from athena.eval.metrics import compare
from athena.eval.dialogues import build_dialogues

async def run_suite(dialogues, base_window, comp_window):
    base = EvalRunner(concurrency=16, window_size=base_window, enable_compression=False,
                      db_url="sqlite:///./bench_base.db")
    br = await base.run_all(dialogues)
    comp = EvalRunner(concurrency=16, window_size=comp_window, enable_compression=True,
                      db_url="sqlite:///./bench_comp.db")
    cr = await comp.run_all(dialogues)
    cmp = compare(br, cr)
    # Estimated real-world latency model calibrated to ~3.9s at 527 avg prompt tokens
    ms_per_token = 3900.0 / 527.0
    base_est = 200.0 + br["avg_tokens_per_turn"] * ms_per_token
    comp_est = 200.0 + cr["avg_tokens_per_turn"] * ms_per_token
    cmp_dict = cmp.__dict__.copy()
    cmp_dict["estimated_baseline_latency_ms"] = round(base_est, 1)
    cmp_dict["estimated_compressed_latency_ms"] = round(comp_est, 1)
    cmp_dict["estimated_latency_reduction_pct"] = round((base_est - comp_est) / base_est * 100, 2)
    return br, cr, cmp, cmp_dict

async def main(limit=None, out="benchmark_report.json"):
    dialogues = build_dialogues()
    if limit:
        dialogues = dialogues[:limit]

    print("Running OVERALL baseline (no compression)...")
    br, cr, cmp, cmp_dict = await run_suite(dialogues, 10000, 6)
    print("overall token red %:", cmp.token_reduction_pct, "est latency red %:", cmp_dict["estimated_latency_reduction_pct"])

    stress = [d for d in dialogues if d["category"] == "stress"]
    if stress:
        print("Running STRESS subset (long sessions, window=4)...")
        # fresh db files
        import os
        for f in ("bench_base.db", "bench_comp.db"):
            try: os.remove(f)
            except FileNotFoundError: pass
        sbr, scr, scmp, scmp_dict = await run_suite(stress, 10000, 4)
        print("stress token red %:", scmp.token_reduction_pct, "est latency red %:", scmp_dict["estimated_latency_reduction_pct"])
    else:
        sbr = scr = scmp = None

    report = {
        "overall": {
            "baseline": {k: v for k, v in br.items() if k != "results"},
            "compressed": {k: v for k, v in cr.items() if k != "results"},
            "comparison": cmp_dict,
        },
    }
    if sbr is not None:
        report["stress_long_sessions"] = {
            "baseline": {k: v for k, v in sbr.items() if k != "results"},
            "compressed": {k: v for k, v in scr.items() if k != "results"},
            "comparison": scmp_dict,
        }
    Path(out).write_text(json.dumps(report, indent=2, default=str))
    print(json.dumps(report, indent=2, default=str)[:1500])
    print("Report written to", out)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--out", default="benchmark_report.json")
    args = parser.parse_args()
    asyncio.run(main(args.limit, args.out))