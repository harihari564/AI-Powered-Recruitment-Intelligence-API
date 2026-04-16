from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.auth import require_api_key
from app.cache import make_key, get_cached, set_cached, incr
from chains.comms import run_comms
from chains.screening import run_screening
router = APIRouter()

class CommsBody(BaseModel):
    candidate_id: str
    outcome: str

@router.post("/comms")
def comms(body: CommsBody, _=Depends(require_api_key)):
    incr("comms")
    key = make_key(body.candidate_id, body.outcome, "comms")
    cached, _ = get_cached(key)
    if cached: cached["cached"]=True; return cached
    try:
        resp = run_screening(body.candidate_id, "")
        report = resp.screening
    except: 
        from chains.models import ScreeningReport
        from datetime import datetime
        report = ScreeningReport(candidate_id=body.candidate_id,candidate_name=body.candidate_id,role_applied="",deal_breaker_triggered=False,overall_score=5,decision="HOLD",rationale="",screened_at=datetime.utcnow())
    try: result = run_comms(body.candidate_id, body.outcome, report)
    except Exception as e: raise HTTPException(502, str(e))
    set_cached(key, result, "comms"); return result
