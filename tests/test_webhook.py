import pytest
from fastapi.testclient import TestClient
from athena.main import app

client = TestClient(app)

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

def test_webhook_verify_ok():
    r = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "athena-verify-token", "hub.challenge": "12345"})
    assert r.status_code == 200
    assert r.text == "12345"

def test_webhook_verify_fail():
    r = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "12345"})
    assert r.status_code == 403

def test_admin_chat():
    r = client.post("/admin/chat", json={"phone": "+1777", "message": "Hi"})
    assert r.status_code == 200
    data = r.json()
    assert "reply" in data and len(data["reply"]) > 0
    assert data["agent"] in ("general", "catalog", "orders", "support")

def test_webhook_post_text():
    payload = {
        "entry": [{
            "changes": [{
                "value": {
                    "messages": [{"from": "+1888", "id": "m1", "type": "text", "text": {"body": "Hello"}}],
                    "contacts": [{"wa_id": "+1888", "profile": {"name": "Test"}}],
                }
            }]
        }]
    }
    r = client.post("/webhook", json=payload)
    assert r.status_code == 200
    assert r.json()["processed"] == 1