import json

import pytest

from starter import tools

GOOD = {"agency_name": "Paxright Claims GmbH", "booking_reference": "U9N6PV", "passengers": ["Chloe Reid"],
        "signed": True, "signed_date": "2026-11-25"}
PASS = {"status": "OK", "poa_valid": True, "reason_code": "NONE", "message": None}


def check(claim_id):
    return tools.check_poa.invoke({"claim_id": claim_id})


@pytest.fixture
def letter(monkeypatch):
    """Stand in for the model: returns whatever the test says the letter contains."""
    fields = dict(GOOD)
    monkeypatch.setattr(tools, "_read_poa", lambda text: tools.PoaLetter(**fields))
    return fields


def test_agency_claim_with_good_letter(letter):
    assert check("CLM-26-10544") == PASS


def test_agency_claim_without_letter(letter):
    assert check("CLM-26-10571") == {"status": "OK", "poa_valid": False, "reason_code": "MISSING_POA",
                                     "message": "Please send a signed power of attorney."}


def test_wrongly_named_file_asks_to_resend(tmp_path, monkeypatch):
    claim = {"agency": {"name": "Paxright Claims GmbH"}, "booking_reference": "U9N6PV",
             "passengers": [{"first_name": "Chloe", "last_name": "Reid"}], "attachments": ["scan001.txt"]}
    (tmp_path / "C1.json").write_text(json.dumps(claim))
    monkeypatch.setattr(tools, "INBOX", str(tmp_path))
    assert check("C1") == {"status": "OK", "poa_valid": False, "reason_code": "MISSING_POA", "message": (
        "Please resend the power of attorney with 'poa' or 'attorney' in the file name. It must name Paxright Claims "
        "GmbH, cover Chloe Reid, show booking reference U9N6PV, and be signed and dated.")}


@pytest.mark.parametrize("content", [b"%PDF\xff\xfe", None])  # not text, or listed but not there
def test_unreadable_file_asks_for_a_readable_copy(tmp_path, monkeypatch, content):
    claim = {"agency": {"name": "X"}, "booking_reference": "B", "passengers": [], "attachments": ["power_of_attorney.pdf"]}
    (tmp_path / "C1.json").write_text(json.dumps(claim))
    if content:
        (tmp_path / "power_of_attorney.pdf").write_bytes(content)
    monkeypatch.setattr(tools, "INBOX", str(tmp_path))
    monkeypatch.setattr(tools, "ATTACH", str(tmp_path))
    result = check("C1")
    assert (result["reason_code"], result["message"]) == (
        "MISSING_POA", "We could not read the power of attorney. Please send a readable copy.")


def test_direct_claim_needs_no_letter(tmp_path, monkeypatch):
    (tmp_path / "C1.json").write_text(json.dumps({"claim_id": "C1", "agency": None}))
    monkeypatch.setattr(tools, "INBOX", str(tmp_path))
    assert check("C1") == PASS


@pytest.mark.parametrize("field,value,needed", [
    ("agency_name", "Delayfix B.V.", "it must name Paxright Claims GmbH"),
    ("booking_reference", "ZZZZZZ", "it must show booking reference U9N6PV"),
    ("passengers", ["John Smith"], "it must cover Chloe Reid"),
    ("signed", False, "it must be signed and dated"),
    ("signed_date", None, "it must be signed and dated"),
])
def test_letter_with_a_gap(letter, field, value, needed):
    letter[field] = value
    assert check("CLM-26-10544") == {"status": "OK", "poa_valid": False, "reason_code": "MISSING_POA",
                                     "message": f"Please send a corrected power of attorney: {needed}."}


def test_unknown_claim():
    result = check("CLM-00-00000")
    assert result["status"] == "ERROR" and "No claim" in result["message"]


def test_model_failure_is_an_error_not_a_refusal(monkeypatch):
    def broken(text):
        raise RuntimeError("no network")

    monkeypatch.setattr(tools, "_read_poa", broken)
    assert check("CLM-26-10544") == {"status": "ERROR", "poa_valid": False, "reason_code": "NONE",
                                     "message": "Could not read the power of attorney, please try again later"}
