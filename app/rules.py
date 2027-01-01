"""Deterministic checks. Code, not the model, decides what the policy allows."""
from datetime import date, timedelta

from .policy import policy
from .schemas import ClaimExtraction, RuleResult

REQUIRED_DOCS = {"driving licence", "registration certificate"}


def run_rules(x: ClaimExtraction) -> list[RuleResult]:
    p = policy()
    start, end = date.fromisoformat(p["policy_start"]), date.fromisoformat(p["policy_end"])
    out = [
        RuleResult(code="IN_POLICY_PERIOD", clause="C1", passed=start <= x.incident_date <= end,
                   detail=f"Incident {x.incident_date} vs policy {start} to {end}"),
        RuleResult(code="WITHIN_LIMIT", clause="C2", passed=x.amount_claimed_inr <= p["own_damage_limit_inr"],
                   detail=f"Claimed ₹{x.amount_claimed_inr:,} vs limit ₹{p['own_damage_limit_inr']:,}"),
        RuleResult(code="NOTICE_48H", clause="C4", passed=(x.reported_date - x.incident_date) <= timedelta(days=2),
                   detail=f"Reported {(x.reported_date - x.incident_date).days} day(s) after the incident"),
    ]
    docs = {d.lower() for d in x.documents}
    missing = sorted(REQUIRED_DOCS - docs)
    if x.incident_type == "theft":
        fir_ok = x.fir_date is not None and (x.fir_date - x.incident_date) <= timedelta(days=1)
        out.append(RuleResult(code="THEFT_FIR_24H", clause="C8", passed=fir_ok,
                              detail=f"FIR filed {x.fir_date or 'not provided'}"))
        if "police fir" not in docs:
            missing.append("police FIR")
    elif "repair estimate" not in docs:
        missing.append("repair estimate")
    out.append(RuleResult(code="REQUIRED_DOCUMENTS", clause="C7", passed=not missing,
                          detail="All required documents received" if not missing else "Missing: " + ", ".join(missing)))
    return out
