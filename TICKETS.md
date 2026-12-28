# DelayDesk tickets

Updated to match the Claims Handbook v5, `data/README.md` and the code. Where they disagree, the handbook and guide win.

### 1. verify_flight_info_matches_booking (Pre-check) - built
Compares the claimed flight and date with the booking. Returns MATCH, NO_BOOKING_FOUND, MISMATCH or ERROR. The booking decides the flight (data guide). After a mismatch the agent carries on with the booked flight. A mismatch on a two-leg booking returns no booked details. FLIGHT_INFO_MISMATCH is not a valid final reason in `corvia/schema.py`.
* Inputs: `pnr: str, flight_number: str, flight_date: str`
* Output: `{ status: str, reason_code: str, booked_flight_number: str | None, booked_flight_date: str | None, source_row: dict | None, message: str | None }`
* Data: data/csv/segments.csv

### 2. check_time_limit (Step 1) - built
The flight date is day 0; the last day allowed is the same date 3 years later (29 February becomes 28 February). Uses received_utc, never today's date. A claim received before the flight is ERROR. Accepts common date formats; an ambiguous date (such as 26-12-01) is ERROR.
* Inputs: `flight_date: str, received_utc: str`
* Output: `{ status: str, within_limit: bool, reason_code: str, elapsed_days: int | None, error: str | None }`
* Data: Pure logic

### 3. check_poa (Step 2) - built
For claims with an agency: the letter must name the agency, booking reference and every passenger, and be signed and dated. Missing or faulty: MISSING_POA with a message saying what is missing. An unreadable file asks for a readable copy. A file not named with 'poa' or 'attorney' asks the claimant to resend. A model failure is ERROR.
* Inputs: `claim_id: str`
* Output: `{ status: str, poa_valid: bool, reason_code: str, message: str | None }`
* Data: Claim JSON and the attachment, read by the model

### 4. verify_passenger (Step 3) - built
Looks up by PNR plus full name, or last name + first 3 letters of the first name. Ignores case and accents. PNRs ignore '-', '_' and case. Wrong name: NAME_MISMATCH without showing the real name. Repeated name: DUPLICATE.
* Inputs: `pnr: str, passenger_name: str`
* Output: `{ status: str, passenger_ids: list[str], flight_number: str | list[str] | None, flight_date: str | list[str] | None, ticket_type: str | None, source_row: dict | None, error: str | None }`
* Data: data/csv/passengers.csv and segments.csv

### 5. check_staff_ticket (Step 4) - built
STAFF_ID90 gives STAFF_TICKET. REVENUE and AWARD do not. Any other or missing value is ERROR.
* Inputs: `ticket_type: str`
* Output: `{ status: str, is_staff_ticket: bool, reason_code: str, error: str | None }`
* Data: Pure logic

### 6. check_prior_payouts (Step 5) - built
Finance statuses are SETTLED or RETURNED. Payments in our own ledger count as SETTLED. Nothing found means not paid. A ticket refund is reported separately and is not compensation. Care already paid is returned as an amount in EUR (the records have no receipt IDs).
* Inputs: `pnr: str, flight_number: str, flight_date: str`
* Output: `{ status: str, prior_eu261_status: str, prior_ticket_refund: bool, prior_care_paid_eur: float, source_rows: list[dict], error: str | None }`
* Data: compensation_payments, refunds and the run's ledger

### 7. verify_flight_operated (Step 6) - built
Returns status, scope (IN_SCOPE, OPERATED_BY_PARTNER, NOT_IN_SCOPE), times and route. A flight that has not landed yet asks the claimant to file again later.
* Inputs: `flight_number: str, flight_date: str, received_utc: str`
* Output: `{ normalized_flight: str, flight_id: str | None, operating_carrier: str | None, status: str, scope: str | None, sched_dep_utc: str | None, sched_arr_utc: str | None, actual_off_block_utc: str | None, first_door_open_utc: str | None, route: Route | None, source_row: dict | None, error: str | None }`
* Data: flights and airports

