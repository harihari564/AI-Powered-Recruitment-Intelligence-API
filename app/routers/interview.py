from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from app.auth import require_api_key
from app.cache import make_key, get_cached, set_cached, incr
from chains.interview import run_interview_pack
from chains.screening import run_screening
router = APIRouter()

class IBody(BaseModel):
    candidate_id: str
    role_title: str

@router.post("/interview-pack")
def interview_pack(body: IBody, _=Depends(require_api_key)):
    incr("interview-pack")
    key = make_key(body.candidate_id, body.role_title, "interview-pack")
    cached, _ = get_cached(key)
    if cached: cached["cached"]=True; return cached
    try:
        resp = run_screening(body.candidate_id, body.role_title)
        pack = run_interview_pack(body.candidate_id, body.role_title, resp.screening)
    except ValueError as e: raise HTTPException(404, str(e))
    except Exception as e: raise HTTPException(502, str(e))
    out = pack.model_dump(mode="json"); set_cached(key, out, "interview-pack"); return out
