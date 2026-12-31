"""Sprint 9 (expert). Planning and task decomposition with the harness agent.

create_harness_agent() returns an Agent that already has to-do tracking, context
compaction, approval handling and telemetry. We switch off the parts we do not need.
"""

import asyncio

import _path  # noqa: F401
from agent_framework import create_harness_agent

from helpdesk.config import make_client
from helpdesk.tools import create_ticket
from helpdesk.tracing import traced


async def main():
    agent = create_harness_agent(
        make_client(),
        name="LabOpener",
        agent_instructions="Split the request into to-dos. File one ticket per fault. Complete each to-do as you go.",
        tools=[create_ticket],
        disable_file_memory=True,
        disable_web_search=True,
        disable_mode=True,
    )
    session = agent.create_session()
    result = await agent.run(
        "Get Lab 5 ready: the tap is leaking; the projector is not working; the Wi-Fi is down", session=session
    )
    for message in result.messages:
        for item in message.contents:
            if item.type == "function_call":
                print("CALL  ", item.name, item.arguments)
    print("\nAgent:", result.text)


if __name__ == "__main__":
    with traced("sprint-09-harness-planning"):
        asyncio.run(main())
