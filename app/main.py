"""ClaimSense: FastAPI app serving a JSON API and a small reviewer UI."""
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import ai
from .db import Base, SessionLocal, engine
from .models import Claim, Review
from .pipeline import process, seed
from .policy import policy, retrieve

app = FastAPI(title="ClaimSense", version="0.1.0", description="AI claim intake with a human reviewer. Replay mode by default.")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
_ready = False


def db():
    global _ready
    if not _ready:
        Base.metadata.create_all(engine)
        with SessionLocal() as s:
            seed(s)
        _ready = True
    with SessionLocal() as s:
        yield s


def get_claim(s: Session, claim_id: str) -> Claim:
    c = s.get(Claim, claim_id)
    if c is None:
        raise HTTPException(404, "Claim not found")
    return c


def claim_json(c: Claim) -> dict:
    return {"id": c.id, "received": c.received, "channel": c.channel, "status": c.status, "text": c.text,
            "extraction": c.extraction, "result": c.result,
            "runs": [{"step": r.step, "attempt": r.attempt, "model": r.model, "valid": r.valid, "error": r.error, "output": r.output} for r in c.runs],
            "reviews": [{"decision": r.decision, "note": r.note, "at": r.created_at.isoformat()} for r in c.reviews]}


class ReviewIn(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str = Field(default="", max_length=500)


# ---------- JSON API ----------
@app.get("/healthz")
def healthz():
    return {"ok": True, "mode": ai.MODE}


@app.get("/api/claims")
def api_claims(s: Session = Depends(db)):
    return [{"id": c.id, "status": c.status, "received": c.received} for c in s.scalars(select(Claim).order_by(Claim.id))]


@app.get("/api/claims/{claim_id}")
def api_claim(claim_id: str, s: Session = Depends(db)):
    return claim_json(get_claim(s, claim_id))


@app.post("/api/claims/{claim_id}/process")
def api_process(claim_id: str, s: Session = Depends(db)):
    return claim_json(process(s, get_claim(s, claim_id)))


@app.post("/api/claims/{claim_id}/review")
def api_review(claim_id: str, body: ReviewIn, s: Session = Depends(db)):
    c = get_claim(s, claim_id)
    if c.extraction is None:
        raise HTTPException(409, "Run AI intake before reviewing")
    c.reviews.append(Review(decision=body.decision, note=body.note))
    c.status = body.decision
    s.commit()
    return claim_json(c)


@app.get("/api/policy/search")
def api_search(q: str):
    return [c.model_dump() for c in retrieve(q)]


# ---------- Reviewer UI ----------
@app.get("/", response_class=HTMLResponse)
def queue(request: Request, s: Session = Depends(db)):
    claims = list(s.scalars(select(Claim).order_by(Claim.id)))
    return templates.TemplateResponse(request, "queue.html", {"claims": claims, "mode": ai.MODE})


@app.post("/process-all")
def process_all(s: Session = Depends(db)):
    for c in s.scalars(select(Claim)):
        if c.status == "received":
            process(s, c)
    return RedirectResponse("/", status_code=303)


@app.post("/reset")
def reset(s: Session = Depends(db)):
    for c in s.scalars(select(Claim)):
        c.runs.clear(); c.reviews.clear(); c.status = "received"; c.extraction = None; c.result = None
    s.commit()
    return RedirectResponse("/", status_code=303)


@app.get("/claims/{claim_id}", response_class=HTMLResponse)
def claim_page(claim_id: str, request: Request, s: Session = Depends(db)):
    return templates.TemplateResponse(request, "claim.html", {"c": get_claim(s, claim_id), "policy": policy(), "mode": ai.MODE})


@app.post("/claims/{claim_id}/process")
def claim_process(claim_id: str, s: Session = Depends(db)):
    process(s, get_claim(s, claim_id))
    return RedirectResponse(f"/claims/{claim_id}", status_code=303)


@app.post("/claims/{claim_id}/review")
def claim_review(claim_id: str, decision: str = Form(...), note: str = Form(""), s: Session = Depends(db)):
    api_review(claim_id, ReviewIn(decision=decision, note=note), s)
    return RedirectResponse(f"/claims/{claim_id}", status_code=303)


@app.get("/about", response_class=HTMLResponse)
def about(request: Request):
    return templates.TemplateResponse(request, "about.html", {"mode": ai.MODE})
