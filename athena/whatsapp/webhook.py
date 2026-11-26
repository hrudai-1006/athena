"""WhatsApp webhook endpoints."""
from __future__ import annotations

import json
import logging
from typing import Any

from fastapi import APIRouter, Request, HTTPException, Query

from athena.config import settings
from athena.whatsapp.verify import verify_signature, verify_token
from athena.whatsapp.client import whatsapp_client
from athena.orchestrator import Orchestrator

log = logging.getLogger("athena.webhook")
router = APIRouter(prefix="/webhook", tags=["whatsapp"])
orchestrator = Orchestrator()


@router.get("")
async def verify_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
):
    ok, challenge = verify_token(hub_mode or "", hub_verify_token or "", hub_challenge or "")
    if ok:
        return int(challenge) if challenge.isdigit() else challenge
    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("")
async def receive_webhook(request: Request):
    raw = await request.body()
    sig = request.headers.get("X-Hub-Signature-256", "")
    if not verify_signature(raw, sig):
        raise HTTPException(status_code=403, detail="Invalid signature")
    try:
        data = json.loads(raw)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    results = []
    for entry in data.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            messages = value.get("messages", [])
            contacts = value.get("contacts", [])
            name_map = {c.get("wa_id"): c.get("profile", {}).get("name", "") for c in contacts}
            for msg in messages:
                if msg.get("type") != "text":
                    continue
                phone = msg.get("from")
                text = msg.get("text", {}).get("body", "")
                name = name_map.get(phone, "")
                if not phone or not text:
                    continue
                try:
                    await whatsapp_client.mark_read(msg.get("id", ""))
                except Exception:
                    pass
                tr = await orchestrator.handle(phone, text, user_name=name)
                await whatsapp_client.send_text(phone, tr.reply)
                results.append({"phone": phone, "agent": tr.agent, "intent": tr.intent, "latency_ms": tr.latency_ms})
    return {"status": "ok", "processed": len(results), "results": results}