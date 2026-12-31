"""Sprint 5. A multi-step workflow: fixed graph, AI only where judgement is needed."""

import asyncio

import _path  # noqa: F401
from agent_framework import WorkflowViz

from helpdesk.tracing import traced
from helpdesk.workflow import build_workflow


async def main():
    for text in (
        "When does the library open?",
        "The rooftop Wi-Fi antenna is broken",
        "Sparks are coming from a socket in Lab 4",
        "asdf qwerty",
    ):
        result = await build_workflow().run(text)
        print(f"\nStudent: {text}\nDesk:    {result.get_outputs()[0]}")

    print("\nPaste this into https://mermaid.live to see the graph:\n")
    print(WorkflowViz(build_workflow()).to_mermaid())


if __name__ == "__main__":
    with traced("sprint-05-workflow"):
        asyncio.run(main())
