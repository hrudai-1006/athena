import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest
from athena.db.session import Base, engine, SessionLocal
from scripts.seed_db import seed_products, seed_orders, seed_tickets


@pytest.fixture(autouse=True, scope="session")
def _seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_products(db)
        seed_orders(db)
        seed_tickets(db)
    finally:
        db.close()
    yield