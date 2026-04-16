from fastapi import APIRouter, Depends, HTTPException
from app.auth import require_api_key
from rag.retriever import list_candidates_for_role
from chains.screening import run_screening
router = APIRouter()

@router.get("/shortlist/{role}")
def shortlist(role:str, min_score:int=1, sort:str="score_desc", page:int=1, per_page:int=10, _=Depends(require_api_key)):
    role=role.replace("%20"," ").replace("+"," ")
    ids=list_candidates_for_role(role)
    if not ids: raise HTTPException(404,f"No candidates for {role}")
    results=[]
    for cid in ids:
        try:
            r=run_screening(cid,role).screening
            if r.decision=="SHORTLIST" and r.overall_score>=min_score: results.append(r)
        except: continue
    if sort=="score_desc": results.sort(key=lambda x:x.overall_score,reverse=True)
    elif sort=="score_asc": results.sort(key=lambda x:x.overall_score)
    start=(page-1)*per_page
    return {"total":len(results),"page":page,"per_page":per_page,"data":[r.model_dump(mode="json") for r in results[start:start+per_page]]}
