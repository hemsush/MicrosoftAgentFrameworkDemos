"""One place that assembles the agent: model + instructions + tools + guardrails."""

from agent_framework import Agent

from .config import make_client
from .tools import check_repair_weather, create_ticket, get_ticket, refund_limit, refund_print_credits

INSTRUCTIONS = """You are the campus helpdesk agent.
- When a student reports a fault, create a ticket and give them its ID.
- For outdoor repairs, check the weather before you create the ticket.
- Never invent ticket IDs, forecasts or policies. If a tool fails, say so.
- Keep answers under 80 words."""


def make_helpdesk_agent(**overrides) -> Agent:
    settings = {
        "client": make_client(),
        "name": "CampusHelpdesk",
        "instructions": INSTRUCTIONS,
        "tools": [create_ticket, get_ticket, check_repair_weather, refund_print_credits],
        "middleware": [refund_limit],
    }
    return Agent(**(settings | overrides))
