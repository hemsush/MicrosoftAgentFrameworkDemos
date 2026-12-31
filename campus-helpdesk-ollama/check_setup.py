"""Run this first: python check_setup.py

It checks that Ollama is running, that the model is downloaded, that it can call a tool and, if you added keys, Langfuse.
"""

import asyncio
import os
import sys

if sys.version_info < (3, 11):
    sys.exit("You need Python 3.11 or newer.")

import httpx
from agent_framework import Agent, tool

from helpdesk import config


@tool(approval_mode="never_require")
def add(a: int, b: int) -> str:
    """Add two numbers."""
    return str(a + b)


def check_ollama():
    try:
        reply = httpx.get(config.BASE_URL.removesuffix("/v1") + "/api/tags", timeout=5)
        reply.raise_for_status()
    except httpx.HTTPError:
        sys.exit("FAIL  Ollama is not running. Open the Ollama app, or run: ollama serve")
    names = [m["name"] for m in reply.json()["models"]]
    if config.MODEL not in names and f"{config.MODEL}:latest" not in names:
        sys.exit(f"FAIL  the model is not downloaded. Run: ollama pull {config.MODEL}")
    print(f"OK    Ollama is running and has {config.MODEL}")


async def check_model():
    agent = Agent(client=config.make_client(), name="SetupCheck", instructions="Use the add tool for sums.", tools=[add])
    result = await agent.run("What is 1234 + 4321? Use the add tool.")
    used = any(c.type == "function_call" for m in result.messages for c in m.contents)
    print(f"OK    {config.MODEL} replied: {result.text.strip()[:80]}")
    print("OK    it used a tool" if used else "WARN  it answered without the tool. A larger model may help.")


def check_langfuse():
    if not (os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")):
        print("SKIP  Langfuse: no keys in .env (optional)")
        return
    from langfuse import get_client

    try:
        ok = get_client().auth_check()
    except Exception as error:
        ok = False
        print(f"      {type(error).__name__}")
    print("OK    Langfuse keys work" if ok else "FAIL  Langfuse: check the keys and the base URL for your region")


if __name__ == "__main__":
    if os.getenv("LLM_PROVIDER", "ollama").lower() == "offline":
        sys.exit("LLM_PROVIDER is offline, so there is no model to check. Set it to ollama in .env.")
    check_ollama()
    try:
        asyncio.run(check_model())
    except Exception as error:
        sys.exit(f"FAIL  the model call did not work: {type(error).__name__}: {str(error)[:300]}\n      Try: ollama run {config.MODEL}")
    check_langfuse()
