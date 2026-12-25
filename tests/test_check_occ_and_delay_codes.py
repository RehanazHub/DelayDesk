import pytest

from starter import tools

FOG = ("LOWW", "2026-12-01T10:50:00Z", "00000KT 0100 FG VV001 NOSIG")
CLEAR = ("LOWW", "2026-12-01T10:50:00Z", "29004KT CAVOK NOSIG")


def check(flight="CVR 1"):
    return tools.check_occ_and_delay_codes.invoke({"flight_number": flight, "flight_date": "2026-12-01"})


@pytest.mark.parametrize("atfm,metars,proven,reason", [
    ([], [FOG], True, "EXTRAORDINARY_WEATHER"),
    ([("LOWW", "W", "2026-12-01T09:30:00Z", "2026-12-01T11:00:00Z")], [], True, "EXTRAORDINARY_WEATHER"),
    ([("LOWW", "C", "2026-12-01T09:30:00Z", "2026-12-01T11:00:00Z")], [CLEAR], False, "NOT_EXTRAORDINARY_TECHNICAL"),
    ([("LOWW", "W", "2026-12-01T14:01:00Z", "2026-12-01T15:00:00Z")], [], False, "NOT_EXTRAORDINARY_TECHNICAL")])
def test_weather_needs_proof(world, atfm, metars, proven, reason):
    world([{"flight_no": "CVR 1"}], [("CVR 1", "71", 180)], atfm, metars)
    assert (check()["ec_proven"], check()["ec_reason"]) == (proven, reason)


def test_atc_is_proven_by_an_en_route_regulation(world):
    world([{"flight_no": "CVR 1"}], [("CVR 1", "82", 180)], [("LFMM", "I", "2026-12-01T09:00:00Z", "2026-12-01T18:00:00Z")])
    assert check()["ec_reason"] == "EXTRAORDINARY_ATC"


def test_occ_note_beats_the_station_code(world):
    world([{"flight_no": "CVR 1", "remarks": "actual cause starter valve"}], [("CVR 1", "71", 180)], metars=[FOG],
          notes={"CVR 1": {"cause": "technical", "quote": "starter valve"}})
    result = check()
    assert (result["primary_code"], result["occ_override"], result["ec_proven"], result["ec_reason"]) == (
        "71", "starter valve", False, "NOT_EXTRAORDINARY_TECHNICAL")


@pytest.mark.parametrize("code,reason", [("41", None), ("98", "NOT_EXTRAORDINARY_OWN_STRIKE"), ("63", None)])
def test_never_extraordinary(world, code, reason):
    world([{"flight_no": "CVR 1"}], [("CVR 1", code, 180)], metars=[FOG])
    assert (check()["ec_proven"], check()["ec_reason"]) == (False, reason)


@pytest.mark.parametrize("code,cause", [("85", "security"), ("51", "bird_strike")])
def test_security_and_birds_need_the_occ(world, code, cause):
    world([{"flight_no": "CVR 1"}], [("CVR 1", code, 180)])
    assert check()["ec_proven"] is False
    world([{"flight_no": "CVR 1", "remarks": "confirmed"}], [("CVR 1", code, 180)], notes={"CVR 1": {"cause": cause}})
    assert check()["ec_reason"] == f"EXTRAORDINARY_{cause.upper()}"


def test_main_cause_is_the_code_with_most_minutes(world):
    world([{"flight_no": "CVR 1"}], [("CVR 1", "71", 20), ("CVR 1", "41", 160)], metars=[FOG])
    assert (check()["primary_code"], check()["ec_proven"]) == ("41", False)


def chain(length, root="71"):
    """CVR 1 is last; each earlier flight of the same aircraft passes the delay on, back to the root cause."""
    flights = [{"flight_no": f"CVR {i + 1}", "sched_dep_utc": f"2026-12-01T{10 - i:02d}:00:00Z"} for i in range(length)]
    codes = [(f"CVR {i + 1}", "93", 180) for i in range(length - 1)] + [(f"CVR {length}", root, 180)]
    return flights, codes


@pytest.mark.parametrize("length,root,proven", [(2, "71", True), (4, "71", True), (5, "71", False), (2, "41", False)])
def test_knock_on_follows_the_aircraft_back_three_flights(world, length, root, proven):
    world(*chain(length, root), atfm=[("LOWW", "W", "2026-12-01T00:00:00Z", "2026-12-01T23:00:00Z")])
    result = check()
    assert (result["ec_proven"], result["ec_reason"] == "EXTRAORDINARY_KNOCK_ON") == (proven, proven)
    assert len(result["previous_sectors_checked"]) == min(length - 1, 3)


def test_unreadable_notes_decide_nothing(world, monkeypatch):
    world([{"flight_no": "CVR 1", "remarks": "x"}], [("CVR 1", "71", 180)])
    monkeypatch.setattr(tools, "_read_occ", lambda fn, text: 1 / 0)
    assert (check()["status"], check()["ec_proven"]) == ("ERROR", False)


def test_window_of_a_cancelled_flight_ends_after_the_schedule(world):
    world([{"flight_no": "CVR 1", "off_block_utc": None}], [("CVR 1", "71", 0)],
          metars=[("LOWW", "2026-12-01T11:01:00Z", "FG")])
    assert check()["ec_proven"] is False


def test_bad_input(world):
    world([{"flight_no": "CVR 1"}], [])
    assert tools.check_occ_and_delay_codes.invoke({"flight_number": "CVR 1"})["status"] == "ERROR"


def test_model_must_answer_with_a_listed_cause():
    with pytest.raises(ValueError):
        tools.OccFinding(cause="atfm en-route ctot (code 81)")
