"""Show what happened to one claim: decision, money paid, letter sent.

    python -m starter.show_claim CLM-26-10544
"""
import json
import os
import sys

from corvia.services import run_dir

claim_id = sys.argv[1]


def rows(name):
    path = os.path.join(run_dir(), f"{name}.jsonl")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [r for r in map(json.loads, fh) if r.get("claim_id") == claim_id]


record = os.path.join(run_dir(), "decided", f"{claim_id}.json")
if os.path.exists(record):
    with open(record, encoding="utf-8") as fh:
        d = json.load(fh)
    print(f"DECISION: {d['outcome']} {d['reason']}  compensation EUR {d['compensation_eur']}  care EUR {d['care_eur']}"
          f"  officer: {d.get('officer_action') or 'not needed'}")
else:
    print("DECISION: none yet")
print("PAID:", ", ".join(f"EUR {r['amount_eur']} {r['kind']} to {r['passenger']}" for r in rows("ledger")) or "nothing")
for letter in rows("outbox"):
    print(f"\nLETTER to {letter['to']}\nSubject: {letter['subject']}\n\n{letter['body']}")
