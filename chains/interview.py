import json
from dotenv import load_dotenv
load_dotenv()

from app.llm import chat
from prompts.registry import registry
from rag.retriever import get_cv_sections, search_jds
from chains.models import InterviewPack, InterviewQuestion

def run_interview_pack(candidate_id, role_title, screening_report=None):
    sections = get_cv_sections(candidate_id)
    cv_text = "\n\n".join(f"[{s['meta'].get('section_type','?').upper()}]\n{s['text']}" for s in sections) or "No CV."
    jd_docs = search_jds(f"{role_title} requirements", role=role_title, k=3)
    jd_text = "\n\n".join(d.page_content for d in jd_docs) or "No JD."

    def call(extra=None):
        msgs = registry.get_messages("interview_questions",
            cv_context=cv_text, jd_context=jd_text,
            candidate_id=candidate_id, role_title=role_title)
        if extra: msgs.append({"role":"user","content":extra})
        raw = chat(msgs, temp=0.3).strip().strip("```json").strip("```").strip()
        return json.loads(raw)

    raw = call()
    qs = [InterviewQuestion(**q) for q in raw.get("questions",[])]
    counts = {t: sum(1 for q in qs if q.question_type==t) for t in ["competency","technical","situational"]}
    if len(qs)!=8 or counts["competency"]!=3 or counts["technical"]!=3 or counts["situational"]!=2:
        raw = call(extra=f"Wrong: {len(qs)} questions {counts}. Need exactly 8: 3 competency, 3 technical, 2 situational. Return corrected JSON.")
        qs = [InterviewQuestion(**q) for q in raw.get("questions",[])]
    return InterviewPack(candidate_id=candidate_id, role_title=role_title, questions=qs)

class _Chain:
    def invoke(self, inp): return run_interview_pack(inp["candidate_id"], inp["role_title"], inp.get("screening_report"))

interview_pack_chain = _Chain()
