import os, json
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma

BASE = Path(__file__).parent.parent
CHROMA_DIR = str(BASE / "chroma_data")
CV_COL = "cv_chunks"
JD_COL = "jd_chunks"

def get_emb():
    return HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

def cv_db():
    return Chroma(collection_name=CV_COL, embedding_function=get_emb(), persist_directory=CHROMA_DIR)

def jd_db():
    return Chroma(collection_name=JD_COL, embedding_function=get_emb(), persist_directory=CHROMA_DIR)

def get_cv_sections(cid):
    cid = cid.strip().upper()
    res = cv_db().get(where={"candidate_id": cid}, include=["documents","metadatas"])
    return [{"text": d, "meta": m} for d, m in zip(res.get("documents",[]), res.get("metadatas",[]))]

def get_jd_rubric(role_title):
    res = jd_db().get(where={"role_title": role_title}, include=["metadatas"])
    for m in res.get("metadatas", []):
        if m.get("rubric_json"):
            try: return json.loads(m["rubric_json"])
            except: return {}
    return {}

def search_cvs(query, role=None, k=6):
    db = cv_db()
    filt = {"role_applied": role} if role else None
    results = db.similarity_search_with_score(query, k=k, filter=filt)
    return [r[0] for r in results]

def search_jds(query, role=None, k=3):
    db = jd_db()
    filt = {"role_title": role} if role else None
    results = db.similarity_search_with_score(query, k=k, filter=filt)
    return [r[0] for r in results]

def list_candidates_for_role(role):
    res = cv_db().get(where={"role_applied": role}, include=["metadatas"])
    seen = set(); ids = []
    for m in res.get("metadatas", []):
        cid = m.get("candidate_id")
        if cid and cid not in seen: seen.add(cid); ids.append(cid)
    return ids

def get_indexed_counts():
    try:
        cv = cv_db().get(include=["metadatas"])
        jd = jd_db().get(include=["metadatas"])
        cv_ids = {m["candidate_id"] for m in cv.get("metadatas",[]) if m.get("candidate_id")}
        jd_ids = {m["jd_id"] for m in jd.get("metadatas",[]) if m.get("jd_id")}
        return len(cv_ids), len(jd_ids)
    except: return 0, 0