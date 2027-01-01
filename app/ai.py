"""Model access. Replay mode returns recorded outputs (free, deterministic). Live mode calls Claude with a tool schema."""
import json
import os
from pathlib import Path

import httpx

DATA = Path(__file__).resolve().parent.parent / "data"
MODE = os.getenv("CLAIMSENSE_MODE", "replay")
MODEL_NAME = "replay:recorded" if MODE == "replay" else os.getenv("CLAIMSENSE_MODEL", "claude-sonnet-4-5")


class ReplayModel:
    """Serves recorded outputs per claim. Extraction can have several attempts, to exercise the retry path."""

    def __init__(self):
        self.data = json.loads((DATA / "replays.json").read_text())

    def extract(self, claim_id: str, text: str, attempt: int) -> dict:
        attempts = self.data[claim_id]["extract"]
        return attempts[min(attempt, len(attempts) - 1)]

    def flags(self, claim_id: str, text: str, extraction: dict, clauses: list[dict]) -> list[dict]:
        return self.data[claim_id]["flags"]


EXTRACT_TOOL = {
    "name": "record_claim",
    "description": "Record the structured fields of an insurance claim.",
    "input_schema": {
        "type": "object",
        "properties": {
            "claimant_name": {"type": "string"}, "policy_number": {"type": "string"},
            "incident_date": {"type": "string", "description": "YYYY-MM-DD"},
            "reported_date": {"type": "string", "description": "YYYY-MM-DD"},
            "incident_type": {"enum": ["collision", "theft", "flood", "natural_calamity", "fire", "other"]},
            "amount_claimed_inr": {"type": "integer"}, "documents": {"type": "array", "items": {"type": "string"}},
            "summary": {"type": "string"}, "fir_date": {"type": "string"}, "keys_handed_over": {"type": "integer"},
        },
        "required": ["claimant_name", "policy_number", "incident_date", "reported_date", "incident_type", "amount_claimed_inr", "summary"],
    },
}


class LiveModel:
    """Calls the Anthropic Messages API with forced tool use, so the answer arrives as JSON arguments."""

    def __init__(self):
        self.key = os.environ["ANTHROPIC_API_KEY"]

    def _call(self, system: str, user: str, tool: dict) -> dict:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": self.key, "anthropic-version": "2023-06-01"},
            json={"model": MODEL_NAME, "max_tokens": 1024, "system": system,
                  "tools": [tool], "tool_choice": {"type": "tool", "name": tool["name"]},
                  "messages": [{"role": "user", "content": user}]},
            timeout=60,
        )
        r.raise_for_status()
        return next(b["input"] for b in r.json()["content"] if b["type"] == "tool_use")

    def extract(self, claim_id: str, text: str, attempt: int) -> dict:
        return self._call("Extract the claim fields exactly as stated. Use ISO dates. Do not guess missing values.", text, EXTRACT_TOOL)

    def flags(self, claim_id: str, text: str, extraction: dict, clauses: list[dict]) -> list[dict]:
        tool = {"name": "record_flags", "description": "Record risk flags, each citing clause ids from the list given.",
                "input_schema": {"type": "object", "properties": {"flags": {"type": "array", "items": {"type": "object", "properties": {
                    "code": {"type": "string"}, "severity": {"enum": ["info", "medium", "high"]}, "note": {"type": "string"},
                    "cites": {"type": "array", "items": {"type": "string"}}}, "required": ["code", "severity", "note", "cites"]}}}, "required": ["flags"]}}
        ctx = "\n".join(f"{c['id']}: {c['text']}" for c in clauses)
        return self._call("Flag coverage risks. Cite only the clause ids provided.", f"Claim:\n{text}\n\nClauses:\n{ctx}", tool)["flags"]


def get_model():
    return ReplayModel() if MODE == "replay" else LiveModel()
