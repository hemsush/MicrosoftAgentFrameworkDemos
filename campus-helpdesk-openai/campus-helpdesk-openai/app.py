"""A web page for the helpdesk agent.

    pip install -r requirements-ui.txt
    streamlit run app.py

It uses the same agent, tools and rules as the sprints. Only the screen is new.
"""

import asyncio
import sys
from uuid import uuid4

import streamlit as st
from agent_framework import Message, chat_middleware, function_middleware

from helpdesk import store
from helpdesk.agent import make_helpdesk_agent
from helpdesk.tools import refund_limit
from helpdesk.tracing import last_trace, traced

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # tree characters on Windows consoles

EXAMPLES = [
    "The tap in Hostel B is leaking",
    "The outdoor Wi-Fi in Pune is down. Check the weather and raise a ticket.",
    "Please refund 40 print credits to S1024, the printer jammed",
]

st.set_page_config(page_title="Campus helpdesk", page_icon="🛠️", layout="wide")


def new_chat():
    st.session_state.update(
        agent_session=make_helpdesk_agent().create_session(),  # the conversation memory
        chat_id=f"web-{uuid4().hex[:6]}",
        history=[],  # what we draw on the page
        waiting=[],  # approval requests that need a person
        trace="",
    )


def run_agent(message, status) -> None:
    """Send one message, show each step as it happens, then save the result."""
    steps = []

    def show(text):
        steps.append(text)
        status.write(text)

    @chat_middleware
    async def show_model_call(context, call_next):
        show("🔵 The model is thinking")
        await call_next()

    @function_middleware
    async def show_tool_call(context, call_next):
        show(f"🟢 Running the tool `{context.function.name}`")
        await call_next()

    async def turn():
        # A fresh agent each time. The session carries the memory from turn to turn.
        agent = make_helpdesk_agent(middleware=[show_model_call, show_tool_call, refund_limit])
        return await agent.run(message, session=st.session_state.agent_session)

    with traced("web-turn", session_id=st.session_state.chat_id):
        result = asyncio.run(turn())

    st.session_state.trace = last_trace()
    st.session_state.waiting = list(result.user_input_requests)
    if st.session_state.waiting:
        steps.append("🟠 Stopped. A person must decide")
    if result.text:
        st.session_state.history.append({"role": "assistant", "text": result.text, "steps": steps})
    elif st.session_state.waiting:
        text = "I need a person to approve this first."
        st.session_state.history.append({"role": "assistant", "text": text, "steps": steps})


def send(message) -> None:
    with st.chat_message("assistant"):
        with st.status("Working...", expanded=True) as status:
            try:
                run_agent(message, status)
            except (Exception, SystemExit) as error:
                status.update(label="Something went wrong", state="error")
                st.error(f"{type(error).__name__}: {str(error)[:300]}")
                st.info("Run `python check_setup.py` in the terminal to find the cause.")
                return
    st.rerun()


def decide(approved: bool) -> None:
    requests, st.session_state.waiting = st.session_state.waiting, []
    st.session_state.history.append({"role": "user", "text": "✅ Approved" if approved else "❌ Rejected", "steps": []})
    answers = [request.to_function_approval_response(approved) for request in requests]
    st.session_state.next_message = Message(role="user", contents=answers)


def ask(text: str) -> None:
    st.session_state.history.append({"role": "user", "text": text, "steps": []})
    st.session_state.next_message = text


if "history" not in st.session_state:
    try:
        new_chat()
    except SystemExit as problem:  # for example, a missing API key
        st.error(str(problem))
        st.stop()

waiting = bool(st.session_state.waiting)

with st.sidebar:
    st.title("🛠️ Campus helpdesk")
    st.button("New chat", on_click=new_chat, width="stretch")
    st.subheader("Try one")
    for example in EXAMPLES:
        st.button(example, on_click=ask, args=(example,), disabled=waiting, width="stretch")
    st.caption("Use made-up names and IDs. This is a class demo.")

chat, records = st.columns([3, 2], gap="large")
chat_box = chat.container(height=600, border=False)  # the chat scrolls, the lists stay in view

with records:
    st.subheader("Tickets")
    tickets = store.recent("tickets")
    if tickets:
        st.dataframe(tickets, hide_index=True)
    else:
        st.caption("No tickets yet.")
    st.subheader("Refunds")
    refunds = store.recent("refunds")
    if refunds:
        st.dataframe(refunds, hide_index=True)
    else:
        st.caption("No refunds yet.")
    if st.session_state.trace:
        with st.expander("Trace of the last turn"):
            st.code(st.session_state.trace, language=None)

typed = st.chat_input("Describe your problem", disabled=waiting)
if typed:
    ask(typed)

with chat_box:
    if not st.session_state.history:
        st.info("Type a problem below, or choose an example on the left.")
    for item in st.session_state.history:
        with st.chat_message(item["role"]):
            st.markdown(item["text"])
            if item["steps"]:
                with st.expander(f"{len(item['steps'])} steps"):
                    for step in item["steps"]:
                        st.markdown(step)

    if st.session_state.waiting:
        with st.container(border=True):
            st.markdown("#### 🟠 A manager must decide")
            for request in st.session_state.waiting:
                call = request.function_call
                st.markdown(f"The agent wants to run `{call.name}` with:")
                st.table({"value": {name: str(value) for name, value in call.parse_arguments().items()}})
            yes, no = st.columns(2)
            yes.button("Approve", type="primary", on_click=decide, args=(True,), width="stretch")
            no.button("Reject", on_click=decide, args=(False,), width="stretch")

    if message := st.session_state.pop("next_message", None):
        send(message)
