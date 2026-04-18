from dotenv import load_dotenv
load_dotenv()

from app.llm import chat
from prompts.registry import registry
from rag.retriever import get_cv_sections
from chains.models import ScreeningReport

BANNED = ["we had many strong candidates", "unfortunately", "at this time", "moving forward with other candidates"]
retry_log = []


def run_comms(candidate_id, outcome, report: ScreeningReport):
    # get CV sections directly by candidate_id for accurate highlight
    sections = get_cv_sections(candidate_id)
    highlight = "Strong application with relevant experience."
    if sections:
        # find experience or projects section for highlight
        for s in sections:
            sec_type = s["meta"].get("section_type", "")
            if sec_type in ("experience", "projects"):
                highlight = s["text"][:300]
                break

    tone = {
        "SHORTLIST": "SHORTLIST",
        "REJECTION_EARLY": "REJECTION_EARLY_STAGE",
        "REJECTION_LATE": "REJECTION_LATE_STAGE"
    }.get(outcome, outcome)

    candidate_name = report.candidate_name
    role_title = report.role_applied
    rationale = report.rationale or ""

    def call(extra=None):
        msgs = registry.get_messages("communications",
            candidate_name=candidate_name,
            role_title=role_title,
            outcome=tone,
            cv_highlight=highlight,
            rationale=rationale)
        if extra:
            msgs.append({"role": "user", "content": extra})
        return chat(msgs, temp=0.5)

    email = call()

    bad = [p for p in BANNED if p in email.lower()]
    if bad:
        email = call(extra=f"Rewrite the email completely. Do not use these phrases: {bad}. Use the candidate's actual name '{candidate_name}' at least twice.")
        retry_log.append({"candidate_id": candidate_id, "banned": bad})
        return {"email_body": email, "tone_used": tone, "retry_count": 1}

    return {"email_body": email, "tone_used": tone, "retry_count": 0}


class _Chain:
    def invoke(self, inp):
        return run_comms(inp["candidate_id"], inp["outcome"], inp["screening_report"])


comms_chain = _Chain()