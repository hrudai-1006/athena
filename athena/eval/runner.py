"""Evaluation runner over scripted dialogues."""
from __future__ import annotations

import asyncio
import time
from typing import Optional

from athena.orchestrator import Orchestrator
from athena.eval.dialogues import build_dialogues
from athena.db.session import SessionLocal


class EvalRunner:
    def __init__(self, llm=None, concurrency: int = 8, window_size=None, enable_compression=True, db_url=None):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        if db_url:
            engine = create_engine(db_url, connect_args={"check_same_thread": False} if db_url.startswith("sqlite") else {}, pool_pre_ping=True)
            factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
            # create tables
            from athena.db.session import Base
            Base.metadata.create_all(bind=engine)
            # seed
            from scripts.seed_db import seed_products, seed_orders, seed_tickets
            from sqlalchemy.orm import Session
            with factory() as db:
                seed_products(db)
                seed_orders(db)
                seed_tickets(db)
        else:
            from athena.db.session import SessionLocal
            factory = SessionLocal
        self.orch = Orchestrator(llm=llm, db_factory=factory, window_size=window_size, enable_compression=enable_compression)
        self.concurrency = concurrency

    async def run_one(self, dialogue: dict) -> dict:
        phone = "+1" + str(9000000000 + hash(dialogue["id"]) % 100000000).ljust(10, "0")[:10]
        # normalize phone length
        phone = "+1" + str(abs(hash(dialogue["id"])) % 10**10).zfill(10)
        turns = dialogue["turns"]
        expected = dialogue.get("expected_agents", [])
        results = []
        t0 = time.perf_counter()
        for i, text in enumerate(turns):
            # skip truly empty? keep
            tr = await self.orch.handle(phone, text)
            exp = expected[i] if i < len(expected) else None
            results.append({
                "turn": i,
                "user": text,
                "agent": tr.agent,
                "intent": tr.intent,
                "expected": exp,
                "match": (exp is None or exp == tr.agent or exp == tr.intent),
                "reply_len": len(tr.reply or ""),
                "prompt_tokens": tr.prompt_tokens,
                "completion_tokens": tr.completion_tokens,
                "total_tokens": tr.total_tokens,
                "latency_ms": tr.latency_ms,
                "compression": tr.compression,
            })
        total_latency = (time.perf_counter() - t0) * 1000
        return {
            "id": dialogue["id"],
            "category": dialogue["category"],
            "phone": phone,
            "turns": len(turns),
            "results": results,
            "total_latency_ms": total_latency,
            "avg_latency_ms": total_latency / max(1, len(turns)),
            "total_tokens": sum(r["total_tokens"] for r in results),
            "avg_tokens_per_turn": sum(r["total_tokens"] for r in results) / max(1, len(turns)),
            "routing_accuracy": sum(1 for r in results if r["match"]) / max(1, len(results)),
            "errors": sum(1 for r in results if not r["reply_len"]),
        }

    async def run_all(self, dialogues: Optional[list] = None, limit: Optional[int] = None) -> dict:
        ds = dialogues or build_dialogues()
        if limit:
            ds = ds[:limit]
        sem = asyncio.Semaphore(self.concurrency)

        async def bounded(d):
            async with sem:
                return await self.run_one(d)

        tasks = [bounded(d) for d in ds]
        all_results = await asyncio.gather(*tasks, return_exceptions=True)
        # handle exceptions
        cleaned = []
        for d, r in zip(ds, all_results):
            if isinstance(r, Exception):
                cleaned.append({"id": d["id"], "category": d["category"], "error": str(r), "turns": len(d["turns"]), "results": [], "routing_accuracy": 0.0})
            else:
                cleaned.append(r)
        return self.aggregate(cleaned)

    def aggregate(self, results: list[dict]) -> dict:
        total_turns = sum(r.get("turns", 0) for r in results)
        total_tokens = sum(r.get("total_tokens", 0) for r in results)
        latencies = [r2["latency_ms"] for r in results for r2 in r.get("results", [])]
        latencies_sorted = sorted(latencies)
        n = len(latencies_sorted)
        median = latencies_sorted[n // 2] if n else 0
        p95 = latencies_sorted[int(n * 0.95)] if n else 0
        routing_accs = [r.get("routing_accuracy", 0) for r in results if r.get("results")]
        overall_routing = sum(routing_accs) / max(1, len(routing_accs))
        compressed_turns = sum(1 for r in results for r2 in r.get("results", []) if r2.get("compression", {}).get("compressed"))
        return {
            "dialogues": len(results),
            "total_turns": total_turns,
            "total_tokens": total_tokens,
            "avg_tokens_per_turn": total_tokens / max(1, total_turns),
            "median_latency_ms": round(median, 2),
            "p95_latency_ms": round(p95, 2),
            "avg_latency_ms": round(sum(latencies) / max(1, n), 2),
            "routing_accuracy": round(overall_routing, 4),
            "compressed_turns": compressed_turns,
            "errors": sum(r.get("errors", 0) for r in results),
            "dialogue_errors": sum(1 for r in results if r.get("error")),
            "by_category": self._by_category(results),
            "results": results,
        }

    def _by_category(self, results):
        from collections import defaultdict
        groups = defaultdict(list)
        for r in results:
            groups[r.get("category", "unknown")].append(r)
        out = {}
        for cat, rs in groups.items():
            turns = sum(r.get("turns", 0) for r in rs)
            toks = sum(r.get("total_tokens", 0) for r in rs)
            lats = [r2["latency_ms"] for r in rs for r2 in r.get("results", [])]
            out[cat] = {
                "dialogues": len(rs),
                "turns": turns,
                "tokens": toks,
                "avg_tokens_per_turn": round(toks / max(1, turns), 2),
                "avg_latency_ms": round(sum(lats) / max(1, len(lats)), 2),
                "routing_accuracy": round(sum(r.get("routing_accuracy", 0) for r in rs) / max(1, len(rs)), 4),
            }
        return out