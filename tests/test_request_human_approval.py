import json
from types import SimpleNamespace

import pytest

from starter import agent, tools

PAY = {"claim_id": "C1", "outcome": "PAY", "reason": "ELIGIBLE_DELAY", "compensation_eur": 600, "care_eur": 0}
SMALL = {**PAY, "compensation_eur": 250}


@pytest.fixture
def inbox(tmp_path, monkeypatch):
    def make(**claim):
        (tmp_path / "C1.json").write_text(json.dumps({"message": "My flight was late.", **claim}))
        monkeypatch.setattr(tools, "INBOX", str(tmp_path))
        monkeypatch.setattr(tools, "run_dir", lambda: str(tmp_path))
    make()
    return make


def answer(monkeypatch, reply):
    seen = []
    monkeypatch.setattr(tools, "interrupt", lambda payload: seen.append(payload) or reply)
    return seen


def ask(decision=PAY, reasons=None):
    return tools.request_human_approval.invoke({"claim_id": "C1", "proposed_decision": decision, "gate_reasons": reasons})


def gate(args):
    return agent.needs_officer(SimpleNamespace(tool_call={"args": args}))


@pytest.mark.parametrize("claim,decision,rules", [
    ({}, SMALL, []), ({}, PAY, ["A1"]), ({}, {**SMALL, "care_eur": 350}, ["A1"]),
    ({}, {**SMALL, "compensation_eur": 0, "reason": "EXTRAORDINARY_WEATHER"}, ["A2"]),
    ({"agency": {"name": "X"}}, SMALL, ["A3"]), ({"message": "My lawyer will go to court."}, SMALL, ["A4"]),
    ({"message": "Ich gehe zum Anwalt."}, SMALL, ["A4"]),
    ({"message": "Thank you for your courtesy. The power of attorney is attached."}, SMALL, [])])
def test_rules(inbox, claim, decision, rules):
    inbox(**claim)
    assert tools.officer_rules("C1", decision) == rules


def test_every_denial_is_not_sent_to_the_officer(inbox):
    assert gate({**SMALL, "outcome": "DENY", "reason": "STAFF_TICKET", "compensation_eur": 0}) is False


def test_no_rule_no_pause(inbox, monkeypatch):
    seen = answer(monkeypatch, None)
    assert (ask(SMALL)["decision"], seen) == ("APPROVE", [])


def test_rule_noticed_by_the_agent_pauses(inbox, monkeypatch):
    seen = answer(monkeypatch, {"approved": True})
    ask(SMALL, ["a4", "nonsense"])
    assert seen[0]["gate_reasons"] == ["A4"]


def test_approved_figures_are_not_asked_twice(inbox, monkeypatch):
    answer(monkeypatch, {"approved": True, "answer": "ok"})
    assert gate(PAY) is True
    assert ask() == {"decision": "APPROVE", "edited_payload": None, "officer_note": "ok"}
    assert gate(PAY) is False
    assert gate({**PAY, "compensation_eur": 1200}) is True


def test_edit_allows_only_the_officers_figures(inbox, monkeypatch):
    answer(monkeypatch, {"approved": True, "edited_payload": {"compensation_eur": 400}})
    assert ask()["decision"] == "EDIT"
    assert gate(PAY) is True
    assert gate({**PAY, "compensation_eur": 400}) is False


def test_reject_allows_only_zero(inbox, monkeypatch):
    inbox(agency={"name": "X"})
    answer(monkeypatch, {"approved": False, "answer": "no"})
    assert ask()["decision"] == "REJECT"
    assert gate(PAY) is True
    assert gate({**PAY, "outcome": "DENY", "compensation_eur": 0}) is False


def test_reply_without_a_yes_or_no_is_refused(inbox, monkeypatch):
    answer(monkeypatch, {"answer": "hm"})
    with pytest.raises(ValueError):
        ask()


def test_reject_with_a_reason_becomes_a_refusal(inbox, monkeypatch):
    inbox(agency={"name": "X"})
    answer(monkeypatch, {"approved": False, "answer": "no", "rejection_reason": "DELAY_UNDER_3H"})
    result = ask()
    assert result["decision"] == "REJECT"
    refusal = result["edited_payload"]
    assert (refusal["outcome"], refusal["reason"], refusal["compensation_eur"]) == ("DENY", "DELAY_UNDER_3H", 0)
    assert gate({**PAY, **refusal}) is False
    assert gate({**PAY, "compensation_eur": 0}) is True  # still recorded as PAY: not what the officer signed
