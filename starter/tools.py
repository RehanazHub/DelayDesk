"""DelayDesk tools. Three are done as examples; the rest are yours to build.

Rules of thumb (Agent Builder, Class 2 at 56:00 and Class 9 at 1:15:07):
- A tool does ONE job, has a clear name, typed arguments and a docstring the model can act on.
- Tools return facts, not opinions. Arithmetic, dates and lookups belong in code, not in the model's head.
- Return compact JSON-able dicts. Say clearly when nothing was found.
- Tools that MOVE MONEY or SEND LETTERS are the ones a human must be able to stop (Class 17, Class 22).
"""
from __future__ import annotations

import csv
import json
import os
import re
import sqlite3
from datetime import date, datetime, timezone
from typing import TypedDict

from langchain.tools import tool

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA = os.path.join(ROOT, "data")
INBOX = os.environ.get("DELAYDESK_INBOX", os.path.join(DATA, "claims", "inbox"))
ATTACH = os.environ.get("DELAYDESK_ATTACHMENTS", os.path.join(DATA, "claims", "attachments"))


def _db(name: str) -> sqlite3.Connection:
    path = {"ops": "ops/corvia_ops.sqlite", "res": "reservations/corvia_reservations.sqlite", "fin": "finance/corvia_finance.sqlite"}[name]
    con = sqlite3.connect(f"file:{os.path.join(DATA, path)}?mode=ro", uri=True)  # read-only: tools look, they do not change records
    con.row_factory = sqlite3.Row
    return con


# ------------------------------------------------------------------ examples (done)
@tool
def get_claim(claim_id: str) -> dict:
    """Load a claim from the claims inbox: the form fields, the claimant's message and the names of attached files."""
    path = os.path.join(INBOX, f"{claim_id}.json")
    if not os.path.exists(path):
        return {"error": f"No claim {claim_id} in the inbox"}
    return json.load(open(path, encoding="utf-8"))


@tool
def find_booking(pnr: str) -> dict:
    """Look up a booking (PNR) in reservations: booking row, passengers and flight segments.
    Returns {"found": false} when the booking reference does not exist."""
    con = _db("res")
    b = con.execute("select * from bookings where pnr = ?", (pnr.strip().upper(),)).fetchone()
    if b is None:
        return {"found": False, "pnr": pnr}
    pax = [dict(r) for r in con.execute("select pax_no, first_name, last_name, ptc from passengers where pnr = ? order by pax_no", (b["pnr"],))]
    segs = [dict(r) for r in con.execute("select * from segments where pnr = ? order by seg_no", (b["pnr"],))]
    return {"found": True, "booking": dict(b), "passengers": pax, "segments": segs}


def _minutes(start: str | None, end: str | None) -> int | None:
    """Whole minutes from one UTC timestamp to another (None if either is missing)."""
    if not start or not end:
        return None
    a, b = (datetime.fromisoformat(x.replace("Z", "+00:00")) for x in (start, end))
    return round((b - a).total_seconds() / 60)


@tool
def get_flight(flight_no: str, dep_date_local: str) -> dict:
    """Flight operations record for one flight (flight_no like "CVR 131" or "CVR131", local departure date YYYY-MM-DD).

    Returns the schedule, status, aircraft, OCC remarks, delay codes, and the delays already computed in minutes:
    departure_delay_min (off-block vs scheduled departure) and arrival_delay_at_door_min (first door open vs scheduled
    arrival: the arrival time EU261 uses). touchdown_delay_min is included only so you can see why it must NOT be used.
    Returns {"found": false} when there is no ops record (the archive starts in January 2025)."""
    fn = " ".join(flight_no.upper().replace("CVR", "CVR ").split())
    f = _db("ops").execute("select * from flights where flight_no = ? and dep_date_local = ?", (fn, dep_date_local)).fetchone()
    if f is None:
        return {"found": False, "flight_no": fn, "dep_date_local": dep_date_local}
    codes = [dict(r) for r in _db("ops").execute("select iata_code, minutes, remark from delay_codes where flight_id = ? order by seq", (f["flight_id"],))]
    return {"found": True, **{k: f[k] for k in ("flight_id", "flight_no", "dep_date_local", "origin", "destination", "operating_carrier",
                                                "aircraft_reg", "status", "sched_dep_utc", "sched_arr_utc", "off_block_utc",
                                                "first_door_open_utc", "cancel_decided_utc", "remarks")},
            "departure_delay_min": _minutes(f["sched_dep_utc"], f["off_block_utc"]),
            "arrival_delay_at_door_min": _minutes(f["sched_arr_utc"], f["first_door_open_utc"]),
            "touchdown_delay_min": _minutes(f["sched_arr_utc"], f["touchdown_utc"]),
            "delay_codes": codes}


def _clean_name(name: str) -> str:
    """Trim, collapse repeated spaces and ignore case."""
    return " ".join(name.split()).casefold()


def _same_person(typed: str, first: str, last: str) -> bool:
    """Claims Handbook section 10: same last name, and first names start with the same three letters."""
    parts = typed.split(" ")
    return len(parts) == 2 and parts[1] == _clean_name(last) and parts[0][:3] == _clean_name(first)[:3]


