import json, re, concurrent.futures
from dotenv import load_dotenv
load_dotenv()

from app.llm import chat
from prompts.registry import registry
from rag.retriever import get_jd_rubric, list_candidates_for_role
from chains.models import ComparisonReport, DimensionScore
from chains.screening import run_screening
from chains.interview import run_interview_pack


def clean_json(text):
    text = re.sub(r'```json', '', text)
    text = re.sub(r'```', '', text)
    text = text.strip()
    start = text.find("{")
    end = text.rfind("}") + 1
    if start >= 0 and end > start:
        return text[start:end]
    return text


def run_comparison(candidate_ids, role_title):
    if len(candidate_ids) < 2:
        raise ValueError("Need at least 2 candidate_ids")

    known_candidates = list_candidates_for_role(role_title)
    if not known_candidates:
        raise ValueError(f"Role '{role_title}' not found in index. No candidates applied for this role.")

    with concurrent.futures.ThreadPoolExecutor() as pool:
        responses = list(pool.map(lambda cid: run_screening(cid, role_title), candidate_ids))

    rubric = get_jd_rubric(role_title)

    # explicitly list every candidate so LLM cannot skip any
    reports_ctx = f"You MUST compare ALL {len(candidate_ids)} candidates: {', '.join(candidate_ids)}\n\n"
    reports_ctx += "\n\n".join(
        f"--- {r.screening.candidate_id} ({r.screening.candidate_name}) ---\n"
        f"Score:{r.screening.overall_score} Decision:{r.screening.decision}\n"
        f"Essential skills found: {[s.skill for s in r.screening.essential_skills if s.status == 'found']}\n"
        f"Rationale:{r.screening.rationale}"
        for r in responses
    )

    msgs = registry.get_messages("candidate_comparison",
        role_title=role_title,
        rubric_json=json.dumps(rubric, indent=2),
        reports_context=reports_ctx)

    raw = json.loads(clean_json(chat(msgs)))

    dims = [DimensionScore(**d) for d in raw.get("dimension_scores", [])]

    comparison = ComparisonReport(
        role_title=raw.get("role_title") or role_title,
        candidates_compared=raw.get("candidates_compared") or candidate_ids,
        dimension_scores=dims,
        key_differentiator=raw.get("key_differentiator") or "No clear differentiator identified.",
        recommendation=raw.get("recommendation") or "Insufficient data to make a recommendation.",
        confidence=raw.get("confidence") or "low",
        too_close_to_call=raw.get("too_close_to_call", False)
    )

    packs = None
    if comparison.too_close_to_call:
        packs = [run_interview_pack(cid, role_title) for cid in candidate_ids]

    return {"comparison": comparison, "screenings": responses, "interview_packs": packs}


class _Chain:
    def invoke(self, inp):
        return run_comparison(inp["candidate_ids"], inp["role_title"])


comparison_chain = _Chain()