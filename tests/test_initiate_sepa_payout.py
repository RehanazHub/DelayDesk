import json

import pytest

from corvia import services
from starter import tools

IBAN = "AT611904300234573201"


@pytest.fixture
def world(tmp_path, monkeypatch):
    """One booking with two passengers, claim C1 (and optionally C2), and a recorded decision."""
    rows = {"segments": [{"seg_no": "1", "flight_no": "CVR 1", "dep_date": "2026-12-01"}],
            "passengers": [{"pax_no": "1", "first_name": "Ann", "last_name": "Ng"},
                           {"pax_no": "2", "first_name": "Bob", "last_name": "Ng"}],
            "bookings": [{"ticket_type": "REVENUE"}],
            "compensation_payments": []}
    monkeypatch.setattr(tools, "_csv_rows", lambda name, pnr: [{"pnr": "ABC123", **r} for r in rows[name]])
    monkeypatch.setattr(tools, "INBOX", str(tmp_path))
    for module in (tools, services):
        monkeypatch.setattr(module, "run_dir", lambda: str(tmp_path))
    (tmp_path / "decided").mkdir()

    def claim(claim_id="C1", outcome="PAY", comp=500, pax=2, care=30, iban=IBAN, payout=None, ids=None):
        (tmp_path / f"{claim_id}.json").write_text(json.dumps({
            "booking_reference": "ABC123", "flight_number": "CVR 1", "flight_date": "2026-12-01",
            "passengers": [{"first_name": "Ann", "last_name": "Ng"}, {"first_name": "Bob", "last_name": "Ng"}],
            "payout": payout or {"method": "SEPA", "iban": iban}}))
        if outcome:
            (tmp_path / "decided" / f"{claim_id}.json").write_text(json.dumps(
                {"outcome": outcome, "compensation_eur": comp, "passengers_compensated": pax, "care_eur": care}))
        if ids is not None:
            (tmp_path / "assessed").mkdir(exist_ok=True)
            (tmp_path / "assessed" / f"{claim_id}.json").write_text(json.dumps({"passenger_ids": ids}))

    claim.rows = rows
    return claim


def pay(claim_id="C1"):
    return tools.initiate_sepa_payout.invoke({"claim_id": claim_id})


def ledger():
    return [(p["passenger"], p["kind"], p["amount_eur"]) for p in services.list_payments()]


def test_one_call_pays_everyone_and_care(world):
    world()
    result = pay()
    assert result["status"] == "INITIATED"
    assert [p["idempotency_key"] for p in result["payments"]] == ["C1:1:COMPENSATION", "C1:2:COMPENSATION", "C1:1:CARE"]
    assert ledger() == [("1 Ann Ng", "COMPENSATION", 250), ("2 Bob Ng", "COMPENSATION", 250), ("1 Ann Ng", "CARE", 30)]


def test_a_retry_pays_nothing_twice(world):
    world()
    first, again = pay(), pay()
    assert (again["status"], again["payments"]) == ("DUPLICATE_SKIPPED", first["payments"])
    assert len(services.list_payments()) == 3


def test_swift_account(world):
    world(payout={"method": "SWIFT", "swift_bic": "HDFCINBBXXX", "account_number": "26187205562718"})
    assert pay()["status"] == "INITIATED"


def test_only_those_assessed_as_eligible(world):
    world(comp=250, pax=1, care=0, ids=["2"])
    assert pay()["status"] == "INITIATED"
    assert ledger() == [("2 Bob Ng", "COMPENSATION", 250)]


def test_unknown_who_qualifies_pays_nobody(world):
    world(comp=250, pax=1)
    assert pay()["status"] == "ERROR" and ledger() == []


@pytest.mark.parametrize("claim", [{"outcome": None}, {"outcome": "DENY"}, {"outcome": "NEED_INFO"},
                                   {"comp": 0, "care": 0}, {"iban": "AT000000000000000000"}])
def test_nothing_payable(world, claim):
    world(**claim)
    assert pay()["status"] == "ERROR" and ledger() == []


def test_unknown_claim(world):
    assert pay("C9")["status"] == "ERROR"


def test_same_passenger_is_not_paid_again_under_a_second_claim(world):
    world()
    world(claim_id="C2")
    assert pay()["status"] == "INITIATED"
    assert "already paid" in pay("C2")["error"]
    assert len(services.list_payments()) == 3


def test_paid_by_finance_before_pays_nobody(world):
    world()
    world.rows["compensation_payments"].append({"flight_no": "CVR 1", "flight_date": "2026-12-01", "type": "EU261_COMP",
                                                "status": "SETTLED", "pax_first_name": "Bob", "pax_last_name": "Ng"})
    assert "already paid" in pay()["error"] and ledger() == []


def test_repeated_name_goes_to_a_person(world):
    world()
    world.rows["passengers"][1]["first_name"] = "Ann"
    assert "check ID" in pay()["error"] and ledger() == []
