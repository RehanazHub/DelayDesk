"""A scripted Claims Officer for batch runs, so you can run all claims without a person at the keyboard.

    from harness.officer_bot import OfficerBot
    bot = OfficerBot()
    resume_value = bot.review(claim_id, interrupt_value)
    agent.invoke(Command(resume=resume_value), config)

It understands two kinds of interrupt payloads:
1. HumanInTheLoopMiddleware requests (a dict with "action_requests"). It APPROVES every action.
   Batched mode: returns {"decisions": [{"type": "approve"}, ...]}.
2. Anything else (your own interrupt() calls, for example an ask_officer tool). It returns
   {"type": "answer", "approved": True, "answer": "..."}: it approves proposals and, for questions,
   tells the agent that no extra information is available.

Every review is logged to runs/<run>/officer_log.jsonl. The scorer reads this log to check that the claims
which need an officer (Claims Handbook section 8) really reached one, and that the rest did not.
For your demo, replace this bot with yourself (see starter/officer_console.py).
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

from corvia.services import run_dir

NO_INFO = "Officer: no further information is available for this claim. Decide on the records you have."


class OfficerBot:
    def __init__(self, name: str = "officer_bot"):
        self.name = name

    def review(self, claim_id: str, value) -> dict:
        if isinstance(value, dict) and "action_requests" in value:
            resume = {"decisions": [{"type": "approve"} for _ in value["action_requests"]]}
            kind = "approve"
        else:
            resume = {"type": "answer", "approved": True, "answer": NO_INFO}
            kind = "answer"
        with open(os.path.join(run_dir(), "officer_log.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(dict(claim_id=claim_id, officer=self.name, action=kind,
                                     at=datetime.now(timezone.utc).isoformat(timespec="seconds")), ensure_ascii=False) + "\n")
        return resume
