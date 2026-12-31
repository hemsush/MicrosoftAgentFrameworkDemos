"""Sprint 12. A team of agents: three reviewers in parallel, then an editor.

Each reviewer sees the same notice and has one job. Ordinary code joins their notes.
"""

import asyncio

import _path  # noqa: F401
from agent_framework import Agent
from agent_framework.orchestrations import ConcurrentBuilder

from helpdesk.config import make_client
from helpdesk.tracing import traced

NOTICE = "Wifi will be down sunday for sometime due to work. Dont use lab 5. Contact IT."

REVIEWERS = {
    "Clarity": "You are the clarity reviewer. In one sentence, name the biggest thing students will not understand.",
    "Facts": "You are the facts reviewer. In one sentence, name the missing facts, such as times and contacts.",
    "Tone": "You are the tone reviewer. In one sentence, say how to make the notice more polite.",
}


def join_notes(results) -> str:
    return "\n".join(f"- {r.executor_id}: {r.agent_response.text}" for r in results)


async def main():
    reviewers = [Agent(client=make_client(), name=name, instructions=job) for name, job in REVIEWERS.items()]
    team = ConcurrentBuilder(participants=reviewers).with_aggregator(join_notes).build()
    notes = (await team.run(NOTICE)).get_outputs()[0]
    print("Reviewers:\n" + notes)

    editor = Agent(
        client=make_client(),
        name="Editor",
        instructions="You are the editor. Rewrite the notice using the notes. Write [TIME] where a fact is missing.",
    )
    print("\nEditor:\n" + (await editor.run(f"Notice: {NOTICE}\n\nNotes:\n{notes}")).text)


if __name__ == "__main__":
    with traced("sprint-12-agent-team"):
        asyncio.run(main())
