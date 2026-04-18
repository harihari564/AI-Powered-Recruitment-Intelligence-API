from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import List
from app.auth import require_api_key
from app.cache import make_key, get_cached, set_cached, incr
from chains.comparison import run_comparison

router = APIRouter()

class CompareBody(BaseModel):
    candidate_ids: List[str]
    role_title: str

@router.post("/compare")
def compare(body: CompareBody, _=Depends(require_api_key)):
    incr("compare")
    if len(body.candidate_ids) < 2:
        raise HTTPException(422, "Send at least 2 candidate_ids.")

    key = make_key(",".join(sorted(body.candidate_ids)), body.role_title, "compare")
    cached, _ = get_cached(key)
    if cached:
        cached["cached"] = True
        return cached

    try:
        result = run_comparison(body.candidate_ids, body.role_title)
    except ValueError as e:
        raise HTTPException(404, str(e))
    except Exception as e:
        raise HTTPException(502, str(e))

    packs = [p.model_dump(mode="json") for p in result["interview_packs"]] if result.get("interview_packs") else None
    out = {
        "comparison": result["comparison"].model_dump(mode="json"),
        "interview_packs": packs,
        "cached": False,
    }
    set_cached(key, out, "compare")
    return out