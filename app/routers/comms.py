from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.auth import require_api_key
from app.cache import make_key, get_cached, set_cached, incr
from chains.comms import run_comms
from chains.screening import run_screening
from rag.retriever import get_cv_sections

router = APIRouter()

class CommsBody(BaseModel):
    candidate_id: str
    outcome: str

def normalize_outcome(outcome: str) -> str:
    o = outcome.strip().lower()
    if o in ["shortlist", "shortlisted", "accept", "accepted", "yes"]:
        return "SHORTLIST"
    if o in ["reject", "rejected", "rejection", "rejection_early","reject early","rejection_early","early", "no"]:
        return "REJECTION_EARLY"
    if o in ["rejection_late", "late", "late_rejection", "late reject", "feedback","reject late","late reject"]:
        return "REJECTION_LATE"
    return outcome.upper()

@router.post("/comms")
def comms(body: CommsBody, _=Depends(require_api_key)):
    incr("comms")
    body.outcome = normalize_outcome(body.outcome)
    if body.outcome not in ["SHORTLIST", "REJECTION_EARLY", "REJECTION_LATE"]:
        raise HTTPException(422, "Invalid outcome. Use: shortlist, reject, rejection_late")

    key = make_key(body.candidate_id, body.outcome, "comms")
    cached, age = get_cached(key)
    if cached:
        cached["cached"] = True
        cached["cache_age_seconds"] = age
        return cached

    # get candidate name and role from index
    sections = get_cv_sections(body.candidate_id)
    if not sections:
        raise HTTPException(404, f"Candidate {body.candidate_id} not found. Run indexing first.")

    meta = sections[0]["meta"]
    candidate_name = meta.get("candidate_name", body.candidate_id)
    role_title = meta.get("role_applied", "the role")

    # run screening with correct role
    try:
        resp = run_screening(body.candidate_id, role_title)
        report = resp.screening
    except Exception:
        from chains.models import ScreeningReport
        from datetime import datetime
        report = ScreeningReport(
            candidate_id=body.candidate_id,
            candidate_name=candidate_name,
            role_applied=role_title,
            deal_breaker_triggered=False,
            essential_skills=[],
            desirable_skills=[],
            overall_score=5,
            decision="HOLD",
            rationale="",
            screened_at=datetime.utcnow()
        )

    try:
        result = run_comms(body.candidate_id, body.outcome, report)
    except Exception as e:
        raise HTTPException(502, str(e))

    set_cached(key, result, "comms")
    return result