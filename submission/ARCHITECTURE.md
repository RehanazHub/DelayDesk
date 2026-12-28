# DelayDesk architecture

**The model coordinates, code decides, and a Claims Officer approves the gated cases.**

## 1. Overview

```mermaid
flowchart LR
    C[Claim JSON] --> A[Agent<br/>create_agent]
    A <--> T[Tools and records]
    A --> Q{Officer rule<br/>A1 to A4?}
    Q -- yes --> O[Claims Officer<br/>approve, edit, reject]
    Q -- no --> R[Record decision]
    O --> R
    R --> P[Pay and send letter]
    A -.saves every step.-> S[(SQLite checkpointer)]
```

One agent, one thread per claim. Two middlewares: the officer pause on `submit_decision` and a limit of 40 model calls per run. A third step makes the model call one tool at a time.

## 2. Claim decision flow

Steps 1 to 11 run inside one tool, `assess_claim`. It applies the Claims Handbook v5.0 in order and stops at the first check that decides the claim. It pays and records no decision. A claim sent before the journey's last flight has landed stops at once: the claimant is asked to file again later, with no officer, payment or decision.

![DelayDesk claim decision flow](claim_flow.png)

An officer rejection means nothing is paid and a refusal letter is sent (section 4).

## 3. Tools

"Model" means the tool also uses a language model to read or translate text. All other tools are plain code.

| Tool | What it does |
|:--|:--|
| `get_claim` | Loads the claim |
| `find_booking` | Finds the booking by its reference (PNR) |
| `get_flight` | Gets flight times, delays and delay codes |
| `assess_claim` | Runs the handbook checks and returns outcome, reason, amounts and officer rules |
| `verify_flight_info_matches_booking` | Compares the claimed flight and date with the booking |
| `check_time_limit` | Filed within 3 years? |
| `check_poa` | Valid power of attorney for an intermediary? (Model) |
| `verify_passenger` | Is the passenger on the booking? Flags repeated names |
| `check_staff_ticket` | Staff ticket? |
| `check_prior_payouts` | Already paid for this flight? |
| `verify_flight_operated` | Did it fly, who operated it, is it in scope? |
| `check_boarding` | Boarded, or denied boarding? |
| `check_cancellation_notice` | How much notice, and was the rerouting close enough? |
| `calculate_flight_delay` | Arrival delay at door opening |
| `check_occ_and_delay_codes` | Is an extraordinary cause proven? (Model) |
| `check_atfm` | Air traffic regulations around the flight |
| `get_metar` | Fog, snow or thunderstorm reports |
| `calculate_compensation` | EUR 250, 400 or 600, halved where the rules say |
| `calculate_care` | Meals, hotel and transport from receipts (Model) |
| `validate_bank_details` | Is the IBAN or SWIFT code valid? |
| `ask_officer` | Pauses to ask about exactly 180 minutes or unclear records |
| `request_human_approval` | Pauses for sign-off when A1 to A4 applies |
| `submit_decision` | Records the decision, once |
| `initiate_sepa_payout` | Pays what the recorded decision allows, once |
| `send_approval_letter` | Letter for a paid claim, in English or German |
| `send_denial_letter` | Refusal letter, in English or German |
| `send_need_info_letter` | Asks the claimant for missing information, or to file again if too early |

## 4. Officer gate

| Rule | The officer must sign off when |
|:--|:--|
| A1 | The total is EUR 600 or more |
| A2 | The reason is extraordinary circumstances |
| A3 | An intermediary (agency) filed the claim |
| A4 | The message mentions a lawyer, court, regulator or the media |

A refusal is not gated just for being a refusal: it pauses only if a rule applies.

- **Main pause:** `request_human_approval`. An edit replaces the proposed figures. On a rejection the officer picks a reason: the claim is recorded as DENY with EUR 0 and the passenger gets a refusal letter. An approval letter is never sent when nothing is paid.
- **Backup pause:** `submit_decision` is interrupted if a rule applies and there is no matching sign-off. A rejection here is recorded the same way, as DENY with the officer's reason.
- **Guard on figures:** `submit_decision` refuses figures that differ from `assess_claim` unless an officer changed them.

## 5. Safety: nobody is paid twice

- Each payment has a key: claim, passenger number and type. A retry is skipped.
- A passenger already paid for the flight stops the whole payment.
- A repeated name on one booking goes to the officer.

## 6. Where state lives

Everything is under `runs/<run>/`, on disk, so a paused claim survives a restart when the same run name is used.

| Path | Holds |
|:--|:--|
| `checkpoints.sqlite` | Each claim's agent thread, including a pending question |
| `assessed/` | What `assess_claim` decided |
| `approvals/` | Officer sign-offs |
| `decided/` | Recorded decisions |
| `decisions.jsonl` | Batch results, used by the scorer |
| `ledger.jsonl` | Payments |
| `outbox.jsonl` | Letters |
| `officer_log.jsonl` | Officer bot answers |
