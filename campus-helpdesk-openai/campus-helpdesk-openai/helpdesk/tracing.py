"""Traces, two ways, from the same OpenTelemetry spans:
1. printed as a tree in your terminal (always, no account needed)
2. sent to Langfuse (only when the two Langfuse keys are in .env)
"""

import os
from contextlib import contextmanager

from agent_framework.observability import enable_instrumentation
from opentelemetry import trace
from opentelemetry.sdk.trace import SpanProcessor, TracerProvider

from . import config  # noqa: F401  (loads .env)

_state = {"tree": None, "langfuse": None}


class SpanTree(SpanProcessor):
    def __init__(self):
        self.spans = []

    def on_end(self, span):
        self.spans.append(span)

    def render(self) -> str:
        ids = {s.context.span_id for s in self.spans}
        children = {}
        for span in sorted(self.spans, key=lambda s: s.start_time):
            parent = span.parent.span_id if span.parent and span.parent.span_id in ids else None
            children.setdefault(parent, []).append(span)
        lines = []

        def walk(parent, depth):
            for span in children.get(parent, []):
                ms = (span.end_time - span.start_time) / 1e6
                a = span.attributes
                tokens = a.get("gen_ai.usage.input_tokens")
                extra = f"  in={tokens} out={a.get('gen_ai.usage.output_tokens')}" if tokens is not None else ""
                flag = "  ERROR" if span.status.status_code.name == "ERROR" else ""
                lines.append(f"{'   ' * depth}{'└─ ' if depth else ''}{span.name}  {ms:.1f} ms{extra}{flag}")
                walk(span.context.span_id, depth + 1)

        walk(None, 0)
        return "\n".join(lines)


def start_tracing() -> None:
    if _state["tree"]:
        return
    provider = TracerProvider()
    _state["tree"] = SpanTree()
    provider.add_span_processor(_state["tree"])
    trace.set_tracer_provider(provider)

    # Prompts, tool arguments and tool results go into the trace. Useful in class.
    # Set TRACE_CONTENT=false before you handle anyone's real data.
    enable_instrumentation(enable_sensitive_data=os.getenv("TRACE_CONTENT", "true").lower() == "true")

    if os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"):
        from langfuse import Langfuse

        # Export every span, so that workflow steps show up beside the model calls.
        _state["langfuse"] = Langfuse(tracer_provider=provider, should_export_span=lambda span: True)


@contextmanager
def traced(name: str, session_id: str = "demo-session", user_id: str = "student-demo"):
    """Group everything inside the block into one trace, then print it."""
    start_tracing()
    _state["tree"].spans.clear()
    langfuse = _state["langfuse"]
    try:
        if langfuse:
            from langfuse import propagate_attributes

            with langfuse.start_as_current_observation(as_type="span", name=name):
                with propagate_attributes(session_id=session_id, user_id=user_id, tags=["campus-helpdesk"]):
                    yield
        else:
            with trace.get_tracer("helpdesk").start_as_current_span(name):
                yield
    finally:
        print(f"\n--- trace ---\n{_state['tree'].render()}")
        if langfuse:
            langfuse.flush()
            print("Sent to Langfuse. Open your project and look under Tracing.")


def last_trace() -> str:
    """The tree of the most recent trace, for the web page."""
    return _state["tree"].render() if _state["tree"] else ""


def score(name: str, value: float, comment: str = "") -> None:
    """Attach a score to the current Langfuse trace. Does nothing without keys."""
    if _state["langfuse"]:
        _state["langfuse"].score_current_trace(name=name, value=value, comment=comment)
