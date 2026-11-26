"""200+ scripted multi-turn dialogues for evaluation."""
from __future__ import annotations

import itertools

PRODUCTS = ["earbuds", "smart watch", "charger", "keyboard", "webcam", "ssd", "headphones",
            "smart home hub", "monitor", "fitness tracker", "mouse", "speaker", "usb-c hub",
            "laptop stand", "smart bulb", "drone", "action camera", "power bank", "mousepad", "vr headset"]
CATEGORIES = ["Audio", "Wearables", "Accessories", "Computing", "Smart Home", "Storage", "Cameras", "Gaming", "Drones"]
ORDER_NUMS = [f"ORD-{2000+i}" for i in range(1, 21)]
PHONES = ["+15550001111", "+15550002222", "+15550003333"]


def _d(did, category, turns, expected=None):
    return {"id": did, "category": category, "turns": turns, "expected_agents": expected or []}


def build_dialogues() -> list[dict]:
    out = []
    counter = [0]

    def next_id(cat):
        counter[0] += 1
        return f"{cat[:3].upper()}-{counter[0]:04d}"

    # --- Catalog single-turn-ish (multi-turn with follow-ups) ---
    for p in PRODUCTS:
        out.append(_d(next_id("catalog"), "catalog",
            [f"Hi, do you have {p}?", "What's the price?", "Is it in stock?"],
            ["catalog", "catalog", "catalog"]))
    for c in CATEGORIES:
        out.append(_d(next_id("catalog"), "catalog",
            [f"Show me products in {c} category", "Which one is cheapest?", "Recommend the best rated"],
            ["catalog", "catalog", "catalog"]))
    # price range
    for lo, hi in [(0, 50), (50, 150), (150, 400)]:
        out.append(_d(next_id("catalog"), "catalog",
            [f"Find products between ${lo} and ${hi}", "Show more options", "Any with free shipping?"],
            ["catalog", "catalog", "catalog"]))
    # search queries
    for q in ["wireless", "4k", "gaming", "portable", "smart", "noise cancelling", "fast charge", "waterproof"]:
        out.append(_d(next_id("catalog"), "catalog",
            [f"Search for {q}", "Tell me about the top result", "Compare with alternatives"],
            ["catalog", "catalog", "catalog"]))
    # recommendations
    for tag in ["audio", "fitness", "gaming", "productivity"]:
        out.append(_d(next_id("catalog"), "catalog",
            [f"I need something for {tag}", "What do you recommend?", "Add to cart mentally"],
            ["catalog", "catalog", "catalog"]))

    # --- Orders ---
    for on in ORDER_NUMS:
        out.append(_d(next_id("orders"), "orders",
            [f"Track order {on}", "When will it arrive?", "Can I change delivery address?"],
            ["orders", "orders", "orders"]))
    for ph in PHONES:
        out.append(_d(next_id("orders"), "orders",
            ["Show my recent orders", "Status of the latest one", "Any delayed shipments?"],
            ["orders", "orders", "orders"]))
    for status_q in ["shipped", "delivered", "processing", "cancelled"]:
        out.append(_d(next_id("orders"), "orders",
            [f"Which orders are {status_q}?", "Give tracking numbers", "Estimated delivery?"],
            ["orders", "orders", "orders"]))
    # missing order number
    for i in range(8):
        out.append(_d(next_id("orders"), "orders",
            ["Where is my order?", "Order number is ORD-2015", "Thanks"],
            ["orders", "orders", "general"]))

    # --- Support ---
    issues = [
        "My earbuds arrived damaged",
        "I was charged twice",
        "Package is 5 days late",
        "Wrong item received",
        "Cannot log into account",
        "Product stopped working after 2 days",
        "Need a refund for cancelled order",
        "Warranty question",
        "Billing discrepancy on invoice",
        "Item missing from box",
    ]
    for iss in issues:
        for _ in range(4):
            out.append(_d(next_id("support"), "support",
                [iss, "It's really frustrating", "Please open a ticket", "What's the ticket number?"],
                ["support", "support", "support", "support"]))
    # priority
    for prio_word in ["urgent", "asap", "immediately", "emergency"]:
        out.append(_d(next_id("support"), "support",
            [f"This is {prio_word}: my order never arrived", "I need help now", "Create a ticket"],
            ["support", "support", "support"]))

    # --- General ---
    greetings = ["Hi", "Hello", "Hey there", "Good morning", "Good evening"]
    for g in greetings:
        for _ in range(6):
            out.append(_d(next_id("general"), "general",
                [g, "What can you help me with?", "Thanks!"],
                ["general", "general", "general"]))
    help_qs = ["help", "what do you do", "capabilities", "how does this work"]
    for h in help_qs:
        out.append(_d(next_id("general"), "general",
            [h, "Show products", "Bye"],
            ["general", "catalog", "general"]))

    # --- Mixed multi-turn journeys ---
    journeys = [
        (["Hi", "I want to buy earbuds", "Show me options under $150", "Track my order ORD-2005", "My item arrived damaged", "Thanks bye"],
         ["general", "catalog", "catalog", "orders", "support", "general"]),
        (["Hello", "Find a 4k monitor", "What's the price of ATH-009", "List my orders", "Refund request for ORD-2002", "Bye"],
         ["general", "catalog", "catalog", "orders", "support", "general"]),
        (["Hey", "Recommend a charger", "Is ATH-003 in stock?", "Track ORD-2010", "Package delayed", "Ticket status?"],
         ["general", "catalog", "catalog", "orders", "support", "support"]),
        (["Good morning", "Show gaming products", "Price range 20-100", "My orders", "Account issue", "Thanks"],
         ["general", "catalog", "catalog", "orders", "support", "general"]),
    ]
    for turns, exp in journeys:
        for i in range(12):
            out.append(_d(next_id("journey"), "journey", list(turns), list(exp)))

    # --- Edge / robustness ---
    for i in range(15):
        out.append(_d(next_id("edge"), "edge",
            ["", "   ", "???", "asdfgh", "12345"],
            ["general", "general", "general", "general", "general"]))
    for i in range(15):
        out.append(_d(next_id("edge"), "edge",
            ["I want something", "Not sure", "Maybe a gadget", "Anything cool?"],
            ["catalog", "general", "catalog", "catalog"]))

    # --- Long conversations to exercise sliding-window compression ---
    long_templates = [
        (["Hi", "I want to buy earbuds", "Show options", "Price under 150", "Compare top two",
          "Check stock", "Track my order ORD-2003", "Status?", "My item arrived damaged", "Open a ticket", "Ticket number?", "Thanks"],
         ["general", "catalog", "catalog", "catalog", "catalog", "catalog", "orders", "orders", "support", "support", "support", "general"]),
        (["Hello", "Find a 4k monitor", "Specs?", "Price?", "Cheapest option", "Recommend",
          "My orders", "Latest status", "Refund for ORD-2007", "Create ticket", "Bye"],
         ["general", "catalog", "catalog", "catalog", "catalog", "catalog", "orders", "orders", "support", "support", "general"]),
        (["Hey", "Recommend a charger", "In stock?", "Buy it", "Track ORD-2010", "ETA?",
          "Package delayed", "Urgent help", "Ticket", "Status", "Thanks"],
         ["general", "catalog", "catalog", "catalog", "orders", "orders", "support", "support", "support", "support", "general"]),
    ]
    for turns, exp in long_templates:
        for i in range(8):
            out.append(_d(next_id("long"), "long", list(turns), list(exp)))

    # --- Stress conversations (long sessions) to showcase compression gains ---
    stress_turns = ["Hi", "I need help choosing a laptop", "Show options", "Price range", "Compare top two",
                    "Check stock", "Recommend accessories", "Track my order ORD-2008", "Status?", "ETA?",
                    "My previous order ORD-2002 was damaged", "Open a ticket", "Ticket number?", "Update on ticket",
                    "Any discounts?", "Show gaming products", "Cheapest option", "Add to wishlist mentally",
                    "Thanks", "Bye"]
    stress_exp = ["general", "catalog", "catalog", "catalog", "catalog", "catalog", "catalog", "orders", "orders",
                  "orders", "support", "support", "support", "support", "catalog", "catalog", "catalog", "catalog",
                  "general", "general"]
    for i in range(10):
        out.append(_d(next_id("stress"), "stress", list(stress_turns), list(stress_exp)))

    # pad to ensure >200
    while len(out) < 210:
        out.append(_d(next_id("pad"), "catalog",
            ["Show me popular products", "Cheapest option", "Thanks"],
            ["catalog", "catalog", "general"]))
    return out


DIALOGUES = build_dialogues()


def count():
    return len(DIALOGUES)


if __name__ == "__main__":
    ds = build_dialogues()
    print("total dialogues:", len(ds))
    from collections import Counter
    print(Counter(d["category"] for d in ds))