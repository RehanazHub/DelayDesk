from datetime import datetime, timedelta

import pytest

from starter.tools import calculate_flight_delay

ARR = "2026-12-01T10:00:00Z"


def calc(**changes):
    args = {"sched_arr_utc": ARR, "first_door_open_utc": "2026-12-01T13:00:00Z", "is_single_pnr_connection": False,
            **changes}
    return calculate_flight_delay.invoke({k: v for k, v in args.items() if v is not None})


def after(minutes):
    return (datetime.fromisoformat(ARR.replace("Z", "+00:00")) + timedelta(minutes=minutes)).isoformat()


@pytest.mark.parametrize("minutes,bucket", [
    (-15, "UNDER_180"), (0, "UNDER_180"), (179, "UNDER_180"), (180, "EXACTLY_180"), (181, "OVER_180"), (1500, "OVER_180")])
@pytest.mark.parametrize("single", [True, False])
def test_buckets(minutes, bucket, single):
    assert calc(first_door_open_utc=after(minutes), is_single_pnr_connection=single) == {
        "status": "OK", "delay_min": minutes, "bucket": bucket, "error": None}


def test_part_minutes_do_not_round_up_to_three_hours():
    assert calc(first_door_open_utc="2026-12-01T12:59:59Z")["bucket"] == "UNDER_180"


def test_other_time_zone_is_converted():
    assert calc(first_door_open_utc="2026-12-01T14:00:00+01:00")["delay_min"] == 180


@pytest.mark.parametrize("field", ["sched_arr_utc", "first_door_open_utc"])
@pytest.mark.parametrize("value", [None, "", "noon", "2026-12-01", "2026-12-01T25:00:00Z"])
def test_missing_or_invalid_timestamp(field, value):
    result = calc(**{field: value})
    assert (result["status"], result["delay_min"], result["bucket"]) == ("ERROR", None, None)
    assert field in result["error"]


def test_missing_connection_flag():
    result = calc(is_single_pnr_connection=None)
    assert result["status"] == "ERROR" and "is_single_pnr_connection" in result["error"]
