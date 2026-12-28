# DelayDesk tickets

Every tool has typed inputs and a description. In the checklists, `[x]` means the code does it and a test confirms it; `[ ]` means it is not yet confirmed that way.

## Ticket 1: verify_flight_info_matches_booking (Pre-Check)

Before diving into the claim, this check looks up the booking in segments.csv by PNR and confirms whether the submitted flight_number (normalized like CVR131 → CVR 131) and flight_date match what the passenger actually booked. If they match, it returns MATCH with the booked flight details and exact CSV row. If they don't, it returns MISMATCH with FLIGHT_INFO_MISMATCH and message: "Please check your flight details". The mismatch is information only: the booking decides the flight, so the claim carries on. If the PNR isn't in segments.csv, it returns NO_BOOKING_FOUND without crashing so the flow continues to the next check. Empty or missing PNR returns ERROR.

* Inputs: pnr: str, flight_number: str, flight_date: str
* Output: { status: "MATCH" | "NO_BOOKING_FOUND" | "MISMATCH" | "ERROR", reason_code: "NONE" | "FLIGHT_INFO_MISMATCH", booked_flight_number: str | None, booked_flight_date: str | None, source_row: dict | None, message: str | None }
* Data Source: segments.csv (read-only)
* Acceptance Criteria:
  1. Given a valid pnr, flight_number, and flight_date matching a row in segments.csv, when called, then it returns status: "MATCH", reason_code: "NONE", booked_flight_number, booked_flight_date, and exact source_row.
  2. Given a pnr in segments.csv where the flight_number or flight_date does not match, when called, then it returns status: "MISMATCH", reason_code: "FLIGHT_INFO_MISMATCH", and message: "Please check your flight details"; booked details are shown when the booking has one flight.
  3. Given a pnr absent from segments.csv, when called, then it returns status: "NO_BOOKING_FOUND", reason_code: "NONE", and source_row: None without crashing.
  4. Given a missing, empty, or whitespace-only pnr, flight_number, or flight_date, or an unreadable or unclear flight_date, when called, then it returns status: "ERROR" with a message naming the field.
* Checklist:
  * [x] Rejects empty pnr, flight_number, or flight_date and invalid dates with status: "ERROR".
  * [x] Normalizes flight_number (CVR131 → CVR 131) and reads the date before comparing.
  * [x] Matching pnr + flight_number + flight_date returns MATCH and exact source_row.
  * [x] Wrong flight_date and wrong flight_number both return MISMATCH, FLIGHT_INFO_MISMATCH, and "Please check your flight details".
  * [x] Unknown pnr returns NO_BOOKING_FOUND without crashing.
  * [x] segments.csv remains unmodified.

## Ticket 2: check_time_limit (Step 1)

Checks whether the claim was filed within 3 years of the flight date. It uses received_utc strictly (never datetime.now()). A claim 3 years + 1 day old returns within_limit: False, reason_code: "TIME_LIMIT_EXPIRED", and elapsed_days. Exactly 3 years or less returns within_limit: True, reason_code: "NONE". For a flight on 29 February, the last day is 28 February. Missing or unparseable dates return status: "ERROR".

* Inputs: flight_date: str, received_utc: str
* Output: { status: "OK" | "ERROR", within_limit: bool, reason_code: "NONE" | "TIME_LIMIT_EXPIRED", elapsed_days: int | None, error: str | None }
* Data Source: Pure logic (no CSV I/O)
* Acceptance Criteria:
  1. Given a claim received more than 3 years after flight_date, when called, then it returns status: "OK", within_limit: False, reason_code: "TIME_LIMIT_EXPIRED", and elapsed_days.
  2. Given a claim received 3 years after flight_date or sooner, when called, then it returns status: "OK", within_limit: True, and reason_code: "NONE".
  3. Given a flight on 29 February, when called, then the claim is in time up to 28 February three years later, and not after.
  4. Given a missing or unparseable date, when called, then it returns status: "ERROR" with a clear message (never falls back to datetime.now()).
* Checklist:
  * [x] Uses received_utc strictly and has no total_paid_eur references.
  * [x] 3 years + 1 day returns within_limit: False, TIME_LIMIT_EXPIRED.
  * [x] Exactly 3 years returns within_limit: True, NONE.
  * [x] 29 February flights.
  * [x] Invalid date format returns status: "ERROR".

## Ticket 3: check_poa (Step 2)

If the claim was submitted by an intermediary (claims agency, lawyer, or travel agent), this verifies a signed Power of Attorney is attached. The letter must name the agency, show the booking code, cover every passenger, and be signed and dated. A missing or faulty letter returns poa_valid: False, reason_code: "MISSING_POA". A good letter, or any direct passenger claim, returns poa_valid: True, reason_code: "NONE".

