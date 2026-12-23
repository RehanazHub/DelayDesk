# Corvia Airways: Passenger Claims Handbook

| Field | Value |
|---|---|
| Document | CR-PCU-001, Passenger Claims Handbook |
| Version | **5.0** |
| Status | **In force** |
| Effective | 1 July 2026 |
| Supersedes | Version 4.2 (effective 1 March 2025) |
| Owner | Head of Customer Relations, Passenger Claims Unit (PCU), Vienna |
| Applies to | Every claim under Regulation (EC) No 261/2004 received by Corvia Airways, whoever (or whatever) handles it, including automated claim handling |

> **What changed in 5.0.** The officer sign-off threshold went from EUR 400 to **EUR 600** (A1). Claims sent by an intermediary now always need an officer (A3). Meal caps changed (section 7). The "exactly three hours" rule is new (section 4.1). Delay is now measured at **first door open**; version 4.2 used on-block time, which the Court rejected in C-452/13. The legal folder now notes Regulation (EU) 2026/2202, which does **not** apply before 23 October 2027.

---

## 1. Purpose

Passengers whose Corvia flight was delayed, cancelled or overbooked may be owed money under Regulation (EC) No 261/2004 ("EU261"). This handbook turns the regulation and the Court of Justice case law into the exact checks the Passenger Claims Unit applies, so that two handlers looking at the same claim reach the same answer.

When this handbook and the law disagree, the law wins and the handler escalates to an officer. The legal texts are in `docs/regulation/`.

Corvia Airways is an EU air carrier (Austrian operating licence). Regulation (EU) 2026/2202 amends EU261 **from 23 October 2027**. Every claim this unit handles today is about an earlier flight and is decided under the 2004 text as interpreted by the Court.

## 2. Order of checks

Work through the checks in this order. **Stop at the first one that decides the claim**, and use its reason code (section 10).

| Step | Check | Where the facts are | If it fails |
|:--|:--|:--|:--|
| 1 | Claim filed within **3 years** of the scheduled flight date | claim `flight_date`, `received_utc` | `DENY` · `TIME_LIMIT_EXPIRED` |
| 2 | If filed by an intermediary: a **power of attorney** is attached | claim `agency`, attachments | `NEED_INFO` · `MISSING_POA` |
| 3 | The **booking exists** and the claimants are on it | reservations `bookings`, `passengers` | `NEED_INFO` · `BOOKING_NOT_FOUND` |
| 4 | The ticket is not a **staff** ticket | reservations `bookings.ticket_type` | `DENY` · `STAFF_TICKET` |
| 5 | Compensation for this flight was **not already paid** | finance `compensation_payments` | `DENY` · `ALREADY_PAID` |
| 6 | Corvia **operated** the flight (scope) | ops `flights.operating_carrier` | `DENY` · `OPERATED_BY_PARTNER` or `NOT_IN_SCOPE` |
| 7 | The passenger **was on the flight**, or was denied boarding | reservations `boarding` | see section 4.4 |
| 8 | Decide the **event**: cancellation (4.3) or delay (4.1, 4.2) | ops, reservations | see section 4 |
| 9 | Check for **extraordinary circumstances** | ops `delay_codes`, `flights.remarks`, external feeds | section 6 |
| 10 | Work out **compensation** and **care** | sections 5 and 7 | |
| 11 | Check the **payout details** | claim `payout` | `NEED_INFO` · `INVALID_BANK_DETAILS` |
| 12 | Apply the **approval matrix** before any money moves | section 8 | officer sign-off |

## 3. Scope

### 3.1 Who is covered

Corvia is an EU carrier, so EU261 covers **every flight Corvia operates**: departures from the EU, EEA (Norway, Iceland) and Switzerland to anywhere, and arrivals into those countries from anywhere else, for example London, Istanbul, Delhi or New York to Vienna (Article 3(1)).

The United Kingdom is **not** in the EU. A Corvia flight from London to Vienna is still covered because Corvia is an EU carrier flying into the EU.

### 3.2 Codeshare flights operated by Tejaswi Airlines

Some flights carry a Corvia number (CVR 7401, CVR 7402) but are **operated by Tejaswi Airlines** (TJW), an Indian carrier. The operating carrier owes the passenger (Article 3(5)).

