"""Run full evaluation over 200+ dialogues."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from athena.eval.runner import EvalRunner
from athena.eval.dialogues import build_dialogues

async def main(limit=None, out="eval_report.json", window=6, compress=True):
    dialogues = build_dialogues()
    if limit:
        dialogues = dialogues[:limit]
    print(f"Dialogues: {len(dialogues)}")
    runner = EvalRunner(concurrency=16, window_size=window, enable_compression=compress,
                       db_url="sqlite:///./eval.db")
    res = await runner.run_all(dialogues)
    # trim results for size? keep summary
    summary = {k: v for k, v in res.items() if k != "results"}
    Path(out).write_text(json.dumps(summary, indent=2, default=str))
    print(json.dumps(summary, indent=2, default=str))
    print("Report written to", out)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--out", default="eval_report.json")
    parser.add_argument("--window", type=int, default=6)
    parser.add_argument("--no-compress", action="store_true")
    args = parser.parse_args()
    asyncio.run(main(args.limit, args.out, args.window, not args.no_compress))