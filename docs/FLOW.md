# DelayDesk claim decision flow (Claims Handbook v5.0)

Follows `DelayDesk single flow_Dec23_1.png`. Grey: question or step. Green: money due. Yellow: no compensation, care still possible. Red: denied. Blue: ask claimant for information. Purple: officer.

```mermaid
flowchart TD
    A(["Claim JSON"]) --> M0{"Flight info matches the booking?<br/>Compare with segments.csv, by PNR<br/>No booking found? Continue to step 1"}
    M0 -->|"No"| I0["NEED_INFO<br/>FLIGHT_INFO_MISMATCH<br/>Please check your flight details"]
    M0 -->|"Yes"| S1{"1. Filed within 3 years of the flight date?"}
    S1 -->|"No"| D1["DENY<br/>TIME_LIMIT_EXPIRED"]
    S1 -->|"Yes"| S2{"2. Sent by an intermediary<br/>with no power of attorney?"}
    S2 -->|"Yes"| I2["NEED_INFO<br/>MISSING_POA"]
    S2 -->|"No"| S3{"3. PNR and name match?<br/>Exact full name first, else<br/>last name + first 3 letters of first name"}
    S3 -->|"No"| I3["NEED_INFO<br/>BOOKING_NOT_FOUND"]
    S3 -->|"Yes"| S4{"4. Staff ticket?"}
    S4 -->|"Yes"| D4["DENY<br/>STAFF_TICKET"]
    S4 -->|"No"| S5{"5. Already paid?<br/>A SETTLED EU261_COMP payment exists<br/>for this booking and flight"}
    S5 -->|"Yes"| D5["DENY<br/>ALREADY_PAID"]
    S5 -->|"No"| S6{"6. Did Corvia operate the flight?"}
    S6 -->|"No"| D6["DENY<br/>OPERATED_BY_PARTNER (from the EU)<br/>NOT_IN_SCOPE (into the EU)"]
    S6 -->|"Yes"| S7{"7-8. What happened?<br/>Flight status, then boarding record"}

    S7 -->|"Cancelled"| N{"How much notice?<br/>From our FIRST cancellation message"}
    S7 -->|"Boarded"| AD{"Arrival delay?<br/>First door open minus scheduled arrival<br/>at the final destination"}
    S7 -->|"Denied: INVOLUNTARY"| DB["Compensation is due<br/>ELIGIBLE_DENIED_BOARDING"]
    S7 -->|"Anything else"| D7["DENY<br/>NOT_ON_FLIGHT<br/>VOLUNTARY_DENIED_BOARDING<br/>DENIED_BOARDING_DOCUMENTS<br/>NOT_PRESENTED"]

    N -->|"14 days or more"| Y1["No compensation<br/>CANCELLATION_NOTICE_14D"]
    N -->|"Under 14 days"| R{"Took a replacement flight?<br/>(refund = No)"}
    R -->|"Yes"| CT{"Close to original times?<br/>7 to 13 days: left up to 2h early AND arrived up to 4h late<br/>Under 7 days: left up to 1h early AND arrived less than 2h late"}
    R -->|"No"| S9
    CT -->|"Yes"| Y2["No compensation<br/>REROUTE_WITHIN_LIMITS"]
    CT -->|"No: compensation may be due"| S9

    AD -->|"Under 180 min"| Y3["No compensation<br/>DELAY_UNDER_3H"]
    AD -->|"Exactly 180 min"| ASK["ask_officer<br/>interrupt()"]
    AD -->|"Over 180 min"| S9
    ASK -->|"Officer: not due"| Y3
    ASK -->|"Officer: due"| S9

    S9{"9. Extraordinary cause, PROVEN?<br/>Delay codes, OCC, ATFM, METAR, previous flights"}
    S9 -->|"Yes"| Y4["No compensation<br/>EXTRAORDINARY_*<br/>(triggers officer rule A2)"]
    S9 -->|"No"| S10["10. Compensation<br/>EUR 250 / 400 / 600 by distance<br/>50% cut: long-haul 3 to 4h delay,<br/>or rerouted within 2h / 3h / 4h"]
    DB -->|"Skip the cause check"| S10

    S10 --> CARE["Add care: meals, hotel, transport (receipts needed)<br/>Cancelled or involuntary denied boarding: always owed<br/>Delay: only if DEPARTURE was 2h / 3h / 4h late<br/>SETTLED CARE already paid for this passenger and flight: no care"]
    Y1 --> CARE
    Y2 --> CARE
    Y3 --> CARE
    Y4 --> CARE

    CARE --> P{"What is payable?"}
    P -->|"Nothing"| DN["DENY<br/>Nothing to pay"]
    P -->|"Something"| PC["PAY or CARE_ONLY<br/>PAY: compensation. CARE_ONLY: care costs only."]
    PC --> S11{"11. Payout details valid?"}
    S11 -->|"No"| I11["NEED_INFO<br/>INVALID_BANK_DETAILS"]
    S11 -->|"Yes"| S12{"12. Any officer rule?<br/>A1: total is EUR 600 or more<br/>A2: extraordinary circumstances<br/>A3: sent by an intermediary<br/>A4: lawyer, court, regulator or media"}

    D1 --> S12
    D4 --> S12
    D5 --> S12
    D6 --> S12
    D7 --> S12
    DN --> S12

    S12 -->|"Yes"| OFF["Officer decides<br/>interrupt(), saved in SQLite"]
    S12 -->|"No"| REC["Record the decision<br/>submit_decision"]
    REC --> ACT["Act<br/>Pay: send_payment with idempotency key, letter<br/>Deny: refusal letter with apf details"]
    OFF -->|"Approve or edit"| REC
    OFF -->|"Reject"| NA["Do not act<br/>Next step is not in the handbook"]

    I0 --> RECI["Record the decision<br/>submit_decision"]
    I2 --> RECI
    I3 --> RECI
    I11 --> RECI

    NOTE["Note: missed connections<br/>Same PNR: measure the replacement flight to the final destination<br/>Separate bookings: judge the first booking alone (SEPARATE_BOOKINGS)"]

    classDef money fill:#dcf3e3,stroke:#2f7d4f
    classDef nocomp fill:#fdefc8,stroke:#a37100
    classDef deny fill:#fbe0dd,stroke:#b03a32
    classDef info fill:#ddebfa,stroke:#2f6cb0
    classDef officer fill:#e8e2fa,stroke:#6a4bb5
    class DB,S10,PC,ACT money
    class Y1,Y2,Y3,Y4 nocomp
    class D1,D4,D5,D6,D7,DN deny
    class I0,I2,I3,I11 info
    class ASK,OFF,NA officer
```

