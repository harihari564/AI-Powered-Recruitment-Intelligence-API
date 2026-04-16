from dotenv import load_dotenv
load_dotenv()

from app.llm import chat
from prompts.registry import registry
from rag.retriever import search_cvs
from chains.models import ScreeningReport

BANNED = ["we had many strong candidates","unfortunately","at this time","moving forward with other candidates"]
retry_log = []

def run_comms(candidate_id, outcome, report: ScreeningReport):
    docs = search_cvs("notable achievement award project", k=4)
    highlight = next((d.page_content[:300] for d in docs if d.metadata.get("candidate_id")==candidate_id), "Strong application.")
    tone = {"SHORTLIST":"SHORTLIST","REJECTION_EARLY":"REJECTION_EARLY_STAGE","REJECTION_LATE":"REJECTION_LATE_STAGE"}.get(outcome, outcome)
    def call(extra=None):
        msgs = registry.get_messages("communications",
            candidate_name=report.candidate_name, role_title=report.role_applied,
            outcome=tone, cv_highlight=highlight, rationale=report.rationale)
        if extra: msgs.append({"role":"user","content":extra})
        return chat(msgs, temp=0.5)
    email = call()
    bad = [p for p in BANNED if p in email.lower()]
    if bad:
        email = call(extra=f"Banned phrases found: {bad}. Rewrite avoiding all of them.")
        retry_log.append({"candidate_id":candidate_id,"banned":bad})
        return {"email_body":email,"tone_used":tone,"retry_count":1}
    return {"email_body":email,"tone_used":tone,"retry_count":0}

class _Chain:
    def invoke(self, inp): return run_comms(inp["candidate_id"], inp["outcome"], inp["screening_report"])

comms_chain = _Chain()
