"""WhatsApp Cloud API client (with mock mode)."""
from __future__ import annotations

import logging
from typing import Any

import httpx

from athena.config import settings

log = logging.getLogger("athena.whatsapp")


class WhatsAppClient:
    def __init__(self):
        self.mock = settings.whatsapp_mock or not settings.whatsapp_access_token

    async def send_text(self, to: str, body: str) -> dict[str, Any]:
        if self.mock:
            log.info("[MOCK WA SEND] to=%s body=%s", to, body)
            return {"mock": True, "to": to, "body": body, "message_id": f"mock-{to}-{hash(body) & 0xffff}"}
        url = f"https://graph.facebook.com/{settings.whatsapp_api_version}/{settings.whatsapp_phone_number_id}/messages"
        headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}", "Content-Type": "application/json"}
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": body},
        }
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(url, json=payload, headers=headers)
            r.raise_for_status()
            return r.json()

    async def mark_read(self, message_id: str) -> dict[str, Any]:
        if self.mock:
            return {"mock": True}
        url = f"https://graph.facebook.com/{settings.whatsapp_api_version}/{settings.whatsapp_phone_number_id}/messages"
        headers = {"Authorization": f"Bearer {settings.whatsapp_access_token}", "Content-Type": "application/json"}
        payload = {"messaging_product": "whatsapp", "status": "read", "message_id": message_id}
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(url, json=payload, headers=headers)
            r.raise_for_status()
            return r.json()


whatsapp_client = WhatsAppClient()