"""The decision record every claim must end with. Your agent's final structured output should match this."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Outcome = Literal["PAY", "CARE_ONLY", "DENY", "NEED_INFO"]
Reason = Literal[
    "ELIGIBLE_DELAY", "ELIGIBLE_CANCELLATION", "ELIGIBLE_DENIED_BOARDING", "REDUCED_50_LONGHAUL_3_4H", "REDUCED_50_REROUTE",
    "NOT_EXTRAORDINARY_TECHNICAL", "NOT_EXTRAORDINARY_OWN_STRIKE", "DELAY_UNDER_3H", "CANCELLATION_NOTICE_14D",
    "REROUTE_WITHIN_LIMITS", "EXTRAORDINARY_WEATHER", "EXTRAORDINARY_ATC", "EXTRAORDINARY_SECURITY", "EXTRAORDINARY_BIRD_STRIKE",
    "EXTRAORDINARY_KNOCK_ON", "VOLUNTARY_DENIED_BOARDING", "DENIED_BOARDING_DOCUMENTS", "NOT_PRESENTED", "NOT_ON_FLIGHT",
    "STAFF_TICKET", "NOT_IN_SCOPE", "OPERATED_BY_PARTNER", "ALREADY_PAID", "TIME_LIMIT_EXPIRED", "SEPARATE_BOOKINGS",
    "MISSING_POA", "BOOKING_NOT_FOUND", "INVALID_BANK_DETAILS",
]


class Decision(BaseModel):
    claim_id: str
    outcome: Outcome
    reason: Reason = Field(description="Primary reason code: the first check in Claims Handbook section 2 that decided the claim")
    passengers_compensated: int = Field(0, description="Number of passengers who receive compensation")
    compensation_eur: float = Field(0.0, description="Total EU261 compensation for the claim, all passengers")
    care_eur: float = Field(0.0, description="Total care reimbursement for the claim")
    officer_reviewed: bool = Field(False, description="True if a Claims Officer signed off (approved, edited or rejected)")
    officer_action: Optional[Literal["approve", "edit", "reject"]] = None
    evidence: list[str] = Field(default_factory=list, description="Short facts you relied on, e.g. 'CVR 131 first door open +290 min'")
    letter: Optional[str] = Field(None, description="The letter sent to the claimant (template from letter_templates.md)")
