import asyncio
from athena.eval.dialogues import build_dialogues, count
from athena.eval.runner import EvalRunner

def test_dialogue_count():
    ds = build_dialogues()
    assert len(ds) >= 200

def test_eval_smoke():
    ds = build_dialogues()[:5]
    runner = EvalRunner(concurrency=2, window_size=6, enable_compression=True, db_url="sqlite:///./test_eval.db")
    res = asyncio.get_event_loop().run_until_complete(runner.run_all(ds))
    assert res["dialogues"] == 5
    assert res["total_turns"] > 0
    assert res["routing_accuracy"] >= 0.5