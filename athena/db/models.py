"""SQLAlchemy models."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, JSON,
)
from sqlalchemy.orm import relationship

from athena.db.session import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String(64), unique=True, index=True, nullable=False)
    name = Column(String(256), nullable=False)
    category = Column(String(128), index=True, nullable=False)
    price = Column(Float, nullable=False)
    currency = Column(String(8), default="USD")
    stock = Column(Integer, default=0)
    rating = Column(Float, default=4.5)
    description = Column(Text, default="")
    tags = Column(JSON, default=list)
    image_url = Column(String(512), default="")

    def to_dict(self) -> dict:
        return {
            "id": self.id, "sku": self.sku, "name": self.name,
            "category": self.category, "price": self.price,
            "currency": self.currency, "stock": self.stock,
            "rating": self.rating, "description": self.description,
            "tags": self.tags or [], "image_url": self.image_url,
        }


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String(32), unique=True, index=True, nullable=False)
    customer_phone = Column(String(32), index=True, nullable=False)
    status = Column(String(32), default="processing", index=True)  # processing|shipped|delivered|cancelled|refunded
    total = Column(Float, default=0.0)
    currency = Column(String(8), default="USD")
    tracking_number = Column(String(64), default="")
    carrier = Column(String(64), default="")
    estimated_delivery = Column(String(64), default="")
    items = Column(JSON, default=list)  # [{sku,name,qty,price}]
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)

    def to_dict(self) -> dict:
        return {
            "id": self.id, "order_number": self.order_number,
            "customer_phone": self.customer_phone, "status": self.status,
            "total": self.total, "currency": self.currency,
            "tracking_number": self.tracking_number, "carrier": self.carrier,
            "estimated_delivery": self.estimated_delivery,
            "items": self.items or [], "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id = Column(Integer, primary_key=True, index=True)
    ticket_number = Column(String(32), unique=True, index=True, nullable=False)
    customer_phone = Column(String(32), index=True, nullable=False)
    category = Column(String(64), default="general")  # billing|shipping|product|account|general
    priority = Column(String(16), default="normal")  # low|normal|high|urgent
    status = Column(String(16), default="open")  # open|in_progress|resolved|closed
    subject = Column(String(256), default="")
    description = Column(Text, default="")
    resolution = Column(Text, default="")
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)

    def to_dict(self) -> dict:
        return {
            "id": self.id, "ticket_number": self.ticket_number,
            "customer_phone": self.customer_phone, "category": self.category,
            "priority": self.priority, "status": self.status,
            "subject": self.subject, "description": self.description,
            "resolution": self.resolution,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, index=True)
    phone = Column(String(32), unique=True, index=True, nullable=False)
    user_name = Column(String(128), default="")
    language = Column(String(8), default="en")
    state = Column(JSON, default=dict)  # arbitrary session state
    summary = Column(Text, default="")  # compressed summary of older turns
    turn_count = Column(Integer, default=0)
    last_agent = Column(String(32), default="router")
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)

    messages = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id"), index=True, nullable=False)
    role = Column(String(16), nullable=False)  # user|assistant|system|tool
    content = Column(Text, default="")
    agent = Column(String(32), default="")
    tool_calls = Column(JSON, default=None)
    tokens = Column(Integer, default=0)
    latency_ms = Column(Float, default=0.0)
    created_at = Column(DateTime, default=_now)

    session = relationship("ChatSession", back_populates="messages")