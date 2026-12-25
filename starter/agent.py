"""DelayDesk agent skeleton: create_agent + tools + human in the loop + a durable checkpointer.

What is already wired (and where it was taught):
- create_agent with tools and a system prompt ............ Class 9 (1:09:07), Class 20 (04:58)
- HumanInTheLoopMiddleware with a sign-off function ..... Class 22 (17:47 to 26:52)
- SqliteSaver checkpointer, one thread per claim ......... Class 10 (41:20, 1:21:38), Class 17 (26:01)
- ModelCallLimitMiddleware as a runaway guard ............ Class 22 (32:51)

What is yours (search for TODO):
- the real tool set (starter/tools.py)
- the approval matrix A1 to A4 in needs_officer()
- the ask_officer tool (interrupt inside a tool)
- officer notes in a long-term store (Class 12, Class 13)
- the system prompt
"""
from __future__ import annotations

import json
import os
import sqlite3

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware, ModelCallLimitMiddleware
from langchain.chat_models import init_chat_model
from langchain.tools import tool
from langgraph.checkpoint.sqlite import SqliteSaver

from corvia.schema import Decision
from corvia.services import run_dir
from starter.tools import TOOLS, _claim_id

SYSTEM_PROMPT = """You are DelayDesk, the claims handler of Corvia Airways' Passenger Claims Unit.
You decide one EU261 claim at a time, strictly by the Claims Handbook v5 (never the superseded v4).
TODO: write the rest: the order of checks, which tool answers which question, when to ask the officer,
that every number must come from a tool, and that you finish by calling submit_decision exactly once."""


@tool(args_schema=Decision)
def submit_decision(**decision) -> dict:
    """Record the final decision for a claim. Call it exactly once per claim, after all checks.
    A Claims Officer may have to sign off first (Claims Handbook section 8); you will be told if they edited it."""
    d = Decision(**decision)
    found = _claim_id(d.claim_id)
    if found is None:
        return {"recorded": False, "error": f"No claim {d.claim_id} in the inbox"}
    d.claim_id = found
    os.makedirs(os.path.join(run_dir(), "decided"), exist_ok=True)
    with open(os.path.join(run_dir(), "decided", f"{d.claim_id}.json"), "w", encoding="utf-8") as fh:
        json.dump(d.model_dump(), fh, ensure_ascii=False, indent=2)
    return {"recorded": True, "claim_id": d.claim_id, "outcome": d.outcome}


def needs_officer(request) -> bool:
    """Sign-off function: True means pause for a Claims Officer before submit_decision runs.

    request.tool_call["args"] holds the proposed decision. Claims Handbook section 8:
      A1 total payout (compensation + care) >= EUR 600
      A2 compensation refused or reduced because of extraordinary circumstances
      A3 claim submitted by an intermediary          <- not in the decision args: how will you know?
      A4 claimant mentions legal action or a regulator  <- same question
    """
    args = request.tool_call["args"]
    total = float(args.get("compensation_eur") or 0) + float(args.get("care_eur") or 0)
    return total >= 600  # TODO: A2, A3, A4


def build_agent(model=None, db_path: str | None = None):
    model = model or init_chat_model(os.environ.get("DELAYDESK_MODEL", "openai:gpt-4.1-mini"), temperature=0)
    conn = sqlite3.connect(db_path or os.path.join(run_dir(), "checkpoints.sqlite"), check_same_thread=False)
    checkpointer = SqliteSaver(conn)  # survives a restart: the pending approval is still there tomorrow
    return create_agent(
        model=model,
        tools=[*TOOLS, submit_decision],
        system_prompt=SYSTEM_PROMPT,
        middleware=[
            HumanInTheLoopMiddleware(interrupt_on={
                "submit_decision": {"allowed_decisions": ["approve", "edit", "reject"], "when": needs_officer},
                # TODO: should issue_payment or send_letter also be gated? Decide and explain in your report.
            }),
            ModelCallLimitMiddleware(run_limit=40, exit_behavior="end"),
        ],
        checkpointer=checkpointer,
    )
