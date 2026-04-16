import json, concurrent.futures
from dotenv import load_dotenv
load_dotenv()

from app.llm import chat
from prompts.registry import registry
from rag.retriever import get_jd_rubric
from chains.models import ComparisonReport, DimensionScore
from chains.screening import run_screening
from chains.interview import run_interview_pack

def run_comparison(candidate_ids, role_title):
    if not 2 <= len(candidate_ids) <= 3:
        raise ValueError("Need 2 or 3 candidate_ids")
    with concurrent.futures.ThreadPoolExecutor() as pool:
        responses = list(pool.map(lambda cid: run_screening(cid, role_title), candidate_ids))
    rubric = get_jd_rubric(role_title)
    reports_ctx = "\n\n".join(
        f"--- {r.screening.candidate_id} ({r.screening.candidate_name}) ---\nScore:{r.screening.overall_score} Decision:{r.screening.decision}\nRationale:{r.screening.rationale}"
        for r in responses)
    msgs = registry.get_messages("candidate_comparison",
        role_title=role_title, rubric_json=json.dumps(rubric, indent=2), reports_context=reports_ctx)
    raw = json.loads(chat(msgs).strip().strip("```json").strip("```").strip())
    dims = [DimensionScore(**d) for d in raw.get("dimension_scores",[])]
    comparison = ComparisonReport(
        role_title=raw.get("role_title",role_title),
        candidates_compared=raw.get("candidates_compared",candidate_ids),
        dimension_scores=dims,
        key_differentiator=raw.get("key_differentiator",""),
        recommendation=raw.get("recommendation",""),
        confidence=raw.get("confidence","medium"),
        too_close_to_call=raw.get("too_close_to_call",False)
    )
    packs = [run_interview_pack(cid, role_title) for cid in candidate_ids] if comparison.too_close_to_call else None
    return {"comparison": comparison, "screenings": responses, "interview_packs": packs}

class _Chain:
    def invoke(self, inp): return run_comparison(inp["candidate_ids"], inp["role_title"])

comparison_chain = _Chain()
