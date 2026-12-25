import pytest

from starter import tools


@pytest.mark.parametrize("pnr", ["37NY2V", "37-NY2V", "37_ny2v", " 37ny-2v "])
def test_pnr_ignores_hyphen_underscore_and_case(pnr):
    assert tools.find_booking.invoke({"pnr": pnr})["found"]
    assert tools.verify_passenger.invoke({"pnr": pnr, "passenger_name": "Elena Gruber"})["status"] == "MATCH"
    assert tools.verify_flight_info_matches_booking.invoke(
        {"pnr": pnr, "flight_number": "CVR 292", "flight_date": "2026-09-03"})["status"] == "MATCH"


@pytest.mark.parametrize("pnr", ["37 NY2V", "37.NY2V"])
def test_other_separators_are_not_ignored(pnr):
    assert tools.verify_passenger.invoke({"pnr": pnr, "passenger_name": "Elena Gruber"})["status"] == "NOT_FOUND"
