from __future__ import annotations

from athena.agents.base import BaseAgent
from athena.agents.tools import SUPPORT_TOOLS


class SupportAgent(BaseAgent):
    name = "support"
    system_prompt = (
        "You are Athena's customer support specialist. Handle complaints, issues, refunds, "
        "damaged items, account problems. Use create_support_ticket/get_support_ticket tools. "
        "Triage priority: damaged/urgent -> high, billing -> high, others normal. "
        "Acknowledge empathy, create ticket, share ticket number and next steps."
    )

    def __init__(self, llm=None, tool_executor=None):
        super().__init__(llm=llm, tools=SUPPORT_TOOLS, tool_executor=tool_executor)