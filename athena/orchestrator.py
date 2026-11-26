"""Top-level orchestration: session -> compress -> route -> specialist -> reply."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Optional

from sqlalchemy.orm import Session as DBSession

from athena.config import settings
from athena.db.models import ChatSession, ChatMessage
from athena.db.session import SessionLocal
from athena.state.session import SessionStore
from athena.state.compression import StateCompressor
from athena.agents.router import RouterAgent, make_specialist
from athena.agents.tools import ToolExecutor
from athena.llm.client import get_llm, LLMClient


@dataclass
class TurnResult:
    phone: str
    agent: str
    intent: str
    reply: str
    tool_calls: list = field(default_factory=list)
    tool_results: list = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_ms: float = 0.0
    compression: dict = field(default_factory=dict)
    session_turns: int = 0


class Orchestrator:
    def __init__(self, llm: Optional[LLMClient] = None, db_factory=SessionLocal, window_size: Optional[int] = None, enable_compression: bool = True):
        self.llm = llm or get_llm()
        self.db_factory = db_factory
        self.window_size = window_size or settings.window_size
        self.enable_compression = enable_compression
        self.compressor = StateCompressor(llm=self.llm, window_size=self.window_size)

    def _db(self):
        return self.db_factory()

    async def handle(self, phone: str, text: str, user_name: str = "") -> TurnResult:
        t0 = time.perf_counter()
        db = self._db()
        try:
            store = SessionStore(db)
            session = store.get_or_create(phone, user_name=user_name)
            # store user message
            store.add_message(session, "user", text, agent="user")

            # fetch messages
            all_msgs = store.all_messages(session)
            # compression check
            comp_metrics = {"compressed": False}
            if self.enable_compression and self.compressor.needs_compression(session, all_msgs):
                new_summary, comp_metrics = await self.compressor.compress(session, all_msgs)
                store.set_summary(session, new_summary)
                # refresh session
                session = store.get_or_create(phone)
                all_msgs = store.all_messages(session)

            # build openai messages with window
            oai_msgs = store.to_openai_messages(session, window_size=self.window_size)

            # route
            router = RouterAgent(llm=self.llm)
            intent = await router.classify(oai_msgs, last_agent=getattr(session, "last_agent", "") or "")

            # general: handle directly with a general agent (no tools) or small talk
            if intent == "general":
                from athena.agents.base import BaseAgent
                gen = BaseAgent(llm=self.llm, tools=[], system_prompt=(
                    "You are Athena, a friendly WhatsApp commerce assistant. "
                    "Greet, help, and guide users to search products, track orders, or get support. "
                    "Keep replies short and warm. Use emojis sparingly."
                ))
                tr = await gen.run(oai_msgs)
                specialist_name = "general"
            else:
                executor = ToolExecutor(db, phone=phone)
                async def exec_tool(name, args, ctx):
                    return await executor.execute(name, args, ctx)
                spec = make_specialist(intent, llm=self.llm, tool_executor=exec_tool)
                ctx = {"phone": phone, "session": session}
                tr = await spec.run(oai_msgs, context=ctx)
                specialist_name = spec.name

            reply = tr.text or "I'm here to help! Could you rephrase?"
            # store assistant message
            store.add_message(
                session, "assistant", reply, agent=specialist_name,
                tool_calls=tr.tool_calls, tokens=tr.total_tokens, latency_ms=tr.latency_ms,
            )
            store.set_last_agent(session, specialist_name)

            result = TurnResult(
                phone=phone,
                agent=specialist_name,
                intent=intent,
                reply=reply,
                tool_calls=tr.tool_calls,
                tool_results=tr.tool_results,
                prompt_tokens=tr.prompt_tokens,
                completion_tokens=tr.completion_tokens,
                total_tokens=tr.total_tokens,
                latency_ms=(time.perf_counter() - t0) * 1000,
                compression=comp_metrics,
                session_turns=session.turn_count or 0,
            )
            return result
        finally:
            db.close()