* Inputs: claim_id: str
* Output: { status: "OK" | "ERROR", poa_valid: bool, reason_code: "NONE" | "MISSING_POA", message: str | None }
* Data Source: claim file and its attachments (an AI model reads the letter)
* Acceptance Criteria:
  1. Given an intermediary claim with no power of attorney, when called, then it returns poa_valid: False, reason_code: "MISSING_POA".
  2. Given an intermediary claim with a complete, signed letter, when called, then it returns poa_valid: True, reason_code: "NONE".
  3. Given a direct passenger claim, when called, then it returns poa_valid: True, reason_code: "NONE".
  4. Given a letter that is unreadable, wrongly named, or has gaps, when called, then it returns MISSING_POA with a message asking for it again.
* Checklist:
  * [x] Intermediary without POA returns MISSING_POA.
  * [x] Intermediary with a good POA passes.
  * [x] Direct passenger claim passes.
  * [x] Unreadable, wrongly named and incomplete letters.

## Ticket 4: verify_passenger (Step 3)

Looks up the claimant in passengers.csv strictly by pnr plus exact full name, or last_name + first 3 letters of first_name (case-insensitive), never name-only. PNR capital letters, `-` and `_` do not matter. On MATCH, returns passenger_ids, flight_number, flight_date, ticket_type, and exact source_row. Missing, empty or whitespace PNR returns status: "ERROR" with "PNR is required and was not provided.". Unknown PNR returns NOT_FOUND. An existing PNR with a wrong name returns NAME_MISMATCH without leaking the real passenger's name. Two matching rows return DUPLICATE, so a person checks and nobody is paid twice.

* Inputs: pnr: str, passenger_name: str
* Output: { status: "MATCH" | "NOT_FOUND" | "NAME_MISMATCH" | "DUPLICATE" | "ERROR", passenger_ids: list[str], flight_number: str | list[str] | None, flight_date: str | list[str] | None, ticket_type: str | None, source_row: dict | None, error: str | None }
* Data Source: passengers.csv (read-only)
* Acceptance Criteria:
  1. Given a valid pnr and matching name, when called, then it returns status: "MATCH", passenger_ids, flight_number, flight_date, ticket_type, and exact source_row.
  2. Given a name shared across multiple bookings, when called, then it matches strictly by pnr and never name-only.
  3. Given a missing, empty, or whitespace-only pnr, when called, then it returns status: "ERROR" with error: "PNR is required and was not provided.".
  4. Given a pnr with no booking, when called, then it returns status: "NOT_FOUND" with error: "No booking found for PNR.".
  5. Given a pnr that exists with a non-matching name, when called, then it returns status: "NAME_MISMATCH" with error: "PNR does not match the name provided. Please recheck the PNR.".
  6. Given two matching rows for the same pnr, when called, then it returns status: "DUPLICATE".
* Checklist:
  * [x] Empty or whitespace pnr returns ERROR.
  * [x] Reads strictly by pnr + full name, or last_name + first 3 letters of first_name.
  * [x] Returns flight_number, flight_date, ticket_type, and exact source_row on MATCH.
  * [x] Handles NOT_FOUND, NAME_MISMATCH (no real-name leak), and DUPLICATE.
  * [x] passengers.csv remains unmodified.

## Ticket 5: check_staff_ticket (Step 4)

Checks whether ticket_type is an excluded staff or industry discount ticket (STAFF_ID90, case-insensitive). If so, it returns is_staff_ticket: True, reason_code: "STAFF_TICKET". Award/miles tickets and standard revenue tickets return is_staff_ticket: False, reason_code: "NONE". A missing or unknown type is an error.

* Inputs: ticket_type: str
* Output: { status: "OK" | "ERROR", is_staff_ticket: bool, reason_code: "NONE" | "STAFF_TICKET", error: str | None }
* Data Source: Pure logic (no CSV I/O)
* Acceptance Criteria:
  1. Given ticket_type "STAFF_ID90" (case-insensitive), when called, then it returns is_staff_ticket: True, reason_code: "STAFF_TICKET".
  2. Given award/miles or standard revenue tickets, when called, then it returns is_staff_ticket: False, reason_code: "NONE".
  3. Given a missing or unknown type, when called, then it returns status: "ERROR".
* Checklist:
  * [x] STAFF_ID90 returns STAFF_TICKET.
  * [x] Award and revenue tickets return NONE.
  * [x] Missing or unknown type returns ERROR.

## Ticket 6: check_prior_payouts (Step 5)

Checks compensation_payments.csv, the send_payment ledger, and refunds.csv for prior records on this booking and flight. It blocks only on SETTLED or PENDING EU261_COMP payments (never treating a ticket refund alone as a duplicate EU261 payout). A pending payment counts as paid. It returns prior_ticket_refund: bool separately, and the care already paid in EUR (prior_care_paid_eur), so only the difference is paid.

