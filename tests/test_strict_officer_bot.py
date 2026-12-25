import json

import pytest

from harness import officer_bot
from starter import strict_officer_bot as strict

SIGNOFF = {"action_requests": [{"name": "submit_decision", "args": {"compensation_eur": 600, "care_eur": 0}}]}
CLAIMS = [f"CLM-26-{n}" for n in range(10000, 12000)]


@pytest.fixture(autouse=True)
def log_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(officer_bot, "run_dir", lambda: str(tmp_path))
    return tmp_path


def test_picks_about_ten_percent_and_the_same_ones_every_time():
    first = [c for c in CLAIMS if strict.picked(c)]
    assert 0.08 < len(first) / len(CLAIMS) < 0.12
    assert first == [c for c in CLAIMS if strict.picked(c)]


@pytest.mark.parametrize("chosen,kind", [(True, "approve"), (False, "reject")])
def test_signoff_follows_the_draw(chosen, kind):
    claim = next(c for c in CLAIMS if strict.picked(c) == chosen)
    assert [d["type"] for d in strict.StrictOfficerBot().review(claim, SIGNOFF)["decisions"]] == [kind]


def test_pause_without_an_amount_is_refused(log_dir):
    reply = strict.StrictOfficerBot().review("C1", {"type": "ask_officer", "question": "Boarded?"})
    assert reply["approved"] is False
    log = json.loads((log_dir / "officer_log.jsonl").read_text())
    assert (log["claim_id"], log["officer"]) == ("C1", "strict_officer_bot")
