"""Sprint 6. Human approval on a tool that moves value.

The model can ask for a refund. Only a person can let it happen.
"""

import asyncio

import _path  # noqa: F401
from agent_framework import Message

from helpdesk import store
from helpdesk.agent import make_helpdesk_agent
from helpdesk.tracing import traced


async def ask_with_approval(agent, text, session, decide):
    """Run the agent, stopping for a yes or no each time a tool needs one."""
    result = await agent.run(text, session=session)
    while result.user_input_requests:
        answers = []
        for request in result.user_input_requests:
            call = request.function_call
            approved = decide(call.name, call.parse_arguments())
            answers.append(request.to_function_approval_response(approved))
        result = await agent.run(Message(role="user", contents=answers), session=session)
    return result.text


def ask_in_terminal(name, arguments) -> bool:
    print(f"\nAPPROVAL NEEDED\n  tool: {name}")
    for key, value in arguments.items():
        print(f"  {key}: {value}")
    return input("Approve? Type yes to approve: ").strip().lower() == "yes"  # anything else is a no


async def main():
    agent = make_helpdesk_agent()
    session = agent.create_session()
    text = "Please refund 40 print credits to S1024, the printer jammed."
    print("Student:", text)
    print("Agent:", await ask_with_approval(agent, text, session, ask_in_terminal))
    print("Refunds recorded so far:", store.count("refunds"))


if __name__ == "__main__":
    with traced("sprint-06-human-approval"):
        asyncio.run(main())
