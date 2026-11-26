import pytest
import asyncio
from athena.db.session import SessionLocal
from athena.state.session import SessionStore
from athena.state.compression import StateCompressor
from athena.llm.client import get_llm

def test_compression_reduces():
    db = SessionLocal()
    store = SessionStore(db)
    phone = "+1COMP"
    # reset
    s = store.get_or_create(phone)
    store.reset(s)
    s = store.get_or_create(phone)
    # add many messages
    for i in range(12):
        store.add_message(s, "user", f"user message {i} about product {i}")
        store.add_message(s, "assistant", f"assistant reply {i}")
    msgs = store.all_messages(s)
    comp = StateCompressor(llm=get_llm(), window_size=4)
    assert comp.needs_compression(s, msgs)
    new_summary, metrics = asyncio.get_event_loop().run_until_complete(comp.compress(s, msgs))
    assert metrics["compressed"] is True
    assert metrics["tokens_saved"] >= 0
    assert len(new_summary) > 0
    db.close()

def test_to_openai_messages_window():
    db = SessionLocal()
    store = SessionStore(db)
    phone = "+1WIN"
    s = store.get_or_create(phone)
    store.reset(s)
    s = store.get_or_create(phone)
    for i in range(10):
        store.add_message(s, "user", f"q{i}")
        store.add_message(s, "assistant", f"a{i}")
    s2 = store.get_or_create(phone)
    msgs = store.to_openai_messages(s2, window_size=3)
    # should not include all 20
    assert len(msgs) <= 3*2 + 2
    db.close()