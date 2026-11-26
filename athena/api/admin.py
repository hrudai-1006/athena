"""Admin / demo endpoints."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from athena.orchestrator import Orchestrator
from athena.db.session import SessionLocal
from athena.db.models import ChatSession, ChatMessage, Order, Product, SupportTicket
from athena.commerce.catalog import CatalogService
from athena.commerce.orders import OrderService
from athena.commerce.support import SupportService
from athena.state.session import SessionStore

router = APIRouter(prefix="/admin", tags=["admin"])
orchestrator = Orchestrator()


class ChatRequest(BaseModel):
    phone: str = "+15550009999"
    message: str
    user_name: Optional[str] = ""


@router.post("/chat")
async def chat(req: ChatRequest):
    tr = await orchestrator.handle(req.phone, req.message, user_name=req.user_name or "")
    return {
        "phone": tr.phone, "agent": tr.agent, "intent": tr.intent,
        "reply": tr.reply, "tool_calls": tr.tool_calls, "tool_results": tr.tool_results,
        "tokens": {"prompt": tr.prompt_tokens, "completion": tr.completion_tokens, "total": tr.total_tokens},
        "latency_ms": tr.latency_ms, "compression": tr.compression, "session_turns": tr.session_turns,
    }


@router.get("/sessions/{phone}")
async def session_detail(phone: str):
    db = SessionLocal()
    try:
        store = SessionStore(db)
        s = db.query(ChatSession).filter(ChatSession.phone == phone).first()
        if not s:
            raise HTTPException(404, "session not found")
        msgs = store.all_messages(s)
        return {
            "phone": s.phone, "user_name": s.user_name, "turn_count": s.turn_count,
            "summary": s.summary, "state": s.state, "last_agent": s.last_agent,
            "messages": [{"id": m.id, "role": m.role, "content": m.content, "agent": m.agent, "tokens": m.tokens, "latency_ms": m.latency_ms} for m in msgs],
        }
    finally:
        db.close()


@router.post("/sessions/{phone}/reset")
async def reset_session(phone: str):
    db = SessionLocal()
    try:
        store = SessionStore(db)
        s = db.query(ChatSession).filter(ChatSession.phone == phone).first()
        if not s:
            raise HTTPException(404, "session not found")
        store.reset(s)
        return {"status": "reset", "phone": phone}
    finally:
        db.close()


@router.get("/products")
async def products(q: str = "", category: str = "", limit: int = 20):
    db = SessionLocal()
    try:
        cs = CatalogService(db)
        return cs.search(query=q, category=category or None, limit=limit)
    finally:
        db.close()


@router.get("/orders")
async def orders(phone: str = "", limit: int = 20):
    db = SessionLocal()
    try:
        os_ = OrderService(db)
        return os_.list_for_phone(phone, limit=limit) if phone else [o.to_dict() for o in db.query(Order).limit(limit).all()]
    finally:
        db.close()


@router.get("/tickets")
async def tickets(phone: str = "", limit: int = 20):
    db = SessionLocal()
    try:
        ss = SupportService(db)
        return ss.list_for_phone(phone, limit=limit) if phone else [t.to_dict() for t in db.query(SupportTicket).limit(limit).all()]
    finally:
        db.close()

@router.get("/stats")
async def stats():
    db = SessionLocal()
    try:
        return {
            "products": db.query(Product).count(),
            "orders": db.query(Order).count(),
            "tickets": db.query(SupportTicket).count(),
            "sessions": db.query(ChatSession).count(),
            "messages": db.query(ChatMessage).count(),
        }
    finally:
        db.close()