"""Journeys with a connection: every flight counts, and arrival is measured at the final destination."""
import json

import pytest

from starter import tools

DAY = "2026-12-01"


@pytest.fixture
def journey(monkeypatch, tmp_path):
    """VIE - FRA - TFS or JFK on one booking, held in memory."""

    def build(destination, case):
        flights = {}

        def add(number, origin, end, departs, arrives, flown=True):
            stamp = lambda t: f"{DAY}T{t}:00Z"
            flights[number] = {
                "flight_no": number, "origin": origin, "destination": end, "operating_carrier": "CVR",
                "status": "OPERATED" if flown else "CANCELLED", "sched_dep_utc": stamp(departs),
                "sched_arr_utc": stamp(arrives), "off_block_utc": stamp(departs) if flown else "",
                "first_door_open_utc": stamp(arrives) if flown else ""}

        add("CVR 901", "VIE", "FRA", "06:00", "07:30", flown=case != "cancelled_first")
        add("CVR 902", "FRA", destination, "08:30", "13:00")
        add("CVR 903", "VIE", "FRA", "08:00", "09:30")           # replacement to the connecting airport only
        add("CVR 904", "FRA", destination, "18:30", "23:00")     # onward flight, 10 hours late
        add("CVR 905", "VIE", destination, "06:00", "14:00")     # direct replacement, 1 hour late

        def boarding(number, boarded="Y", denied="NONE"):
            return {"pax_no": "1", "flight_no": number, "dep_date": DAY, "checked_in_utc": "x",
                    "boarded": boarded, "denied_boarding": denied, "note": ""}

        def rebooked(old, new, why):
            return {"orig_flight": old, "orig_date": DAY, "new_flight": new, "new_date": DAY, "reason": why}

        data = {
            "bookings": [{"ticket_type": "REVENUE"}],
            "passengers": [{"pax_no": "1", "first_name": "Test", "last_name": "Person"}],
            "segments": [
                {"seg_no": "1", "flight_no": "CVR 901", "dep_date": DAY, "origin": "VIE", "destination": "FRA"},
                {"seg_no": "2", "flight_no": "CVR 902", "dep_date": DAY, "origin": "FRA", "destination": destination}],
            "boarding": [boarding("CVR 901"), boarding("CVR 902")],
        }
        if case == "denied_first":
            data["boarding"][0] = boarding("CVR 901", "N", "INVOLUNTARY")
            data["reaccommodation"] = [rebooked("CVR 901", "CVR 903", "DENIED_BOARDING"),
                                       rebooked("CVR 902", "CVR 904", "MISSED_CONNECTION")]
        elif case == "denied_second":
            data["boarding"][1] = boarding("CVR 902", "N", "INVOLUNTARY")
            data["reaccommodation"] = [rebooked("CVR 902", "CVR 904", "DENIED_BOARDING")]
        else:
            data["notifications"] = [{"sent_utc": "2026-11-28T06:00:00Z", "template": "FLIGHT_CANCELLED"}]
            data["reaccommodation"] = [rebooked("CVR 901", "CVR 905", "CANCELLATION")]

        claim = {"booking_reference": "TEST01", "flight_number": "CVR 901", "flight_date": DAY,
                 "received_utc": "2026-12-05T10:00:00Z", "passengers": [{"first_name": "Test", "last_name": "Person"}],
                 "message": "", "payout": {"method": "SEPA", "iban": "AT611904300234573201"}}
        (tmp_path / "SIM-1.json").write_text(json.dumps(claim))

        class Fake:
            def __init__(self, result):
                self.invoke = lambda args: result

        look_up = lambda number, day: flights.get(number)
        monkeypatch.setattr(tools, "INBOX", str(tmp_path))
        monkeypatch.setattr(tools, "_csv_rows", lambda name, pnr: [{"pnr": pnr, **r} for r in data.get(name, [])])
        monkeypatch.setattr(tools, "_flight", look_up)
        monkeypatch.setattr(tools, "_flight_row", look_up)
        monkeypatch.setattr(tools, "_ledger_rows", lambda *a: [])
        monkeypatch.setattr(tools, "assessment_path", lambda claim_id: str(tmp_path / "assessed.json"))
        monkeypatch.setattr(tools, "verify_flight_operated",
                            Fake({"status": "OPERATED", "scope": "IN_SCOPE", "operating_carrier": "CVR"}))
        monkeypatch.setattr(tools, "check_occ_and_delay_codes",
                            Fake({"status": "OK", "ec_proven": False, "ec_reason": None}))
        return tools.assess_claim.invoke({"claim_id": "SIM-1"})

    return build


@pytest.mark.parametrize("destination, amount", [("TFS", 400), ("JFK", 600)])
@pytest.mark.parametrize("case", ["denied_first", "denied_second"])
def test_denied_boarding_on_either_flight_pays_in_full(journey, case, destination, amount):
    result = journey(destination, case)
    assert (result["outcome"], result["reason"], result["compensation_eur"]) == (
        "PAY", "ELIGIBLE_DENIED_BOARDING", amount)


@pytest.mark.parametrize("destination", ["TFS", "JFK"])
def test_cancelled_first_flight_is_compared_at_the_final_destination(journey, destination):
    result = journey(destination, "cancelled_first")
    assert (result["reason"], result["compensation_eur"]) == ("REROUTE_WITHIN_LIMITS", 0)


def test_single_flight_uses_its_replacement_whatever_airport_the_record_names():
    """CLM-26-10574: a one-flight booking whose replacement record points the other way still gets checked."""
    result = tools.check_cancellation_notice.invoke({
        "pnr": "Y997S3", "flight_number": "CVR 171", "flight_date": "2026-12-05",
        "sched_dep_utc": "2026-12-05T10:05:00Z", "sched_arr_utc": "2026-12-05T13:45:00Z"})
    assert (result["status"], result["exempt_reason"]) == ("FOUND", "NONE")
