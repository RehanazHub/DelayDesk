"""Officer edit and reject, carried through to the money and the letter. No AI model is used."""
import pytest

from corvia import services
from starter import agent, tools

CLAIM = "CLM-26-10679"  # one passenger, EUR 600, so an officer must sign off
PROPOSED = {"claim_id": CLAIM, "outcome": "PAY", "reason": "ELIGIBLE_DELAY", "compensation_eur": 600,
            "care_eur": 0, "passengers_compensated": 1}


@pytest.fixture
def officer(tmp_path, monkeypatch):
    for module in (tools, agent, services):
        monkeypatch.setattr(module, "run_dir", lambda: str(tmp_path))

    def answers(**reply):
        monkeypatch.setattr(tools, "interrupt", lambda payload: reply)
        return tools.request_human_approval.invoke(
            {"claim_id": CLAIM, "proposed_decision": PROPOSED, "gate_reasons": None})

    return answers


def record(**changes):
    return agent.submit_decision.invoke({**PROPOSED, "evidence": ["test"], **changes})


def test_edit_pays_the_officers_amount(officer):
    signed = officer(approved=True, edited_payload={"compensation_eur": 300})
    assert signed["decision"] == "EDIT"
    assert record(compensation_eur=300)["status"] == "RECORDED"
    paid = tools.initiate_sepa_payout.invoke({"claim_id": CLAIM})["payments"]
    assert [p["amount_eur"] for p in paid] == [300]
    letter = tools.send_approval_letter.invoke({"claim_id": CLAIM})
    assert letter["status"] == "SENT" and "300.00" in letter["body"] and "600.00" not in letter["body"]


def test_reject_pays_nothing_and_sends_a_refusal(officer):
    signed = officer(approved=False, rejection_reason="DELAY_UNDER_3H")
    assert signed["decision"] == "REJECT"
    assert record(**signed["edited_payload"])["status"] == "RECORDED"
    assert tools.initiate_sepa_payout.invoke({"claim_id": CLAIM})["status"] == "ERROR"
    assert services.list_payments() == []
    assert tools.send_approval_letter.invoke({"claim_id": CLAIM})["status"] == "ERROR"
    letter = tools.send_denial_letter.invoke(
        {"claim_id": CLAIM, "reason_code": "DELAY_UNDER_3H", "article_ref": "Article 7(1)"})
    assert letter["status"] == "SENT" and "cannot pay compensation" in letter["body"]