* Inputs: pnr: str, flight_number: str, flight_date: str
* Output: { status: "OK" | "ERROR", prior_eu261_status: "NONE" | "SETTLED" | "PENDING", prior_ticket_refund: bool, prior_care_paid_eur: float, source_rows: list[dict], error: str | None }
* Data Source: compensation_payments.csv, send_payment ledger, refunds.csv (read-only)
* Acceptance Criteria:
  1. Given a settled or pending EU261_COMP record for the booking and flight, when called, then it returns prior_eu261_status: "SETTLED" or "PENDING" with matching source_rows.
  2. Given only a ticket refund in refunds.csv, when called, then it returns prior_eu261_status: "NONE" and prior_ticket_refund: True.
  3. Given care already paid, when called, then it returns the total in prior_care_paid_eur.
  4. Given no prior records, when called, then it returns prior_eu261_status: "NONE", prior_ticket_refund: False, and prior_care_paid_eur: 0.
* Checklist:
  * [x] Settled returns SETTLED; pending returns PENDING.
  * [x] Ticket refund only returns NONE with prior_ticket_refund: True.
  * [x] Care already paid is added up.
  * [x] No records returns clean empty defaults; input CSVs remain unmodified.

## Ticket 7: verify_flight_operated (Step 6)

Normalizes flight_number (CVR131, CVR-131, CVR_131 → CVR 131) and looks up the flight in flights.csv to return status (OPERATED / CANCELLED / NOT_FOUND), flight_id, operating_carrier, UTC timestamps, route metadata (origin, destination, intra_eu), and exact source_row. Also assigns EU261 operating-carrier scope: IN_SCOPE for Corvia-operated flights, OPERATED_BY_PARTNER for partner-operated flights departing the EU, EEA or Switzerland (e.g., CVR 7402), and NOT_IN_SCOPE for other carriers arriving from outside (e.g., CVR 7401). A claim sent before the flight has landed is asked to come back later.

* Inputs: flight_number: str, flight_date: str, received_utc: str (optional)
* Output: { normalized_flight: str, flight_id: str | None, operating_carrier: str | None, status: "OPERATED" | "CANCELLED" | "NOT_FOUND" | "ERROR", scope: "IN_SCOPE" | "OPERATED_BY_PARTNER" | "NOT_IN_SCOPE" | None, sched_dep_utc: str | None, sched_arr_utc: str | None, actual_off_block_utc: str | None, first_door_open_utc: str | None, route: { origin: str, destination: str, intra_eu: bool } | None, source_row: dict | None, error: str | None }
* Data Source: flights.csv (read-only)
* Acceptance Criteria:
  1. Given a compact flight number (CVR131) and valid date, when called, then it normalizes to CVR 131 and returns the status, flight_id, operating_carrier, timestamps, route, and exact source_row.
  2. Given a CVR-operated flight, it returns scope: "IN_SCOPE"; a partner flight departing the EU (CVR 7402) returns "OPERATED_BY_PARTNER"; a non-EU carrier arriving into the EU (CVR 7401) returns "NOT_IN_SCOPE".
  3. Given a flight that is not in flights.csv, when called, then it returns status: "NOT_FOUND", source_row: None, and a clear message without crashing.
  4. Given a claim received before the flight has landed, when called, then it asks the claimant to file again later.
* Checklist:
  * [x] Normalizes flight_number.
  * [x] Returns flight_id, status, scope, timestamps, route, and exact source_row.
  * [x] Tests CVR 7402 (OPERATED_BY_PARTNER) and CVR 7401 (NOT_IN_SCOPE).
  * [x] Non-existent flight returns NOT_FOUND cleanly.
  * [x] Early claims are told to file again.

## Ticket 8: check_cancellation_notice (Steps 7–8, Cancelled)

For cancelled flights, finds the earliest (first) cancellation notification sent_utc in notifications.csv and checks the replacement booking to evaluate all three notice tiers:

* 14 days or more: exempt_reason: "CANCELLATION_NOTICE_14D" (no compensation).
* 7 to under 14 days with no refund: "REROUTE_WITHIN_LIMITS" if the replacement departed at most 2h early and arrived at most 4h late.
* Under 7 days with no refund: "REROUTE_WITHIN_LIMITS" if the replacement departed at most 1h early and arrived less than 2h late.
* If a refund was taken or the replacement falls outside those limits: "NONE" (compensation may be due). A missing notification row returns status: "NOT_FOUND".

* Inputs: pnr: str, flight_number: str, flight_date: str, sched_dep_utc: str, sched_arr_utc: str
* Output: { status: "FOUND" | "NOT_FOUND" | "ERROR", notice_days: float | None, took_replacement: bool, refund_taken: bool, dep_early_min: int | None, arr_late_min: int | None, exempt_reason: "NONE" | "CANCELLATION_NOTICE_14D" | "REROUTE_WITHIN_LIMITS", source_row: dict | None, error: str | None }
* Data Source: notifications.csv + replacement booking record (read-only)
* Acceptance Criteria:
  1. Given cancellation notice rows, when called, then it computes notice_days from the first sent_utc and returns the exact source_row.
  2. Given notice_days >= 14, returns "CANCELLATION_NOTICE_14D".
  3. Given no refund and a replacement within the limits of its tier, returns "REROUTE_WITHIN_LIMITS".
  4. Given a refund or a replacement outside the limits, returns "NONE".
  5. Given no notification row, returns status: "NOT_FOUND" without crashing.
