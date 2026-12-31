"""Connects the agent to a model on your own laptop, through Ollama. Every sprint calls make_client()."""

import os
from pathlib import Path

from agent_framework import chat_middleware
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")  # the framework does not load .env files by itself

CAMPUS_CITY = os.getenv("CAMPUS_CITY", "Pune")
MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:4b")
BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
REASONING = os.getenv("OLLAMA_REASONING", "none")  # none is much faster on a laptop


@chat_middleware
async def set_reasoning(context, call_next):
    """Runs before every model call and sets how long the model may think."""
    context.options = {**(context.options or {}), "reasoning_effort": REASONING}
    await call_next()


def make_client():
    provider = os.getenv("LLM_PROVIDER", "ollama").lower()

    if provider == "offline":
        # Not an AI model: rule-based stand-in, used by the tests.
        from .offline_client import OfflineChatClient

        return OfflineChatClient()

    if provider == "ollama":
        # Ollama offers an OpenAI-style endpoint, so the same client class works for it.
        from agent_framework.openai import OpenAIChatCompletionClient

        return OpenAIChatCompletionClient(
            model=MODEL,
            base_url=BASE_URL,
            api_key="ollama",  # required by the library, ignored by Ollama
            middleware=[set_reasoning],
        )

    raise SystemExit(f"Unknown LLM_PROVIDER={provider!r}. Use ollama or offline.")
