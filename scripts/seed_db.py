"""Seed the database with catalog + sample orders + tickets."""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from athena.db.session import Base, engine, SessionLocal
from athena.db.models import Product, Order, SupportTicket, ChatSession
from athena.config import settings

PRODUCTS_FILE = ROOT / "data" / "products.json"


def seed_products(db) -> int:
    if db.query(Product).count() > 0:
        return 0
    items = json.loads(PRODUCTS_FILE.read_text())
    n = 0
    for p in items:
        db.add(Product(
            sku=p["sku"], name=p["name"], category=p["category"],
            price=p["price"], stock=p["stock"], rating=p["rating"],
            description=p["description"], tags=p["tags"],
            image_url=p.get("image_url", ""),
        ))
        n += 1
    db.commit()
    return n


def seed_orders(db) -> int:
    if db.query(Order).count() > 0:
        return 0
    phones = ["+15550001111", "+15550002222", "+15550003333", "+15550004444"]
    statuses = ["processing", "shipped", "delivered", "cancelled"]
    carriers = ["UPS", "FedEx", "USPS", "DHL"]
    products = db.query(Product).all()
    n = 0
    for i in range(1, 21):
        phone = random.choice(phones)
        status = random.choice(statuses)
        items = random.sample(products, k=random.randint(1, 3))
        order_items = [{"sku": p.sku, "name": p.name, "qty": random.randint(1, 2), "price": p.price} for p in items]
        total = round(sum(it["qty"] * it["price"] for it in order_items), 2)
        tracking = f"TRK{100000 + i}" if status in ("shipped", "delivered") else ""
        est = random.choice(["2-3 business days", "Tomorrow", "5-7 business days", "Delivered"])
        db.add(Order(
            order_number=f"ORD-{2000 + i}",
            customer_phone=phone,
            status=status,
            total=total,
            tracking_number=tracking,
            carrier=random.choice(carriers) if tracking else "",
            estimated_delivery=est,
            items=order_items,
        ))
        n += 1
    db.commit()
    return n


def seed_tickets(db) -> int:
    if db.query(SupportTicket).count() > 0:
        return 0
    subjects = [
        ("billing", "Charged twice for order", "high"),
        ("shipping", "Package delayed", "normal"),
        ("product", "Item arrived damaged", "high"),
        ("account", "Cannot reset password", "normal"),
        ("general", "Question about warranty", "low"),
    ]
    n = 0
    for i, (cat, subj, prio) in enumerate(subjects, start=1):
        db.add(SupportTicket(
            ticket_number=f"TKT-{3000 + i}",
            customer_phone="+15550001111",
            category=cat, priority=prio, status="open",
            subject=subj, description=f"Customer reports: {subj}.",
        ))
        n += 1
    db.commit()
    return n


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        print("products:", seed_products(db))
        print("orders:", seed_orders(db))
        print("tickets:", seed_tickets(db))
    finally:
        db.close()


if __name__ == "__main__":
    main()