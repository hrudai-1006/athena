import pytest
from athena.db.session import SessionLocal
from athena.commerce.catalog import CatalogService

def test_search_returns_results():
    db = SessionLocal()
    cs = CatalogService(db)
    res = cs.search("earbuds")
    assert len(res) >= 1
    assert any("Earbuds" in r["name"] for r in res)
    db.close()

def test_categories():
    db = SessionLocal()
    cs = CatalogService(db)
    cats = cs.categories()
    assert "Audio" in cats
    assert len(cats) >= 5
    db.close()

def test_price_filter():
    db = SessionLocal()
    cs = CatalogService(db)
    res = cs.search("", min_price=200, max_price=300)
    assert all(200 <= r["price"] <= 300 for r in res)
    db.close()

def test_get_product():
    db = SessionLocal()
    cs = CatalogService(db)
    p = cs.get("ATH-003")
    assert p is not None
    assert p["sku"] == "ATH-003"
    db.close()