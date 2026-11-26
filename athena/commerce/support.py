"""Support ticket service."""
from __future__ import annotations

import random
import string
from typing import Optional

from sqlalchemy.orm import Session

from athena.db.models import SupportTicket


class SupportService:
    def __init__(self, db: Session):
        self.db = db

    def create(self, phone: str, category: str = "general", subject: str = "", description: str = "", priority: str = "normal") -> dict:
        num = "TKT-" + "".join(random.choices(string.digits, k=6))
        t = SupportTicket(
            ticket_number=num, customer_phone=phone, category=category,
            priority=priority, status="open", subject=subject[:256], description=description,
        )
        self.db.add(t)
        self.db.commit()
        self.db.refresh(t)
        return t.to_dict()

    def get(self, ticket_number: str) -> Optional[dict]:
        t = self.db.query(SupportTicket).filter(SupportTicket.ticket_number == ticket_number).first()
        return t.to_dict() if t else None

    def list_for_phone(self, phone: str, limit: int = 10) -> list[dict]:
        rows = self.db.query(SupportTicket).filter(SupportTicket.customer_phone == phone).order_by(SupportTicket.created_at.desc()).limit(limit).all()
        return [t.to_dict() for t in rows]

    def update_status(self, ticket_number: str, status: str, resolution: str = "") -> Optional[dict]:
        t = self.db.query(SupportTicket).filter(SupportTicket.ticket_number == ticket_number).first()
        if not t:
            return None
        t.status = status
        if resolution:
            t.resolution = resolution
        self.db.commit()
        self.db.refresh(t)
        return t.to_dict()

    CATEGORIES = ["billing", "shipping", "product", "account", "general"]
    PRIORITIES = ["low", "normal", "high", "urgent"]