"""get_flight must work for every flight, including a cancelled one that never left."""
from starter import tools


def _cancelled_flight():
    row = tools._db("ops").execute(
        "select flight_no, dep_date_local from flights where status = 'CANCELLED' limit 1").fetchone()
    return row["flight_no"], row["dep_date_local"]


def test_cancelled_flight_has_no_delays_and_does_not_crash():
    number, day = _cancelled_flight()
    result = tools.get_flight.invoke({"flight_no": number, "dep_date_local": day})
    assert result["found"] is True
    assert result["departure_delay_min"] is None and result["arrival_delay_at_door_min"] is None


def test_a_late_flight_shows_a_positive_delay():
    row = tools._db("ops").execute(
        "select flight_no, dep_date_local from flights "
        "where first_door_open_utc > sched_arr_utc and status != 'CANCELLED' limit 1").fetchone()
    result = tools.get_flight.invoke({"flight_no": row["flight_no"], "dep_date_local": row["dep_date_local"]})
    assert result["arrival_delay_at_door_min"] > 0
