"""Connects the agent to OpenAI. Every sprint calls make_client()."""

import os
from pathlib import Path

from agent_framework import chat_middleware
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")  # the framework does not load .env files by itself

CAMPUS_CITY = os.getenv("CAMPUS_CITY", "Pune")
MODEL = os.getenv("OPENAI_MODEL", "gpt-6-luna")
REASONING = os.getenv("OPENAI_REASONING", "low")  # more thinking costs more tokens


@chat_middleware
async def set_reasoning(context, call_next):
    """Runs before every model call and sets how long the model may think."""
    context.options = {**(context.options or {}), "reasoning": {"effort": REASONING}}
    await call_next()


def make_client():
    provider = os.getenv("LLM_PROVIDER", "openai").lower()

    if provider == "offline":
        # Not an AI model: rule-based stand-in, used by the tests.
        from .offline_client import OfflineChatClient

        return OfflineChatClient()

    if provider == "openai":
        # Uses OpenAI's Responses API, which OpenAI recommends for tool calling.
        from agent_framework.openai import OpenAIChatClient

        key = os.getenv("OPENAI_API_KEY")
        if not key:
            raise SystemExit("OPENAI_API_KEY is missing. Copy .env.example to .env and add your key.")
        return OpenAIChatClient(model=MODEL, api_key=key, middleware=[set_reasoning])

    raise SystemExit(f"Unknown LLM_PROVIDER={provider!r}. Use openai or offline.")
