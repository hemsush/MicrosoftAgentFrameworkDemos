"""Sprint 4. Three kinds of memory.

1. No session: each run starts blank.
2. AgentSession: the conversation so far (short-term).
3. ContextProvider: facts that you store and inject yourself (long-term).
"""

import asyncio
import json

import _path  # noqa: F401
from agent_framework import AgentSession, ContextProvider

from helpdesk.agent import make_helpdesk_agent
from helpdesk.tracing import traced

PROFILES = {"S1024": "Asha"}  # imagine a database


class StudentProfile(ContextProvider):
    """Runs before every model call and adds what we know about this student."""

    def __init__(self, student_id: str):
        super().__init__("student_profile")
        self.student_id = student_id

    async def before_run(self, *, agent, session, context, state) -> None:
        context.extend_instructions(self.source_id, f"The student's name: {PROFILES[self.student_id]}")


async def main():
    agent = make_helpdesk_agent()

    print("1. No session")
    await agent.run("Hi, my name is Ravi")
    print("  ", (await agent.run("What is my name?")).text)

    print("2. Same session")
    session = agent.create_session()
    await agent.run("Hi, my name is Ravi", session=session)
    print("  ", (await agent.run("What is my name?", session=session)).text)

    print("   ...saved to JSON, then restored as if the app had restarted")
    restored = AgentSession.from_dict(json.loads(json.dumps(session.to_dict())))
    print("  ", (await agent.run("What is my name?", session=restored)).text)

    print("3. Context provider, brand-new session")
    agent = make_helpdesk_agent(context_providers=[StudentProfile("S1024")])
    print("  ", (await agent.run("What is my name?")).text)


if __name__ == "__main__":
    with traced("sprint-04-memory"):
        asyncio.run(main())
