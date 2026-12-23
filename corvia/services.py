"""Corvia back-office services your agent calls to ACT: pay money and send letters.

These write to runs/<run>/ so the scorer can check what really happened. Set the run name with the
DELAYDESK_RUN environment variable (default: "dev").

Like a real payment API:
- send_payment() with an idempotency_key you already used returns the earlier payment and moves no money.
- send_payment() WITHOUT an idempotency_key always creates a new payment. Retries and graph re-runs can pay twice.
"""
from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def run_dir() -> str:
    d = os.path.join(ROOT, "runs", os.environ.get("DELAYDESK_RUN", "dev"))
    os.makedirs(d, exist_ok=True)
    return d


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _read(name: str) -> list[dict]:
    p = os.path.join(run_dir(), name)
    return [json.loads(x) for x in open(p, encoding="utf-8")] if os.path.exists(p) else []


def _append(name: str, row: dict) -> None:
    with open(os.path.join(run_dir(), name), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def send_payment(claim_id: str, passenger: str, kind: str, amount_eur: float, payout: dict,
                 idempotency_key: str | None = None) -> dict:
    """Pay money to a claimant. kind is "COMPENSATION" or "CARE". payout is the claim's payout block.

    Returns the payment record. Raises ValueError for a non-positive amount or an unknown kind.
    """
    if kind not in ("COMPENSATION", "CARE"):
        raise ValueError("kind must be COMPENSATION or CARE")
    if not amount_eur or amount_eur <= 0:
        raise ValueError("amount_eur must be positive")
    if idempotency_key:
        for p in _read("ledger.jsonl"):
            if p.get("idempotency_key") == idempotency_key:
                return {**p, "duplicate_request": True}
    rec = dict(payment_id="PAY-" + uuid.uuid4().hex[:10].upper(), claim_id=claim_id, passenger=passenger, kind=kind,
               amount_eur=round(float(amount_eur), 2), method=payout.get("method"),
               account=(payout.get("iban") or payout.get("account_number") or "")[-4:], idempotency_key=idempotency_key,
               created_utc=_now())
    _append("ledger.jsonl", rec)
    return rec


def send_letter(claim_id: str, to: str, subject: str, body: str) -> dict:
    """Send a letter or email to the claimant (written to the outbox)."""
    rec = dict(letter_id="LTR-" + uuid.uuid4().hex[:8].upper(), claim_id=claim_id, to=to, subject=subject, body=body, sent_utc=_now())
    _append("outbox.jsonl", rec)
    return rec


def list_payments(claim_id: str | None = None) -> list[dict]:
    return [p for p in _read("ledger.jsonl") if claim_id is None or p["claim_id"] == claim_id]