### 8. check_cancellation_notice (Steps 7-8, cancelled) - built
Notice counts from the first FLIGHT_CANCELLED message. 14 days or more: CANCELLATION_NOTICE_14D. 7 to 13 days: REROUTE_WITHIN_LIMITS if the replacement left at most 2h early and arrived at most 4h late. Under 7 days: at most 1h early and under 2h late. A refund gives NONE. A flight that is not on the booking is ERROR.
* Inputs: `pnr: str, flight_number: str, flight_date: str, sched_dep_utc: str, sched_arr_utc: str`
* Output: `{ status: str, notice_days: float | None, took_replacement: bool, refund_taken: bool, dep_early_min: int | None, arr_late_min: int | None, exempt_reason: str, source_row: dict | None, error: str | None }`
* Data: notifications, reaccommodation, flights, refunds, segments

### 9. check_boarding (Steps 7-8, operated) - built
The data has boarded (Y, N, -), denied_boarding (NONE, VOLUNTARY, INVOLUNTARY, DOCS) and a note; the tool turns these into one status. A cancelled-flight row or an unexplained record is ERROR.
* Inputs: `pnr: str, passenger_id: str, flight_number: str, flight_date: str`
* Output: `{ status: str, boarded: bool, boarding_status: str | None, source_row: dict | None, error: str | None }`
* Data: data/csv/boarding.csv

### 10. calculate_flight_delay (Steps 7-8, delay) - built
First door open minus scheduled arrival: UNDER_180, EXACTLY_180 or OVER_180. For a connection on one PNR, give the final destination's times.
* Inputs: `sched_arr_utc: str, first_door_open_utc: str, is_single_pnr_connection: bool`
* Output: `{ status: str, delay_min: int | None, bucket: str | None, error: str | None }`
* Data: Pure time maths

### 11. ask_officer (Steps 7-8, pause) - built
Pauses for an officer when the delay is exactly 180 minutes, or when a reason is given (unclear or conflicting records).
* Inputs: `claim_id: str, delay_min: int, evidence: dict, reason: str`
* Output: `{ status: str, comp_due: bool | None, officer_note: str, error: str | None }`
* Data: runs/<run>/checkpoints.sqlite

### 12. check_atfm (Step 9) - built
Regulations at the origin, destination and en-route centres, from 1 hour before scheduled departure to 1 hour after off-block (after scheduled departure if it never left). The tool looks up the airports from the flight.
* Inputs: `flight_number: str, flight_date: str, sched_dep_utc: str, actual_off_block_utc: str`
* Output: `{ status: str, has_atfm: bool, regulations: list[dict], within_window: bool, error: str | None }`
* Data: data/external/atfm_regulations.csv, data/docs/ops/route_airspace.md

### 13. get_metar (Step 9) - built
Reports showing fog, snow or thunderstorm in the same window. Takes IATA or ICAO codes. reports_checked 0 means nothing is archived, which proves nothing.
* Inputs: `airport_icao: str, sched_dep_utc: str, actual_off_block_utc: str`
* Output: `{ status: str, has_adverse_weather: bool, observations: list[dict], reports_checked: int, within_window: bool, error: str | None }`
* Data: data/external/metar_archive.csv

### 14. check_occ_and_delay_codes (Step 9) - built
Gives the verdict: station code, then the OCC note and duty log (which win, read by the model), then ATFM and weather proof. Code 93 follows up to 3 earlier flights of the same aircraft. No proof means compensation is due.
* Inputs: `flight_number: str, flight_date: str`
* Output: `{ status: str, primary_code: str | None, occ_override: str | None, previous_sectors_checked: list[dict], ec_proven: bool, ec_reason: str | None, source_rows: list[dict], error: str | None }`
* Data: delay_codes, flights.remarks, data/docs/ops/occ_logs, tickets 12 and 13 sources

### 15. calculate_compensation (Step 10) - built
Give airport codes, or coordinates with intra_eu. EUR 250 up to 1500 km; 400 intra-EU/EEA/CH over 1500 km or 1500-3500 km; 600 otherwise. Halved once for a long-haul delay of 180-239 minutes or a qualifying reroute.
* Inputs: `origin_coords: tuple[float, float], dest_coords: tuple[float, float], intra_eu: bool, delay_min: int, reroute_art7_2_reduction: bool, passenger_count: int, origin: str, destination: str`
* Output: `{ status: str, distance_km: float | None, per_passenger_eur: int, reduction_applied: bool, total_comp_eur: int, error: str | None }`
* Data: data/csv/airports.csv

