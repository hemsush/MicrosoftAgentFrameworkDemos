"""Sprint 3. An external API plus a second tool: the agent chains two calls.

No internet in class? Put WEATHER_MODE=sample in .env (clearly labelled as sample data).
"""

import asyncio

import _path  # noqa: F401

from helpdesk.agent import make_helpdesk_agent
from helpdesk.tracing import traced


async def main():
    agent = make_helpdesk_agent()
    question = "The outdoor access point in Pune is down. Check the weather for the repair and raise a ticket."
    print("Student:", question)
    print("Agent:", (await agent.run(question)).text)


if __name__ == "__main__":
    with traced("sprint-03-external-api"):
        asyncio.run(main())
