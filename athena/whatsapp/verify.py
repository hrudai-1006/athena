"""Webhook verification and signature validation."""
from __future__ import annotations

import hashlib
import hmac

from athena.config import settings


def verify_signature(payload: bytes, signature_header: str) -> bool:
    if not settings.whatsapp_app_secret:
        return True  # skip in dev/mock
    if not signature_header:
        return False
    # header format: sha256=<hex>
    expected = "sha256=" + hmac.new(settings.whatsapp_app_secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


def verify_token(mode: str, token: str, challenge: str) -> tuple[bool, str]:
    if mode == "subscribe" and token == settings.whatsapp_verify_token:
        return True, challenge
    return False, ""