import json, re
from chains.screening import run_screening, clean_json
from app.llm import chat
from prompts.registry import registry
from rag.retriever import get_cv_sections, get_jd_rubric

sections = get_cv_sections("C001")
rubric = get_jd_rubric("Junior Software Engineer")
cname = sections[0]["meta"].get("candidate_name", "C001")
cv_text = "\n\n".join(f"[{s['meta'].get('section_type','?').upper()}]\n{s['text']}" for s in sections)

msgs = registry.get_messages("cv_screening",
    cv_context=cv_text,
    rubric_json=json.dumps(rubric, indent=2),
    candidate_id="C001",
    candidate_name=cname,
    role_title="Junior Software Engineer")

raw = chat(msgs)
cleaned = clean_json(raw)
parsed = json.loads(cleaned)

print("essential_skills count:", len(parsed.get("essential_skills", [])))
print("first skill:", parsed.get("essential_skills", [{}])[0].get("skill", "NONE"))

# now simulate what run_screening does
from chains.models import SkillAssessment
ess = [SkillAssessment(
    skill=x.get("skill", ""),
    status=x.get("status", "not_found"),
    evidence=x.get("evidence", "")
) for x in parsed.get("essential_skills", [])]
print("SkillAssessment list count:", len(ess))