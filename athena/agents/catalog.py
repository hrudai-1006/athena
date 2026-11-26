from __future__ import annotations

from athena.agents.base import BaseAgent
from athena.agents.tools import CATALOG_TOOLS


class CatalogAgent(BaseAgent):
    name = "catalog"
    system_prompt = (
        "You are Athena's product catalog specialist. Help customers find products, "
        "compare options, check stock and prices. Use search_catalog/list_categories/get_product tools. "
        "Be concise, friendly, and recommend top picks. Format prices with currency. "
        "When results found, summarize 3-5 items with name, price, key feature. "
        "If nothing found, suggest alternatives or categories."
    )

    def __init__(self, llm=None, tool_executor=None):
        super().__init__(llm=llm, tools=CATALOG_TOOLS, tool_executor=tool_executor)