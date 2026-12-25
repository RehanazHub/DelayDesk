import csv
import os
import unicodedata

import pytest

from starter.tools import DATA, verify_passenger



def failed(status, error):
    return {"status": status, "passenger_ids": [], "flight_number": None, "flight_date": None,
            "ticket_type": None, "source_row": None, "error": error}


PNR_REQUIRED = failed("ERROR", "PNR is required and was not provided.")
NAME_REQUIRED = failed("ERROR", "Name is required to check further")
NOT_FOUND = failed("NOT_FOUND", "No booking found for PNR.")
MISMATCH = failed("NAME_MISMATCH", "PNR does not match the name provided. Please recheck the PNR.")
DUPLICATE = failed("DUPLICATE", "Call call center for more assistance")


def verify(**args):
    return verify_passenger.invoke(args)


def row(pnr, pax_no):
    """Expected MATCH for one of the Sophie Schmid bookings, checked against the files themselves."""
    def rows(name):
        with open(os.path.join(DATA, "csv", f"{name}.csv"), encoding="utf-8", newline="") as fh:
            return [r for r in csv.DictReader(fh) if r["pnr"] == pnr]

    flight = rows("segments")[0]
    return {"status": "MATCH", "passenger_ids": [pax_no], "flight_number": flight["flight_no"],
            "flight_date": flight["dep_date"], "ticket_type": rows("bookings")[0]["ticket_type"],
            "source_row": {"pnr": pnr, "pax_no": pax_no, "first_name": "Sophie", "last_name": "Schmid", "ptc": "ADT"},
            "error": None}


@pytest.mark.parametrize("pnr,pax_no", [("DMX73V", "1"), ("NLZ7FR", "1"), ("BPYHMN", "2")])
def test_shared_name_matches_by_pnr(pnr, pax_no):
    assert verify(pnr=pnr, passenger_name="Sophie Schmid") == row(pnr, pax_no)


def test_case_and_extra_spaces_are_ignored():
    assert verify(pnr=" dmx73v ", passenger_name="  sophie    SCHMID ") == row("DMX73V", "1")


def test_first_three_letters_and_last_name_match():
    assert verify(pnr="DMX73V", passenger_name="Sop Schmid") == row("DMX73V", "1")


@pytest.mark.parametrize("args", [{}, {"pnr": ""}, {"pnr": "   "}])
def test_pnr_required(args):
    assert verify(passenger_name="Sophie Schmid", **args) == PNR_REQUIRED


@pytest.mark.parametrize("args", [{}, {"passenger_name": ""}, {"passenger_name": "   "}])
def test_name_required(args):
    assert verify(pnr="DMX73V", **args) == NAME_REQUIRED


def test_unknown_pnr():
    assert verify(pnr="ZZZZZZ", passenger_name="Sophie Schmid") == NOT_FOUND


@pytest.mark.parametrize("name", ["Elena Gruber", "SophieSchmid", "Schmid Sophie", "So Schmid"])
def test_name_mismatch(name):
    assert verify(pnr="DMX73V", passenger_name=name) == MISMATCH


def test_repeated_name_in_one_booking_is_duplicate():
    assert verify(pnr="FQKWT2", passenger_name="Luca Rossi") == DUPLICATE


@pytest.mark.parametrize("first_name,pax_no", [("Carmen", "1"), ("Carlos", "2")])
def test_exact_full_name_wins_over_three_letters(first_name, pax_no):
    result = verify(pnr="FM8JDA", passenger_name=f"{first_name} Romero")
    assert (result["status"], result["passenger_ids"], result["source_row"]["first_name"]) == ("MATCH", [pax_no], first_name)


def test_three_letters_matching_two_people_is_duplicate():
    assert verify(pnr="FM8JDA", passenger_name="Car Romero") == DUPLICATE


def test_connection_lists_both_flights():
    first = next(iter(_passengers("M6NWG2")))
    result = verify(pnr="M6NWG2", passenger_name=f"{first['first_name']} {first['last_name']}")
    assert result["flight_number"] == ["CVR 162", "CVR 401"]
    assert result["flight_date"] == ["2026-11-12", "2026-11-12"]


def _passengers(pnr):
    with open(os.path.join(DATA, "csv", "passengers.csv"), encoding="utf-8", newline="") as fh:
        return [r for r in csv.DictReader(fh) if r["pnr"] == pnr]


@pytest.mark.parametrize("change", [lambda n: unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode(),
                                    lambda n: unicodedata.normalize("NFD", n), str.upper])
def test_accents_do_not_matter(change):
    with open(os.path.join(DATA, "csv", "passengers.csv"), encoding="utf-8", newline="") as fh:
        everyone = list(csv.DictReader(fh))
    person = next(r for r in everyone if r["last_name"] == "Fernández"
                  and sum(x["pnr"] == r["pnr"] for x in everyone) == 1)
    result = verify(pnr=person["pnr"], passenger_name=change(f"{person['first_name']} {person['last_name']}"))
    assert (result["status"], result["source_row"]) == ("MATCH", person)
