"""A tiny search over the made-up campus handbook in data/handbook.

It scores each file by the words it shares with the question. Real systems often
use embeddings and a vector database, but the shape is the same: search, then
give the best passages to the model.
"""

import re
from typing import Annotated

from agent_framework import tool
from pydantic import Field

from .config import ROOT

FOLDER = ROOT / "data" / "handbook"
COMMON = set("a an and are can do for how i in is it my of on or the to what when which with you your does".split())


def words(text: str) -> set[str]:
    return {w.removesuffix("s") for w in re.findall(r"[a-z]+", text.lower())} - COMMON


def search(question: str, top: int = 2) -> list[tuple[str, str]]:
    asked, found = words(question), []
    for path in sorted(FOLDER.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        if score := len(asked & words(text)):
            found.append((score, path.name, text))
    found.sort(key=lambda item: -item[0])
    return [(name, text) for _, name, text in found[:top]]


@tool(approval_mode="never_require")
def search_handbook(
    question: Annotated[str, Field(description="What to look up, in a few key words")],
) -> str:
    """Search the campus handbook for rules on Wi-Fi, printing, library loans and hostel repairs."""
    hits = search(question)
    if not hits:
        return "Nothing found in the handbook. Say that you do not know."
    return "\n\n".join(f"[source: {name}]\n{text.strip()}" for name, text in hits)
