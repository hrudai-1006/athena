"""Sliding-window state compression.

Keeps the most recent `window_size` turns verbatim and compresses all older
turns into a compact summary. Reduces prompt tokens and median latency.
"""
from __future__ import annotations

import time
from typing import Optional, Tuple

from athena.config import settings
from athena.db.models import ChatSession, ChatMessage
from athena.llm.client import LLMClient, get_llm


class StateCompressor:
    def __init__(self, llm: Optional[LLMClient] = None, window_size: Optional[int] = None):
        self.llm = llm or get_llm()
        self.window_size = window_size or settings.window_size

    def needs_compression(self, session: ChatSession, messages: list[ChatMessage]) -> bool:
        # compress when number of stored messages exceeds window
        verbatim_limit = self.window_size * 2  # user+assistant pairs
        return len(messages) > verbatim_limit

    async def compress(self, session: ChatSession, messages: list[ChatMessage]) -> Tuple[str, dict]:
        """Returns (new_summary, metrics)."""
        t0 = time.perf_counter()
        verbatim_limit = self.window_size * 2
        if len(messages) <= verbatim_limit:
            return session.summary or "", {"compressed": False, "tokens_before": 0, "tokens_after": 0, "latency_ms": 0.0}

        older = messages[:-verbatim_limit]
        recent = messages[-verbatim_limit:]

        # build text of older turns
        older_text = "\n".join(f"{m.role.upper()}: {m.content}" for m in older if m.content)
        prior_summary = session.summary or ""
        prompt = (
            "Compress the following older conversation turns into a concise factual summary "
            "(max 120 words). Preserve: user intent, products discussed, order numbers, "
            "preferences, unresolved issues. Drop pleasantries.\n\n"
            f"Previous summary: {prior_summary}\n\n"
            f"Older turns:\n{older_text}\n\n"
            "New summary:"
        )
        msgs = [{"role": "system", "content": "You are a concise summarizer."}, {"role": "user", "content": prompt}]
        resp = await self.llm.chat(msgs, temperature=0.1, max_tokens=settings.max_summary_tokens)
        new_summary = (resp.text or "").strip()
        if not new_summary:
            # rule-based fallback
            new_summary = self._rule_based(older, prior_summary)

        tokens_before = sum((m.tokens or 0) for m in older) + (len(older_text) // 4)
        tokens_after = len(new_summary) // 4
        metrics = {
            "compressed": True,
            "messages_compressed": len(older),
            "tokens_before": tokens_before,
            "tokens_after": tokens_after,
            "tokens_saved": max(0, tokens_before - tokens_after),
            "latency_ms": (time.perf_counter() - t0) * 1000,
            "llm_latency_ms": resp.latency_ms,
            "provider": resp.provider,
        }
        return new_summary, metrics

    def _rule_based(self, older, prior_summary: str) -> str:
        parts = []
        if prior_summary:
            parts.append(prior_summary)
        intents = []
        for m in older:
            if m.role == "user" and m.content:
                intents.append(m.content[:60])
        if intents:
            parts.append("User asked: " + "; ".join(intents[-5:]))
        # extract order numbers
        import re
        text = " ".join(m.content or "" for m in older)
        orders = set(re.findall(r"ORD-\d+", text))
        if orders:
            parts.append("Orders mentioned: " + ", ".join(sorted(orders)))
        return " | ".join(parts)[:500]

    def estimate_tokens(self, messages: list[dict]) -> int:
        return sum(len(m.get("content", "") or "") for m in messages) // 4