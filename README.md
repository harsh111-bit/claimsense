# ClaimSense

AI-assisted insurance claim intake where **the model helps and a person decides**. Python, FastAPI, SQLAlchemy 2.0, Pydantic.

**Live demo:** https://claimsense-two.vercel.app (replay mode, free to run)

## What it does

A claim arrives as free text (email, portal or phone note). For each claim:

1. **Extract**: the model returns structured fields (claimant, policy, dates, incident type, amount, documents). The output must validate against a Pydantic schema. One retry is allowed; after that the claim is sent to a person.
2. **Retrieve**: BM25 search over the policy wording finds the most relevant clauses.
3. **Check**: plain Python rules check the policy period, the own-damage limit, the 48-hour notice rule, theft FIR timing and required documents. Rules, not the model, decide what the policy allows.
4. **Flag**: the model adds risk notes, each citing clauses. A **citation guard** blocks any note that cites a clause the pipeline never retrieved or checked.
5. **Decide**: a reviewer approves or rejects. Every model call is stored in an audit trail with its raw output and validation result.

## Replay mode

The public demo replays prepared model outputs (fixtures) from `data/replays.json`, so it costs nothing and behaves the same every time. The fixtures include failure cases on purpose:

- `CLM-1008`: the first extraction has a bad date and no amount, so it fails validation and the retry succeeds.
- `CLM-1002`: one risk note cites clause `C12`, which does not exist, so the guard blocks it.

Live mode calls the Claude Messages API with forced tool use (`CLAIMSENSE_MODE=live`, `ANTHROPIC_API_KEY`).

## Evals

`data/evals.json` holds the expected outcome for all 8 claims: incident type, amount, failed rules, shown and blocked flags, retrieved clauses, final status and number of extraction attempts. `pytest` runs them in GitHub Actions on every push, together with tests for the human fallback, the retry, the citation guard and the API flow.

```bash
pip install -r requirements-dev.txt
pytest -q
uvicorn app.main:app --reload   # http://localhost:8000
```

## Layout

```
app/main.py       FastAPI app: JSON API (/api/...) and reviewer pages
app/pipeline.py   extract -> validate -> retrieve -> rules -> flags (citation guard)
app/schemas.py    Pydantic models for model output
app/models.py     SQLAlchemy models: Claim, AIRun (audit trail), Review
app/rules.py      deterministic policy checks
app/policy.py     policy wording and BM25 retrieval
app/ai.py         ReplayModel and LiveModel (Claude with tool use)
data/             policy, sample claims, prepared model outputs, evals
```

The database is SQLite by default (PostgreSQL via `DATABASE_URL`). On Vercel the demo database lives in temporary storage and resets when the server restarts.

All names, policies and claims are fictional.