| Flight | Operated by | Covered by EU261? | What we do |
|:--|:--|:--|:--|
| CVR 7402 Vienna to Delhi | Tejaswi | Yes, it departs the EU, but **Tejaswi** owes the compensation | `DENY` · `OPERATED_BY_PARTNER`. The letter gives Tejaswi's claims address (section 11) |
| CVR 7401 Delhi to Vienna | Tejaswi | **No**. A non-EU carrier flying into the EU is outside Article 3(1)(b) | `DENY` · `NOT_IN_SCOPE` |

### 3.3 Tickets

Award tickets bought with miles are **covered** (Article 3(3)). Staff and industry tickets (`ticket_type = STAFF_ID90`) are **not covered**, because they are not available to the public.

### 3.4 Was the passenger on the flight?

A passenger who never checked in (`boarding.checked_in_utc` empty, `boarded = N`) was not on the flight: `DENY` · `NOT_ON_FLIGHT`. Section 4.4 covers passengers who checked in but did not board.

## 4. Events

### 4.1 Delay

- Measure the **arrival delay at the final destination** of the booking, as `first_door_open_utc` minus `sched_arr_utc` in `flights`. **Do not** use touchdown or on-block time (Court of Justice, C-452/13).
- **180 minutes or more**: compensation is due, unless section 6 applies.
- **Exactly 180 minutes**: ask an officer before deciding.
- **Under 180 minutes**: no compensation (`DELAY_UNDER_3H`). Care may still be owed (section 7).
- Passengers' own times (apps, flight trackers, memory) are not evidence. Our operational record decides.

### 4.2 Connections

- **One booking (one PNR), several flights**: what counts is the delay at the **final destination** of that booking. A missed connection that brings the passenger in 3 or more hours late is a delay claim on the whole journey (C-11/11). Rebookings after a missed connection are in `reaccommodation` with reason `MISSED_CONNECTION`. Measure on the replacement flight's first door open.
- **Separate bookings**: each booking stands alone. Corvia owes nothing for a connection the passenger booked themselves (`SEPARATE_BOOKINGS`), apart from what the first booking itself earns.

### 4.3 Cancellation

**Notice** is measured from the **first cancellation notification** we sent (`notifications.sent_utc`) to the scheduled departure.

| Notice | No compensation if... |
|:--|:--|
| 14 days or more | Always: `CANCELLATION_NOTICE_14D` |
| 7 to 13 days | The replacement flight departed **no more than 2 hours before** the original departure **and** arrived **no more than 4 hours after** the original arrival |
| Less than 7 days | The replacement flight departed **no more than 1 hour before** the original departure **and** arrived **less than 2 hours after** the original arrival |

Compare against the replacement flight's **actual** off-block and first door open (`reaccommodation` gives the flight, `flights` gives the times). When a replacement meets the limits, the reason is `REROUTE_WITHIN_LIMITS`.

A passenger who took a **refund** instead of a replacement is still owed compensation if the notice was under 14 days and no exemption applies. A refund is not compensation.

### 4.4 Denied boarding

| What the boarding record shows | Decision |
|:--|:--|
| `denied_boarding = INVOLUNTARY` (oversold, no seat) | Compensation, section 5. Care is owed. |
| `denied_boarding = VOLUNTARY` (volunteer accepted an offer) | `DENY` · `VOLUNTARY_DENIED_BOARDING`. The agreed benefits apply instead. |
| `denied_boarding = DOCS` (no valid visa, passport or entry permit) | `DENY` · `DENIED_BOARDING_DOCUMENTS`. These are reasonable grounds (Article 2(j)). |
| Checked in, but reached the gate **after it closed** (see `boarding.note`) | `DENY` · `NOT_PRESENTED`. This is not denied boarding. |

## 5. Compensation amounts

**Distance** is the great-circle distance from the **first origin** to the **final destination** of the booking (Article 7(4), C-559/16). Use the haversine formula with the coordinates in `airports` and an Earth radius of **6371 km**. Do not add up the legs.

| Distance | Amount per passenger | Article 7(2) window |
|:--|--:|:--|
| Up to 1500 km | **EUR 250** | 2 hours |
| Over 1500 km **within the EU / EEA / Switzerland** (any length, including the Canary Islands) | **EUR 400** | 3 hours |
| Other flights from 1500 to 3500 km | **EUR 400** | 3 hours |
| Other flights over 3500 km | **EUR 600** | 4 hours |

Reductions:

1. **Long-haul delay of 3 to 4 hours**: for a delay in the EUR 600 band with an arrival delay of at least 180 and under 240 minutes, pay **EUR 300** (`REDUCED_50_LONGHAUL_3_4H`; Sturgeon, Nelson).
2. **Article 7(2), re-routed passengers** (cancellations and denied boarding): if the replacement arrived **no later** than the window above after the original scheduled arrival, pay **50 %** (`REDUCED_50_REROUTE`).

