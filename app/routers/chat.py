import uuid, json, os
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.auth import require_api_key
from app.cache import _r, incr
router = APIRouter()
TTL = 1800

class ChatBody(BaseModel):
    question: str
    session_id: Optional[str] = None

def load_session(sid):
    try:
        r=_r(); val=r.get(f"session:{sid}")
        if val: r.expire(f"session:{sid}",TTL); return json.loads(val)
    except: pass
    return None

def save_session(sid, history):
    try: _r().setex(f"session:{sid}", TTL, json.dumps(history))
    except: pass

@router.post("/chat")
def chat(body: ChatBody, _=Depends(require_api_key)):
    incr("chat")
    from chains.agent import run_agent
    reset=False; sid=body.session_id
    if sid:
        history=load_session(sid)
        if history is None: history=[]; reset=True
    else: sid=str(uuid.uuid4()); history=[]
    try: result=run_agent(body.question, chat_history=history or None)
    except Exception as e: raise HTTPException(502, str(e))
    history.append({"role":"human","content":body.question})
    history.append({"role":"assistant","content":result["answer"]})
    save_session(sid, history)
    return {"answer":result["answer"],"thought_trace":result["thought_trace"],"session_id":sid,"tools_used":result["tools_used"],"session_reset":reset}
