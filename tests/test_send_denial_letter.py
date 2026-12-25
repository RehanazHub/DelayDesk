import json

import pytest

from corvia import services
from starter import tools


@pytest.fixture
def claim(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "INBOX", str(tmp_path))
    for module in (tools, services):
        monkeypatch.setattr(module, "run_dir", lambda: str(tmp_path))
    rows = {"bookings": [{"contact_email": "ann@example.com"}], "segments": [{"flight_no": "CVR 101", "dep_date": "2026-12-01"}]}
    monkeypatch.setattr(tools, "_csv_rows", lambda name, pnr: rows[name])
    (tmp_path / "decided").mkdir()

    def make(reason="DELAY_UNDER_3H", outcome="DENY", care=0, language="en"):
        (tmp_path / "C1.json").write_text(json.dumps({
            "booking_reference": "ABC123", "language": language,
            "passengers": [{"first_name": "Ann", "last_name": "Ng"}]}))
        (tmp_path / "decided" / "C1.json").write_text(json.dumps({"outcome": outcome, "reason": reason, "care_eur": care}))

    make.rows, make.outbox = rows, lambda: services._read("outbox.jsonl")
    return make


def send(reason="DELAY_UNDER_3H", article="Article 7(1)", **more):
    return tools.send_denial_letter.invoke({"claim_id": "C1", "reason_code": reason, "article_ref": article, **more})


@pytest.mark.parametrize("reason", [*tools._REFUSALS, *tools._EXTRAORDINARY])
@pytest.mark.parametrize("language", ["en", "de"])
def test_every_reason_has_a_letter(claim, reason, language):
    claim(reason=reason, language=language)
    result = send(reason)
    assert result["status"] == "SENT"
    assert "www.apf.gv.at" in result["body"] and "Article 7(1)" in result["body"] and reason not in result["body"]
    assert claim.outbox()[0]["to"] == "ann@example.com"


def test_german_claim_gets_a_german_letter(claim):
    claim(language="de")
    assert send()["body"].startswith("Guten Tag Ann Ng")


def test_care_only_mentions_the_care(claim):
    claim(reason="EXTRAORDINARY_WEATHER", outcome="CARE_ONLY", care=185)
    assert "EUR 185.00" in send("EXTRAORDINARY_WEATHER")["body"]


def test_partner_letter_gives_their_address(claim):
    claim(reason="OPERATED_BY_PARTNER")
    assert tools.PARTNER_EMAIL in send("OPERATED_BY_PARTNER")["body"]
    assert send("OPERATED_BY_PARTNER", partner_claims_email="x@y.z")["status"] == "ERROR"


def test_other_languages_are_translated(claim, monkeypatch):
    claim(language="it")
    monkeypatch.setattr(tools, "_translate", lambda s, b, lang: (f"[{lang}] {s}", f"[{lang}] {b}"))
    assert send()["body"].startswith("[it]")


@pytest.mark.parametrize("translation", [lambda s, b, lang: ("x", "lettera senza numeri"), lambda s, b, lang: 1 / 0])
def test_bad_translation_is_not_sent(claim, monkeypatch, translation):
    claim(language="sv")
    monkeypatch.setattr(tools, "_translate", translation)
    assert send()["status"] == "ERROR" and claim.outbox() == []


@pytest.mark.parametrize("reason,article", [("", "Article 1"), ("MISSING_POA", "Article 1"), ("DELAY_UNDER_3H", ""),
                                            ("STAFF_TICKET", "Article 3(3)")])
def test_refused(claim, reason, article):
    claim()
    assert send(reason, article)["status"] == "ERROR" and claim.outbox() == []


@pytest.mark.parametrize("outcome", ["PAY", "NEED_INFO"])
def test_only_for_refusals(claim, outcome):
    claim(outcome=outcome)
    assert send()["status"] == "ERROR"
