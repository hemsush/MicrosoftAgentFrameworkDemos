"""Sprint 11. RAG: answer from your own documents, and say which one.

Retrieval augmented generation means: search first, then answer from what was found.
"""

import asyncio

import _path  # noqa: F401
from agent_framework import Agent

from helpdesk.config import make_client
from helpdesk.handbook import search_handbook
from helpdesk.tracing import traced


async def main():
    agent = Agent(
        client=make_client(),
        name="HandbookGuide",
        instructions=(
            "Answer only from search_handbook results and name the source file."
            " If the handbook does not cover it, say that you do not know."
        ),
        tools=[search_handbook],
    )
    for question in (
        "How many print credits do I get each term?",
        "How long can I borrow a library book?",
        "Who won the cricket match?",  # not in the handbook: the right answer is "I do not know"
    ):
        print(f"\nStudent: {question}\nAgent:   {(await agent.run(question)).text}")


if __name__ == "__main__":
    with traced("sprint-11-handbook-rag"):
        asyncio.run(main())
