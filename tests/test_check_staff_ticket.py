import pytest

from starter.tools import check_staff_ticket


@pytest.mark.parametrize("ticket_type,staff,reason", [
    ("STAFF_ID90", True, "STAFF_TICKET"),
    ("staff_id90", True, "STAFF_TICKET"),
    (" Staff_Id90 ", True, "STAFF_TICKET"),
    ("AWARD", False, "NONE"),
    ("REVENUE", False, "NONE"),
])
def test_check_staff_ticket(ticket_type, staff, reason):
    assert check_staff_ticket.invoke({"ticket_type": ticket_type}) == {
        "status": "OK", "is_staff_ticket": staff, "reason_code": reason, "error": None}


@pytest.mark.parametrize("args", [{}, {"ticket_type": ""}, {"ticket_type": "  "}, {"ticket_type": "STAFF"},
                                  {"ticket_type": "STAFF ID90"}])
def test_missing_or_unknown_type_is_an_error(args):
    assert check_staff_ticket.invoke(args) == {
        "status": "ERROR", "is_staff_ticket": False, "reason_code": "NONE",
        "error": "Missing or unknown ticket_type (expected one of REVENUE, AWARD, STAFF_ID90)"}