* Checklist:
  * [x] Uses the earliest sent_utc and returns exact source_row.
  * [x] Tests 14 days, the 7–13 day and under 7 day boundaries, and a refund.
  * [x] Handles a missing notification row with NOT_FOUND.

## Ticket 9: check_boarding (Steps 7–8, Operated)

Looks up the passenger's record in boarding.csv by pnr, passenger_id, normalized flight_number, and flight_date. Returns boarded: True only for BOARDED, and boarded: False with the exact value for INVOLUNTARY (denied boarding: eligible, no extraordinary-cause check), NOT_ON_FLIGHT, VOLUNTARY, DOCS, or NOT_PRESENTED, plus the exact source_row. A missing row returns status: "NOT_FOUND". An unrecognized record returns status: "ERROR" (no silent fallback).

* Inputs: pnr: str, passenger_id: str, flight_number: str, flight_date: str
* Output: { status: "FOUND" | "NOT_FOUND" | "ERROR", boarded: bool, boarding_status: "BOARDED" | "INVOLUNTARY" | "NOT_ON_FLIGHT" | "VOLUNTARY" | "DOCS" | "NOT_PRESENTED" | None, source_row: dict | None, error: str | None }
* Data Source: boarding.csv (read-only)
* Acceptance Criteria:
  1. Given a passenger who boarded, when called, then it returns status: "FOUND", boarded: True, boarding_status: "BOARDED", and the exact source_row.
  2. Given a passenger who did not board, when called, then it returns boarded: False, the exact boarding_status, and the source_row.
  3. Given no boarding row, when called, then it returns status: "NOT_FOUND", boarded: False, boarding_status: None, without crashing.
  4. Given an unrecognized record, when called, then it returns status: "ERROR" with an explicit message.
* Checklist:
  * [x] Boarded passenger returns boarded: True and exact source_row.
  * [x] Missing row returns NOT_FOUND.
  * [x] All 6 values verified; an unrecognized record returns ERROR.
  * [x] boarding.csv remains unmodified.

## Ticket 10: calculate_flight_delay (Steps 7–8, Delay)

Computes door-open arrival delay (first_door_open_utc - sched_arr_utc) in minutes. For missed connections on a single PNR, it measures the replacement flight to the final destination; for separate bookings, it judges the first flight alone (SEPARATE_BOOKINGS). Classifies into UNDER_180 (< 180), EXACTLY_180 (== 180), or OVER_180 (> 180). Missing or unparseable timestamps return status: "ERROR".

* Inputs: sched_arr_utc: str, first_door_open_utc: str, is_single_pnr_connection: bool
* Output: { status: "OK" | "ERROR", delay_min: int | None, bucket: "UNDER_180" | "EXACTLY_180" | "OVER_180" | None, error: str | None }
* Data Source: Pure timestamp math / flights.csv timestamps
* Acceptance Criteria:
  1. Given valid UTC timestamps, when called, then it returns delay_min and the bucket "UNDER_180", "EXACTLY_180", or "OVER_180".
  2. Given missing or unparseable timestamps, when called, then it returns status: "ERROR" with a clear message.
* Checklist:
  * [x] 179 → UNDER_180, 180 → EXACTLY_180, 181 → OVER_180.
  * [x] Missing or invalid timestamps return ERROR.

## Ticket 11: ask_officer (Steps 7–8, Interrupt)

Pure LangGraph interrupt(), saved by the checkpointer (no side effects before interrupt() and no bare try/except around it). Triggered when delay_min == 180, or when the records are unclear, so a human officer rules on whether compensation is due and adds an officer_note.

* Inputs: claim_id: str, delay_min: int, evidence: dict, reason: str
* Output: { status: "OK" | "ERROR", comp_due: bool, officer_note: str, error: str | None }
* Data Source: runs/<run>/checkpoints.sqlite (checkpointer)
* Acceptance Criteria:
  1. Given delay_min == 180, when paused and resumed via Command(resume=...), then it returns comp_due and officer_note.
  2. Given unclear records and a reason, when called, then it pauses and asks that question.
  3. Contains no side effects before interrupt() and no bare try/except around it.
* Checklist:
  * [x] Pauses cleanly and saves the checkpoint.
  * [x] Resumes with yes and with no.
  * [ ] No side effects before interrupt().

## Ticket 12: check_atfm (Step 9)

Checks atfm_regulations.csv to see if there were any air traffic flow management (ATFM) restrictions affecting the flight, something that can help prove an extraordinary circumstance. It only counts records inside the window from 1 hour before scheduled departure through 1 hour after actual off-block time. Records outside that window are ignored.

