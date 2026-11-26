"""Tool schemas and executor for commerce operations."""
from __future__ import annotations

import json
from typing import Any, Callable

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "search_catalog",
            "description": "Search the product catalog by keyword, category, or price range. Returns matching products.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Free-text search query"},
                    "category": {"type": "string", "description": "Optional category filter"},
                    "min_price": {"type": "number", "description": "Minimum price"},
                    "max_price": {"type": "number", "description": "Maximum price"},
                    "limit": {"type": "integer", "description": "Max results (default 5)"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_product",
            "description": "Get details for a product by SKU.",
            "parameters": {
                "type": "object",
                "properties": {"sku": {"type": "string"}},
                "required": ["sku"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_categories",
            "description": "List available product categories.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_order_status",
            "description": "Get status and tracking for an order by order number.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_number": {"type": "string", "description": "Order number like ORD-2001"},
                    "phone": {"type": "string", "description": "Customer phone (optional fallback)"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_orders",
            "description": "List recent orders for a customer phone.",
            "parameters": {
                "type": "object",
                "properties": {"phone": {"type": "string"}, "limit": {"type": "integer"}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_support_ticket",
            "description": "Create a support ticket for an issue/complaint.",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "enum": ["billing", "shipping", "product", "account", "general"]},
                    "subject": {"type": "string"},
                    "description": {"type": "string"},
                    "priority": {"type": "string", "enum": ["low", "normal", "high", "urgent"]},
                },
                "required": ["subject", "description"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_support_ticket",
            "description": "Get a support ticket by ticket number.",
            "parameters": {
                "type": "object",
                "properties": {"ticket_number": {"type": "string"}},
                "required": ["ticket_number"],
            },
        },
    },
]

CATALOG_TOOLS = [t for t in TOOL_SCHEMAS if t["function"]["name"] in ("search_catalog", "get_product", "list_categories")]
ORDER_TOOLS = [t for t in TOOL_SCHEMAS if t["function"]["name"] in ("get_order_status", "list_orders")]
SUPPORT_TOOLS = [t for t in TOOL_SCHEMAS if t["function"]["name"] in ("create_support_ticket", "get_support_ticket")]
ALL_TOOLS = TOOL_SCHEMAS


class ToolExecutor:
    """Executes tool calls against DB services. db session provided per request."""

    def __init__(self, db, phone: str = ""):
        self.db = db
        self.phone = phone
        from athena.commerce.catalog import CatalogService
        from athena.commerce.orders import OrderService
        from athena.commerce.support import SupportService
        self.catalog = CatalogService(db)
        self.orders = OrderService(db)
        self.support = SupportService(db)

    async def execute(self, name: str, args: dict, context: dict | None = None) -> Any:
        phone = (context or {}).get("phone") or self.phone or ""
        if name == "search_catalog":
            return self.catalog.search(
                query=args.get("query", ""),
                category=args.get("category"),
                min_price=args.get("min_price"),
                max_price=args.get("max_price"),
                limit=args.get("limit", 5),
            )
        if name == "get_product":
            return self.catalog.get(args["sku"])
        if name == "list_categories":
            return self.catalog.categories()
        if name == "get_order_status":
            on = args.get("order_number", "")
            if not on and phone:
                o = self.orders.latest_for_phone(phone)
                return o
            o = self.orders.get_by_number(on)
            if o is None and phone:
                o = self.orders.latest_for_phone(phone)
            return o
        if name == "list_orders":
            p = args.get("phone") or phone
            return self.orders.list_for_phone(p, limit=args.get("limit", 10))
        if name == "create_support_ticket":
            return self.support.create(
                phone=phone,
                category=args.get("category", "general"),
                subject=args.get("subject", ""),
                description=args.get("description", ""),
                priority=args.get("priority", "normal"),
            )
        if name == "get_support_ticket":
            return self.support.get(args["ticket_number"])
        return {"error": f"unknown tool {name}"}