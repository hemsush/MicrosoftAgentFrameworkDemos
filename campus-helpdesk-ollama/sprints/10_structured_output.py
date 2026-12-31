"""Sprint 10. Structured output: turn a messy email into data your code can use."""

import asyncio
from typing import Literal

import _path  # noqa: F401
from agent_framework import Agent
from pydantic import BaseModel

from helpdesk.config import make_client
from helpdesk.tracing import traced

EMAIL = """hi, sorry to bother you again!! the tap in hostel B room 214 is STILL leaking
and now the floor is slippery, someone nearly fell. pls send someone. thanks, Ravi"""


class FaultReport(BaseModel):
    building: str | None
    room: str | None
    problem: str
    category: Literal["network", "electrical", "plumbing", "printing", "other"]
    urgent: bool
    missing: list[str]  # what a technician would still need to ask


async def main():
    agent = Agent(
        client=make_client(),
        name="ReportReader",
        instructions="Extract a fault report from the email. Use null when a detail is absent. Never guess.",
        default_options={"response_format": FaultReport},
    )
    report = FaultReport.model_validate_json((await agent.run(EMAIL)).text)  # fails loudly if a field is wrong

    print(report.model_dump_json(indent=2))
    print("Send now" if report.urgent else "Add to the normal queue")  # plain Python takes over from here


if __name__ == "__main__":
    with traced("sprint-10-structured-output"):
        asyncio.run(main())
