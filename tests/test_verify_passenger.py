import pytest

from starter.tools import verify_passenger

PNR_REQUIRED = {"status": "error", "error": "PNR is required and was not provided."}
NAME_REQUIRED = {"status": "Reject", "error": "Name is required to check further"}
NOT_FOUND = {"status": "not_found", "error": "No booking found for PNR."}
MISMATCH = {"status": "name_mismatch", "error": "PNR does not match the name provided. Please recheck the PNR."}


def verify(**args):
    return verify_passenger.invoke(args)


def row(pnr, pax_no):
    return {"status": "success", "pnr": pnr, "pax_no": pax_no, "first_name": "Sophie", "last_name": "Schmid", "ptc": "ADT"}


@pytest.mark.parametrize("pnr,pax_no", [("DMX73V", "1"), ("NLZ7FR", "1"), ("BPYHMN", "2")])
def test_shared_name_matches_by_pnr(pnr, pax_no):
    assert verify(pnr=pnr, full_name="Sophie Schmid") == row(pnr, pax_no)


def test_case_and_extra_spaces_are_ignored():
    assert verify(pnr=" dmx73v ", full_name="  sophie    SCHMID ") == row("DMX73V", "1")


def test_first_three_letters_and_last_name_match():
    assert verify(pnr="DMX73V", full_name="Sop Schmid") == row("DMX73V", "1")


@pytest.mark.parametrize("args", [{}, {"pnr": ""}, {"pnr": "   "}])
def test_pnr_required(args):
    assert verify(full_name="Sophie Schmid", **args) == PNR_REQUIRED


@pytest.mark.parametrize("args", [{}, {"full_name": ""}, {"full_name": "   "}])
def test_name_required(args):
    assert verify(pnr="DMX73V", **args) == NAME_REQUIRED


def test_unknown_pnr():
    assert verify(pnr="ZZZZZZ", full_name="Sophie Schmid") == NOT_FOUND


@pytest.mark.parametrize("name", ["Elena Gruber", "SophieSchmid", "Schmid Sophie", "So Schmid"])
def test_name_mismatch(name):
    assert verify(pnr="DMX73V", full_name=name) == MISMATCH


def test_repeated_name_in_one_booking_is_rejected():
    assert verify(pnr="FQKWT2", full_name="Luca Rossi") == {"status": "Reject", "error": "Call call center for more assistance"}


@pytest.mark.parametrize("first_name,pax_no", [("Carmen", "1"), ("Carlos", "2")])
def test_exact_full_name_wins_over_three_letters(first_name, pax_no):
    expected = {"status": "success", "pnr": "FM8JDA", "pax_no": pax_no, "first_name": first_name, "last_name": "Romero", "ptc": "ADT"}
    assert verify(pnr="FM8JDA", full_name=f"{first_name} Romero") == expected


def test_three_letters_matching_two_people_is_rejected():
    assert verify(pnr="FM8JDA", full_name="Car Romero") == {"status": "Reject", "error": "Call call center for more assistance"}