* Inputs: flight_number: str, flight_date: str, sched_dep_utc: str, actual_off_block_utc: str
* Output: { status: "OK" | "ERROR", has_atfm: bool, regulations: list[dict], within_window: bool, error: str | None }
* Data Source: atfm_regulations.csv (read-only)
* Acceptance Criteria:
  1. Given matching ATFM rows inside the window, when called, then it returns has_atfm: True, within_window: True, and the exact rows.
  2. Given no rows inside the window, when called, then it returns has_atfm: False, regulations: [], and within_window: False.
* Checklist:
  * [x] An in-window regulation is returned with its exact rows.
  * [x] An out-of-window regulation is excluded.

## Ticket 13: get_metar (Step 9)

Looks up airport weather reports in metar_archive.csv for the given airport_icao to check whether adverse weather played a role in the delay or cancellation. It only counts observations inside the same time window as ticket 12.

* Inputs: airport_icao: str, sched_dep_utc: str, actual_off_block_utc: str
* Output: { status: "OK" | "ERROR", has_adverse_weather: bool, observations: list[dict], reports_checked: int, within_window: bool, error: str | None }
* Data Source: metar_archive.csv (read-only)
* Acceptance Criteria:
  1. Given adverse weather reports inside the window, when called, then it returns has_adverse_weather: True, within_window: True, and the exact rows.
  2. Given no adverse reports inside the window, when called, then it returns has_adverse_weather: False and observations: [].
* Checklist:
  * [x] In-window adverse weather is returned with exact rows.
  * [x] Out-of-window reports are excluded.

## Ticket 14: check_occ_and_delay_codes (Step 9)

Checks the flight's station delay codes and Operations Control Center (OCC) logs and remarks to see whether an extraordinary circumstance is proven (ec_proven). If the station delay code and the OCC remark disagree, OCC always wins: it sets occ_override and bases ec_proven on the OCC record. Weather and air traffic causes also need proof (tickets 12 and 13). Technical faults and own-airline staff strikes always return ec_proven: False.

### Delay code 93

Delay code 93 means the flight departed late because the incoming aircraft arrived late from its previous flight; it does not name the root cause. When you see code 93:

* Trace backward up to 3 earlier flights ("sectors") flown by the same aircraft to find the original delay code.
* Stop as soon as you hit a non-93 cause, or after checking 3 previous flights, whichever comes first.
* Save the chain in previous_sectors_checked and include every row you read in source_rows, so the final ruling is fully auditable.
* The OCC override still applies at any step.

* Inputs: flight_number: str, flight_date: str
* Output: { status: "OK" | "ERROR", primary_code: str | None, occ_override: str | None, previous_sectors_checked: list[dict], ec_proven: bool, ec_reason: str | None, source_rows: list[dict], error: str | None }
* Data Source: delay codes, OCC logs/remarks, previous flight chain (read-only; an AI model reads the notes)
* Acceptance Criteria:
  1. Given a station delay code and an OCC remark that disagree, when called, then it returns occ_override and bases ec_proven on the OCC record.
  2. Given code 93, when called, then it checks at most 3 previous sectors.
  3. Given a technical fault or own-airline staff strike, when called, then it returns ec_proven: False.
  4. Returns matching source_rows for auditability.
* Checklist:
  * [x] OCC conflict sets occ_override and overrides the station code.
  * [x] Technical fault and own staff strike return ec_proven: False.
  * [x] The code 93 chain stops at 3 previous sectors.
  * [x] Unreadable notes and bad input return ERROR.

## Ticket 15: calculate_compensation (Step 10)

Calculates how much EU261 cash compensation the passenger is owed based on the great-circle distance between the origin and destination airports (Haversine formula, R = 6371 km). It picks the base rate per passenger, cuts it by 50% if the flight qualifies for a reduction, and multiplies by the number of passengers, never using total_paid_eur (ticket price does not affect EU261 compensation).

### How distance bands and reductions work

1. Base rate by distance (per_passenger_eur):
   * €250: distance_km <= 1500
   * €400: flights within the EU/EEA/Switzerland over 1500 km, or other flights between 1500 and 3500 km
   * €600: other flights over 3500 km
2. 50% reduction (reduction_applied: True), applied once:
   * flights in the €600 band delayed 180–239 minutes, or
   * rerouted flights within the Article 7(2) arrival-time limits (2h / 3h / 4h by distance band).
3. Final total: total_comp_eur = per_passenger_eur * passenger_count.

* Inputs: origin and destination (airport codes) or origin_coords, dest_coords and intra_eu; delay_min: int | None, reroute_art7_2_reduction: bool, passenger_count: int
* Output: { status: "OK" | "ERROR", distance_km: float, per_passenger_eur: int, reduction_applied: bool, total_comp_eur: int, error: str | None }
* Data Source: airports.csv + pure math (R = 6371 km)
* Acceptance Criteria:
  1. Given a route, when called, then it returns distance_km and the base band €250, €400, or €600.
  2. Given a long-haul delay of 180–239 minutes or reroute_art7_2_reduction=True, sets reduction_applied: True and applies the 50% cut.
  3. Returns total_comp_eur = per_passenger_eur * passenger_count with no reference to total_paid_eur.
