"""A multi-step workflow. The graph is fixed in code; AI is used only where a
step needs judgement (triage and answering).

             ┌─ question ─> answer ──────────────────> result
    triage ──┼─ fault ────> site_check ─> file_ticket ─> result
             ├─ refund ───> manager_approval (pauses) ─> result
             └─ unsure ───> human_desk ──────────────> result
"""

from dataclasses import dataclass
from typing import Literal
from uuid import uuid4

from agent_framework import (
    Agent,
    Case,
    Default,
    Executor,
    WorkflowBuilder,
    WorkflowContext,
    handler,
    response_handler,
)
from pydantic import BaseModel, ValidationError
from typing_extensions import Never

from . import store, weather
from .config import CAMPUS_CITY, make_client
from .tools import MAX_REFUND


class Triage(BaseModel):
    """The shape the triage model must fill in. Validated before anything runs.

    No defaults on purpose: strict structured output expects every field to be filled in.
    """

    route: Literal["question", "fault", "refund", "unsure"]
    area: Literal["network", "electrical", "plumbing", "printing", "other"]
    priority: Literal["low", "normal", "urgent"]
    outdoor: bool
    student_id: str | None
    credits: int | None


UNSURE = Triage(route="unsure", area="other", priority="normal", outdoor=False, student_id=None, credits=None)


@dataclass
class HelpCase:
    text: str
    triage: Triage
    note: str = ""


@dataclass
class RefundRequest:
    """What the manager sees. Everything needed to decide, in one place."""

    student_id: str
    credits: int
    reason: str
    key: str  # made once and saved in the checkpoint, so a replay cannot pay twice


class TriageStep(Executor):
    def __init__(self):
        super().__init__(id="triage")
        self.agent = Agent(
            client=make_client(),
            name="Triage",
            instructions=(
                "Classify the student's message. route is fault for something broken, refund for print-credit"
                " refunds, question for anything else you understand, and unsure if you cannot tell."
                " Reply only with JSON that matches the schema."
            ),
            default_options={"response_format": Triage},
        )

    @handler
    async def run(self, text: str, ctx: WorkflowContext[HelpCase]) -> None:
        reply = await self.agent.run(text)
        try:
            triage = Triage.model_validate_json(reply.text)
        except ValidationError:
            triage = UNSURE  # bad output goes to a person, never onwards
        await ctx.send_message(HelpCase(text, triage))


class AnswerStep(Executor):
    def __init__(self):
        super().__init__(id="answer")
        self.agent = Agent(
            client=make_client(),
            name="Answerer",
            instructions="Answer campus questions in under 60 words. If you do not know, say so.",
        )

    @handler
    async def run(self, case: HelpCase, ctx: WorkflowContext[Never, str]) -> None:
        await ctx.yield_output((await self.agent.run(case.text)).text)


class SiteCheck(Executor):
    """No AI here. An outdoor fault always gets a weather check, every time."""

    def __init__(self):
        super().__init__(id="site_check")

    @handler
    async def run(self, case: HelpCase, ctx: WorkflowContext[HelpCase]) -> None:
        if case.triage.outdoor:
            case.note = await weather.repair_outlook(CAMPUS_CITY)
        await ctx.send_message(case)


class FileTicket(Executor):
    def __init__(self):
        super().__init__(id="file_ticket")

    @handler
    async def run(self, case: HelpCase, ctx: WorkflowContext[Never, str]) -> None:
        t = case.triage
        ticket = store.add_ticket(case.text[:120], t.area, t.priority, case.note)
        await ctx.yield_output(f"Ticket {ticket} filed ({t.area}, {t.priority}). {case.note}".strip())


class ManagerApproval(Executor):
    def __init__(self):
        super().__init__(id="manager_approval")

    @handler
    async def ask(self, case: HelpCase, ctx: WorkflowContext[Never, str]) -> None:
        t = case.triage
        if not t.student_id or not t.credits or not 0 < t.credits <= MAX_REFUND:
            await ctx.yield_output(f"Refund not started: need a student ID and 1 to {MAX_REFUND} credits.")
            return
        # The workflow stops here until someone answers, for seconds or for days.
        request = RefundRequest(t.student_id, t.credits, case.text, uuid4().hex)
        await ctx.request_info(request, response_type=bool)

    @response_handler
    async def decided(self, request: RefundRequest, approved: bool, ctx: WorkflowContext[Never, str]) -> None:
        if not approved:
            await ctx.yield_output(f"Refund for {request.student_id} was declined. Nothing changed.")
            return
        fresh = store.add_refund(request.key, request.student_id, request.credits, request.reason)
        await ctx.yield_output(
            f"Refunded {request.credits} credits to {request.student_id}." if fresh else "Already refunded."
        )


class HumanDesk(Executor):
    def __init__(self):
        super().__init__(id="human_desk")

    @handler
    async def run(self, case: HelpCase, ctx: WorkflowContext[Never, str]) -> None:
        await ctx.yield_output("I am not sure how to route this, so I passed it to the front desk.")


def route_is(name: str):
    return lambda case: case.triage.route == name


def build_workflow(checkpoint_storage=None):
    triage, answer, site, ticket, approval, desk = (
        TriageStep(), AnswerStep(), SiteCheck(), FileTicket(), ManagerApproval(), HumanDesk()
    )
    return (
        WorkflowBuilder(
            name="helpdesk",
            start_executor=triage,
            checkpoint_storage=checkpoint_storage,
            output_from=[answer, ticket, approval, desk],
        )
        .add_switch_case_edge_group(
            triage,
            [
                Case(condition=route_is("question"), target=answer),
                Case(condition=route_is("fault"), target=site),
                Case(condition=route_is("refund"), target=approval),
                Default(target=desk),
            ],
        )
        .add_edge(site, ticket)
        .build()
    )
