"""Sprint 13. MCP: use tools that another program publishes.

The library server runs as a separate process. The agent asks it which tools
exist, so we never write those tools in this file.
"""

import asyncio
import sys

import _path  # noqa: F401
from agent_framework import Agent, MCPStdioTool

from helpdesk.config import ROOT, make_client
from helpdesk.tracing import traced


async def main():
    library = MCPStdioTool(
        name="library",
        command=sys.executable,
        args=[str(ROOT / "helpdesk" / "mcp_library_server.py")],
        allowed_tools=["opening_hours", "study_rooms"],  # only what you have checked
        approval_mode="never_require",  # both tools only read
    )
    async with library:
        print("Tools found:", [t.name for t in library.functions])
        agent = Agent(
            client=make_client(),
            name="LibraryHelper",
            instructions="Answer questions about the library with the library tools.",
            tools=[library],
        )
        print("Agent:", (await agent.run("When is the library open on Saturday?")).text)


if __name__ == "__main__":
    with traced("sprint-13-mcp-tools"):
        asyncio.run(main())
