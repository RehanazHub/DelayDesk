import json

import pytest

from corvia import services
from starter import tools


@pytest.fixture
def claim(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "INBOX", str(tmp_path))
    for module in (tools, services):
        monkeypatch.setattr(module, "run_dir", lambda: str(tmp_path))
    rows = {"bookings": [{"contact_email": "ann@example.com"}],
            "segments": [{"flight_no": "CVR 101", "dep_date": "2026-12-01", "origin": "VIE", "destination": "FRA"}]}
    monkeypatch.setattr(tools, "_csv_rows", lambda name, pnr: rows[name])
    (tmp_path / "decided").mkdir()

    def make(outcome="PAY", reason="ELIGIBLE_DELAY", care=30, paid=530, language="en"):
        (tmp_path / "C1.json").write_text(json.dumps({
            "booking_reference": "ABC123", "language": language, "payout": {"iban": "AT61 1904 3002 3457 3201"},
            "passengers": [{"first_name": "Ann", "last_name": "Ng"}]}))
        (tmp_path / "decided" / "C1.json").write_text(json.dumps(
            {"outcome": outcome, "reason": reason, "compensation_eur": 500, "care_eur": care, "passengers_compensated": 2}))
        if paid:
            services.send_payment("C1", "1 Ann Ng", "COMPENSATION", paid, {"method": "SEPA"}, idempotency_key="k")

    make.outbox = lambda: services._read("outbox.jsonl")
    return make


def send():
    return tools.send_approval_letter.invoke({"claim_id": "C1"})


@pytest.mark.parametrize("reason", list(tools._APPROVALS))
@pytest.mark.parametrize("language", ["en", "de"])
def test_every_paid_reason_has_a_letter(claim, reason, language):
    claim(reason=reason, language=language)
    result = send()
    body = result["body"]
    assert result["status"] == "SENT" and reason not in body
    assert all(part in body for part in ("CVR 101", "VIE", "FRA", "EUR 250.00", "EUR 500.00", "EUR 30.00", "EUR 530.00", "3201"))
    assert claim.outbox()[0]["to"] == "ann@example.com"


@pytest.mark.parametrize("case", [{"paid": 0}, {"paid": 500}, {"outcome": "DENY"}, {"reason": "DELAY_UNDER_3H"}])
def test_not_sent(claim, case):
    claim(**case)
    assert send()["status"] == "ERROR" and claim.outbox() == []


def test_translation_must_keep_the_amounts(claim, monkeypatch):
    claim(language="it")
    monkeypatch.setattr(tools, "_translate", lambda s, b, lang: ("x", "senza numeri"))
    assert send()["status"] == "ERROR" and claim.outbox() == []
