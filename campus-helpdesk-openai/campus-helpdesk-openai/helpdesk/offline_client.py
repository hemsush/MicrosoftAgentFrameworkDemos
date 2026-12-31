"""A stand-in "model" made of plain if-statements.

It is NOT an LLM. The tests use it, and you can fall back to it with
LLM_PROVIDER=offline when there is no key, no model or no network. It plugs into the
same slot as a real model, so the agent loop, tool validation, approvals,
workflows and traces around it are all the genuine framework code.
"""

import json
import re
from uuid import uuid4

from agent_framework import (
    BaseChatClient,
    ChatMiddlewareLayer,
    ChatResponse,
    ChatResponseUpdate,
    Content,
    FunctionInvocationLayer,
    Message,
    ResponseStream,
)
from agent_framework.observability import ChatTelemetryLayer

from .config import CAMPUS_CITY

TICKET = re.compile(r"\bT-\d{4}\b", re.I)
STUDENT = re.compile(r"\bS\d{3,}\b", re.I)


class OfflineChatClient(FunctionInvocationLayer, ChatMiddlewareLayer, ChatTelemetryLayer, BaseChatClient):
    OTEL_PROVIDER_NAME = "offline"

    def __init__(self) -> None:
        super().__init__()
        self.model = "offline-rules"

    def _inner_get_response(self, *, messages, options, stream=False, **kwargs):
        contents, reason = decide(list(messages), options)
        words = sum(len(m.text or "") for m in messages) // 4
        usage = {"input_token_count": words, "output_token_count": 12, "total_token_count": words + 12}

        if stream:

            async def chunks():
                for item in contents:
                    if item.type == "text":
                        for word in re.findall(r"\S+\s*", item.text):
                            yield ChatResponseUpdate(role="assistant", contents=[Content.from_text(word)])
                    else:
                        yield ChatResponseUpdate(role="assistant", contents=[item])

            return ResponseStream(chunks(), finalizer=ChatResponse.from_updates)

        async def once():
            return ChatResponse(
                messages=[Message(role="assistant", contents=contents)],
                response_id=f"offline-{uuid4().hex[:8]}",
                model=self.model,
                finish_reason=reason,
                usage_details=usage,
                response_format=options.get("response_format"),
            )

        return once()


def decide(messages, options):
    """Return the next action, the way a model would: call a tool, or answer."""
    last_user = max((i for i, m in enumerate(messages) if m.role == "user" and m.text), default=-1)
    text = messages[last_user].text if last_user >= 0 else ""

    if options.get("response_format"):
        report = getattr(options["response_format"], "__name__", "") == "FaultReport"
        return [Content.from_text(json.dumps(read_report(text) if report else triage(text)))], "stop"

    # What has already happened since the user's last message?
    called, results = [], []
    for message in messages[last_user + 1 :]:
        for item in message.contents:
            if item.type == "function_call":
                called.append(item.name)
            elif item.type == "function_result":
                results.append(str(item.result))

    available = {getattr(t, "name", None) for t in options.get("tools") or []}
    if "search_handbook" in available and not called:
        call = Content.from_function_call(call_id="call_search", name="search_handbook", arguments={"question": text})
        return [call], "tool_calls"
    steps = job_list(text) if "todos_add" in available and ";" in text else plan(text)
    for name, arguments in steps:
        if name in called:
            called.remove(name)  # this step is already done
        elif name in available:
            call = Content.from_function_call(call_id=f"call_{uuid4().hex[:8]}", name=name, arguments=arguments)
            return [call], "tool_calls"

    if results:
        return [Content.from_text("Here is what I found or did:\n" + "\n".join(f"- {r}" for r in results))], "stop"
    return [Content.from_text(small_talk(text, messages, options))], "stop"


