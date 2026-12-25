import hashlib
import os

import pytest

from starter.tools import DATA, verify_flight_info_matches_booking

SEGMENTS = os.path.join(DATA, "csv", "segments.csv")
ROW = {"pnr": "37NY2V", "seg_no": "1", "flight_no": "CVR 292", "dep_date": "2026-09-03", "origin": "LCA",
       "destination": "VIE", "cabin": "Y", "booking_class": "M", "status": "HK"}


def verify(**args):
    return verify_flight_info_matches_booking.invoke(args)


def expected(status, reason_code="NONE", row=None, message=None):
    return {"status": status, "reason_code": reason_code, "booked_flight_number": row and row["flight_no"],
            "booked_flight_date": row and row["dep_date"], "source_row": row, "message": message}


@pytest.mark.parametrize("pnr,flight_number", [("37NY2V", "CVR 292"), (" 37ny2v ", "cvr292"), ("37NY2V", " CVR  292 ")])
def test_match(pnr, flight_number):
    assert verify(pnr=pnr, flight_number=flight_number, flight_date="2026-09-03") == expected("MATCH", row=ROW)


@pytest.mark.parametrize("flight_number,flight_date", [("CVR 292", "2026-09-04"), ("CVR 102", "2026-09-03")])
def test_mismatch(flight_number, flight_date):
    assert verify(pnr="37NY2V", flight_number=flight_number, flight_date=flight_date) == expected(
        "MISMATCH", "FLIGHT_INFO_MISMATCH", ROW, "Please check your flight details")


@pytest.mark.parametrize("flight_number", ["CVR 162", "CVR 401"])
def test_either_connection_leg_matches(flight_number):
    result = verify(pnr="M6NWG2", flight_number=flight_number, flight_date="2026-11-12")
    assert result["status"] == "MATCH"
    assert result["source_row"]["flight_no"] == flight_number


def test_connection_mismatch_names_no_flight():
    assert verify(pnr="M6NWG2", flight_number="CVR 999", flight_date="2026-11-12") == expected(
        "MISMATCH", "FLIGHT_INFO_MISMATCH", message="Please check your flight details")


def test_unknown_pnr():
    assert verify(pnr="ZZZZZZ", flight_number="CVR 292", flight_date="2026-09-03") == expected("NO_BOOKING_FOUND")


@pytest.mark.parametrize("field", ["pnr", "flight_number", "flight_date"])
@pytest.mark.parametrize("value", [None, "", "   "])
def test_missing_field(field, value):
    args = {"pnr": "37NY2V", "flight_number": "CVR 292", "flight_date": "2026-09-03", field: value}
    if value is None:
        del args[field]
    result = verify(**args)
    assert (result["status"], result["reason_code"], result["source_row"]) == ("ERROR", "NONE", None)
    assert field in result["message"]


@pytest.mark.parametrize("flight_date", ["03-09-2026", "2026-13-01", "2026-9-3", "tomorrow"])
def test_unparseable_date(flight_date):
    result = verify(pnr="37NY2V", flight_number="CVR 292", flight_date=flight_date)
    assert result["status"] == "ERROR"
    assert "flight_date" in result["message"]


@pytest.mark.parametrize("flight_date", [
    "Sep 3 2026", "September 3, 2026", "3 Sep 2026", "03-Sep-2026", "3 september 2026", "Sep 3 26", "Sep 3, 26", "3-Sep-26"])
def test_month_name_formats(flight_date):
    assert verify(pnr="37NY2V", flight_number="CVR 292", flight_date=flight_date) == expected("MATCH", row=ROW)


@pytest.mark.parametrize("flight_date", ["14/11/2026", "11/14/2026", "14.11.2026", "14 11 2026", "14/11/26"])
def test_numeric_date_with_only_one_meaning(flight_date):
    result = verify(pnr="37NY2V", flight_number="CVR 292", flight_date=flight_date)
    assert result["status"] == "MISMATCH"  # read correctly, but not the booked day


@pytest.mark.parametrize("flight_date", ["03/09/2026", "09/03/2026", "3-9-2026", "3/9/26"])
def test_ambiguous_date_asks_for_the_order(flight_date):
    result = verify(pnr="37NY2V", flight_number="CVR 292", flight_date=flight_date)
    assert result["status"] == "ERROR"
    assert "MM DD YYYY or DD MM YYYY" in result["message"]


@pytest.mark.parametrize("flight_date", ["14 Jan 204", "Jan 14", "31/31/2026"])
def test_incomplete_or_impossible_date(flight_date):
    assert verify(pnr="37NY2V", flight_number="CVR 292", flight_date=flight_date)["status"] == "ERROR"


def test_segments_csv_not_modified():
    def digest():
        with open(SEGMENTS, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()

    before = digest()
    verify(pnr="37NY2V", flight_number="CVR 292", flight_date="2026-09-03")
    assert digest() == before


@pytest.mark.parametrize("flight_date", ["3rd Sep 2026", "Sep 3rd, 2026", "3 Sept 2026", "3RD SEPT 26"])
def test_ordinals_and_sept(flight_date):
    assert verify(pnr="37NY2V", flight_number="CVR 292", flight_date=flight_date) == expected("MATCH", row=ROW)


def test_year_first_with_slashes_is_still_an_error():
    assert verify(pnr="37NY2V", flight_number="CVR 292", flight_date="2026/09/03")["status"] == "ERROR"
