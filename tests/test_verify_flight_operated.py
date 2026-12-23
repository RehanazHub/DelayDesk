import pytest

from starter.tools import verify_flight_operated

REQUIRED = {"status": "Reject", "error": "Flight number and date are required to check further"}
NOT_FOUND = {"status": "not_found", "error": "No flight found for this number and date."}


def verify(**args):
    return verify_flight_operated.invoke(args)


def flight(flight_no, date, origin, destination, carrier, flight_status):
    return {"flight_no": flight_no, "dep_date_local": date, "origin": origin, "destination": destination,
            "operating_carrier": carrier, "flight_status": flight_status}


@pytest.mark.parametrize("flight_no", ["CVR 131", "cvr131", " CVR  131 "])
def test_corvia_flight(flight_no):
    expected = {"status": "success", **flight("CVR 131", "2026-12-01", "VIE", "AMS", "CVR", "OPERATED")}
    assert verify(flight_no=flight_no, dep_date_local="2026-12-01") == expected


def test_cancelled_corvia_flight():
    expected = {"status": "success", **flight("CVR 141", "2026-10-12", "VIE", "BRU", "CVR", "CANCELLED")}
    assert verify(flight_no="CVR 141", dep_date_local="2026-10-12") == expected


@pytest.mark.parametrize("flight_no,origin,destination,reason", [
    ("CVR 7402", "VIE", "DEL", "OPERATED_BY_PARTNER"),
    ("CVR 7401", "DEL", "VIE", "NOT_IN_SCOPE"),
])
def test_partner_flight(flight_no, origin, destination, reason):
    expected = {"status": "deny", "reason": reason,
                **flight(flight_no, "2025-01-02", origin, destination, "TJW", "OPERATED")}
    assert verify(flight_no=flight_no, dep_date_local="2025-01-02") == expected


@pytest.mark.parametrize("args", [{}, {"flight_no": "CVR 131"}, {"dep_date_local": "2026-12-01"},
                                  {"flight_no": "  ", "dep_date_local": "2026-12-01"}])
def test_required_inputs(args):
    assert verify(**args) == REQUIRED


def test_unknown_flight():
    assert verify(flight_no="CVR 9999", dep_date_local="2026-12-01") == NOT_FOUND