def plan(text):
    """Keyword rules that map a request to an ordered list of tool calls."""
    low, steps = text.lower(), []
    ticket, student = TICKET.search(text), STUDENT.search(text)
    day = re.search(r"\b(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day\b", text)
    if "library" in low and day:
        return [("opening_hours", {"day": day[0]})]
    amount = re.search(r"\b(\d+)\s*(?:print\s*)?credits?\b", low)

    if "refund" in low and student and amount:
        steps.append(
            ("refund_print_credits", {"student_id": student[0].upper(), "credits": int(amount[1]), "reason": text[:120]})
        )
    elif ticket:
        steps.append(("get_ticket", {"ticket_id": ticket[0].upper()}))
    else:
        if re.search(r"weather|rain|outdoor|rooftop", low):
            place = re.search(r"\bin ([A-Z][a-z]+(?: [A-Z][a-z]+)?)", text)
            steps.append(("check_repair_weather", {"city": place[1] if place else CAMPUS_CITY}))
        if re.search(r"broken|not working|down\b|leak|ticket|fault|sparks", low):
            info = triage(text)
            steps.append(
                (
                    "create_ticket",
                    {
                        "title": re.split(r"[.!?]", text)[0][:80],
                        "category": info["area"],
                        "priority": info["priority"],
                    },
                )
            )
    return steps


def job_list(text):
    """For the harness sprint: write a to-do list, then work through it."""
    jobs = [job.strip() for job in text.split(":", 1)[-1].split(";") if job.strip()]
    steps = [("todos_add", {"todos": [{"title": job} for job in jobs]})]
    for number, job in enumerate(jobs, 1):
        steps += plan(job)
        steps.append(("todos_complete", {"items": [{"id": number, "reason": "ticket filed"}]}))
    return steps


def read_report(text):
    """For sprint 10: pull the fields out of an email with patterns."""
    info = triage(text)
    building = re.search(r"\b(?:hostel|block|lab) \w+", text, re.I)
    room = re.search(r"\broom (\w+)", text, re.I)
    return {
        "building": building[0].title() if building else None,
        "room": room[1] if room else None,
        "problem": f"{info['area']} fault reported by email",
        "category": info["area"],
        "urgent": bool(re.search(r"slippery|spark|smoke|flood", text, re.I)),
        "missing": [] if room else ["room number"],
    }


def triage(text):
    low = text.lower()
    area = (
        "network" if re.search(r"wi-?fi|network|internet", low)
        else "electrical" if re.search(r"spark|power|light|electric", low)
        else "plumbing" if re.search(r"leak|water|tap", low)
        else "printing" if re.search(r"print|credit", low)
        else "other"
    )
    route = (
        "refund" if "refund" in low
        else "fault" if re.search(r"broken|not working|down\b|leak|spark|fault", low)
        else "question" if "?" in text
        else "unsure"
    )
    student = STUDENT.search(text)
    amount = re.search(r"\b(\d+)\s*(?:print\s*)?credits?\b", low)
    return {
        "route": route,
        "area": area,
        "priority": "urgent" if re.search(r"spark|flood|smoke", low) else "normal",
        "outdoor": bool(re.search(r"outdoor|rooftop|field", low)),
        "student_id": student[0].upper() if student else None,
        "credits": int(amount[1]) if amount else None,
    }


def small_talk(text, messages, options):
    everything = " ".join([str(options.get("instructions") or "")] + [m.text or "" for m in messages])
    role = re.search(r"You are the (clarity|facts|tone|editor)", str(options.get("instructions") or ""))
    if role:
        return f"(stand-in reply for the {role[1]}, no real review was done)"
    name = re.search(r"(?:my name is|student's name:) ([A-Z][a-z]+)", everything, re.I)
    if re.search(r"what(?:'s| is) my name|who am i", text, re.I):
        return f"You are {name[1]}." if name else "You have not told me your name in this session."
    if name and "my name is" in text.lower():
        return f"Nice to meet you, {name[1]}. How can I help?"
    if "library" in text.lower():
        return "I do not have the library hours to hand. Please check the notice board or ask at the desk."
    return "I am the campus helpdesk agent. I can file tickets, look them up and check repair weather."