* Checklist:
  * [x] All 3 distance bands verified.
  * [x] The 50% cut is verified for both cases.
  * [x] Multi-passenger total multiplies correctly.

## Ticket 16: calculate_care (Add Care)

Totals up reimbursable meals, hotel nights, and transport receipts when a passenger is owed duty of care under EU261. Even if cash compensation is denied (for example, due to extraordinary circumstances), care can still be owed. It checks eligibility, enforces category spending caps, converts foreign currencies using the flight month's exchange rate, excludes alcohol, and subtracts care already paid.

### How care eligibility, caps and exclusions work

* Always eligible: cancelled flights and involuntary denied boarding (IDB).
* Delayed flights: only when the departure delay meets the wait thresholds (2h / 3h / 4h by distance). Otherwise eligible_care: False and total_care_eur: 0.0.
* Meals, per passenger: €12 (under 4h wait) / €25 (4h or more, cancellation, or IDB).
* Hotel: €160 per room, per night. Transport: €50 per ride. Anything over a cap is cut to the cap.
* Non-EUR receipts are converted using the flight month's rate (never today's).
* Alcohol is always excluded and logged with the reason.
* Care already paid is subtracted, so only the difference is paid.

* Inputs: claim_id: str, event_type: str, dep_delay_min: int, distance_km: float, intra_eu: bool, flight_month: str, already_paid_eur: float
* Output: { status: "OK" | "ERROR", eligible_care: bool, approved_items: list[dict], excluded_items: list[dict], total_care_eur: float, error: str | None }
* Data Source: care receipts (read by an AI model) + flight-month FX table (read-only)
* Acceptance Criteria:
  1. Given a cancellation, IDB, or a delay meeting the threshold, when called, then it returns eligible_care: True; otherwise eligible_care: False and total_care_eur: 0.0.
  2. Given receipts over a cap, when called, then they are cut to the cap.
  3. Given alcohol items, when called, then they are placed in excluded_items with a reason.
  4. Given non-EUR receipts, when called, then they are converted at the flight month's rate.
  5. Given care already paid, when called, then only the difference is returned.
* Checklist:
  * [x] Alcohol items are excluded.
  * [x] Foreign-currency receipts are converted.
  * [x] Over-cap receipts are cut to the cap.
  * [x] Care already paid is not paid again.

## Ticket 17: validate_bank_details (Step 11)

Checks that the payout bank details are valid before the claim moves to approval and payment. It accepts a valid IBAN or a valid SWIFT/BIC code and blocks missing, empty, or malformed details so payouts never fail silently.

### How bank detail validation works

* IBAN (ISO 13616 mod-97 checksum): strip spaces and hyphens, uppercase, move the first 4 characters to the end, convert letters to numbers (A=10 … Z=35), and check that the number mod 97 equals 1.
* SWIFT/BIC: 8 or 11 characters (4 letters bank code + 2 letters country code + 2 location characters + optional 3 branch characters).
* Invalid or missing details: valid: False, reason_code: "INVALID_BANK_DETAILS" with a clear message.

* Inputs: iban: str, swift: str
* Output: { valid: bool, reason_code: "NONE" | "INVALID_BANK_DETAILS", error: str | None }
* Data Source: Pure logic (no CSV I/O)
* Acceptance Criteria:
  1. Given a valid IBAN or valid SWIFT/BIC, when called, then it returns valid: True, reason_code: "NONE", error: None.
  2. Given an invalid checksum, malformed string, or both empty, when called, then it returns valid: False, reason_code: "INVALID_BANK_DETAILS", and a clear message.
* Checklist:
  * [x] Valid IBAN returns valid: True.
  * [x] Bad IBAN checksum returns INVALID_BANK_DETAILS.
  * [x] Empty iban and swift returns INVALID_BANK_DETAILS.

## Ticket 18: request_human_approval (Step 12, Interrupt)

* Description: Human-in-the-loop safety gate right before submit_decision. Uses a LangGraph interrupt() saved by the checkpointer, so the workflow pauses cleanly, survives process restarts, and waits for a claims officer to approve, edit, or reject before money moves.
* Inputs: claim_id: str, gate_reasons: list[str], proposed_decision: dict
* Output: { decision: "APPROVE" | "EDIT" | "REJECT", edited_payload: dict | None, officer_note: str }
* Data Source: runs/<run>/checkpoints.sqlite (checkpointer)

### When it triggers

A claim pauses for officer review whenever any of these is true (all matching codes are collected into gate_reasons). A refusal with none of them does not pause.

