"""Sprint 1. The smallest useful agent: a client, instructions and a name."""

import asyncio

import _path  # noqa: F401
from agent_framework import Agent

from helpdesk.config import make_client
from helpdesk.tracing import traced


async def main():
    agent = Agent(
        client=make_client(),
        name="CampusHelpdesk",
        instructions="You are a friendly campus helpdesk agent. Keep answers short.",
    )

    # Whole answer at once
    result = await agent.run("What can you do?")
    print("Agent:", result.text)

    # Word by word, as it is generated
    print("Agent (streaming): ", end="")
    async for chunk in agent.run("What can you do?", stream=True):
        print(chunk.text or "", end="", flush=True)
    print()


if __name__ == "__main__":
    with traced("sprint-01-first-agent"):
        asyncio.run(main())
