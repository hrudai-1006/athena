"""Base agent abstractions."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from athena.llm.client import LLMClient, LLMResponse, get_llm


@dataclass
class AgentResult:
    agent: str
    text: str = ""
    tool_calls: list[dict] = field(default_factory=list)
    tool_results: list[dict] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_ms: float = 0.0
    iterations: int = 0
    error: Optional[str] = None


class BaseAgent:
    name: str = "base"
    system_prompt: str = "You are a helpful assistant."

    def __init__(self, llm: Optional[LLMClient] = None, tools: Optional[list[dict]] = None, tool_executor: Optional[Callable] = None, system_prompt: Optional[str] = None):
        self.llm = llm or get_llm()
        self.tools = tools or []
        self.tool_executor = tool_executor
        if system_prompt:
            self.system_prompt = system_prompt

    async def run(self, messages: list[dict], context: Optional[dict] = None) -> AgentResult:
        t0 = time.perf_counter()
        result = AgentResult(agent=self.name)
        working = [{"role": "system", "content": self.system_prompt}] + list(messages)
        max_iters = 4
        for it in range(max_iters):
            result.iterations = it + 1
            # After tool results are available, force a final text answer (no more tool calls)
            has_tool_result = any(m.get("role") == "tool" for m in working)
            tools_to_use = None if has_tool_result else (self.tools if self.tools else None)
            resp: LLMResponse = await self.llm.chat(working, tools=tools_to_use)
            result.prompt_tokens += resp.prompt_tokens
            result.completion_tokens += resp.completion_tokens
            result.total_tokens += resp.total_tokens

            if resp.tool_calls:
                # append assistant message with tool_calls
                working.append({"role": "assistant", "content": resp.text or "", "tool_calls": [
                    {"id": tc["id"], "type": "function", "function": {"name": tc["name"], "arguments": __import__("json").dumps(tc["arguments"])}}
                    for tc in resp.tool_calls
                ]})
                for tc in resp.tool_calls:
                    result.tool_calls.append({"name": tc["name"], "arguments": tc["arguments"]})
                    # execute
                    out = None
                    if self.tool_executor:
                        try:
                            out = await self._maybe_await(self.tool_executor(tc["name"], tc["arguments"], context))
                        except Exception as e:
                            out = {"error": str(e)}
                    else:
                        out = {"error": "no executor"}
                    result.tool_results.append({"name": tc["name"], "result": out})
                    working.append({"role": "tool", "tool_call_id": tc["id"], "content": __import__("json").dumps(out, default=str)})
                continue
            # final text
            result.text = resp.text or ""
            break
        else:
            if not result.text:
                result.text = "I'm sorry, I couldn't complete that request."

        result.latency_ms = (time.perf_counter() - t0) * 1000
        return result

    async def _maybe_await(self, val):
        import asyncio
        if asyncio.iscoroutine(val):
            return await val
        return val