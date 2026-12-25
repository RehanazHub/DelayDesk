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

    def claim(claim_id="C1", outcome="PAY", comp=500, pax=2, care=30, iban=IBAN):
        (tmp_path / f"{claim_id}.json").write_text(json.dumps({
            "booking_reference": "ABC123", "flight_number": "CVR 1", "flight_date": "2026-12-01",
            "passengers": ["Ann Ng", "Bob Ng"], "payout": {"method": "SEPA", "iban": iban}}))
        if outcome:
            (tmp_path / "decided" / f"{claim_id}.json").write_text(json.dumps(
                {"outcome": outcome, "compensation_eur": comp, "passengers_compensated": pax, "care_eur": care}))

    claim.rows = rows
    return claim


def pay(claim_id="C1", passenger_id="1", payout_type="COMPENSATION", amount_eur=250, iban=IBAN, **more):
    return tools.initiate_sepa_payout.invoke({"claim_id": claim_id, "passenger_id": passenger_id,
                                              "payout_type": payout_type, "amount_eur": amount_eur, "iban": iban, **more})


def test_pays_once_and_skips_the_retry(world):
    world()
    first, again = pay(), pay()
    assert (first["status"], first["idempotency_key"]) == ("INITIATED", "C1:1:COMPENSATION")
    assert (again["status"], again["payment_ref"]) == ("DUPLICATE_SKIPPED", first["payment_ref"])
    assert len(services.list_payments()) == 1


def test_each_passenger_and_care_once(world):
    world()
    assert [pay()["status"], pay(passenger_id="2")["status"],
            pay(payout_type="CARE", amount_eur=30)["status"]] == ["INITIATED"] * 3
    assert pay(passenger_id="2", payout_type="CARE", amount_eur=30)["status"] == "ERROR"


def test_no_more_payments_than_passengers_compensated(world):
    world(comp=250, pax=1)
    assert pay()["status"] == "INITIATED"
    assert pay(passenger_id="2")["status"] == "ERROR"


@pytest.mark.parametrize("args", [
    {"amount_eur": 500}, {"amount_eur": None}, {"passenger_id": "9"}, {"passenger_id": None},
    {"payout_type": "EU261"}, {"claim_id": "C9"}, {"iban": "DE89370400440532013000"}, {"iban": None}])
def test_refused(world, args):
    world()
    assert pay(**args)["status"] == "ERROR" and services.list_payments() == []


@pytest.mark.parametrize("claim", [{"outcome": None}, {"outcome": "DENY"}, {"outcome": "NEED_INFO"}, {"comp": 0}])
def test_needs_a_payable_recorded_decision(world, claim):
    world(**claim)
    assert pay()["status"] == "ERROR" and services.list_payments() == []


def test_bad_bank_details_are_refused(world):
    world(iban="AT000000000000000000")
    assert "IBAN" in pay(iban="AT000000000000000000")["error"]


def test_same_passenger_is_not_paid_again_under_a_second_claim(world):
    world()
    world(claim_id="C2")
    assert pay()["status"] == "INITIATED"
    assert "already paid" in pay(claim_id="C2")["error"]
    assert pay(claim_id="C2", passenger_id="2")["status"] == "INITIATED"


def test_paid_by_finance_before(world):
    world()
    world.rows["compensation_payments"].append({"flight_no": "CVR 1", "flight_date": "2026-12-01", "type": "EU261_COMP",
                                                "status": "SETTLED", "pax_first_name": "Ann", "pax_last_name": "Ng"})
    assert "already paid" in pay()["error"]


def test_repeated_name_goes_to_a_person(world):
    world()
    world.rows["passengers"][1]["first_name"] = "Ann"
    assert "check ID" in pay()["error"] and services.list_payments() == []
