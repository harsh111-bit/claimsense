"""Intake pipeline: extract -> validate (one retry, then a human) -> retrieve clauses -> rules -> flags with a citation guard."""
import json
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import ai
from .models import AIRun, Claim
from .policy import policy, retrieve
from .rules import run_rules
from .schemas import ClaimExtraction, RiskFlag

DATA = Path(__file__).resolve().parent.parent / "data"
MAX_ATTEMPTS = 2


def seed(session: Session) -> None:
    if session.scalar(select(Claim).limit(1)) is not None:
        return
    for c in json.loads((DATA / "claims.json").read_text()):
        session.add(Claim(id=c["id"], received=c["received"], channel=c["channel"], text=c["text"]))
    session.commit()


def process(session: Session, claim: Claim, model=None) -> Claim:
    model = model or ai.get_model()
    claim.runs.clear()
    claim.reviews.clear()

    extraction = None
    for attempt in range(MAX_ATTEMPTS):
        raw = model.extract(claim.id, claim.text, attempt)
        try:
            extraction = ClaimExtraction.model_validate(raw)
            claim.runs.append(AIRun(step="extract", attempt=attempt, model=ai.MODEL_NAME, output=raw, valid=True))
            break
        except ValidationError as e:
            errors = "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
            claim.runs.append(AIRun(step="extract", attempt=attempt, model=ai.MODEL_NAME, output=raw, valid=False, error=errors))

    if extraction is None:
        claim.status, claim.extraction = "needs_human", None
        claim.result = {"reason": f"The model's output failed validation {MAX_ATTEMPTS} times, so a person must read this claim."}
        session.commit()
        return claim

    x = extraction.model_dump(mode="json")
    found = retrieve(f"{extraction.incident_type.replace('_', ' ')} {extraction.summary}")
    rules = run_rules(extraction)
    allowed = {c.id for c in found} | {r.clause for r in rules}

    raw_flags = model.flags(claim.id, claim.text, x, [c.model_dump() for c in found])
    accepted, rejected = [], []
    for f in raw_flags:
        try:
            flag = RiskFlag.model_validate(f)
        except ValidationError as e:
            rejected.append({"flag": f, "reason": "invalid shape: " + str(e.errors()[0]["msg"])})
            continue
        unknown = [c for c in flag.cites if c not in allowed]
        if unknown:
            rejected.append({"flag": f, "reason": f"cites {', '.join(unknown)}, which is not in the retrieved clauses or rules"})
        else:
            accepted.append(flag.model_dump())
    claim.runs.append(AIRun(step="flags", model=ai.MODEL_NAME, output={"flags": raw_flags}, valid=not rejected,
                            error="; ".join(r["reason"] for r in rejected) or None))

    failed = [r for r in rules if not r.passed]
    serious = [f for f in accepted if f["severity"] != "info"]
    p = policy()
    payable = max(0, min(extraction.amount_claimed_inr, p["own_damage_limit_inr"]) - p["deductible_inr"])
    claim.extraction = x
    claim.result = {
        "clauses": [c.model_dump() for c in found],
        "rules": [r.model_dump() for r in rules],
        "flags": accepted,
        "rejected_flags": rejected,
        "suggested_payable_inr": payable if not failed and not serious else None,
        "suggestion": "Ready for approval" if not failed and not serious else "Needs review",
    }
    claim.status = "ready" if not failed and not serious else "needs_review"
    session.commit()
    return claim
