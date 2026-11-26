"""Order tracking service."""
from __future__ import annotations

from typing import List, Optional

from sqlalchemy.orm import Session

from athena.db.models import Order


class OrderService:
    def __init__(self, db: Session):
        self.db = db

    def get_by_number(self, order_number: str) -> Optional[dict]:
        if not order_number:
            return None
        o = self.db.query(Order).filter(Order.order_number.ilike(order_number.strip())).first()
        return o.to_dict() if o else None

    def list_for_phone(self, phone: str, limit: int = 10) -> List[dict]:
        q = self.db.query(Order)
        if phone:
            q = q.filter(Order.customer_phone == phone)
        rows = q.order_by(Order.created_at.desc()).limit(limit).all()
        return [o.to_dict() for o in rows]

    def latest_for_phone(self, phone: str) -> Optional[dict]:
        rows = self.list_for_phone(phone, limit=1)
        return rows[0] if rows else None

    def status_summary(self, order: dict) -> str:
        status = order.get("status", "unknown")
        msgs = {
            "processing": "Your order is being prepared.",
            "shipped": f"Shipped via {order.get('carrier','')} (tracking: {order.get('tracking_number','')}).",
            "delivered": "Delivered. Enjoy!",
            "cancelled": "This order was cancelled.",
            "refunded": "Refunded.",
        }
        base = msgs.get(status, "Status unknown.")
        if order.get("estimated_delivery"):
            base += f" ETA: {order['estimated_delivery']}."
        return base