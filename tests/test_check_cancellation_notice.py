import hashlib
import os
from datetime import datetime, timedelta, timezone

import pytest

from starter import tools

DEP = datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc)
ARR = DEP + timedelta(hours=3)
ARGS = {"pnr": "ABC123", "flight_number": "CVR 1", "flight_date": "2026-12-20",
        "sched_dep_utc": DEP.isoformat(), "sched_arr_utc": ARR.isoformat()}


def check(**changes):
    return tools.check_cancellation_notice.invoke({**ARGS, **changes})


@pytest.fixture
def booking(monkeypatch):
    """A made-up cancelled booking, so each boundary can be set exactly."""
    def make(days=10.0, early=0, late=0, replaced=True, refunded=False, notices=None):
        rows = {
            "notifications": notices if notices is not None else
            [{"pnr": "ABC123", "sent_utc": (DEP - timedelta(days=days)).isoformat(), "template": "FLIGHT_CANCELLED_REBOOKED"}],
            "segments": [{"flight_no": "CVR 1", "dep_date": "2026-12-20"}],
            "refunds": [{"pnr": "ABC123"}] if refunded else [],
            "reaccommodation": [{"reason": "CANCELLATION", "orig_flight": "CVR 1", "orig_date": "2026-12-20",
                                 "new_flight": "CVR 3", "new_date": "2026-12-20"}] if replaced else [],
        }
        monkeypatch.setattr(tools, "_csv_rows", lambda name, pnr: rows[name])
        monkeypatch.setattr(tools, "_flight_row", lambda no, day: {
            "off_block_utc": (DEP - timedelta(minutes=early)).isoformat(),
            "first_door_open_utc": (ARR + timedelta(minutes=late)).isoformat()})
        return rows
    return make


@pytest.mark.parametrize("days,early,late,reason", [
    (14, 999, 999, "CANCELLATION_NOTICE_14D"),
    (13.99, 120, 240, "REROUTE_WITHIN_LIMITS"),
    (7, 120, 240, "REROUTE_WITHIN_LIMITS"),
    (10, 121, 240, "NONE"),
    (10, 120, 241, "NONE"),
    (6.99, 60, 119, "REROUTE_WITHIN_LIMITS"),
    (6.99, 61, 119, "NONE"),
    (6.99, 60, 120, "NONE"),
])
def test_tiers_and_boundaries(booking, days, early, late, reason):
    rows = booking(days=days, early=early, late=late)
    result = check()
    assert (result["status"], result["exempt_reason"], result["dep_early_min"], result["arr_late_min"]) == (
        "FOUND", reason, early, late)
    assert result["notice_days"] == round(days, 2) and result["source_row"] == rows["notifications"][0]


@pytest.mark.parametrize("replaced,refunded", [(True, True), (False, True), (False, False)])
def test_refund_or_no_replacement_gives_no_exemption(booking, replaced, refunded):
    booking(replaced=replaced, refunded=refunded)
    result = check()
    assert (result["exempt_reason"], result["took_replacement"], result["refund_taken"]) == ("NONE", replaced, refunded)


def test_earliest_cancellation_notice_is_used_and_schedule_changes_ignored(booking):
    def notice(days, template="FLIGHT_CANCELLED_REBOOKED"):
        return {"pnr": "ABC123", "sent_utc": (DEP - timedelta(days=days)).isoformat(), "template": template}

    first = notice(15)
    booking(notices=[notice(3), first, notice(30, "SCHEDULE_CHANGE_MINOR")])
    result = check()
    assert (result["notice_days"], result["source_row"]) == (15.0, first)


def test_no_notification(booking):
    booking(notices=[])
    result = check()
    assert (result["status"], result["source_row"]) == ("NOT_FOUND", None)
    assert result["error"] == "No cancellation notification found for this booking."


@pytest.mark.parametrize("field", list(ARGS))
@pytest.mark.parametrize("value", ["", "soon"])
def test_bad_input(field, value):
    if value == "soon" and field in ("pnr", "flight_number"):
        pytest.skip("any text is a readable PNR or flight number")
    result = check(**{field: value})
    assert result["status"] == "ERROR" and field in result["error"]


def test_real_cancelled_booking_and_files_unmodified():
    names = ("notifications", "refunds", "reaccommodation", "flights")

    def digests():
        out = []
        for name in names:
            with open(os.path.join(tools.DATA, "csv", f"{name}.csv"), "rb") as fh:
                out.append(hashlib.sha256(fh.read()).hexdigest())
        return out

    before = digests()
    new = next(r for r in tools._csv_rows("reaccommodation", "HPMLUN") if r["reason"] == "CANCELLATION")
    original = tools._flight_row(new["orig_flight"], new["orig_date"])
    result = tools.check_cancellation_notice.invoke({
        "pnr": "HPMLUN", "flight_number": new["orig_flight"], "flight_date": new["orig_date"],
        "sched_dep_utc": original["sched_dep_utc"], "sched_arr_utc": original["sched_arr_utc"]})
    assert result["status"] == "FOUND" and result["took_replacement"]
    print(result)
    assert digests() == before


def test_long_notice_exempts_even_with_a_refund(booking):
    booking(days=20, replaced=False, refunded=True)
    assert check()["exempt_reason"] == "CANCELLATION_NOTICE_14D"


def test_replacement_leaving_later_and_arriving_early(booking):
    booking(days=3, early=-30, late=-10)
    result = check()
    assert (result["dep_early_min"], result["arr_late_min"], result["exempt_reason"]) == (-30, -10, "REROUTE_WITHIN_LIMITS")


@pytest.mark.parametrize("change", [{"reason": "VOLUNTARY_CHANGE"}, {"orig_flight": "CVR 2"}, {"orig_date": "2026-12-21"}])
def test_other_rebookings_are_not_the_replacement(booking, change):
    booking()["reaccommodation"][0].update(change)
    result = check()
    assert (result["took_replacement"], result["exempt_reason"]) == (False, "NONE")


@pytest.mark.parametrize("flight", [None, {"off_block_utc": "", "first_door_open_utc": ""}])
def test_replacement_without_actual_times_is_an_error(booking, monkeypatch, flight):
    booking()
    monkeypatch.setattr(tools, "_flight_row", lambda no, day: flight)
    result = check()
    assert result["status"] == "ERROR" and "CVR 3" in result["error"]


def test_ambiguous_date_is_an_error(booking):
    booking()
    result = check(flight_date="03/09/2026")
    assert result["status"] == "ERROR" and "flight_date" in result["error"]


@pytest.mark.parametrize("change", [{"flight_number": "CVR 9999"}, {"flight_date": "2026-12-21"}])
def test_flight_not_on_the_booking_is_an_error(booking, change):
    booking()
    result = check(**change)
    assert (result["status"], result["source_row"], result["exempt_reason"]) == ("ERROR", None, "NONE")
    assert "has no flight" in result["error"]