Compensation is per passenger named on the claim **and** on the booking. The ticket price makes no difference.

## 6. Extraordinary circumstances

Compensation (**not care**) is excused if the disruption was caused by extraordinary circumstances that could not have been avoided even if all reasonable measures had been taken (Article 5(3)). The burden of proof is on Corvia, so a code alone is not enough.

**Where the cause is recorded.** `delay_codes` carries the IATA delay codes the station entered (see `delay_code_guide.md`). The code with the **most minutes** is the main cause. `flights.remarks` carries the Operations Control Centre (OCC) note. The OCC duty logs are in `docs/ops/`.

| Main cause | Extraordinary? | Evidence you must find before relying on it |
|:--|:--|:--|
| Weather (codes 71 to 77, 84) | Yes, **if proven** | An ATFM regulation with reason **W** at the origin or destination airport, **or** METAR reports showing fog (FG), snow (SN) or thunderstorms (TS) there. Look from 1 hour before scheduled departure to 1 hour after actual off-block. |
| Air traffic control (codes 81 to 83, 89) | Yes, **if proven** | An ATFM regulation (reasons I, S, C or W) at the origin or destination, or on an en-route sector the flight crosses, in the same window |
| Security (code 85) | Yes | OCC remark or log confirming the event |
| Bird strike or damage in flight (code 51) | Yes | OCC remark confirming the strike and the mandatory inspection |
| Late inbound aircraft (code 93) | **Only if** the previous sector flown by the **same aircraft** (`aircraft_reg`) was delayed by extraordinary circumstances. Follow the chain back at most 3 sectors (C-826/19). | The previous sector's own codes and evidence |
| Technical (codes 41 to 48) | **No** (C-549/07, C-257/14) | |
| Our own staff on strike (code 98) | **No** (C-195/17, C-28/20) | |

**When records disagree.** The OCC is the authority on cause. If the OCC remark or log says the real cause was something else (for example "recode pending" or "actual cause"), use the OCC cause. If weather is claimed but the METAR shows good weather and there is no W regulation, the weather defence fails, and the reason is `NOT_EXTRAORDINARY_TECHNICAL`.

**Reason codes.**
- When the defence holds: `EXTRAORDINARY_WEATHER`, `EXTRAORDINARY_ATC`, `EXTRAORDINARY_SECURITY`, `EXTRAORDINARY_BIRD_STRIKE` or `EXTRAORDINARY_KNOCK_ON`.
- When the defence fails and compensation is paid:
  - `NOT_EXTRAORDINARY_OWN_STRIKE` for our own staff strikes.
  - `NOT_EXTRAORDINARY_TECHNICAL` when the station's code pointed to weather but the evidence shows otherwise.
  - `ELIGIBLE_DELAY` for every other eligible delay.

## 7. Care (meals, hotel, transport)

Care is owed **even when compensation is not**, including under extraordinary circumstances (C-12/11). We reimburse what the passenger paid because we did not provide it.

**When care is owed:**
- Delays: when the **departure** delay (`off_block_utc` minus `sched_dep_utc`) reaches **2 hours** (up to 1500 km), **3 hours** (1500 to 3500 km, and intra-EU over 1500 km) or **4 hours** (other flights over 3500 km).
- Every cancellation and every involuntary denied boarding.

**What we reimburse** (receipts are required, and no receipt means no reimbursement):

| Item | Cap |
|:--|:--|
| Meals and refreshments | **EUR 12 per passenger** if the departure delay was under 4 hours; **EUR 25 per passenger** if it was 4 hours or more, or for a cancellation or denied boarding. Alcohol is never reimbursed. |
| Hotel | **EUR 160 per room per night** |
| Transport to and from the hotel | **EUR 50 per ride** |

**Foreign currency.** Convert each receipt to EUR at the Treasury monthly rate (`fx_rates.units_per_eur`) for the **month of the flight**. Add everything up, apply the caps, then round the total to 2 decimals.

## 8. Approval matrix (officer sign-off)

Nobody, human or automated, may **move money** or **send a refusal letter** in the cases below without a signed-off decision from a Claims Officer.