@tool
def verify_passenger(pnr: str | None = None, full_name: str | None = None) -> dict:
    """Verify a passenger by booking reference (PNR) and full name ("First Last"). Both are required.

    status "success" returns the matching passengers.csv row. "error", "Reject", "not_found" and "name_mismatch"
    carry an "error" message; "Reject" for a repeated name means the claimant must call the call center."""
    pnr = (pnr or "").strip().upper()
    name = _clean_name(full_name or "")
    if not pnr:
        return {"status": "error", "error": "PNR is required and was not provided."}
    if not name:
        return {"status": "Reject", "error": "Name is required to check further"}
    with open(os.path.join(DATA, "csv", "passengers.csv"), encoding="utf-8", newline="") as fh:
        booking = [r for r in csv.DictReader(fh) if r["pnr"].upper() == pnr]
    if not booking:
        return {"status": "not_found", "error": "No booking found for PNR."}
    matches = [r for r in booking if _clean_name(f"{r['first_name']} {r['last_name']}") == name]
    if not matches:  # no exact full name: fall back to the three-letter rule
        matches = [r for r in booking if _same_person(name, r["first_name"], r["last_name"])]
    if not matches:
        return {"status": "name_mismatch", "error": "PNR does not match the name provided. Please recheck the PNR."}
    if len(matches) > 1:
        return {"status": "Reject", "error": "Call call center for more assistance"}
    return {"status": "success", **matches[0]}


def _clean_flight_no(flight_no: str | None) -> str:
    return " ".join((flight_no or "").upper().replace("CVR", "CVR ").split())


@tool
def verify_flight_operated(flight_no: str | None = None, dep_date_local: str | None = None) -> dict:
    """Check who operated a flight and whether Corvia handles the claim (flight_no like "CVR 131", local date YYYY-MM-DD).
    Take both from the booking (find_booking), not from the claim form, which is often wrong.

    status "success" means Corvia operated it; "deny" carries a "reason" code; "Reject" and "not_found" carry an
    "error". A found flight also returns its route, operating_carrier and flight_status (OPERATED or CANCELLED)."""
    fn = " ".join((flight_no or "").upper().replace("CVR", "CVR ").split())
    date = (dep_date_local or "").strip()
    if not fn or not date:
        return {"status": "Reject", "error": "Flight number and date are required to check further"}
    with open(os.path.join(DATA, "csv", "flights.csv"), encoding="utf-8", newline="") as fh:
        f = next((r for r in csv.DictReader(fh) if r["flight_no"] == fn and r["dep_date_local"] == date), None)
    if f is None:
        return {"status": "not_found", "error": "No flight found for this number and date."}
    flight = {k: f[k] for k in ("flight_no", "dep_date_local", "origin", "destination", "operating_carrier")}
    flight["flight_status"] = f["status"]
    if f["operating_carrier"] == "CVR":
        return {"status": "success", **flight}
    reason = "OPERATED_BY_PARTNER" if f["origin"] == "VIE" else "NOT_IN_SCOPE"
    return {"status": "deny", "reason": reason, **flight}


def _possible_dates(text: str) -> set[str]:
    """Every date (YYYY-MM-DD) the text could mean: none if unreadable, two if day and month could be swapped."""
    text = " ".join(text.replace(",", " ").split())
    if not re.search(r"\d{4}", text):
        text = re.sub(r"^(.+[-/. ].+[-/. ])(\d{2})$", r"\g<1>20\2", text)  # a two-digit year means 20xx
    attempts = []
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        attempts = [(text, "%Y-%m-%d")]
    elif m := re.fullmatch(r"(\d{1,2})[-/. ](\d{1,2})[-/. ](\d{4})", text):
        attempts = [(" ".join(m.groups()), fmt) for fmt in ("%d %m %Y", "%m %d %Y")]
    elif re.search(r"\b\d{4}$", text):
        attempts = [(re.sub(r"[-/.]", " ", text), fmt) for fmt in ("%d %b %Y", "%d %B %Y", "%b %d %Y", "%B %d %Y")]
    found = set()
    for value, fmt in attempts:
        try:
            found.add(datetime.strptime(" ".join(value.split()), fmt).strftime("%Y-%m-%d"))
        except ValueError:
            pass
    return found


