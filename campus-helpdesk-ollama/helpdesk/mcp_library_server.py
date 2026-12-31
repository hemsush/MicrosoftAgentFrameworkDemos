"""A small MCP server: the library publishes two tools that any agent can use.

Sprint 13 starts it for you, as a separate process. The opening hours are made up.
"""

from typing import Literal

from mcp.server.mcpserver import MCPServer

server = MCPServer("campus-library")

Day = Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


@server.tool()
def opening_hours(day: Day) -> str:
    """Library opening hours for a day of the week."""
    return f"{day}: 10:00 to 16:00" if day in ("Saturday", "Sunday") else f"{day}: 08:00 to 21:00"


@server.tool()
def study_rooms(day: Day) -> str:
    """Study rooms that can be booked on a day of the week."""
    return f"{day}: rooms 1 and 3" if day in ("Saturday", "Sunday") else f"{day}: rooms 1, 2, 3 and 5"


if __name__ == "__main__":
    server.run()  # talks over standard input and output
