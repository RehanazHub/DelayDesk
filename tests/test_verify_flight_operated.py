import csv
import hashlib
import os
from datetime import datetime, timedelta

import pytest

from starter.tools import DATA, verify_flight_operated

FLIGHTS = os.path.join(DATA, "csv", "flights.csv")


def verify(**args):
    return verify_flight_operated.invoke(args)


def source(flight_no, date):
    with open(FLIGHTS, encoding="utf-8", newline="") as fh:
        return next(r for r in csv.DictReader(fh) if r["flight_no"] == flight_no and r["dep_date_local"] == date)


def found(flight_no, date, scope, intra_eu):
    f = source(flight_no, date)
    return {"normalized_flight": flight_no, "flight_id": f["flight_id"], "operating_carrier": f["operating_carrier"],
            "status": f["status"], "scope": scope, "sched_dep_utc": f["sched_dep_utc"] or None,
            "sched_arr_utc": f["sched_arr_utc"] or None, "actual_off_block_utc": f["off_block_utc"] or None,
            "first_door_open_utc": f["first_door_open_utc"] or None,
            "route": {"origin": f["origin"], "destination": f["destination"], "intra_eu": intra_eu},
            "source_row": f, "error": None}


def failed(result, status, error):
    assert (result["status"], result["error"], result["source_row"], result["scope"]) == (status, error, None, None)


@pytest.mark.parametrize("flight_number", ["CVR 131", "CVR131", "cvr131", " CVR  131 "])
def test_corvia_flight(flight_number):
    result = verify(flight_number=flight_number, flight_date="2026-12-01")
    assert result == found("CVR 131", "2026-12-01", "IN_SCOPE", intra_eu=True)


def test_cancelled_flight():
    result = verify(flight_number="CVR141", flight_date="12 Oct 2026")
    assert result == found("CVR 141", "2026-10-12", "IN_SCOPE", intra_eu=True)
    assert result["status"] == "CANCELLED" and result["first_door_open_utc"] is None


@pytest.mark.parametrize("flight_number,scope", [("CVR 7402", "OPERATED_BY_PARTNER"), ("CVR 7401", "NOT_IN_SCOPE")])
def test_partner_flights(flight_number, scope):
    with open(FLIGHTS, encoding="utf-8", newline="") as fh:
        date = next(r["dep_date_local"] for r in csv.DictReader(fh) if r["flight_no"] == flight_number)
    result = verify(flight_number=flight_number, flight_date=date)
    assert result == found(flight_number, date, scope, intra_eu=False)
    assert result["operating_carrier"] == "TJW"


@pytest.mark.parametrize("flight_number,date", [("CVR 131", "2030-01-01"), ("CVR 9999", "2026-12-01")])
def test_not_found(flight_number, date):
    failed(verify(flight_number=flight_number, flight_date=date), "NOT_FOUND", "No flight found for this number and date.")


NEED_NUMBER = "Please provide the flight number, for example CVR 131."
NEED_DATE = "Please provide the flight date, for example 2026-12-01."


@pytest.mark.parametrize("args,message", [
    ({}, f"{NEED_NUMBER} {NEED_DATE}"),
    ({"flight_number": "CVR 131"}, NEED_DATE),
    ({"flight_date": "2026-12-01"}, NEED_NUMBER),
    ({"flight_number": " ", "flight_date": "2026-12-01"}, NEED_NUMBER),
    ({"flight_number": "CVR 131", "flight_date": "tomorrow"},
     "We could not read the flight date 'tomorrow'. Please enter it like 2026-12-01 or 1 Dec 2026."),
])
def test_validation_errors_ask_for_the_right_input(args, message):
    failed(verify(**args), "ERROR", message)


def test_ambiguous_date():
    failed(verify(flight_number="CVR 131", flight_date="01/12/2026"), "ERROR",
           "flight_date 01/12/2026 is ambiguous: is it MM DD YYYY or DD MM YYYY?")


@pytest.mark.parametrize("flight_number,date,column,message", [
    ("CVR 131", "2026-12-01", "first_door_open_utc", "Your flight has not landed yet. Please file again after arrival."),
    ("CVR 141", "2026-10-12", "cancel_decided_utc", "Please try again later, after the system has more details."),
])
def test_claim_filed_before_and_after_outcome_is_known(flight_number, date, column, message):
    known = datetime.fromisoformat(source(flight_number, date)[column].replace("Z", "+00:00"))
    early = verify(flight_number=flight_number, flight_date=date, received_utc=(known - timedelta(minutes=1)).isoformat())
    failed(early, "ERROR", message)
    assert verify(flight_number=flight_number, flight_date=date, received_utc=known.isoformat())["scope"] == "IN_SCOPE"


@pytest.mark.parametrize("received_utc", ["", "yesterday"])
def test_invalid_received_utc(received_utc):
    failed(verify(flight_number="CVR 131", flight_date="2026-12-01", received_utc=received_utc), "ERROR",
           "Please provide the time the claim was received, like 2026-12-01T10:30:00Z.")


def test_flights_csv_not_modified():
    def digest():
        with open(FLIGHTS, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()

    before = digest()
    verify(flight_number="CVR 131", flight_date="2026-12-01")
    assert digest() == before
