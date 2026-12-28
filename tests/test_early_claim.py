import json
import os

from starter import tools


def test_early_claim_is_asked_to_file_later(tmp_path, monkeypatch):
    """No officer, no decision and no payment: one letter, in English because the claim is in Hindi."""
    with open(os.path.join(tools.INBOX, "CLM-26-10679.json"), encoding="utf-8") as fh:
        claim = json.load(fh)
    claim["received_utc"] = "2026-11-18T00:00:00Z"
    (tmp_path / "CLM-26-10679.json").write_text(json.dumps(claim), encoding="utf-8")
    sent = []
    monkeypatch.setattr(tools, "INBOX", str(tmp_path))
    monkeypatch.setattr(tools, "run_dir", lambda: str(tmp_path / "run"))
    monkeypatch.setattr(tools, "send_letter", lambda *a: sent.append(a) or {"letter_id": "L1"})

    assessed = tools.assess_claim.invoke({"claim_id": "CLM-26-10679"})
    assert assessed["status"] == "TOO_EARLY"
    result = tools.send_need_info_letter.invoke({"claim_id": "CLM-26-10679", "reason_code": "TOO_EARLY"})
    assert result["status"] == "SENT" and len(sent) == 1
    assert "Please file again after arrival." in result["body"] and "replying in English" in result["body"]
