import json

import pytest

from corvia import services
from starter import tools


@pytest.fixture
def claim(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "INBOX", str(tmp_path))
    for module in (tools, services):
        monkeypatch.setattr(module, "run_dir", lambda: str(tmp_path))
    rows = {"bookings": [{"contact_email": "booker@example.com"}],
            "passengers": [{"last_name": "Ng"}, {"last_name": "Hidden"}]}
    monkeypatch.setattr(tools, "_csv_rows", lambda name, pnr: rows[name])
    (tmp_path / "decided").mkdir()

    def make(reason="MISSING_POA", outcome="NEED_INFO", language="en"):
        (tmp_path / "C1.json").write_text(json.dumps({"booking_reference": "ABC123", "language": language,
                                                      "channel": "web_form",
                                                      "passengers": [{"first_name": "Ann", "last_name": "Ng"}]}))
        (tmp_path / "decided" / "C1.json").write_text(json.dumps({"outcome": outcome, "reason": reason}))

    make.outbox = lambda: services._read("outbox.jsonl")
    return make


def send(reason="MISSING_POA", **more):
    return tools.send_need_info_letter.invoke({"claim_id": "C1", "reason_code": reason, **more})


@pytest.mark.parametrize("reason", list(tools._NEEDED))
@pytest.mark.parametrize("language", ["en", "de"])
def test_each_reason_has_a_letter(claim, reason, language):
    claim(reason=reason, language=language)
    result = send(reason)
    assert result["status"] == "SENT" and tools._NEEDED[reason][language == "de"] in result["body"]
    assert "Hidden" not in result["body"]


def test_unverified_claimant_does_not_write_to_the_booker(claim):
    claim(reason="BOOKING_NOT_FOUND")
    send("BOOKING_NOT_FOUND")
    assert claim.outbox()[0]["to"] == "claimant of C1 (reply by web_form)"


def test_extra_sentence_is_included(claim):
    claim()
    assert "The signature date is missing." in send(prompt_message="The signature date is missing.")["body"]


def test_extra_sentence_must_not_name_others(claim):
    claim()
    assert send(prompt_message="Ask Hidden to sign.")["status"] == "ERROR" and claim.outbox() == []


def test_other_languages_are_translated(claim, monkeypatch):
    claim(language="es")
    monkeypatch.setattr(tools, "_translate", lambda s, b, lang: (f"[{lang}] {s}", f"[{lang}] {b} 14"))
    assert send()["body"].startswith("[es]")


@pytest.mark.parametrize("reason", ["FLIGHT_INFO_MISMATCH", "DELAY_UNDER_3H", "", "INVALID_BANK_DETAILS"])
def test_refused(claim, reason):
    claim()
    assert send(reason)["status"] == "ERROR" and claim.outbox() == []


def test_only_for_need_info(claim):
    claim(outcome="DENY")
    assert send()["status"] == "ERROR"
