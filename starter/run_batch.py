"""Run DelayDesk over every claim in the inbox, with the scripted officer answering every pause.

    DELAYDESK_RUN=v1 python -m starter.run_batch            # all claims
    DELAYDESK_RUN=v1 python -m starter.run_batch CLM-26-10583   # one claim

Writes runs/<run>/decisions.jsonl (scored by harness/score.py). Re-running skips claims already decided,
so a crash in the middle loses nothing (the checkpointer keeps each claim's thread).
"""
from __future__ import annotations

import json
import os
import sys

from langgraph.types import Command

from corvia.services import run_dir
from harness.officer_bot import OfficerBot
from starter.agent import build_agent
from starter.strict_officer_bot import StrictOfficerBot
from starter.tools import INBOX


def decide(agent, bot: OfficerBot, claim_id: str) -> dict | None:
    config = {"configurable": {"thread_id": claim_id}, "recursion_limit": 80}
    result = agent.invoke({"messages": [{"role": "user", "content": f"Decide claim {claim_id}."}]}, config, version="v2")
    action = None
    while result.interrupts:  # the run is frozen until someone answers (Class 17, 41:12)
        if len(result.interrupts) == 1:
            it = result.interrupts[0]
            resume = bot.review(claim_id, it.value)
        else:  # several pauses at once: answer each one by its interrupt id
            resume = {it.id: bot.review(claim_id, it.value) for it in result.interrupts}
        if any(isinstance(it.value, dict) and "action_requests" in it.value for it in result.interrupts):
            answers = resume.get("decisions") or [d for r in resume.values() if isinstance(r, dict) for d in r.get("decisions", [])]
            action = "reject" if any(a["type"] == "reject" for a in answers) else "approve"
        result = agent.invoke(Command(resume=resume), config, version="v2")
    path = os.path.join(run_dir(), "decided", f"{claim_id}.json")
    if not os.path.exists(path):
        print(f"  {claim_id}: no decision recorded (agent never called submit_decision)")
        return None
    d = json.load(open(path, encoding="utf-8"))
    if action:
        d["officer_reviewed"], d["officer_action"] = True, d.get("officer_action") or action
    return d


def main(ids: list[str]):
    agent = build_agent()
    bot = OfficerBot()
    if os.environ.get("DELAYDESK_OFFICER") == "strict":  # optional testing officer, see strict_officer_bot.py
        bot = StrictOfficerBot()
    out = os.path.join(run_dir(), "decisions.jsonl")
    done = {json.loads(x)["claim_id"] for x in open(out)} if os.path.exists(out) else set()
    ids = ids or sorted(f[:-5] for f in os.listdir(INBOX) if f.endswith(".json"))
    for cid in ids:
        if cid in done:
            continue
        d = decide(agent, bot, cid)
        if d:
            with open(out, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(d, ensure_ascii=False) + "\n")
            print(f"  {cid}: {d['outcome']:9} {d['reason']:28} EUR {d['compensation_eur'] + d['care_eur']:8.2f}  officer={d['officer_reviewed']}")


if __name__ == "__main__":
    main(sys.argv[1:])
