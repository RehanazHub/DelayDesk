import pytest

from starter.tools import validate_bank_details

GOOD = "AT611904300234573201"
OK = {"valid": True, "reason_code": "NONE", "error": None}


def check(**args):
    return validate_bank_details.invoke(args)


@pytest.mark.parametrize("args", [
    {"iban": GOOD}, {"iban": "at61 1904-3002 3457 3201"}, {"swift": "SBININBB"}, {"swift": "sbininbb104"},
    {"iban": GOOD, "swift": "BKAUATWW"}, {"iban": "DE89370400440532013000"}])
def test_valid(args):
    assert check(**args) == OK


@pytest.mark.parametrize("args", [
    {}, {"iban": None, "swift": None}, {"iban": "  ", "swift": ""}, {"iban": "AT611904300234573202"},
    {"iban": "AT61"}, {"iban": "not an iban"}, {"swift": "SBIN"}, {"swift": "12345678"},
    {"iban": "AT611904300234573202", "swift": "BKAUATWW"}, {"iban": GOOD, "swift": "BAD"}])
def test_invalid(args):
    result = check(**args)
    assert (result["valid"], result["reason_code"]) == (False, "INVALID_BANK_DETAILS")
    assert result["error"].startswith("Please check your bank details")
