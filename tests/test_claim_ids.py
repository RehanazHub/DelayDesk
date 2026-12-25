import json

import pytest

from starter import tools


@pytest.mark.parametrize("typed", ["CLM-26-10544", " CLM-26-10544 "])
def test_exact_claim_id(typed):
    assert tools.get_claim.invoke({"claim_id": typed})["claim_id"] == "CLM-26-10544"


@pytest.mark.parametrize("typed", ["clm-26-10544", "CLM2610544", "CLM_26_10544", "26-10544", "", "../inbox/CLM-26-10544"])
def test_anything_else_is_not_found(typed):
    assert "No claim" in tools.get_claim.invoke({"claim_id": typed})["error"]


def test_cannot_read_outside_the_inbox(tmp_path, monkeypatch):
    (tmp_path / "inbox").mkdir()
    (tmp_path / "secret.json").write_text(json.dumps({"secret": True}))
    monkeypatch.setattr(tools, "INBOX", str(tmp_path / "inbox"))
    assert tools.get_claim.invoke({"claim_id": "../secret"}) == {"error": "No claim ../secret in the inbox"}
