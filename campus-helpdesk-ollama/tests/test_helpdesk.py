import subprocess
import sys
from importlib import import_module
from pathlib import Path

import httpx
import pytest
from agent_framework import FileCheckpointStorage

from helpdesk import handbook, store, weather
from helpdesk.agent import make_helpdesk_agent
from helpdesk.workflow import build_workflow

approval = import_module("06_human_approval")
durable = import_module("07_durable_approval")
evaluate = import_module("08_evaluate")

REFUND = "Refund 40 print credits to S1024, the printer jammed"


async def test_agent_files_one_real_ticket():
    result = await make_helpdesk_agent().run("The Wi-Fi in Lab 2 is not working")
    assert "T-0001" in result.text
    assert store.count("tickets") == 1
    assert store.find_ticket("T-0001")["category"] == "network"


@pytest.mark.parametrize("text, expected", evaluate.CASES)
async def test_right_tools_in_right_order(text, expected):
    assert evaluate.tools_called(await make_helpdesk_agent().run(text)) == expected


async def test_nothing_is_refunded_before_a_decision():
    result = await make_helpdesk_agent().run(REFUND)
    assert result.user_input_requests
    assert store.count("refunds") == 0


@pytest.mark.parametrize("decision, rows", [(True, 1), (False, 0)])
async def test_refund_follows_the_human_decision(decision, rows):
    agent = make_helpdesk_agent()
    await approval.ask_with_approval(agent, REFUND, agent.create_session(), lambda name, args: decision)
    assert store.count("refunds") == rows


async def test_policy_limit_holds_even_when_a_human_approves():
    agent = make_helpdesk_agent()
    text = await approval.ask_with_approval(
        agent, "Refund 9000 print credits to S1024", agent.create_session(), lambda name, args: True
    )
    assert "Blocked by policy" in text
    assert store.count("refunds") == 0


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Sparks from a socket in Lab 4", "electrical, urgent"),
        ("The rooftop Wi-Fi antenna is broken", "NOT suitable"),
        ("asdf qwerty", "front desk"),
        ("Refund 9000 print credits to S1024", "not started"),
    ],
)
async def test_workflow_routes(text, expected):
    assert expected in (await build_workflow().run(text)).get_outputs()[0]


async def test_paused_refund_resumes_in_a_new_workflow_and_pays_once(tmp_path):
    def storage():
        return FileCheckpointStorage(tmp_path, allowed_checkpoint_types=durable.ALLOWED)

    first = await build_workflow(storage()).run(REFUND)
    request = first.get_request_info_events()[0]
    checkpoint = await storage().get_latest(workflow_name="helpdesk")
    assert store.count("refunds") == 0

    for expected in ("Refunded 40", "Already refunded"):  # the second pass replays the same checkpoint
        again = await build_workflow(storage()).run(
            checkpoint_id=checkpoint.checkpoint_id, responses={request.request_id: True}
        )
        assert expected in again.get_outputs()[0]
    assert store.count("refunds") == 1


def fake_api(request: httpx.Request) -> httpx.Response:
    if "geocoding" in request.url.host:
        return httpx.Response(200, json={"results": [{"name": "Pune", "latitude": 18.5, "longitude": 73.8}]})
    assert request.url.params["timezone"] == "auto"
    return httpx.Response(200, json={"daily": {"precipitation_probability_max": [90, 5], "wind_speed_10m_max": [9, 11]}})


async def test_weather_uses_tomorrow_and_survives_an_outage(monkeypatch):
    monkeypatch.setenv("WEATHER_MODE", "live")
    good = await weather.repair_outlook("Pune", httpx.MockTransport(fake_api))
    assert "5% chance" in good and "NOT" not in good
    down = await weather.repair_outlook("Pune", httpx.MockTransport(lambda r: httpx.Response(503)))
    assert "unavailable" in down


async def test_harness_agent_plans_then_works_through_the_list(capsys):
    await import_module("09_harness_planning").main()
    calls = [line.split()[1] for line in capsys.readouterr().out.splitlines() if line.startswith("CALL")]
    assert calls == ["todos_add"] + ["create_ticket", "todos_complete"] * 3
    assert store.count("tickets") == 3


async def test_messy_email_becomes_valid_data(capsys):
    await import_module("10_structured_output").main()
    out = capsys.readouterr().out
    assert '"category": "plumbing"' in out and '"room": "214"' in out and "Send now" in out


@pytest.mark.parametrize(
    "question, source",
    [
        ("How many print credits do I get each term?", "printing.md"),
        ("How long can I borrow a library book?", "library.md"),
        ("My login is locked", "wifi.md"),
    ],
)
def test_handbook_search_finds_the_right_file(question, source):
    assert handbook.search(question)[0][0] == source


def test_handbook_search_admits_when_nothing_matches():
    assert handbook.search("Who won the cricket match?") == []


async def test_every_reviewer_reports_to_the_editor(capsys):
    await import_module("12_agent_team").main()
    out = capsys.readouterr().out
    assert all(f"- {name}:" in out for name in ("Clarity", "Facts", "Tone")) and "Editor:" in out


def test_mcp_tools_come_from_the_other_process():
    # Run as a real script, because the server is started as a separate process.
    script = Path(__file__).parent.parent / "sprints" / "13_mcp_tools.py"
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert "opening_hours" in run.stdout and "Saturday: 10:00 to 16:00" in run.stdout, run.stderr


async def test_the_session_remembers_and_a_new_run_does_not():
    agent = make_helpdesk_agent()
    session = agent.create_session()
    await agent.run("Hi, my name is Ravi", session=session)
    assert "Ravi" in (await agent.run("What is my name?", session=session)).text
    assert "Ravi" not in (await agent.run("What is my name?")).text
