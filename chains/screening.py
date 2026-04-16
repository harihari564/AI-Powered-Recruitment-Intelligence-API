import json
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

from app.llm import chat
from prompts.registry import registry
from rag.retriever import get_cv_sections, get_jd_rubric
from chains.models import ScreeningReport, SkillAssessment, BiasAuditReport, BiasFlag, ScreeningResponse

def fmt_cv(sections):
    return "\n\n".join(f"[{s['meta'].get('section_type','?').upper()}]\n{s['text']}" for s in sections) or "No CV data."

def parse_report(raw, cid, role, sections):
    if isinstance(raw, str):
        raw = raw.strip().strip("```json").strip("```").strip()
        raw = json.loads(raw)
    cname = sections[0]["meta"].get("candidate_name", "") if sections else ""
    if not cname:
        cname = raw.get("candidate_name","") or cid
    ess = [SkillAssessment(skill=x.get("skill",""), status=x.get("status","not_found"), evidence=x.get("evidence","")) for x in raw.get("essential_skills",[])]
    des = [SkillAssessment(skill=x.get("skill",""), status=x.get("status","not_found"), evidence=x.get("evidence","")) for x in raw.get("desirable_skills",[])]
    score_raw = raw.get("overall_score", 5)
    try:
        score = max(1, min(10, int(score_raw)))
    except (TypeError, ValueError):
        score = 1
    return ScreeningReport(
        candidate_id=raw.get("candidate_id", cid),
        candidate_name=cname,
        role_applied=raw.get("role_applied", role),
        deal_breaker_triggered=raw.get("deal_breaker_triggered", False),
        deal_breaker_reason=raw.get("deal_breaker_reason"),
        essential_skills=ess, desirable_skills=des,
        overall_score=score,
        decision=raw.get("decision","HOLD"),
        rationale=raw.get("rationale",""),
        screened_at=datetime.utcnow()
    )

def run_bias_check(report: ScreeningReport) -> BiasAuditReport:
    msgs = registry.get_messages("bias_detection",
        screening_report_json=report.model_dump_json(indent=2),
        candidate_id=report.candidate_id)
    try:
        raw = json.loads(chat(msgs).strip().strip("```json").strip("```").strip())
        flags = [BiasFlag(**f) for f in raw.get("flags",[])]
        return BiasAuditReport(screened_report_id=report.candidate_id, flags=flags,
            overall_risk=raw.get("overall_risk","none"), recommendation=raw.get("recommendation",""))
    except Exception as e:
        return BiasAuditReport(screened_report_id=report.candidate_id, flags=[],
            overall_risk="none", recommendation=f"Bias check error: {e}")

def run_screening(candidate_id: str, role_title: str) -> ScreeningResponse:
    sections = get_cv_sections(candidate_id)
    if not sections:
        raise ValueError(f"Candidate {candidate_id} not found. Run: python rag/index.py --all")
    rubric = get_jd_rubric(role_title) or {"note": f"No rubric for {role_title}"}
    cname = sections[0]["meta"].get("candidate_name", candidate_id) if sections else candidate_id
    msgs = registry.get_messages("cv_screening",
        cv_context=fmt_cv(sections),
        rubric_json=json.dumps(rubric, indent=2),
        candidate_id=candidate_id,
        candidate_name=cname,
        role_title=role_title)
    raw = chat(msgs)
    report = parse_report(raw, candidate_id, role_title, sections)
    bias = run_bias_check(report)
    return ScreeningResponse(screening=report, bias_audit=bias)

class _Chain:
    def invoke(self, inp): return run_screening(inp["candidate_id"], inp["role_title"])

screening_chain = _Chain()
