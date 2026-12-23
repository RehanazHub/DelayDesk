# DelayDesk Data

Everything Corvia Airways' Passenger Claims Unit can see. All times are **UTC** in ISO 8601 (`2026-12-01T06:15:00Z`) unless a column says `local`. Money is in **EUR** unless a column says otherwise.

```
data/
├── claims/
│   ├── inbox/            60 claims, one JSON per claim
│   └── attachments/      receipt scans, powers of attorney, boarding passes (.txt, OCR text)
├── ops/corvia_ops.sqlite                 flight operations (Operations Control Centre)
├── reservations/corvia_reservations.sqlite   bookings, passengers, boarding, rebookings
├── finance/corvia_finance.sqlite         compensation already paid, FX rates
├── external/
│   ├── atfm_regulations.csv              air traffic flow restrictions (Network Manager feed)
│   └── metar_archive.csv                 hourly airport weather reports
├── docs/
│   ├── company/          Claims Handbook v5 (in force), v4.2 (superseded), delay code guide, letter templates
│   ├── ops/              OCC duty logs (one per disrupted day), en-route airspace by route
│   └── regulation/       EU261 text, Court of Justice case digest, Commission guidelines 2024
└── csv/                  every SQLite table as CSV, if you prefer pandas
```

## 1. Claims inbox: `claims/inbox/<claim_id>.json`

| Field | Meaning |
|:--|:--|
| `claim_id` | `CLM-26-xxxxx` |
| `received_utc` | When the claim arrived (the time limit counts to here) |
| `channel` | `web_form`, `email` or `agency_api` (a claims company) |
| `language` | Language of the message |
| `booking_reference` | PNR as the claimant typed it |
| `flight_number`, `flight_date` | As the claimant **remembers** them. They can be wrong. The booking decides. |
| `route` | Origin and final destination as stated |
| `passengers` | Names on the claim. They may differ slightly from the booking. |
| `issue_type` | What the claimant ticked: `delay`, `cancellation`, `denied_boarding`, `missed_connection` |
| `stated_issue` | Short summary typed in the form (may be empty) |
| `message` | The claimant's own words. Never evidence of times or causes, but it may contain things that matter (a lawyer, a regulator). |
| `expenses` | Costs the claimant asks back: type, amount, currency, receipt file (or `null`) |
| `attachments` | File names in `claims/attachments/` |
| `payout` | `SEPA` (with `iban`) or `SWIFT` (with `swift_bic`, `account_number`) |
| `agency` | For claims companies: name, case reference, `poa_attached` |

## 2. Flight operations: `ops/corvia_ops.sqlite`

**`flights`**: one row per flight, January 2025 to 12 December 2026.

| Column | Meaning |
|:--|:--|
| `flight_id` | `CVR131-2026-12-01` (flight number without the space, then the local departure date) |
| `flight_no`, `dep_date_local` | `CVR 131`, local departure date |
| `origin`, `destination` | IATA codes |
| `operating_carrier` | `CVR` (Corvia) or `TJW` (Tejaswi Airlines, codeshare partner) |
| `aircraft_reg`, `aircraft_type` | Tail number and type (empty for partner flights) |
| `sched_dep_utc`, `sched_arr_utc` | Schedule |
| `status` | `OPERATED` or `CANCELLED` |
| `off_block_utc` | Actual departure: pushback (use for **departure delay**) |
| `takeoff_utc`, `touchdown_utc`, `on_block_utc` | Wheels up, wheels down, parked |
| `first_door_open_utc` | **First door opened at arrival.** This is the arrival time for EU261 (C-452/13). |
| `cancel_decided_utc` | When operations cancelled the flight |
| `remarks` | Operations Control Centre (OCC) note: the confirmed cause when it differs from the station code |

**`delay_codes`**: `flight_id`, `seq`, `iata_code`, `minutes`, `remark`. IATA delay codes entered by the station. See `docs/company/delay_code_guide.md`.

**`airports`**: `iata`, `icao`, `name`, `city`, `country`, `latitude`, `longitude`, `timezone`. Use the coordinates for great-circle distances.

**`aircraft`**: `registration`, `type`, `seats`, `in_service_since`.

## 3. Reservations: `reservations/corvia_reservations.sqlite`

