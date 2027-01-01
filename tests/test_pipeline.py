from app.models import Claim
from app.pipeline import process
from app.policy import retrieve


class BrokenModel:
    """Always returns invalid JSON-shaped output, to prove the human fallback."""
    def extract(self, claim_id, text, attempt):
        return {"claimant_name": "X"}

    def flags(self, *a):
        raise AssertionError("flags must not run when extraction failed")


def test_invalid_output_goes_to_a_human(session):
    c = process(session, session.get(Claim, "CLM-1001"), model=BrokenModel())
    assert c.status == "needs_human" and c.extraction is None
    assert [r.valid for r in c.runs] == [False, False]


def test_retry_recovers_from_a_bad_first_answer(session):
    c = process(session, session.get(Claim, "CLM-1008"))
    runs = [r for r in c.runs if r.step == "extract"]
    assert [r.valid for r in runs] == [False, True]
    assert "incident_date" in runs[0].error


def test_invented_citation_is_blocked(session):
    c = process(session, session.get(Claim, "CLM-1002"))
    assert "C12" in c.result["rejected_flags"][0]["reason"]
    assert all("C12" not in f["cites"] for f in c.result["flags"])


def test_payable_subtracts_deductible(session):
    c = process(session, session.get(Claim, "CLM-1001"))
    assert c.result["suggested_payable_inr"] == 48000 - 2000


def test_retrieval_ranks_the_obvious_clause_first():
    assert retrieve("car stolen police FIR keys")[0].id == "C8"
    assert retrieve("ride-hailing taxi trip")[0].id == "C10"
