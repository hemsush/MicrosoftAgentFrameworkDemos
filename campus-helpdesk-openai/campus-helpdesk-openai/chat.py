"""Talk to the finished agent: tools, memory, approval and traces together."""

import asyncio
import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).parent / "sprints"))
from importlib import import_module  # noqa: E402

approval = import_module("06_human_approval")
from helpdesk.agent import make_helpdesk_agent  # noqa: E402
from helpdesk.tracing import traced  # noqa: E402


async def main():
    agent = make_helpdesk_agent()
    session, session_id = agent.create_session(), f"chat-{uuid4().hex[:6]}"
    print("Campus helpdesk. Type quit to stop.")
    while (text := (await asyncio.to_thread(input, "\nYou: ")).strip()).lower() not in {"quit", "exit"}:
        if text:
            with traced("chat-turn", session_id=session_id):  # one trace per turn, grouped by session
                print("Agent:", await approval.ask_with_approval(agent, text, session, approval.ask_in_terminal))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, EOFError):
        print("\nBye.")
