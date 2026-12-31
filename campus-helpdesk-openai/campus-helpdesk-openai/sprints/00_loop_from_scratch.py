"""Sprint 0. An agent is a loop. Here it is with no framework at all.

The "model" is a stub, so you can see every moving part.
"""

import json


def create_ticket(title: str) -> str:
    return f"Created ticket T-0001: {title}"


TOOLS = {"create_ticket": create_ticket}


def model(messages: list[dict]) -> dict:
    """Stand-in for an LLM: look at the history, choose the next action."""
    if messages[-1]["role"] == "tool":
        return {"answer": f"Done. {messages[-1]['content']}"}
    return {"tool": "create_ticket", "arguments": json.dumps({"title": messages[-1]["content"]})}


def run_agent(goal: str, max_steps: int = 5) -> str:
    messages = [{"role": "user", "content": goal}]
    for step in range(1, max_steps + 1):  # a hard stop, so that it can never run forever
        action = model(messages)  # think
        print(f"step {step}: model chose {action}")
        if "answer" in action:  # finish
            return action["answer"]
        result = TOOLS[action["tool"]](**json.loads(action["arguments"]))  # act
        messages.append({"role": "tool", "content": result})  # observe
    return "Stopped: step limit reached."


if __name__ == "__main__":
    print(run_agent("Projector in Lab 2 is broken"))