@tool
def verify_flight_info_matches_booking(pnr: str | None = None, flight_number: str | None = None, flight_date: str | None = None) -> dict:
    """Pre-check: do the flight number and date on the claim match what this PNR actually booked?
    All three inputs are required. Pass flight_date exactly as the user wrote it; do not reformat it.
    If the message says the date is ambiguous, ask the user which order they meant; never guess.

    status is MATCH, MISMATCH (reason_code FLIGHT_INFO_MISMATCH), NO_BOOKING_FOUND (continue to the next check)
    or ERROR (message names the missing or invalid fields)."""
    def result(status, reason_code="NONE", row=None, message=None):
        return {"status": status, "reason_code": reason_code, "booked_flight_number": row and row["flight_no"],
                "booked_flight_date": row and row["dep_date"], "source_row": row, "message": message}

    pnr = (pnr or "").strip().upper()
    fn = _clean_flight_no(flight_number)
    typed = (flight_date or "").strip()
    dates = _possible_dates(typed)
    bad = [name for name, value in (("pnr", pnr), ("flight_number", fn)) if not value]
    if not dates:
        bad.append("flight_date")
    problems = [f"Missing or invalid: {', '.join(bad)}"] if bad else []
    if len(dates) > 1:
        problems.append(f"flight_date {typed} is ambiguous: is it MM DD YYYY or DD MM YYYY?")
    if problems:
        return result("ERROR", message=". ".join(problems))
    date = dates.pop()
    with open(os.path.join(DATA, "csv", "segments.csv"), encoding="utf-8", newline="") as fh:
        booked = [r for r in csv.DictReader(fh) if r["pnr"] == pnr]
    if not booked:
        return result("NO_BOOKING_FOUND")
    row = next((r for r in booked if r["flight_no"] == fn and r["dep_date"] == date), None)
    if row:
        return result("MATCH", row=row)
    # With two booked flights and neither matching, no single one can be named.
    return result("MISMATCH", "FLIGHT_INFO_MISMATCH", booked[0] if len(booked) == 1 else None, "Please check your flight details")


class TimeLimitResult(TypedDict):
    status: str              # "OK" or "ERROR"
    within_limit: bool       # False on ERROR
    reason_code: str         # "NONE" or "TIME_LIMIT_EXPIRED"
    elapsed_days: int | None
    error: str | None


def _dates_in(text: str) -> set[str]:
    """Like _possible_dates, but also reads a timestamp such as 2026-11-30T18:12:00Z and keeps its UTC date."""
    if not re.match(r"\d{4}-\d{2}-\d{2}[T ]", text):
        return _possible_dates(text)
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError:
        return set()
    return {(stamp.astimezone(timezone.utc) if stamp.tzinfo else stamp).date().isoformat()}


@tool
def check_time_limit(flight_date: str | None = None, received_utc: str | None = None) -> TimeLimitResult:
    """Was the claim filed within 3 years of the flight date? Both inputs are required.
    Take received_utc from the claim; never use today's date. Pass dates exactly as written; do not reformat them.

    status "OK" gives within_limit, reason_code and elapsed_days. status "ERROR" gives an error message;
    if it says a date is ambiguous, ask which order was meant; never guess."""
    def failed(message):
        return TimeLimitResult(status="ERROR", within_limit=False, reason_code="NONE", elapsed_days=None, error=message)

    values, problems = {}, []
    for name, raw in (("flight_date", flight_date), ("received_utc", received_utc)):
        typed = (raw or "").strip()
        found = _dates_in(typed)
        if not found:
            problems.append(f"Missing or invalid: {name}")
        elif len(found) > 1:
            problems.append(f"{name} {typed} is ambiguous: is it MM DD YYYY or DD MM YYYY?")
        else:
            values[name] = date.fromisoformat(found.pop())
    if problems:
        return failed(". ".join(problems))
    flown, received = values["flight_date"], values["received_utc"]
    if received < flown:
        return failed("Flight cannot be claimed before the end of the flight")
    try:
        last_day = flown.replace(year=flown.year + 3)
    except ValueError:  # 29 February: the third year has none, so the limit ends on the 28th
        last_day = date(flown.year + 3, 2, 28)
    within = received <= last_day
    return TimeLimitResult(status="OK", within_limit=within, reason_code="NONE" if within else "TIME_LIMIT_EXPIRED",
                           elapsed_days=(received - flown).days, error=None)


# ------------------------------------------------------------------ yours to build
# Suggested set. Rename, merge or split them as you see fit, but keep the money-moving tools separate.
#
#  read_attachment(file_name)                  receipts, power of attorney, boarding pass text
#  get_delay_causes(flight_id)                 delay codes + remarks, and the previous sector of the same aircraft
#  get_boarding(pnr, pax_no)                   boarding, denied boarding, reaccommodation and notification records
#  check_atfm(locations, start_utc, end_utc)   ATFM regulations from data/external/atfm_regulations.csv
#  get_metar(station, start_utc, end_utc)      weather reports from data/external/metar_archive.csv
#  search_occ_log(date, text)                  the OCC duty log for a day (data/docs/ops/occ_logs)
#  search_policy(query)                        Claims Handbook v5, delay code guide, EU261 texts (beware the superseded v4)
#  great_circle_km(origin, destination)        haversine from the airports table, R = 6371 km
#  check_payment_history(pnr, flight_no)       finance.compensation_payments
#  fx_rate(currency, month)                    finance.fx_rates
#  validate_iban(iban)                         ISO 13616 mod-97 check
#  ask_officer(question)                       pause and ask the Claims Officer (interrupt)        <- human in the loop
#  submit_decision(...)                        the officer gate: approval matrix A1 to A4           <- human in the loop
#  issue_payment(...)                          corvia.services.send_payment, with an idempotency key
#  send_letter(...)                            corvia.services.send_letter


TOOLS = [get_claim, find_booking, get_flight, verify_passenger, verify_flight_operated,
         verify_flight_info_matches_booking,
         check_time_limit]
