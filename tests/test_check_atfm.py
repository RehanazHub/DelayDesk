import pytest

from starter import tools


def test_returns_the_exact_rows(world):
    world([{"flight_no": "CVR 1"}], [], [("LFMM", "I", "2026-12-01T09:00:00Z", "2026-12-01T18:00:00Z")])
    result = tools.check_atfm.invoke({"flight_number": "CVR1", "flight_date": "2026-12-01"})
    assert result["has_atfm"] and result["regulations"][0]["location"] == "LFMM"


@pytest.mark.parametrize("args", [{"flight_number": "CVR 9", "flight_date": "2026-12-01"}, {}])
def test_bad_input(world, args):
    world([{"flight_no": "CVR 1"}], [])
    assert tools.check_atfm.invoke(args)["status"] == "ERROR"
