import time
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from app.auth import require_api_key
from app.cache import invalidate_candidate, flush_all
from rag.retriever import get_indexed_counts
router = APIRouter()

class IndexBody(BaseModel):
    target: str

@router.post("/index")
def run_index(body: IndexBody, _=Depends(require_api_key)):
    from rag.index import index_all_cvs, index_all_jds, reindex_candidate, run_probes, get_cv_store
    t0 = time.time()
    probes = []
    if body.target == "all":
        cv_db = index_all_cvs(); index_all_jds()
        p = run_probes(cv_db); probes = [{"passed":p,"total":5}]
        flush_all()
    elif body.target == "jds":
        index_all_jds()
    else:
        reindex_candidate(body.target); invalidate_candidate(body.target)
    cv, jd = get_indexed_counts()
    return {"status":"done","candidates_indexed":cv,"jds_indexed":jd,"probe_results":probes,"duration_seconds":round(time.time()-t0,2)}
