import asyncio, time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import List
from app.auth import require_api_key
from app.cache import make_key, get_cached, set_cached, incr
from chains.screening import run_screening
router = APIRouter()

class ScreenBody(BaseModel):
    candidate_id: str
    role_title: str

class BatchBody(BaseModel):
    candidate_ids: List[str]
    role_title: str

@router.post("/screen")
def screen(body: ScreenBody, _=Depends(require_api_key)):
    incr("screen")
    key = make_key(body.candidate_id, body.role_title, "screen")
    cached, age = get_cached(key)
    if cached: cached["cached"]=True; cached["cache_age_seconds"]=age; return cached
    try: resp = run_screening(body.candidate_id, body.role_title)
    except ValueError as e: raise HTTPException(404, str(e))
    except Exception as e: raise HTTPException(502, f"LLM error: {e}")
    out = {"screening":resp.screening.model_dump(mode="json"),"bias_audit":resp.bias_audit.model_dump(mode="json"),"cached":False,"cache_age_seconds":None,"retrieval_scores":[]}
    set_cached(key, out, "screen"); return out

@router.post("/screen/batch")
async def batch_screen(body: BatchBody, _=Depends(require_api_key)):
    incr("screen_batch"); t0=time.time()
    loop = asyncio.get_event_loop()
    async def one(cid): return await loop.run_in_executor(None, run_screening, cid, body.role_title)
    responses = await asyncio.gather(*[one(cid) for cid in body.candidate_ids], return_exceptions=True)
    results=[]; sl=rl=hl=0
    for cid,resp in zip(body.candidate_ids,responses):
        if isinstance(resp,Exception): results.append({"candidate_id":cid,"error":str(resp)}); continue
        d=resp.screening.decision
        if d=="SHORTLIST": sl+=1
        elif d=="REJECT": rl+=1
        else: hl+=1
        results.append({"screening":resp.screening.model_dump(mode="json"),"bias_audit":resp.bias_audit.model_dump(mode="json"),"cached":False})
    return {"results":results,"total_duration_ms":round((time.time()-t0)*1000),"shortlisted":sl,"rejected":rl,"on_hold":hl}
