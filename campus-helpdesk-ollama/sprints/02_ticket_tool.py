"""Sprint 2. Tool calling: the agent files a real row in SQLite."""

import asyncio

import _path  # noqa: F401
from agent_framework import Agent

from helpdesk.config import make_client
from helpdesk.tools import create_ticket, get_ticket
from helpdesk.tracing import traced


async def main():
    agent = Agent(
        client=make_client(),
        name="CampusHelpdesk",
        instructions="When a student reports a fault, create a ticket and give them its ID.",
        tools=[create_ticket, get_ticket],
    )
    result = await agent.run("The Wi-Fi in Library Room 3 is not working. Please raise a ticket.")

    # Open the box: every message the loop produced
    for message in result.messages:
        for item in message.contents:
            if item.type == "function_call":
                print(f"CALL    {item.name}({item.arguments})")
            elif item.type == "function_result":
                print(f"RESULT  {item.result}")
    print("ANSWER ", result.text)


if __name__ == "__main__":
    with traced("sprint-02-ticket-tool"):
        asyncio.run(main())