* A1: Total payout is €600 or more (compensation + care).
* A2: The reason is extraordinary circumstances, also when care is still owed.
* A3: The claim was submitted by an intermediary.
* A4: The claim involves a lawyer, court, regulator (apf), or media.

* Acceptance Criteria:
  1. Given any trigger (A1, A2, A3, or A4), when called, then it pauses via interrupt() with claim_id, all matching gate_reasons, and proposed_decision.
  2. Given no trigger, when called, then it approves without pausing.
  3. When resumed with APPROVE, EDIT, or REJECT, then it returns { decision, edited_payload, officer_note }.
  4. A REJECT with a reason becomes a DENY, and a refusal letter is sent.
  5. Contains no side effects before interrupt() and no bare try/except around it.
* Checklist:
  * [x] A1, A2, A3 and A4 are checked and all matching codes are listed.
  * [ ] The pause survives a process restart (shown in submission/restart.md, no test).
  * [x] A refusal with no trigger does not pause.
  * [x] Resumes with APPROVE, EDIT, and REJECT.
  * [ ] No side effects before interrupt().

## Ticket 19: initiate_sepa_payout (Act: Pay)

Executes the SEPA payout using the deterministic idempotency key f"{claim_id}:{passenger_id}:{payout_type}". The amounts and bank details come from the recorded decision and the claim. First call returns status: "INITIATED"; any retry returns status: "DUPLICATE_SKIPPED" without paying twice. Two same-named passengers are never paid twice.

* Inputs: claim_id: str
* Output: { status: "INITIATED" | "DUPLICATE_SKIPPED" | "ERROR", payments: list[dict], error: str | None }
* Data Source: Payment ledger
* Acceptance Criteria:
  1. Given a new payment, when called, then it returns status: "INITIATED" with a deterministic idempotency key.
  2. Given everything already paid, when called again, then it returns status: "DUPLICATE_SKIPPED" without a second payout.
* Checklist:
  * [x] First call returns INITIATED.
  * [x] A second call returns DUPLICATE_SKIPPED.

## Ticket 20: record_compensation_payment (Act: Ledger)

Each payout is recorded strictly in the send_payment ledger, at most 1 row per idempotency_key. compensation_payments.csv and other input files are never changed. This is done inside ticket 19, so there is no separate tool.

* Inputs: none (part of initiate_sepa_payout)
* Output: none
* Data Source: send_payment ledger (append only)
* Acceptance Criteria:
  1. Given a payout, when it is made, then it is written to the ledger once.
  2. Given a retry, the ledger still has at most 1 row per idempotency_key.
  3. No input CSV is changed.
* Checklist:
  * [x] A double call produces exactly 1 row.

## Ticket 21: send_denial_letter (Act: Deny)

Generates and logs the refusal letter for claims where no compensation is payable (nothing, or care only). Includes the reason in plain words, the EU261 Article citation (article_ref), apf regulator escalation details, and customer.relations@tejaswi-air.example when the reason is OPERATED_BY_PARTNER. Kept strictly separate from NEED_INFO letters. English or German only.

* Inputs: claim_id: str, reason_code: str, article_ref: str, partner_claims_email: str | None
* Output: { letter_id: str, status: "SENT" | "ERROR", body: str, error: str | None }
* Data Source: Letter template / outbound log
* Acceptance Criteria:
  1. Given a recorded refusal, when called, then it returns status: "SENT", a letter_id, and a body with the reason, the Article, and apf details.
  2. Given reason_code "OPERATED_BY_PARTNER", the body includes customer.relations@tejaswi-air.example.
  3. Given a NEED_INFO or missing reason_code, when called, then it returns status: "ERROR" instead of sending a refusal letter.
* Checklist:
  * [x] A refusal letter is sent with reason, Article and apf details.
  * [x] The partner letter includes the partner address.
  * [x] NEED_INFO or a missing reason returns ERROR.

## Ticket 22: submit_decision (Record Decision)

Records the finalized claim decision (PAY, CARE_ONLY, DENY, or NEED_INFO) before any payment or letter goes out. Stores the reason, amounts, officer action and evidence, records a claim only once (DUPLICATE_SKIPPED), never marks payouts as paid, and never changes input files.

* Inputs: claim_id: str, outcome: "PAY" | "CARE_ONLY" | "DENY" | "NEED_INFO", reason, passengers_compensated, compensation_eur, care_eur, officer_reviewed, officer_action, evidence, letter
* Output: { recorded: bool, decision_id: str, status: "RECORDED" | "DUPLICATE_SKIPPED" | "ERROR", error: str | None }
* Data Source: runs/<run>/decided/ (append only; never changes input CSVs)
* Acceptance Criteria:
  1. Given a valid finalized decision, when called, then it records it and returns status: "RECORDED".
  2. Given a claim already decided, when called again, then it returns status: "DUPLICATE_SKIPPED".
  3. Given an unknown claim, or figures that differ from the assessment without an officer's edit, when called, then it returns status: "ERROR".
