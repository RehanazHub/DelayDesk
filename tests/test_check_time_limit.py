import pytest

from starter.tools import check_time_limit


def check(**args):
    return check_time_limit.invoke(args)


def ok(within, days):
    return {"status": "OK", "within_limit": within, "reason_code": "NONE" if within else "TIME_LIMIT_EXPIRED",
            "elapsed_days": days, "error": None}


@pytest.mark.parametrize("flight_date,received_utc,within,days", [
    ("2023-10-05", "2026-10-05T23:59:59Z", True, 1096),   # exactly 3 years
    ("2023-10-05", "2026-10-06T00:00:00Z", False, 1097),  # 3 years + 1 day
    ("2023-10-05", "2026-11-30T18:12:00Z", False, 1152),  # CLM-26-10442
    ("2018-06-01", "2019-02-01T10:00:00Z", True, 245),    # historical claim
    ("2023-03-10", "2026-03-10", True, 1096),             # 3 calendar years spanning a leap day
    ("2024-02-29", "2027-02-28", True, 1095),
    ("2024-02-29", "2027-03-01", False, 1096),
    ("2026-09-03", "2026-09-03T08:00:00Z", True, 0),
])
def test_limit(flight_date, received_utc, within, days):
    assert check(flight_date=flight_date, received_utc=received_utc) == ok(within, days)


@pytest.mark.parametrize("flight_date", ["5 Oct 2023", "Oct 5, 23", "05/Oct/2023"])
def test_other_date_formats(flight_date):
    assert check(flight_date=flight_date, received_utc="5 October 2026") == ok(True, 1096)


def failed(result):
    assert (result["status"], result["within_limit"], result["reason_code"], result["elapsed_days"]) == (
        "ERROR", False, "NONE", None)
    return result["error"]


def test_received_before_flight():
    message = failed(check(flight_date="2026-09-03", received_utc="2026-09-02T23:00:00Z"))
    assert message == "Flight cannot be claimed before the end of the flight"


@pytest.mark.parametrize("field", ["flight_date", "received_utc"])
@pytest.mark.parametrize("value", [None, "", "  ", "yesterday", "2026-13-01", "2026-09-03Tnoon"])
def test_missing_or_unparseable(field, value):
    args = {"flight_date": "2026-09-03", "received_utc": "2026-10-01T10:00:00Z", field: value}
    if value is None:
        del args[field]
    assert field in failed(check(**args))


@pytest.mark.parametrize("field", ["flight_date", "received_utc"])
def test_ambiguous_date(field):
    args = {"flight_date": "2026-09-03", "received_utc": "2026-10-01", field: "03/09/2026"}
    assert "MM DD YYYY or DD MM YYYY" in failed(check(**args))


@pytest.mark.parametrize("flight_date", ["26-12-01", "26-09-03"])
def test_two_digit_year_first_is_ambiguous(flight_date):
    message = failed(check(flight_date=flight_date, received_utc="2026-12-20"))
    assert "ambiguous" in message
