from fastapi import APIRouter
from app.cache import redis_ok
from rag.retriever import get_indexed_counts
router = APIRouter()

@router.get("/health")
def health():
    cv, jd = get_indexed_counts()
    return {"status":"ok","chromadb_cv":cv>0,"chromadb_jd":jd>0,"redis":redis_ok(),"candidates_indexed":cv,"jds_indexed":jd}
