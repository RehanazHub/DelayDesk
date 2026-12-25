import json
from types import SimpleNamespace

import pytest

from starter import agent, tools

PAY = {"claim_id": "C1", "outcome": "PAY", "reason": "ELIGIBLE_DELAY", "compensation_eur": 600, "passengers_compensated": 1}


@pytest.fixture
def run(tmp_path, monkeypatch):
    (tmp_path / "C1.json").write_text(json.dumps({"message": "late"}))
    monkeypatch.setattr(tools, "INBOX", str(tmp_path))
    for module in (tools, agent):
        monkeypatch.setattr(module, "run_dir", lambda: str(tmp_path))
    return lambda: json.loads((tmp_path / "decided" / "C1.json").read_text())


def submit(**changes):
    return agent.submit_decision.invoke({**PAY, **changes})


def test_a_claim_is_decided_once(run):
    first = submit()
    again = submit(outcome="DENY", reason="STAFF_TICKET", compensation_eur=0)
    assert (first["status"], first["decision_id"]) == ("RECORDED", "DEC-C1")
    assert (again["status"], again["recorded"], again["decision_id"]) == ("DUPLICATE_SKIPPED", False, "DEC-C1")
    assert run()["outcome"] == "PAY"
    assert agent.needs_officer(SimpleNamespace(tool_call={"args": PAY})) is False  # no second pause either


def test_officer_note_is_saved_in_their_words(run, monkeypatch):
    monkeypatch.setattr(tools, "interrupt", lambda payload: {"approved": True, "answer": "Receipt checked."})
    tools.request_human_approval.invoke({"claim_id": "C1", "proposed_decision": PAY})
    submit()
    assert (run()["officer_note"], run()["officer_action"]) == ("Receipt checked.", "approve")


def test_no_sign_off_no_note(run):
    submit(compensation_eur=250)
    assert run()["officer_note"] is None


def test_unknown_claim(run):
    assert submit(claim_id="C9")["status"] == "ERROR"
