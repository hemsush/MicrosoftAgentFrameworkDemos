"""The agent's hands. The model reads each name, docstring and type hint to
decide when and how to call a tool, so treat them as part of the prompt."""

from typing import Annotated, Literal
from uuid import uuid4

from agent_framework import FunctionInvocationContext, function_middleware, tool
from pydantic import Field

from . import store, weather

Category = Literal["network", "electrical", "plumbing", "printing", "other"]
Priority = Literal["low", "normal", "urgent"]
MAX_REFUND = 500


@tool(approval_mode="never_require")
def create_ticket(
    title: Annotated[str, Field(description="One-line summary of the fault", min_length=5, max_length=120)],
    category: Annotated[Category, Field(description="Team that should handle it")],
    priority: Annotated[Priority, Field(description="Use urgent only when someone could get hurt")] = "normal",
) -> str:
    """Create a campus support ticket. Use when a student reports something broken."""
    ticket_id = store.add_ticket(title, category, priority)
    return f"Created ticket {ticket_id} ({category}, {priority}): {title}"


@tool(approval_mode="never_require")
def get_ticket(
    ticket_id: Annotated[str, Field(description="Ticket ID such as T-0001", pattern=r"^T-\d{4}$")],
) -> str:
    """Look up the status of an existing ticket."""
    row = store.find_ticket(ticket_id)
    return f"{ticket_id}: {row['title']} is {row['status']} ({row['priority']})" if row else f"No ticket {ticket_id}."


@tool(approval_mode="never_require")
async def check_repair_weather(
    city: Annotated[str, Field(description="City name, for example Pune")],
) -> str:
    """Check whether tomorrow's weather is safe for outdoor repair work."""
    return await weather.repair_outlook(city)


@tool(approval_mode="always_require")  # the framework pauses until a person decides
def refund_print_credits(
    student_id: Annotated[str, Field(description="Student ID such as S1024", pattern=r"^S\d{3,}$")],
    credits: Annotated[int, Field(description="Number of credits to refund", gt=0)],
    reason: Annotated[str, Field(description="Why the refund is due")],
) -> str:
    """Refund print credits to a student. This moves value and cannot be undone here."""
    store.add_refund(uuid4().hex, student_id, credits, reason)
    return f"Refunded {credits} credits to {student_id}."


@function_middleware
async def refund_limit(context: FunctionInvocationContext, call_next):
    """A hard rule in code. No prompt, and no human click, can talk its way past it."""
    if context.function.name == "refund_print_credits":
        args = context.arguments
        credits = args["credits"] if isinstance(args, dict) else args.credits
        if credits > MAX_REFUND:
            context.result = f"Blocked by policy: refunds above {MAX_REFUND} credits need the finance office."
            return
    await call_next()
