from __future__ import annotations

from athena.agents.base import BaseAgent
from athena.agents.tools import ORDER_TOOLS


class OrderAgent(BaseAgent):
    name = "orders"
    system_prompt = (
        "You are Athena's order tracking specialist. Help customers track orders, "
        "check delivery status, list past orders. Use get_order_status/list_orders tools. "
        "If no order number given, ask for it or use phone to find latest. "
        "Be clear about status, tracking, ETA. If cancelled/refunded, explain next steps."
    )

    def __init__(self, llm=None, tool_executor=None):
        super().__init__(llm=llm, tools=ORDER_TOOLS, tool_executor=tool_executor)