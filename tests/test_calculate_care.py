import json

import pytest

from starter import tools


def facts(category="meal", total=10.0, currency="EUR", alcohol=0, nights=None):
    return {"category": category, "total": total, "currency": currency, "alcohol_total": alcohol, "nights": nights}


@pytest.fixture
def claim(tmp_path, monkeypatch):
    """Each receipt file holds the facts the model would read from it."""
    def make(receipts, passengers=1, expenses=None):
        names = []
        for i, r in enumerate(receipts):
            names.append(f"receipt_{i}.txt")
            (tmp_path / names[-1]).write_text(json.dumps(r))
        (tmp_path / "C1.json").write_text(json.dumps(
            {"passengers": [{}] * passengers, "attachments": names, "expenses": expenses or []}))
        monkeypatch.setattr(tools, "INBOX", str(tmp_path))
        monkeypatch.setattr(tools, "ATTACH", str(tmp_path))
        monkeypatch.setattr(tools, "_read_receipt", lambda text: tools.ReceiptFacts(**json.loads(text)))
    return make


def care(**changes):
    args = {"claim_id": "C1", "event_type": "CANCELLATION", "flight_month": "2026-12", **changes}
    return tools.calculate_care.invoke(args)


@pytest.mark.parametrize("km,intra,delay,eligible", [
    (1000, False, 119, False), (1000, False, 120, True), (2000, False, 179, False), (2000, False, 180, True),
    (5000, True, 180, True), (5000, False, 239, False), (5000, False, 240, True)])
def test_delay_thresholds(claim, km, intra, delay, eligible):
    claim([facts()])
    assert care(event_type="DELAY", distance_km=km, intra_eu=intra, dep_delay_min=delay)["eligible_care"] is eligible


@pytest.mark.parametrize("args,total", [({}, 25), ({"event_type": "DENIED_BOARDING"}, 25),
                                        ({"event_type": "DELAY", "dep_delay_min": 200, "distance_km": 1000, "intra_eu": True}, 12),
                                        ({"event_type": "DELAY", "dep_delay_min": 240, "distance_km": 1000, "intra_eu": True}, 25)])
def test_meal_cap(claim, args, total):
    claim([facts(total=40)])
    assert care(**args)["total_care_eur"] == total


def test_meal_cap_is_per_passenger_across_receipts(claim):
    claim([facts(total=30), facts(total=30)], passengers=2)
    assert care()["total_care_eur"] == 50


def test_hotel_and_transport_caps(claim):
    claim([facts("hotel", 400, nights=2), facts("hotel", 200), facts("transport", 70)])
    assert care()["total_care_eur"] == 320 + 160 + 50


def test_alcohol_and_other_items_are_excluded(claim):
    claim([facts(total=18.10, alcohol=6.40), facts("other", 99)])
    result = care()
    assert result["total_care_eur"] == 11.70
    assert [e["why"] for e in result["excluded_items"]] == ["alcohol", "not meals, hotel or transport"]


def test_foreign_currency_uses_the_flight_months_rate(claim):
    claim([facts(total=1000, currency="INR")])
    result = care()
    assert result["status"] == "OK" and 0 < result["total_care_eur"] < 25


@pytest.mark.parametrize("paid,total", [(10, 15), (25, 0), (100, 0)])
def test_care_already_paid_is_subtracted(claim, paid, total):
    claim([facts(total=25)])
    assert care(already_paid_eur=paid)["total_care_eur"] == total


def test_no_receipt_no_money(claim):
    claim([], expenses=[{"type": "meal", "amount": 20}])
    result = care()
    assert (result["total_care_eur"], result["excluded_items"][0]["why"]) == (0, "no receipt")


@pytest.mark.parametrize("receipt", [facts(total=None), facts(currency="XXX")])
def test_unusable_receipt_goes_to_an_officer(claim, receipt):
    claim([receipt])
    result = care()
    assert (result["status"], result["total_care_eur"]) == ("ERROR", 0)


@pytest.mark.parametrize("changes", [{"claim_id": "nope"}, {"event_type": "STRIKE"}, {"flight_month": "12-2026"},
                                     {"event_type": "DELAY"}])
def test_bad_input(claim, changes):
    claim([facts()])
    assert care(**changes)["status"] == "ERROR"
