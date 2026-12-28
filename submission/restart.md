# Restart proof: a paused claim survives a killed process

Run on 26 December 2026 with `DELAYDESK_MODEL=anthropic:claude-haiku-5-5`, claim `CLM-26-10544`.
The paused state is in `runs/restart/checkpoints.sqlite`.

## Setup

```bash
set -a; . ./.env; set +a        # API key
export DELAYDESK_RUN=restart DELAYDESK_MODEL=anthropic:claude-haiku-5-5
```

## 1. Process 1: the claim pauses, then the process is killed

`start_claim` normally exits after pausing, so here it was kept alive with a sleep and then killed.

```bash
python -u -c "import sys,time,runpy; sys.argv=['start_claim','CLM-26-10544']; runpy.run_module('starter.start_claim', run_name='__main__'); time.sleep(600)" &
kill -9 $!                      # once it has printed WAITING FOR AN OFFICER
```

```text
WAITING FOR AN OFFICER
--- kill -9 4185
PID 4185 is gone
```

## 2. Process 2: a new process lists it as pending

```text
$ python -m starter.officer_console
Waiting for an officer: ['CLM-26-10544']
```

## 3. Process 3: the officer approves and the claim resumes

```text
$ python -m starter.officer_console CLM-26-10544
{
  "type": "request_human_approval",
  "claim_id": "CLM-26-10544",
  "gate_reasons": ["A1", "A3"],
  "proposed_decision": {"outcome": "PAY", "reason": "ELIGIBLE_DELAY", "compensation_eur": 600.0, "care_eur": 0.0},
  "question": "Sign off this decision? Rules: A1, A3"
}
Approve payment? (yes/no/edit): yes
Your note to the agent: Approved in restart test.
Resumed. Pending again? False

$ python -m starter.officer_console
Waiting for an officer: none
```

## 4. Result: paid once, letter sent

```text
$ python -m starter.show_claim CLM-26-10544
DECISION: PAY ELIGIBLE_DELAY  compensation EUR 600.0  care EUR 0.0  officer: approve
PAID: EUR 600.0 COMPENSATION to 1 Chloe Reid
```

The ledger has one row, with idempotency key `CLM-26-10544:1:COMPENSATION`.

## 5. A process killed in the middle of working (27 December 2026)

Claim `CLM-26-10679`, run with `python -m starter.run_batch CLM-26-10679`, stopped with `kill -9`, then the same command run again.

| Killed just after | At the kill | After the restart |
|:--|:--|:--|
| The assessment was saved | 0 payments, 0 letters | PAY EUR 600: 1 payment, 1 letter, 1 decision |
| The decision was recorded | 0 payments, 0 letters | PAY EUR 600: 1 payment, 1 letter, 1 decision |

Restart a half-finished claim with `run_batch` and the same run name; `start_claim` refuses a claim that was already started.
Not tested: a kill between the payment and the letter.
