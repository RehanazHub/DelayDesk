from math import degrees

import pytest

from starter.tools import calculate_compensation

ORIGIN = (0.0, 0.0)


def calc(km, **changes):
    args = {"origin_coords": ORIGIN, "dest_coords": (0.0, degrees(km / 6371)), "intra_eu": False,
            "passenger_count": 1, **changes}
    return calculate_compensation.invoke(args)


@pytest.mark.parametrize("km,intra_eu,amount", [
    (500, False, 250), (1499.9, True, 250), (1500.1, False, 400), (1500.1, True, 400),
    (3499.9, False, 400), (3500.1, False, 600), (5000, True, 400)])
def test_bands(km, intra_eu, amount):
    result = calc(km, intra_eu=intra_eu)
    assert (result["per_passenger_eur"], result["total_comp_eur"], result["reduction_applied"]) == (amount, amount, False)


@pytest.mark.parametrize("delay,amount", [(179, 600), (180, 300), (239, 300), (240, 600), (None, 600)])
def test_long_haul_reduction(delay, amount):
    assert calc(5000, delay_min=delay)["per_passenger_eur"] == amount


@pytest.mark.parametrize("km,amount", [(500, 250), (2000, 400)])
def test_delay_does_not_reduce_shorter_flights(km, amount):
    assert calc(km, delay_min=200)["per_passenger_eur"] == amount


@pytest.mark.parametrize("km,amount", [(500, 125), (2000, 200), (5000, 300)])
def test_reroute_reduction(km, amount):
    result = calc(km, reroute_art7_2_reduction=True, delay_min=200)  # halved once, never twice
    assert (result["per_passenger_eur"], result["reduction_applied"]) == (amount, True)


def test_several_passengers():
    assert calc(5000, passenger_count=3)["total_comp_eur"] == 1800


def test_real_route_vienna_to_dubai():
    result = calculate_compensation.invoke({"origin_coords": (48.1103, 16.5697), "dest_coords": (25.2532, 55.3657),
                                            "intra_eu": False, "passenger_count": 1})
    assert 4200 < result["distance_km"] < 4300 and result["total_comp_eur"] == 600


@pytest.mark.parametrize("field,value", [("origin_coords", None), ("dest_coords", (91.0, 0.0)),
                                         ("intra_eu", None), ("passenger_count", 0)])
def test_bad_input(field, value):
    result = calc(500, **{field: value})
    assert (result["status"], result["total_comp_eur"]) == ("ERROR", 0) and field in result["error"]


@pytest.mark.parametrize("origin,destination,amount", [("VIE", "FRA", 250), ("vie", " dxb ", 600)])
def test_airport_codes(origin, destination, amount):
    result = calculate_compensation.invoke({"origin": origin, "destination": destination, "passenger_count": 1})
    assert (result["status"], result["total_comp_eur"]) == ("OK", amount)


def test_unknown_airport_code():
    result = calculate_compensation.invoke({"origin": "VIE", "destination": "ZZZ", "passenger_count": 1})
    assert result["status"] == "ERROR" and "destination" in result["error"]