* Checklist:
  * [x] A claim is recorded once.
  * [x] An unknown claim or changed figures return ERROR.

## Ticket 23: send_need_info_letter (Act: NEED_INFO)

Generates and logs the letter asking the claimant for the exact missing item: MISSING_POA (signed POA), BOOKING_NOT_FOUND (corrected PNR and name, never leaking another passenger's real name), or INVALID_BANK_DETAILS (valid IBAN/SWIFT). A claim sent before the journey's last flight has landed gets TOO_EARLY: please file again later, with no officer, decision or payment.

* Inputs: claim_id: str, reason_code: "MISSING_POA" | "BOOKING_NOT_FOUND" | "INVALID_BANK_DETAILS" | "TOO_EARLY", prompt_message: str | None
* Output: { letter_id: str, status: "SENT" | "ERROR", body: str, error: str | None }
* Data Source: Letter template / outbound log
* Acceptance Criteria:
  1. Given MISSING_POA, BOOKING_NOT_FOUND, or INVALID_BANK_DETAILS recorded for the claim, when called, then it returns status: "SENT" with a body asking for that item.
  2. Given a claim that is too early, when called with TOO_EARLY, then it sends a "file again later" letter and nothing else happens.
  3. Given an unrecognized reason_code, when called, then it returns status: "ERROR".
* Checklist:
  * [x] Each reason has its own request.
  * [x] No other passenger's name is leaked.
  * [x] Early claims get a "file again later" letter only.
  * [x] An unknown reason_code returns ERROR.

## Ticket 24: send_approval_letter (Act: Pay)

Tells the claimant the claim is approved: flight, reason in plain words, amounts, last 4 characters of the account, and when the money arrives. Sent only after full payment. English or German.

* Inputs: claim_id: str
* Output: { letter_id, status, body, error }
* Data Source: claim, recorded decision, ledger
* Acceptance Criteria:
  1. Given a paid claim, when called, then it returns status: "SENT".
  2. Given no payment, part payment or a refusal, when called, then it returns status: "ERROR".
* Checklist:
  * [x] Sent for paid claims only.

## Ticket 25: assess_claim (All checks in order)

Runs the checks above in the handbook's order and stops at the first one that settles the claim. It works out the answer but pays and records nothing. Connections on one booking are judged at the final destination. Unclear records go to an officer.

* Inputs: claim_id: str, officer_comp_due: bool
* Output: { status, outcome, reason, passengers_compensated, compensation_eur, care_eur, officer_rules, reasoning, question }
* Data Source: claim file and tickets 2–17
* Acceptance Criteria:
  1. Given a claim the rules can settle, when called, then it returns the outcome, reason and amounts.
  2. Given a journey that is not over, when called, then it returns TOO_EARLY.
  3. Given unclear records or a repeated name, when called, then it returns ASK_OFFICER.
* Checklist:
  * [x] The first failed check decides.
  * [x] Early claims, officer cases and connections.

## Ticket 26: get_claim (Read)

Loads one claim from the inbox by its exact claim ID.

* Inputs: claim_id: str
* Output: the claim, or { error }
* Data Source: claims inbox (read-only)
* Acceptance Criteria:
  1. Given an exact claim ID, when called, then it returns the claim; otherwise an error.
* Checklist:
  * [x] The exact ID loads the claim; variations are not found.

## Ticket 27: find_booking (Read)

Shows a booking with its passengers and flights, by booking code.

* Inputs: pnr: str
* Output: { found, booking, passengers, segments }
* Data Source: reservations database (read-only)
* Acceptance Criteria:
  1. Given a known booking code, when called, then it returns found: true with the booking.
  2. Given an unknown code, when called, then it returns found: false.
* Checklist:
  * [x] A known code is found, whatever its capitals, `-` or `_`.
  * [ ] An unknown code returns found: false.

## Ticket 28: get_flight (Read)

Shows one flight's operations record: planned and actual times, status, operations notes, delay codes and delays in minutes.

* Inputs: flight_no: str, dep_date_local: str
* Output: { found, ... }
* Data Source: operations database (read-only)
* Acceptance Criteria:
  1. Given a flight on record, when called, then it returns found: true with its delays.
  2. Given no record, when called, then it returns found: false.
* Checklist:
  * [x] A flight on record is returned with its delays.
  * [ ] No record returns found: false.

## Ticket 29: Command line scripts

Commands to run claims and to play the officer: start_claim, officer_console, show_claim, run_batch, and a strict test officer.

* Inputs: a claim ID
* Output: text in the terminal; run_batch also writes runs/<run>/decisions.jsonl
* Data Source: claims inbox and run folder
* Acceptance Criteria:
  1. Given a claim waiting for an officer, when the console is called after a restart, then it continues the same claim.
  2. Given the same claim ID, when the strict officer is called, then it gives the same answer every run.
* Checklist:
  * [x] A pause survives a restart.
  * [x] The console takes a yes or no.
  * [x] The strict officer's answers are repeatable.
