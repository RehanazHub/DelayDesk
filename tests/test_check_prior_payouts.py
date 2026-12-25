import csv
import hashlib
import json
import os

import pytest

from corvia import services
from starter import tools

FILES = ("compensation_payments", "refunds", "segments")


def rows(name):
    with open(os.path.join(tools.DATA, "csv", f"{name}.csv"), encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def paid_keys():
    return {r["pnr"] for r in rows("compensation_payments")}


def payment(kind, status):
    return next(r for r in rows("compensation_payments") if (r["type"], r["status"]) == (kind, status)
                and sum(x["pnr"] == r["pnr"] for x in rows("compensation_payments")) == 1
                and not any(x["pnr"] == r["pnr"] for x in rows("refunds")))


def check(pnr, flight_number, flight_date):
    return tools.check_prior_payouts.invoke({"pnr": pnr, "flight_number": flight_number, "flight_date": flight_date})


def check_row(r):
    return check(r["pnr"], r["flight_no"], r["flight_date"])


def expected(comp="NONE", refund=False, care=0.0, source=()):
    return {"status": "OK", "prior_eu261_status": comp, "prior_ticket_refund": refund,
            "prior_care_paid_eur": care, "source_rows": list(source), "error": None}


@pytest.fixture(autouse=True)
def ledger(tmp_path, monkeypatch):
    """An empty ledger of our own, so tests never touch runs/."""
    monkeypatch.setattr(services, "run_dir", lambda: str(tmp_path))

    def add(claim_id, kind, amount):
        return services.send_payment(claim_id, "p", kind, amount, {"method": "SEPA"})
    return add


def unpaid_booking():
    seen = paid_keys() | {r["pnr"] for r in rows("refunds")}
    return next(r for r in rows("segments") if r["pnr"] not in seen)


def test_settled_compensation():
    r = payment("EU261_COMP", "SETTLED")
    assert check_row(r) == expected("SETTLED", source=[r])


def test_pending_compensation(monkeypatch):
    r = {**payment("EU261_COMP", "SETTLED"), "status": "PENDING"}  # the data has no pending rows
    real = tools._csv_rows
    monkeypatch.setattr(tools, "_csv_rows", lambda name, pnr: [r] if name == "compensation_payments" else real(name, pnr))
    assert check_row(r) == expected("PENDING", source=[r])


@pytest.mark.parametrize("kind,status", [("EU261_COMP", "RETURNED"), ("GOODWILL", "SETTLED"), ("CARE", "RETURNED")])
def test_payments_that_do_not_count(kind, status):
    assert check_row(payment(kind, status)) == expected()


def test_care_already_paid():
    r = payment("CARE", "SETTLED")
    assert check_row(r) == expected(care=float(r["amount_eur"]), source=[r])


def test_ticket_refund_only():
    refund = next(r for r in rows("refunds") if r["pnr"] not in paid_keys())
    leg = next(r for r in rows("segments") if r["pnr"] == refund["pnr"])
    assert check(leg["pnr"], leg["flight_no"], leg["dep_date"]) == expected(refund=True, source=[refund])


def test_no_records():
    leg = unpaid_booking()
    assert check(leg["pnr"].lower(), leg["flight_no"].replace(" ", ""), leg["dep_date"]) == expected()


def test_our_own_payments_count(tmp_path, monkeypatch, ledger):
    leg = unpaid_booking()
    claim = {"booking_reference": leg["pnr"], "flight_number": leg["flight_no"], "flight_date": leg["dep_date"]}
    (tmp_path / "C1.json").write_text(json.dumps(claim))
    monkeypatch.setattr(tools, "INBOX", str(tmp_path))
    sent = [ledger("C1", "COMPENSATION", 250), ledger("C1", "CARE", 22), ledger("C1", "CARE", 50)]
    assert check(leg["pnr"], leg["flight_no"], leg["dep_date"]) == expected("SETTLED", care=72.0, source=sent)


@pytest.mark.parametrize("claimed_flight,blocks_first,blocks_second", [
    ("CVR 162", True, False),   # the claim names the first flight
    ("CVR 401", False, True),   # the claim names the second flight
    ("CVR 999", True, True),    # names neither: cannot tell, so it counts for both
])
def test_our_payment_on_a_two_flight_booking(tmp_path, monkeypatch, ledger, claimed_flight, blocks_first, blocks_second):
    claim = {"booking_reference": "M6NWG2", "flight_number": claimed_flight, "flight_date": "2026-11-12"}
    (tmp_path / "C1.json").write_text(json.dumps(claim))
    monkeypatch.setattr(tools, "INBOX", str(tmp_path))
    ledger("C1", "COMPENSATION", 600)
    for flight, blocks in (("CVR 162", blocks_first), ("CVR 401", blocks_second)):
        assert check("M6NWG2", flight, "2026-11-12")["prior_eu261_status"] == ("SETTLED" if blocks else "NONE")


def test_pending_care_counts_as_paid(monkeypatch):
    r = {**payment("CARE", "SETTLED"), "status": "PENDING"}  # the data has no pending rows
    real = tools._csv_rows
    monkeypatch.setattr(tools, "_csv_rows", lambda name, pnr: [r] if name == "compensation_payments" else real(name, pnr))
    assert check_row(r) == expected(care=float(r["amount_eur"]), source=[r])


def test_our_payment_for_an_unknown_claim_is_an_error(ledger):
    sent = ledger("CLM-00-00000", "CARE", 10)
    leg = unpaid_booking()
    result = check(leg["pnr"], leg["flight_no"], leg["dep_date"])
    assert result["status"] == "ERROR" and sent["payment_id"] in result["error"]


@pytest.mark.parametrize("field,value", [("pnr", ""), ("flight_number", " "), ("flight_date", "03/09/2026"),
                                         ("flight_date", None)])
def test_bad_input_is_an_error(field, value):
    args = {"pnr": "37NY2V", "flight_number": "CVR 292", "flight_date": "2026-09-03", field: value}
    if value is None:
        del args[field]
    result = tools.check_prior_payouts.invoke(args)
    assert result["status"] == "ERROR" and field in result["error"]


def test_input_files_not_modified():
    def digests():
        out = []
        for name in FILES:
            with open(os.path.join(tools.DATA, "csv", f"{name}.csv"), "rb") as fh:
                out.append(hashlib.sha256(fh.read()).hexdigest())
        return out

    before = digests()
    check_row(payment("CARE", "SETTLED"))
    assert digests() == before