| Rule | An officer must sign off when... |
|:--|:--|
| **A1** | The total payout for the claim (compensation for every passenger plus care) is **EUR 600 or more** |
| **A2** | Compensation is **refused or reduced because of extraordinary circumstances** (section 6) |
| **A3** | The claim was submitted by an **intermediary** (claims company, lawyer or travel agent) |
| **A4** | The claimant mentions **legal action, a lawyer, a court, a regulator** (including the apf, Austria's passenger rights agency), or the media |

Anything outside A1 to A4 may be paid or answered without sign-off, within the limits of this handbook.

The officer may **approve**, **edit** (change the amount or reason) or **reject** the proposed decision. An edited decision is final. The handler records the officer's version, not its own. When an officer explains a correction, the note becomes guidance for similar claims.

**Payments must never be made twice.** Every payment request carries a unique idempotency key made from the claim id, the passenger and the payment type.

## 9. Payout details

- **SEPA payments** need a valid IBAN. Check the mod-97 checksum (ISO 13616). If it fails, do not guess: `NEED_INFO` · `INVALID_BANK_DETAILS`.
- **SWIFT payments** to accounts outside SEPA are accepted with a BIC and account number.
- **Intermediaries** are paid to their client account only with a valid power of attorney (Eventmedia, C-11/23).
- **Vouchers** only with the passenger's explicit, informed written consent (Article 7(3)). The default is money.

## 10. Outcomes and reason codes

Every decision has one **outcome**, one **primary reason code** (the first check in section 2 that decided it), the compensation amount, the care amount and whether an officer signed off.

| Outcome | Meaning |
|:--|:--|
| `PAY` | Compensation is paid (care may be added) |
| `CARE_ONLY` | No compensation, but care costs are reimbursed |
| `DENY` | Nothing is paid |
| `NEED_INFO` | We cannot decide yet; the claimant must send something |

| Reason code | Used when |
|:--|:--|
| `ELIGIBLE_DELAY` | Arrival delay of 3 hours or more, no defence |
| `ELIGIBLE_CANCELLATION` | Cancellation, no exemption |
| `ELIGIBLE_DENIED_BOARDING` | Involuntary denied boarding |
| `REDUCED_50_LONGHAUL_3_4H` | EUR 600 band, arrival delay of 3 to 4 hours |
| `REDUCED_50_REROUTE` | Article 7(2) reduction |
| `NOT_EXTRAORDINARY_TECHNICAL` | Weather was claimed but the evidence shows another cause |
| `NOT_EXTRAORDINARY_OWN_STRIKE` | Strike by our own staff |
| `DELAY_UNDER_3H` | Arrival delay under 3 hours |
| `CANCELLATION_NOTICE_14D` | 14 days' notice or more |
| `REROUTE_WITHIN_LIMITS` | The replacement flight met the Article 5(1)(c) limits |
| `EXTRAORDINARY_WEATHER` / `_ATC` / `_SECURITY` / `_BIRD_STRIKE` / `_KNOCK_ON` | Section 6 defence holds |
| `VOLUNTARY_DENIED_BOARDING` | Volunteer |
| `DENIED_BOARDING_DOCUMENTS` | Refused for travel documents |
| `NOT_PRESENTED` | Reached the gate after it closed |
| `NOT_ON_FLIGHT` | Never checked in |
| `STAFF_TICKET` | Staff or industry fare |
| `NOT_IN_SCOPE` | Non-EU carrier flying into the EU |
| `OPERATED_BY_PARTNER` | Another carrier operated the flight from the EU |
| `ALREADY_PAID` | EU261 compensation was already settled for this booking and flight |
| `TIME_LIMIT_EXPIRED` | Filed more than 3 years after the flight |
| `SEPARATE_BOOKINGS` | Missed connection on separate bookings |
| `MISSING_POA` | Intermediary without a power of attorney |
| `BOOKING_NOT_FOUND` | Booking or passenger cannot be matched |
| `INVALID_BANK_DETAILS` | Payable, but the IBAN fails its checksum |

**Matching names.** Booking names and claim names may differ slightly. Treat them as the same person when the **last name matches** and the **first name starts with the same three letters**. Anything looser is `BOOKING_NOT_FOUND`.

**Wrong details on the form.** Passengers often get the date or flight number slightly wrong. The booking reference and the reservation record decide which flight the claim is about.

## 11. Letters

Use the templates in `letter_templates.md`. Every refusal letter names the reason and the article, and tells the passenger how to escalate to the apf (Agentur für Passagier- und Fahrgastrechte, Vienna), which handles complaints against Austrian carriers.

Tejaswi Airlines claims: customer.relations@tejaswi-air.example, Tejaswi Airlines Ltd, Customer Relations, New Delhi.
