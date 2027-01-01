"""Pydantic models for everything the model returns. Anything that doesn't validate is rejected."""
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field

IncidentType = Literal["collision", "theft", "flood", "natural_calamity", "fire", "other"]


class ClaimExtraction(BaseModel):
    claimant_name: str = Field(min_length=2)
    policy_number: str = Field(pattern=r"^PV-\d{4}-\d{4}$")
    incident_date: date
    reported_date: date
    incident_type: IncidentType
    amount_claimed_inr: int = Field(gt=0)
    documents: list[str] = []
    summary: str = Field(min_length=10, max_length=400)
    fir_date: Optional[date] = None
    keys_handed_over: Optional[int] = Field(default=None, ge=0, le=2)


class RiskFlag(BaseModel):
    code: str = Field(pattern=r"^[A-Z_]+$")
    severity: Literal["info", "medium", "high"]
    note: str = Field(min_length=5, max_length=300)
    cites: list[str] = Field(min_length=1)


class RuleResult(BaseModel):
    code: str
    passed: bool
    detail: str
    clause: str


class Clause(BaseModel):
    id: str
    title: str
    text: str
    score: float = 0.0
