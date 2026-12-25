import json

import pytest

from starter import tools

FLIGHT = {"status": "OPERATED", "sched_dep_utc": "2026-12-01T10:00:00Z", "off_block_utc": "2026-12-01T14:00:00Z",
          "sched_arr_utc": "2026-12-01T12:00:00Z", "first_door_open_utc": "2026-12-01T16:00:00Z"}


class Fake:
    def __init__(self, answer):
        self.answer = answer

    def invoke(self, args):
        return self.answer(args) if callable(self.answer) else self.answer


@pytest.fixture
def world(tmp_path, monkeypatch):
    """One booking, one delayed flight; every check passes unless a test changes it."""
    monkeypatch.setattr(tools, "INBOX", str(tmp_path))
    monkeypatch.setattr(tools, "run_dir", lambda: str(tmp_path))
    rows = {"segments": [{"seg_no": "1", "flight_no": "CVR 1", "dep_date": "2026-12-01", "origin": "VIE", "destination": "DXB"}],
            "reaccommodation": []}
    monkeypatch.setattr(tools, "_csv_rows", lambda name, pnr: rows[name])
    flight = dict(FLIGHT)
    monkeypatch.setattr(tools, "_flight", lambda fn, day: dict(flight))
    ok = {"status": "OK", "error": None}

    def fake(name, **answer):
        monkeypatch.setattr(tools, name, Fake({**ok, **answer}))

    fake("check_time_limit", within_limit=True)
    fake("check_poa", poa_valid=True, message=None)
    monkeypatch.setattr(tools, "verify_passenger", Fake(lambda a: {"status": "MATCH", "passenger_ids": [a["passenger_name"][-1]],
                                                                   "ticket_type": "REVENUE"}))
    fake("check_staff_ticket", is_staff_ticket=False)
    fake("check_prior_payouts", prior_eu261_status="NONE", prior_care_paid_eur=0)
    fake("verify_flight_operated", scope="IN_SCOPE", operating_carrier="CVR")
    fake("check_boarding", status="FOUND", boarding_status="BOARDED")
    fake("check_occ_and_delay_codes", ec_proven=False, ec_reason=None)
    fake("calculate_care", total_care_eur=0.0)

    def claim(passengers=1, **extra):
        (tmp_path / "C1.json").write_text(json.dumps({
            "booking_reference": "ABC123", "flight_number": "CVR 1", "flight_date": "2026-12-01",
            "received_utc": "2026-12-05T00:00:00Z", "message": "late", "payout": {"iban": "AT611904300234573201"},
            "passengers": [{"first_name": "P", "last_name": str(i + 1)} for i in range(passengers)], **extra}))

    claim()
    claim.fake, claim.flight, claim.rows = fake, flight, rows
    return claim


def assess(**more):
    return tools.assess_claim.invoke({"claim_id": "C1", **more})


def decided(result):
    return result["status"], result["outcome"], result["reason"], result["compensation_eur"], result["care_eur"]


def test_delay_is_paid_and_flagged_for_the_officer(world):
    result = assess()
    assert decided(result) == ("OK", "PAY", "ELIGIBLE_DELAY", 600, 0)
    assert result["officer_rules"] == ["A1"] and result["passengers_compensated"] == 1 and result["reasoning"]


@pytest.mark.parametrize("tool,answer,expected", [
    ("check_time_limit", {"within_limit": False}, ("DENY", "TIME_LIMIT_EXPIRED")),
    ("check_staff_ticket", {"is_staff_ticket": True}, ("DENY", "STAFF_TICKET")),
    ("check_prior_payouts", {"prior_eu261_status": "SETTLED", "prior_care_paid_eur": 0}, ("DENY", "ALREADY_PAID")),
    ("verify_flight_operated", {"scope": "OPERATED_BY_PARTNER", "operating_carrier": "TJW"}, ("DENY", "OPERATED_BY_PARTNER")),
    ("check_boarding", {"status": "FOUND", "boarding_status": "VOLUNTARY"}, ("DENY", "VOLUNTARY_DENIED_BOARDING")),
    ("check_occ_and_delay_codes", {"ec_proven": True, "ec_reason": "EXTRAORDINARY_WEATHER"}, ("DENY", "EXTRAORDINARY_WEATHER"))])
def test_the_first_failed_check_decides(world, tool, answer, expected):
    world.fake(tool, **answer)
    result = assess()
    assert (result["outcome"], result["reason"], result["compensation_eur"]) == (*expected, 0)


def test_proven_weather_still_owes_care(world):
    world.fake("check_occ_and_delay_codes", ec_proven=True, ec_reason="EXTRAORDINARY_WEATHER")
    world.fake("calculate_care", total_care_eur=40.0)
    result = assess()
    assert decided(result) == ("OK", "CARE_ONLY", "EXTRAORDINARY_WEATHER", 0, 40)
    assert result["officer_rules"] == ["A2"]


@pytest.mark.parametrize("door,due,expected", [
    ("2026-12-01T14:59:00Z", None, ("OK", "DENY", "DELAY_UNDER_3H")),
    ("2026-12-01T15:00:00Z", None, ("ASK_OFFICER", None, None)),
    ("2026-12-01T15:00:00Z", False, ("OK", "DENY", "DELAY_UNDER_3H")),
    ("2026-12-01T15:00:00Z", True, ("OK", "PAY", "REDUCED_50_LONGHAUL_3_4H"))])
def test_delay_thresholds(world, door, due, expected):
    world.flight["first_door_open_utc"] = door
    result = assess(officer_comp_due=due)
    assert (result["status"], result["outcome"], result["reason"]) == expected


def test_only_those_who_qualify_are_paid(world):
    world(passengers=2)
    world.fake("check_boarding", status="FOUND", boarding_status="BOARDED")
    tools.check_boarding.answer = lambda a: {"status": "FOUND",
                                             "boarding_status": "BOARDED" if a["passenger_id"] == "1" else "NOT_ON_FLIGHT"}
    result = assess()
    assert (result["outcome"], result["passengers_compensated"], result["compensation_eur"]) == ("PAY", 1, 600)


def test_bad_bank_details(world):
    world(payout={"iban": "AT000000000000000000"})
    assert decided(assess()) == ("OK", "NEED_INFO", "INVALID_BANK_DETAILS", 0, 0)


@pytest.mark.parametrize("tool,answer", [
    ("check_boarding", {"status": "ERROR", "error": "unclear"}),
    ("check_occ_and_delay_codes", {"status": "ERROR", "error": "unreadable"}),
    ("verify_passenger", {"status": "DUPLICATE"})])
def test_unclear_records_go_to_the_officer(world, tool, answer):
    world.fake(tool, **answer)
    result = assess()
    assert result["status"] == "ASK_OFFICER" and result["question"] and result["outcome"] is None


def test_unknown_claim():
    assert tools.assess_claim.invoke({"claim_id": "nope"})["status"] == "ERROR"
