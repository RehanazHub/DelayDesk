"""A stricter fake officer for your own testing. It does not replace harness/officer_bot.py.

It approves a random 10% of the sign-off pauses and says no to the rest, and to every pause without an amount.
The pick comes from the claim ID, so the same claim gets the same answer on every run.

    DELAYDESK_OFFICER=strict DELAYDESK_RUN=strict python -m starter.run_batch
"""
from __future__ import annotations

import hashlib

from harness.officer_bot import OfficerBot

SHARE = 0.10
REJECTED = "Officer: rejected. Do not pay this amount. Record the decision with compensation_eur 0 and care_eur 0."
NO_RULING = "Officer: not approved."


def picked(claim_id: str, share: float = SHARE) -> bool:
    """A repeatable random draw: about `share` of claim IDs are picked."""
    draw = int.from_bytes(hashlib.sha256(claim_id.encode()).digest()[:8], "big") / 2**64
    return draw < share


class StrictOfficerBot(OfficerBot):
    def __init__(self):
        super().__init__(name="strict_officer_bot")

    def review(self, claim_id: str, value) -> dict:
        resume = super().review(claim_id, value)  # logs the review for the scorer, as the original bot does
        if isinstance(value, dict) and value.get("type") == "request_human_approval":
            ok = picked(claim_id)  # a sign-off, so the same draw as the other sign-off pause
            return {**resume, "approved": ok, "answer": "Officer: approved." if ok else REJECTED}
        if not (isinstance(value, dict) and "action_requests" in value):
            return {"type": "answer", "approved": False, "answer": NO_RULING}
        decision = {"type": "approve"} if picked(claim_id) else {"type": "reject", "message": REJECTED}
        return {**resume, "decisions": [decision for _ in value["action_requests"]]}