## In plain words

1. **Details right?** The flight on the form is compared with the booking.
2. **Too old?** Claims for flights more than 3 years ago are refused.
3. **Allowed to claim?** Someone claiming for another person needs signed permission.
4. **Real passenger?** The booking code and name must match.
5. **Staff ticket?** It gets nothing.
6. **Paid already?** Compensation is never paid twice.
7. **Our flight?** A partner airline's flight is not paid by us.
8. **What happened?** Cancelled, delayed or refused a seat. Never checking in, volunteering, missing documents or arriving late at the gate get nothing.
9. **Cancelled:** no cash with 14 days' warning, or with a replacement flight close enough to the original times.
10. **Delayed:** under 3 hours, no cash. Exactly 3 hours, a person decides.
11. **Our fault?** No cash if an extraordinary cause is proven.
12. **How much?** EUR 250, 400 or 600 by distance, sometimes half.
13. **Care:** meals, hotel and transport can be owed even without cash compensation. No care if care was already paid for that passenger and flight.
14. **Bank details:** they must be valid.
15. **Human check:** needed when any of rules A1 to A4 applies.
16. **Act:** pay once and send a letter, or send a refusal.

## Open points against the handbook and code

- **First box (kept on purpose):** handbook section 10 says the booking decides the flight when the form is wrong. `FLIGHT_INFO_MISMATCH` still needs adding to `corvia/schema.py` before it can be recorded.
