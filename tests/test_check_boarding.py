import csv
import hashlib
import os

import pytest

from starter import tools

PATH = os.path.join(tools.DATA, "csv", "boarding.csv")


def rows():
    with open(PATH, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def find(boarded, denied="NONE", checked_in=True, note=None):
    return next(r for r in rows() if r["boarded"] == boarded and r["denied_boarding"] == denied
                and bool(r["checked_in_utc"]) == checked_in
                and (note is None or (note in r["note"] if note else not r["note"])))


def check(row, **changes):
    args = {"pnr": row["pnr"], "passenger_id": row["pax_no"], "flight_number": row["flight_no"],
            "flight_date": row["dep_date"], **changes}
    return tools.check_boarding.invoke(args)


@pytest.mark.parametrize("record,status", [
    (dict(boarded="Y"), "BOARDED"),
    (dict(boarded="Y", checked_in=False), "BOARDED"),
    (dict(boarded="N", denied="INVOLUNTARY"), "INVOLUNTARY"),
    (dict(boarded="N", denied="VOLUNTARY"), "VOLUNTARY"),
    (dict(boarded="N", denied="DOCS"), "DOCS"),
    (dict(boarded="N", checked_in=False), "NOT_ON_FLIGHT"),
    (dict(boarded="N", note="gate closed"), "NOT_PRESENTED"),
])
def test_each_status(record, status):
    row = find(**record)
    assert check(row) == {"status": "FOUND", "boarded": status == "BOARDED", "boarding_status": status,
                          "source_row": row, "error": None}


def test_inputs_are_normalised():
    row = find("Y")
    result = check(row, pnr=f" {row['pnr'].lower()} ", flight_number=row["flight_no"].replace(" ", ""))
    assert result["source_row"] == row


@pytest.mark.parametrize("record", [dict(boarded="-"), dict(boarded="N", note=""), dict(boarded="N", note="Misconnected")])
def test_unrecognised_record_is_an_error(record):
    row = find(**record)
    result = check(row)
    assert (result["status"], result["boarded"], result["boarding_status"], result["source_row"]) == (
        "ERROR", False, None, row)
    assert "Unrecognised boarding record" in result["error"]


@pytest.mark.parametrize("change", [{"pnr": "ZZZZZZ"}, {"passenger_id": "99"}, {"flight_number": "CVR 9999"},
                                    {"flight_date": "2030-01-01"}])
def test_missing_row(change):
    assert check(find("Y"), **change) == {
        "status": "NOT_FOUND", "boarded": False, "boarding_status": None, "source_row": None,
        "error": "No boarding record found for this passenger and flight."}


@pytest.mark.parametrize("field", ["pnr", "passenger_id", "flight_number", "flight_date"])
def test_missing_input(field):
    result = check(find("Y"), **{field: "  "})
    assert result["status"] == "ERROR" and field in result["error"]


def test_boarding_csv_not_modified():
    def digest():
        with open(PATH, "rb") as fh:
            return hashlib.sha256(fh.read()).hexdigest()

    before = digest()
    check(find("Y"))
    assert digest() == before
