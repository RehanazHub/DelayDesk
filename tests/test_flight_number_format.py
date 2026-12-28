import pytest

from starter.tools import _clean_flight_no


@pytest.mark.parametrize("typed", ["CVR 131", "cvr131", "CVR-131", " cvr-131 ", "CVR--131", "CVR_131"])
def test_hyphen_space_and_case_are_ignored(typed):
    assert _clean_flight_no(typed) == "CVR 131"
