"""LLM client supporting NVIDIA NIM, DeepSeek, OpenAI (OpenAI-compatible) and a mock."""
from __future__ import annotations

import json
import time
import random
from dataclasses import dataclass, field
from typing import Any, Optional

from openai import OpenAI, AsyncOpenAI

from athena.config import settings


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: list[dict] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_ms: float = 0.0
    provider: str = ""
    model: str = ""
    raw: Any = None


class LLMClient:
    """Unified sync+async LLM client."""

    def __init__(self, provider: Optional[str] = None):
        self.provider = provider or settings.llm_provider
        self._client: Optional[AsyncOpenAI] = None
        self._sync: Optional[OpenAI] = None
        self._init()

    def _init(self):
        if self.provider == "mock":
            return
        if self.provider == "nim":
            self._sync = OpenAI(api_key=settings.nim_api_key or "dummy", base_url=settings.nim_base_url)
            self._client = AsyncOpenAI(api_key=settings.nim_api_key or "dummy", base_url=settings.nim_base_url)
            self.model = settings.nim_model
        elif self.provider == "deepseek":
            self._sync = OpenAI(api_key=settings.deepseek_api_key or "dummy", base_url=settings.deepseek_base_url)
            self._client = AsyncOpenAI(api_key=settings.deepseek_api_key or "dummy", base_url=settings.deepseek_base_url)
            self.model = settings.deepseek_model
        elif self.provider == "openai":
            self._sync = OpenAI(api_key=settings.openai_api_key or "dummy", base_url=settings.openai_base_url)
            self._client = AsyncOpenAI(api_key=settings.openai_api_key or "dummy", base_url=settings.openai_base_url)
            self.model = settings.openai_model
        else:
            self.provider = "mock"
            self.model = "mock-llm"

    @property
    def model(self) -> str:
        return getattr(self, "_model", "mock-llm")

    @model.setter
    def model(self, v: str):
        self._model = v

    async def chat(
        self,
        messages: list[dict],
        tools: Optional[list[dict]] = None,
        temperature: float = 0.2,
        max_tokens: int = 512,
        **kwargs,
    ) -> LLMResponse:
        t0 = time.perf_counter()
        if self.provider == "mock":
            resp = await self._mock_chat(messages, tools)
            resp.latency_ms = (time.perf_counter() - t0) * 1000
            resp.provider = "mock"
            resp.model = self.model
            return resp
        try:
            params = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if tools:
                params["tools"] = tools
                params["tool_choice"] = "auto"
            r = await self._client.chat.completions.create(**params, timeout=settings.llm_timeout)
            msg = r.choices[0].message
            tool_calls = []
            if getattr(msg, "tool_calls", None):
                for tc in msg.tool_calls:
                    try:
                        args = json.loads(tc.function.arguments or "{}")
                    except Exception:
                        args = {}
                    tool_calls.append({"id": tc.id, "name": tc.function.name, "arguments": args})
            usage = getattr(r, "usage", None)
            pt = getattr(usage, "prompt_tokens", 0) if usage else 0
            ct = getattr(usage, "completion_tokens", 0) if usage else 0
            tt = getattr(usage, "total_tokens", 0) if usage else (pt + ct)
            resp = LLMResponse(
                text=msg.content or "",
                tool_calls=tool_calls,
                prompt_tokens=pt, completion_tokens=ct, total_tokens=tt,
                provider=self.provider, model=self.model, raw=r,
            )
            resp.latency_ms = (time.perf_counter() - t0) * 1000
            return resp
        except Exception as e:
            # Fallback to mock on failure
            resp = await self._mock_chat(messages, tools)
            resp.text = resp.text or f"[llm-error: {e}]"
            resp.latency_ms = (time.perf_counter() - t0) * 1000
            resp.provider = f"{self.provider}-fallback"
            resp.model = self.model
            return resp

    async def _mock_chat(self, messages: list[dict], tools: Optional[list[dict]]) -> LLMResponse:
        # Routing mode detection
        sys_text = " ".join(m.get("content", "") or "" for m in messages if m.get("role") == "system")
        if "Classify the user's latest message" in sys_text:
            last_user = ""
            for m in reversed(messages):
                if m.get("role") == "user":
                    last_user = (m.get("content") or "").lower()
                    break
            intent = self._classify_intent(last_user)
            text = '{"intent": "%s", "confidence": 0.9, "reason": "keyword"}' % intent
            pt = sum(len(m.get("content", "") or "") for m in messages)//4
            ct = len(text)//4 + 5
            return LLMResponse(text=text, tool_calls=[], prompt_tokens=pt, completion_tokens=ct, total_tokens=pt+ct)

        # Deterministic, lightweight mock that mimics tool-calling based on last user message.
        last_user = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                last_user = m.get("content", "")
                break
        text = ""
        tool_calls: list[dict] = []
        low = last_user.lower()

        # If tool results already present in conversation, produce final text (no more tool calls)
        has_tool_result = any(m.get("role") == "tool" for m in messages)
        if has_tool_result:
            text = self._mock_final_reply(messages, tools)
            pt = sum(len(m.get("content", "") or "") for m in messages)//4
            ct = len(text)//4+5
            return LLMResponse(text=text, tool_calls=[], prompt_tokens=pt, completion_tokens=ct, total_tokens=pt+ct)

        # Decide tool calls heuristically
        if tools:
            names = {t["function"]["name"] for t in tools}
            if "search_catalog" in names and any(k in low for k in ["search", "find", "show", "looking", "product", "earbuds", "watch", "charger", "keyboard", "laptop", "headphone", "speaker", "monitor", "drone", "camera", "mouse", "bulb", "vr", "ssd", "power bank", "mousepad", "stand", "hub", "recommend", "cheapest", "category", "gaming", "portable", "smart", "wireless", "4k", "noise"]):
                q = last_user
                tool_calls.append({"id": "mock-1", "name": "search_catalog", "arguments": {"query": q, "limit": 5}})
            elif "get_order_status" in names and any(k in low for k in ["order", "track", "status", "where is", "delivery", "shipment", "ord-"]):
                import re
                m = re.search(r"ORD-\d+", last_user, re.I)
                num = m.group(0).upper() if m else ""
                tool_calls.append({"id": "mock-1", "name": "get_order_status", "arguments": {"order_number": num, "phone": ""}})
            elif "create_support_ticket" in names and any(k in low for k in ["issue", "problem", "broken", "damaged", "complaint", "support", "help", "refund", "not working", "late", "wrong", "missing", "charged", "warranty", "account"]):
                # category inference
                cat = "general"
                if "damaged" in low or "broken" in low or "not working" in low or "wrong item" in low or "missing from box" in low:
                    cat = "product"
                elif "ship" in low or "delivery" in low or "package" in low or "late" in low:
                    cat = "shipping"
                elif "bill" in low or "charge" in low or "refund" in low or "invoice" in low:
                    cat = "billing"
                elif "account" in low or "password" in low or "login" in low:
                    cat = "account"
                prio = "high" if any(k in low for k in ["urgent", "asap", "immediately", "emergency", "damaged", "charged twice"]) else "normal"
                tool_calls.append({"id": "mock-1", "name": "create_support_ticket", "arguments": {
                    "category": cat, "subject": last_user[:80], "description": last_user, "priority": prio,
                }})
            elif "list_orders" in names and any(k in low for k in ["my orders", "order history", "past orders", "recent orders", "show my", "list orders"]):
                tool_calls.append({"id": "mock-1", "name": "list_orders", "arguments": {"phone": ""}})

        if not tool_calls:
            text = self._mock_reply(last_user, messages)

        # token estimate
        pt = sum(len(m.get("content", "") or "") for m in messages) // 4
        ct = len(text) // 4 + 5
        return LLMResponse(text=text, tool_calls=tool_calls, prompt_tokens=pt, completion_tokens=ct, total_tokens=pt + ct)

    def _mock_reply(self, last_user: str, messages: list[dict]) -> str:
        low = last_user.lower()
        if any(k in low for k in ["hi", "hello", "hey", "good morning", "good evening"]):
            return "Hi! I'm Athena, your shopping assistant. I can help you search products, track orders, or raise a support ticket. What would you like to do?"
        if any(k in low for k in ["thanks", "thank you", "bye"]):
            return "You're welcome! Let me know if you need anything else. Have a great day!"
        if "help" in low:
            return "I can help with: 1) Product search & recommendations, 2) Order tracking & status, 3) Support & complaints. Just tell me what you need."
        return "I understand. Could you share a bit more detail so I can help you better?"

    def _classify_intent(self, text: str) -> str:
        t = text.lower()
        if any(k in t for k in ["complaint", "issue", "problem", "broken", "damaged", "refund", "not working", "stopped working", "support", "ticket", "wrong", "missing", "charged", "warranty", "account", "password", "login", "late", "urgent", "delayed", "frustrat"]):
            return "support"
        if "free shipping" in t:
            return "catalog"
        if any(k in t for k in ["order", "track", "tracking", "shipment", "delivery", "where is my", "ord-", "eta", "arrive", "status of", "my orders"]):
            return "orders"
        if any(k in t for k in ["search", "find", "show", "product", "price", "stock", "recommend", "earbuds", "webcam", "fitness tracker", "audio", "fitness", "gaming", "productivity", "watch", "charger", "keyboard", "laptop", "headphone", "speaker", "monitor", "drone", "camera", "mouse", "bulb", "vr", "ssd", "power bank", "mousepad", "stand", "hub", "category", "catalog", "cheapest", "top", "option", "spec", "compare", "portable", "smart", "wireless", "4k", "noise", "under", "between", "details", "tell me", "what's", "whats", "do you have", "any with", "options", "have"]):
            return "catalog"
        if any(k in t for k in ["hi", "hello", "hey", "thanks", "thank you", "bye", "help", "what can you", "capabilities", "how does"]):
            return "general"
        return "general"

    def _mock_final_reply(self, messages: list[dict], tools) -> str:
        # find last tool result
        tool_result = None
        for m in reversed(messages):
            if m.get("role") == "tool":
                tool_result = m.get("content", "")
                break
        # determine tool name from preceding assistant tool_calls? infer from content
        import json
        try:
            data = json.loads(tool_result) if tool_result else None
        except Exception:
            data = tool_result
        # search_catalog result: list of products
        if isinstance(data, list) and data and isinstance(data[0], dict) and "sku" in data[0]:
            lines = []
            for p in data[:5]:
                lines.append(f"- {p['name']}: ${p['price']} ({p['stock']} in stock, rating {p['rating']})")
            return "Here are some options:\n" + "\n".join(lines) + "\n\nWant details on any?"
        # order result: dict with status
        if isinstance(data, dict) and "order_number" in data:
            o = data
            status = o.get("status", "unknown")
            msg = f"Order {o['order_number']}: {status}."
            if o.get("tracking_number"):
                msg += f" Tracking: {o['tracking_number']} ({o.get('carrier','')})."
            if o.get("estimated_delivery"):
                msg += f" ETA: {o['estimated_delivery']}."
            return msg
        # list orders
        if isinstance(data, list) and data and isinstance(data[0], dict) and "order_number" in data[0]:
            lines = [f"- {o['order_number']}: {o['status']} (${o['total']})" for o in data[:5]]
            return "Your recent orders:\n" + "\n".join(lines)
        # support ticket
        if isinstance(data, dict) and "ticket_number" in data:
            t = data
            return f"Support ticket {t['ticket_number']} created ({t['category']}, {t['priority']} priority). Status: {t['status']}. We'll get back to you soon."
        # categories
        if isinstance(data, list) and data and isinstance(data[0], str):
            return "Available categories: " + ", ".join(data)
        # product detail
        if isinstance(data, dict) and "sku" in data and "name" in data:
            p = data
            return f"{p['name']} ({p['sku']}): ${p['price']}, {p['stock']} in stock. {p.get('description','')}"
        if data is None:
            return "I couldn't find that. Could you provide more details?"
        return "Here's what I found. Let me know if you need anything else!"

    def sync_chat(self, messages, tools=None, **kwargs):
        import asyncio
        return asyncio.get_event_loop().run_until_complete(self.chat(messages, tools, **kwargs)) if False else None


def get_llm(provider: Optional[str] = None) -> LLMClient:
    return LLMClient(provider)