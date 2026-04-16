from fastapi import APIRouter, Depends
from typing import Optional
from app.auth import require_admin_key
from app.cache import get_usage, flush_all, invalidate_candidate, redis_ok, _r
from rag.retriever import get_indexed_counts
router = APIRouter(prefix="/admin")

@router.get("/usage")
def usage(_=Depends(require_admin_key)):
    cv,jd=get_indexed_counts()
    try: sessions=len(_r().keys("session:*"))
    except: sessions=0
    return {"requests_today":sum(get_usage().values()),"per_endpoint_counts":get_usage(),"candidates_indexed":cv,"jds_indexed":jd,"active_sessions":sessions}

@router.delete("/cache")
def clear_cache(candidate_id:Optional[str]=None, _=Depends(require_admin_key)):
    deleted=invalidate_candidate(candidate_id) if candidate_id else flush_all()
    return {"keys_deleted":deleted}
