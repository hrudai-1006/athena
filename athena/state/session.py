"""Stateful chat session store."""
from __future__ import annotations

from typing import List, Optional

from sqlalchemy.orm import Session as DBSession

from athena.db.models import ChatSession, ChatMessage


class SessionStore:
    def __init__(self, db: DBSession):
        self.db = db

    def get_or_create(self, phone: str, user_name: str = "") -> ChatSession:
        s = self.db.query(ChatSession).filter(ChatSession.phone == phone).first()
        if not s:
            s = ChatSession(phone=phone, user_name=user_name, state={}, summary="")
            self.db.add(s)
            self.db.commit()
            self.db.refresh(s)
        elif user_name and not s.user_name:
            s.user_name = user_name
            self.db.commit()
        return s

    def add_message(self, session: ChatSession, role: str, content: str, agent: str = "", tool_calls=None, tokens: int = 0, latency_ms: float = 0.0) -> ChatMessage:
        m = ChatMessage(
            session_id=session.id, role=role, content=content, agent=agent,
            tool_calls=tool_calls, tokens=tokens, latency_ms=latency_ms,
        )
        self.db.add(m)
        session.turn_count = (session.turn_count or 0) + (1 if role == "user" else 0)
        session.updated_at = m.created_at
        self.db.commit()
        self.db.refresh(m)
        return m

    def recent_messages(self, session: ChatSession, limit: int = 20) -> List[ChatMessage]:
        return (
            self.db.query(ChatMessage)
            .filter(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.id.desc())
            .limit(limit)
            .all()[::-1]
        )

    def all_messages(self, session: ChatSession) -> List[ChatMessage]:
        return (
            self.db.query(ChatMessage)
            .filter(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.id.asc())
            .all()
        )

    def set_state(self, session: ChatSession, key: str, value) -> None:
        st = dict(session.state or {})
        st[key] = value
        session.state = st
        self.db.commit()

    def get_state(self, session: ChatSession, key: str, default=None):
        return (session.state or {}).get(key, default)

    def set_summary(self, session: ChatSession, summary: str) -> None:
        session.summary = summary
        self.db.commit()

    def set_last_agent(self, session: ChatSession, agent: str) -> None:
        session.last_agent = agent
        self.db.commit()

    def reset(self, session: ChatSession) -> None:
        self.db.query(ChatMessage).filter(ChatMessage.session_id == session.id).delete()
        session.summary = ""
        session.state = {}
        session.turn_count = 0
        session.last_agent = "router"
        self.db.commit()

    def to_openai_messages(self, session: ChatSession, window_size: int = 6) -> List[dict]:
        """Build message list with sliding window + compressed summary."""
        msgs: List[dict] = []
        if session.summary:
            msgs.append({"role": "system", "content": f"Conversation summary (older turns): {session.summary}"})
        recent = self.recent_messages(session, limit=window_size * 2)
        for m in recent:
            if m.role in ("user", "assistant", "system"):
                msgs.append({"role": m.role, "content": m.content or ""})
            elif m.role == "tool":
                msgs.append({"role": "tool", "content": m.content or "", "tool_call_id": (m.tool_calls or {}).get("id", "t")})
        return msgs