import pytest
import asyncio
from athena.orchestrator import Orchestrator

def test_catalog_routing():
    orch = Orchestrator()
    tr = asyncio.get_event_loop().run_until_complete(orch.handle("+1AG1", "Find me a wireless mouse"))
    assert tr.agent == "catalog"
    assert tr.intent == "catalog"
    assert len(tr.reply) > 0

def test_order_routing():
    orch = Orchestrator()
    tr = asyncio.get_event_loop().run_until_complete(orch.handle("+1AG2", "Track order ORD-2005"))
    assert tr.agent == "orders"
    assert "ORD-2005" in tr.reply or "order" in tr.reply.lower()

def test_support_routing():
    orch = Orchestrator()
    tr = asyncio.get_event_loop().run_until_complete(orch.handle("+1AG3", "My package arrived damaged"))
    assert tr.agent == "support"
    assert "TKT-" in tr.reply

def test_general_greeting():
    orch = Orchestrator()
    tr = asyncio.get_event_loop().run_until_complete(orch.handle("+1AG4", "Hello"))
    assert tr.agent == "general"

def test_multi_turn_context():
    orch = Orchestrator()
    asyncio.get_event_loop().run_until_complete(orch.handle("+1AG5", "Hi"))
    tr = asyncio.get_event_loop().run_until_complete(orch.handle("+1AG5", "Search earbuds"))
    assert tr.agent == "catalog"
    assert "Earbuds" in tr.reply