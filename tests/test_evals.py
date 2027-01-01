"""Evals: run every recorded claim through the pipeline and check the outcome the reviewer would see."""
import json
from pathlib import Path

import pytest

from app.models import Claim
from app.pipeline import process

CASES = json.loads((Path(__file__).resolve().parent.parent / "data" / "evals.json").read_text())


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_eval_case(session, case):
    c = process(session, session.get(Claim, case["id"]))
    assert c.extraction["incident_type"] == case["incident_type"]
    assert c.extraction["amount_claimed_inr"] == case["amount"]
    failed = sorted(r["code"] for r in c.result["rules"] if not r["passed"])
    assert failed == sorted(case["failed_rules"])
    assert sorted(f["code"] for f in c.result["flags"]) == sorted(case["flags"])
    assert sorted(x["flag"]["code"] for x in c.result["rejected_flags"]) == sorted(case.get("blocked", []))
    retrieved = {cl["id"] for cl in c.result["clauses"]}
    assert set(case["clauses_include"]) <= retrieved
    allowed = retrieved | {r["clause"] for r in c.result["rules"]}
    for f in c.result["flags"]:
        assert set(f["cites"]) <= allowed, "a shown flag cites a clause the pipeline never provided"
    assert c.status == case["status"]
    assert len([r for r in c.runs if r.step == "extract"]) == case.get("extract_attempts", 1)
