"""DelayDesk tools. Three are done as examples; the rest are yours to build.

Rules of thumb (Agent Builder, Class 2 at 56:00 and Class 9 at 1:15:07):
- A tool does ONE job, has a clear name, typed arguments and a docstring the model can act on.
- Tools return facts, not opinions. Arithmetic, dates and lookups belong in code, not in the model's head.
- Return compact JSON-able dicts. Say clearly when nothing was found.
- Tools that MOVE MONEY or SEND LETTERS are the ones a human must be able to stop (Class 17, Class 22).
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime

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


TOOLS = [get_claim, find_booking, get_flight]