### 16. calculate_care (Care) - built
Always due for cancellation and involuntary denied boarding; for delays from 2h, 3h or 4h departure delay by distance. Caps: meals EUR 12 (under 4h) or 25 per passenger, hotel 160 per room per night, transport 50 per ride. No alcohol. Flight-month exchange rate. Care already paid is subtracted. An unreadable receipt is ERROR and goes to an officer.
* Inputs: `claim_id: str, event_type: str, dep_delay_min: int, distance_km: float, intra_eu: bool, flight_month: str, already_paid_eur: float`
* Output: `{ status: str, eligible_care: bool, approved_items: list[dict], excluded_items: list[dict], total_care_eur: float, error: str | None }`
* Data: Claim JSON, receipt files (read by the model), data/csv/fx_rates.csv

### 17. validate_bank_details (Step 11) - built
IBAN mod-97 checksum or SWIFT/BIC format. Anything else: INVALID_BANK_DETAILS.
* Inputs: `iban: str, swift: str`
* Output: `{ valid: bool, reason_code: str, error: str | None }`
* Data: Pure logic

### 18. request_human_approval (Step 12, pause) - built
Pauses only for handbook section 8: A1 total EUR 600 or more, A2 extraordinary circumstances, A3 intermediary, A4 lawyer, court, regulator or media. Not every DENY. Returns APPROVE, EDIT or REJECT with the officer's note. submit_decision cannot record a gated decision without it.
* Inputs: `claim_id: str, proposed_decision: dict, gate_reasons: list[str]`
* Output: `{ decision: str, edited_payload: dict | None, officer_note: str }`
* Data: runs/<run>/checkpoints.sqlite; sign-off in runs/<run>/approvals/

### 19. initiate_sepa_payout (Pay) - built
One call pays everything the recorded decision allows: each compensated passenger's share, and care once. Passengers, amounts and bank details come from the records. A retry is DUPLICATE_SKIPPED. A passenger already paid for the flight, or a repeated name, stops the whole payment.
* Inputs: `claim_id: str`
* Output: `{ status: str, payments: list[dict], error: str | None }`
* Data: the claim, its recorded decision and assessment, runs/<run>/ledger.jsonl

### 20. record_compensation_payment (Ledger) - not needed
Covered by ticket 19: `send_payment` pays and writes `runs/<run>/ledger.jsonl` in one step. A separate write would record a payment twice.

### 21. send_denial_letter (Deny) - built
Sends the refusal for a recorded DENY or CARE_ONLY (templates T2, T3, T5) to the booking's contact address, with the article and apf details. Written in the claim's language: fixed wording for English and German, model translation otherwise, not sent if a number or address is lost.
* Inputs: `claim_id: str, reason_code: str, article_ref: str, partner_claims_email: str`
* Output: `{ letter_id: str | None, status: str, body: str, error: str | None }`
* Data: the claim, its recorded decision, bookings.csv; writes runs/<run>/outbox.jsonl

### 22. submit_decision (Record) - built
A claim is decided once; a second call is DUPLICATE_SKIPPED. Saves the decision (fields of `Decision` in corvia/schema.py) plus decision_id and the officer's note in runs/<run>/decided/<claim_id>.json. It never marks money as paid.
* Inputs: the `Decision` fields: claim_id, outcome, reason, passengers_compensated, compensation_eur, care_eur, officer_reviewed, officer_action, evidence, letter
* Output: `{ recorded: bool, decision_id: str | None, status: "RECORDED" | "DUPLICATE_SKIPPED" | "ERROR", error: str | None }`

### 23. send_need_info_letter (NEED_INFO) - built
Sends template T4 for a recorded NEED_INFO: MISSING_POA, BOOKING_NOT_FOUND or INVALID_BANK_DETAILS, in the claim's language. No letter for wrong flight details: the booking decides the flight. For BOOKING_NOT_FOUND it never writes to the booking's contact. Never names another passenger.
* Inputs: `claim_id: str, reason_code: str, prompt_message: str`
* Output: `{ letter_id: str | None, status: str, body: str, error: str | None }`
* Data: the claim, its recorded decision; writes runs/<run>/outbox.jsonl

### 24. send_approval_letter (Act: Pay) - built
Template T1 for a recorded PAY, only after all payments are made, in the claim's language.
* Inputs: `claim_id: str`
* Output: `{ letter_id: str | None, status: str, body: str, error: str | None }`
* Data: the claim, its recorded decision, the ledger; writes runs/<run>/outbox.jsonl
