"""Sprint 7 (expert). Approval that survives a restart.

    python sprints/07_durable_approval.py start      the workflow pauses and the program exits
    python sprints/07_durable_approval.py approve    a new process loads the checkpoint and finishes
    python sprints/07_durable_approval.py reject
"""

import asyncio
import json
import sys

import _path  # noqa: F401
from agent_framework import FileCheckpointStorage

from helpdesk.config import ROOT
from helpdesk.tracing import traced
from helpdesk.workflow import build_workflow

FOLDER = ROOT / "checkpoints"
PENDING = FOLDER / "pending.json"
# Checkpoints are loaded back into Python objects, so list exactly what is allowed.
ALLOWED = [f"helpdesk.workflow:{name}" for name in ("HelpCase", "Triage", "RefundRequest")]


def storage():
    FOLDER.mkdir(exist_ok=True)
    return FileCheckpointStorage(FOLDER / "data", allowed_checkpoint_types=ALLOWED)


async def start():
    store = storage()
    result = await build_workflow(store).run("Refund 40 print credits to S1024, the printer jammed")
    request = result.get_request_info_events()[0]
    checkpoint = await store.get_latest(workflow_name="helpdesk")
    PENDING.write_text(json.dumps({"checkpoint": checkpoint.checkpoint_id, "request": request.request_id}))
    r = request.data
    print(f"Paused. A manager must decide: refund {r.credits} credits to {r.student_id}? Reason: {r.reason}")
    print("This program now exits. Run it again with approve or reject.")


async def finish(approved: bool):
    if not PENDING.exists():
        raise SystemExit("Nothing is waiting. Run with start first.")
    pending = json.loads(PENDING.read_text())
    result = await build_workflow(storage()).run(
        checkpoint_id=pending["checkpoint"], responses={pending["request"]: approved}
    )
    PENDING.unlink()
    print("Manager decided. Workflow says:", result.get_outputs()[0])


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "start"
    if command not in {"start", "approve", "reject"}:
        raise SystemExit(__doc__)
    with traced(f"sprint-07-{command}"):
        asyncio.run(start() if command == "start" else finish(command == "approve"))
