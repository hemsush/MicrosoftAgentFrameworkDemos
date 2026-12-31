"""Sprint 8 (expert). Test behaviour, not wording.

Each case states which tools should be called. Run this after every prompt or
model change. With Langfuse keys set, the pass rate is attached to the trace.
"""

import asyncio

import _path  # noqa: F401

from helpdesk.agent import make_helpdesk_agent
from helpdesk.tracing import score, traced

CASES = [
    ("The tap in Hostel B is leaking", ["create_ticket"]),
    ("What is the status of T-0001?", ["get_ticket"]),
    ("Outdoor light in Pune is broken, check the weather and raise a ticket", ["check_repair_weather", "create_ticket"]),
    ("Refund 40 print credits to S1024", ["refund_print_credits"]),
    ("Hello there", []),
]


def tools_called(result) -> list[str]:
    calls = [c.name for m in result.messages for c in m.contents if c.type == "function_call"]
    waiting = [r.function_call.name for r in result.user_input_requests]
    return list(dict.fromkeys(calls + waiting))


async def main():
    passed = 0
    for text, expected in CASES:
        actual = tools_called(await make_helpdesk_agent().run(text))
        ok = actual == expected
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {text}\n      expected {expected}, got {actual}")
    rate = passed / len(CASES)
    score("tool_choice_pass_rate", rate, f"{passed} of {len(CASES)}")
    print(f"\n{passed} of {len(CASES)} passed")


if __name__ == "__main__":
    with traced("sprint-08-evaluate"):
        asyncio.run(main())
