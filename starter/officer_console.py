"""You are the Claims Officer. Review paused claims in the terminal: approve, edit or reject.

    python -m starter.officer_console                 # list claims waiting for an officer
    python -m starter.officer_console CLM-26-10583    # review one

Because the checkpointer is SQLite, this works in a NEW process, hours after the agent paused
(Class 17 at 06:21 and 24:43: the restart and the two redeploys).
"""
from __future__ import annotations

import json
import sys

from langgraph.types import Command

from starter.agent import build_agent
from starter.tools import _EXTRAORDINARY, _REFUSALS


def pending(agent) -> list[str]:
    seen = []
    for cp in agent.checkpointer.list(None):
        tid = cp.config["configurable"]["thread_id"]
        if tid in seen:
            continue
        seen.append(tid)
    return [t for t in seen if agent.get_state({"configurable": {"thread_id": t}}).interrupts]


def ask_refusal_reason() -> str:
    """A refusal letter has to give a reason (handbook section 11)."""
    reasons = [*_REFUSALS, *_EXTRAORDINARY]
    print("\nWhy is it refused? The passenger is told this reason.")
    for number, code in enumerate(reasons, 1):
        print(f"  {number:2} {code}")
    choice = ""
    while not (choice.isdigit() and 1 <= int(choice) <= len(reasons)):
        choice = input("Number: ").strip()
    return reasons[int(choice) - 1]


def review(agent, claim_id: str):
    config = {"configurable": {"thread_id": claim_id}}
    state = agent.get_state(config)
    if not state.interrupts:
        print("Nothing is waiting for an officer on this claim.")
        return
    it = state.interrupts[0]
    print(json.dumps(it.value, indent=2, ensure_ascii=False, default=str))
    if isinstance(it.value, dict) and "action_requests" in it.value:
        decisions = []
        for req in it.value["action_requests"]:
            choice = input(f"\n{req['name']}: [a]pprove, [e]dit, [r]eject? ").strip().lower()
            if choice.startswith("e"):
                args = dict(req["args"])
                for k in ("outcome", "reason", "compensation_eur", "care_eur"):
                    v = input(f"  {k} [{args.get(k)}]: ").strip()
                    if v:
                        args[k] = float(v) if k.endswith("_eur") else v
                args["officer_action"] = "edit"
                decisions.append({"type": "edit", "edited_action": {"name": req["name"], "args": args}})
            elif choice.startswith("r"):
                args = {**req["args"], "outcome": "DENY", "reason": ask_refusal_reason(), "compensation_eur": 0,
                        "care_eur": 0, "passengers_compensated": 0, "officer_action": "edit"}
                decisions.append({"type": "edit", "edited_action": {"name": req["name"], "args": args}})
            else:
                decisions.append({"type": "approve"})
        resume = {"decisions": decisions}
    else:
        choice = ""
        signoff = isinstance(it.value, dict) and it.value.get("type") == "request_human_approval"
        options = ("yes", "no", "edit") if signoff else ("yes", "no")
        while choice not in options:
            choice = input(f"\nApprove payment? ({'/'.join(options)}): ").strip().lower()
        edited = {}
        if choice == "edit":
            for k in ("outcome", "reason", "compensation_eur", "care_eur"):
                v = input(f"  {k} [{it.value['proposed_decision'].get(k)}]: ").strip()
                if v:
                    edited[k] = float(v) if k.endswith("_eur") else v
        resume = {"type": "answer", "approved": choice != "no", "edited_payload": edited or None,
                  "rejection_reason": ask_refusal_reason() if signoff and choice == "no" else None,
                  "answer": input("Your note to the agent: ")}
    # TODO (must-have): when you edit or reject, ask for a one-line note and save it to the long-term store,
    # so the agent can use it on similar claims (Class 12 at 21:48, Class 13 at 1:13:05).
    result = agent.invoke(Command(resume=resume), config, version="v2")
    print("\nResumed. Pending again?" , bool(result.interrupts))


if __name__ == "__main__":
    a = build_agent()
    if len(sys.argv) > 1:
        review(a, sys.argv[1])
    else:
        print("Waiting for an officer:", pending(a) or "none")
