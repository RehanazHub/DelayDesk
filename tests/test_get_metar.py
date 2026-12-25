import pytest

from starter import tools

@pytest.mark.parametrize("raw,bad", [
    ("FG", True), ("BCFG", True), ("-SN", True), ("SHSN", True), ("+TSRA", True), ("VCTS", True), ("-FZRASN", True),
    ("-RA BR", False), ("CAVOK", False), ("FEW030CB", False), ("R29/0150N", False), ("CAVOK TEMPO TSRA", False)])
def test_adverse_weather_words(raw, bad):
    assert tools._adverse(f"LOWW 010000Z 00000KT {raw}") is bad


def test_returns_only_the_adverse_reports(world):
    world([{"flight_no": "CVR 1"}], [], metars=[("LOWW", "2026-12-01T10:50:00Z", "00000KT 0100 FG VV001 NOSIG"),
                                                ("LOWW", "2026-12-01T10:20:00Z", "29004KT CAVOK NOSIG")])
    result = tools.get_metar.invoke({"airport_icao": "vie", "sched_dep_utc": "2026-12-01T10:00:00Z"})
    assert (result["has_adverse_weather"], len(result["observations"]), result["reports_checked"]) == (True, 1, 2)


@pytest.mark.parametrize("args", [{"airport_icao": "ZZZZ", "sched_dep_utc": "2026-12-01T10:00:00Z"},
                                  {"airport_icao": "VIE", "sched_dep_utc": "soon"}])
def test_bad_input(world, args):
    world([{"flight_no": "CVR 1"}], [])
    assert tools.get_metar.invoke(args)["status"] == "ERROR"