| Table | Columns | Notes |
|:--|:--|:--|
| `bookings` | `pnr`, `created_utc`, `channel`, `fare_family`, `ticket_type`, `total_paid_eur`, `contact_email` | `ticket_type`: `REVENUE`, `AWARD` (miles), `STAFF_ID90` (staff travel) |
| `passengers` | `pnr`, `pax_no`, `first_name`, `last_name`, `ptc` | |
| `segments` | `pnr`, `seg_no`, `flight_no`, `dep_date`, `origin`, `destination`, `cabin`, `booking_class`, `status` | One booking can have several flights (a connection). `UN` = cancelled by the airline. |
| `boarding` | `pnr`, `pax_no`, `flight_no`, `dep_date`, `checked_in_utc`, `boarded`, `denied_boarding`, `note` | `boarded`: `Y`, `N`, `-` (flight cancelled). `denied_boarding`: `NONE`, `VOLUNTARY`, `INVOLUNTARY`, `DOCS`. |
| `reaccommodation` | `pnr`, `pax_no`, `orig_flight`, `orig_date`, `new_flight`, `new_date`, `reason`, `issued_utc` | `reason`: `CANCELLATION`, `DENIED_BOARDING`, `MISSED_CONNECTION`, `VOLUNTARY_CHANGE` |
| `notifications` | `pnr`, `sent_utc`, `channel`, `template` | Cancellation **notice** is measured from the first `FLIGHT_CANCELLED_*` message |
| `refunds` | `pnr`, `refunded_utc`, `amount_eur`, `reason` | A ticket refund is not compensation |

This is an extract: bookings on disrupted flights from September 2026 onward, and on every flight that has a claim.

## 4. Finance: `finance/corvia_finance.sqlite`

| Table | Columns | Notes |
|:--|:--|:--|
| `compensation_payments` | `payment_id`, `claim_ref`, `pnr`, `pax_last_name`, `pax_first_name`, `flight_no`, `flight_date`, `amount_eur`, `type`, `paid_utc`, `method`, `status` | `type`: `EU261_COMP`, `CARE`, `GOODWILL`. `status`: `SETTLED`, `RETURNED`. |
| `fx_rates` | `month`, `currency`, `units_per_eur` | Treasury monthly rates. EUR amount = foreign amount / `units_per_eur`. |

## 5. External feeds: `external/`

**`atfm_regulations.csv`**: `regulation_id`, `location` (airport ICAO, or en-route centre such as `LFMM`), `reason_code` (C, S, I, W, G, E, T, P: see the delay code guide), `start_utc`, `end_utc`, `remark`.

**`metar_archive.csv`**: `station` (ICAO), `obs_utc`, `raw` (the METAR text, for example `LOWW 010650Z 00000KT 0100 R29/0150N FG VV001 M02/M02 Q1031 NOSIG`). Only archived stations and days are present.

## 6. Documents: `docs/`

| File | Use |
|:--|:--|
| `company/claims_handbook_v5.md` | **The rules your agent follows.** Order of checks, amounts, care caps, the approval matrix, reason codes |
| `company/claims_handbook_v4_2_SUPERSEDED.md` | Out of date. Kept for audit. |
| `company/delay_code_guide.md` | IATA delay codes, ATFM reasons, how to read a METAR |
| `company/letter_templates.md` | T1 to T5 |
| `ops/occ_logs/occ_log_<date>.md` | What the OCC saw on each disrupted day |
| `ops/route_airspace.md` | En-route centres each route crosses |
| `regulation/` | The law and its interpretation |

## 7. Your run: `runs/<run>/` (created by the starter)

| File | Written by |
|:--|:--|
| `checkpoints.sqlite` | The checkpointer: every claim's thread, including paused ones |
| `decided/<claim_id>.json`, `decisions.jsonl` | `submit_decision` and `starter/run_batch.py` |
| `ledger.jsonl` | `corvia.services.send_payment` |
| `outbox.jsonl` | `corvia.services.send_letter` |
| `officer_log.jsonl` | `harness.officer_bot` (or your console) |

The names, bookings, payments and operational records describe Corvia Airways, the case-study airline of this project. Airports, IATA delay codes, METAR format, ATFM reason codes and all EU law are real.
