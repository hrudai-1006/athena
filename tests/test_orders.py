from athena.db.session import SessionLocal
from athena.commerce.orders import OrderService

def test_get_by_number():
    db = SessionLocal()
    os_ = OrderService(db)
    o = os_.get_by_number("ORD-2001")
    assert o is not None
    assert o["order_number"] == "ORD-2001"
    db.close()

def test_list_for_phone():
    db = SessionLocal()
    os_ = OrderService(db)
    rows = os_.list_for_phone("+15550003333")
    assert isinstance(rows, list)
    db.close()

def test_status_summary():
    db = SessionLocal()
    os_ = OrderService(db)
    o = os_.get_by_number("ORD-2001")
    s = os_.status_summary(o)
    assert isinstance(s, str) and len(s) > 0
    db.close()