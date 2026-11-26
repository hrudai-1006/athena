"""Supervisor/router agent that dispatches to specialists."""
from __future__ import annotations

import json
import re
from typing import Optional

from athena.agents.base import BaseAgent, AgentResult
from athena.agents.catalog import CatalogAgent
from athena.agents.orders import OrderAgent
from athena.agents.support import SupportAgent
from athena.llm.client import LLMClient, get_llm


ROUTING_PROMPT = """Classify the user's latest message into ONE of: catalog, orders, support, general.
- catalog: product search, recommendations, prices, stock, categories
- orders: order status, tracking, delivery, order history
- support: complaints, issues, damaged, refund, account problems, help ticket
- general: greetings, thanks, small talk, unclear

Reply with JSON only: {"intent": "<one>", "confidence": 0.0-1.0, "reason": "..."}"""


class RouterAgent(BaseAgent):
    name = "router"
    system_prompt = "You are Athena's routing supervisor. Classify intent accurately."

    def __init__(self, llm=None):
        super().__init__(llm=llm, tools=[])
        self.llm = llm or get_llm()

    async def classify(self, messages: list[dict], last_agent: str = "") -> str:
        # keyword fast-path
        last_user = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                last_user = (m.get("content") or "").lower()
                break
        kw_intent = self._keyword(last_user)
        if kw_intent:
            return kw_intent
        # context-aware follow-up: inherit last agent for short/ambiguous messages
        if last_agent in ("catalog", "orders", "support") and len(last_user.split()) <= 8:
            return last_agent
        # LLM classification
        try:
            msgs = [{"role": "system", "content": ROUTING_PROMPT}] + messages[-4:]
            resp = await self.llm.chat(msgs, temperature=0.0, max_tokens=80)
            text = resp.text or ""
            # parse json
            m = re.search(r"\{.*\}", text, re.S)
            if m:
                data = json.loads(m.group(0))
                intent = data.get("intent", "general")
                if intent in ("catalog", "orders", "support", "general"):
                    return intent
        except Exception:
            pass
        return "general"

    def _keyword(self, text: str) -> Optional[str]:
        if not text:
            return None
        low = text.lower()
        # support first (complaints/refunds/issues override order/catalog)
        if any(k in low for k in ["complaint", "issue", "problem", "broken", "damaged", "refund", "not working", "stopped working", "support", "ticket", "wrong item", "late", "charged", "warranty", "account", "password", "login", "missing", "delayed", "frustrat"]):
            return "support"
        if "free shipping" in low:
            return "catalog"
        if any(k in low for k in ["order", "track", "tracking", "shipment", "delivery", "where is my", "ord-", "status of", "my orders", "order history"]):
            return "orders"
        if any(k in low for k in ["search", "find", "show", "product", "price", "stock", "recommend", "earbuds", "webcam", "fitness tracker", "audio", "fitness", "gaming", "productivity", "watch", "charger", "keyboard", "laptop", "headphone", "speaker", "monitor", "drone", "camera", "mouse", "bulb", "vr", "ssd", "power bank", "mousepad", "stand", "hub", "category", "catalog", "cheapest", "top", "option", "spec", "compare", "portable", "smart", "wireless", "4k", "noise", "under", "between", "details", "tell me", "what's", "whats", "do you have", "any with", "options"]):
            return "catalog"
        if any(k in low for k in ["hi", "hello", "hey", "thanks", "thank you", "bye", "help", "what can you", "capabilities", "how does"]):
            return "general"
        return None

    async def run(self, messages, context=None):
        # Router doesn't produce final user-facing text by itself; orchestrator uses classify.
        intent = await self.classify(messages)
        return AgentResult(agent=self.name, text=intent)


def make_specialist(intent: str, llm=None, tool_executor=None):
    if intent == "catalog":
        return CatalogAgent(llm=llm, tool_executor=tool_executor)
    if intent == "orders":
        return OrderAgent(llm=llm, tool_executor=tool_executor)
    if intent == "support":
        return SupportAgent(llm=llm, tool_executor=tool_executor)
    return None