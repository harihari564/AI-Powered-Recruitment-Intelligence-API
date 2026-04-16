
import json
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

from app.llm import chat
from prompts.registry import registry

OUT = Path(__file__).parent / "validation_results.txt"

SAMPLES = {
    "cv_screening": {
        "cv_context": "EXPERIENCE\nJunior Developer at Acme 2022-2024. Built REST APIs in Python/Django.\nEDUCATION\nBSc Computer Science, 2022.\nSKILLS\nPython, Django, PostgreSQL, Git, Docker.",
        "rubric_json": '{"essential_skills":[{"skill":"Python"}],"deal_breakers":["No degree"]}',
        "candidate_id": "C_TEST",
        "candidate_name": "Test User",
        "role_title": "Junior Software Engineer",
    },
    "gap_analysis": {
        "cv_context": "Skills: Python, SQL. No cloud experience.",
        "jd_context": "Required: Python, SQL, AWS. Desirable: Spark.",
        "candidate_id": "C_TEST",
        "role_title": "Data Analyst",
    },
    "interview_questions": {
        "cv_context": "Built a FastAPI app with PostgreSQL. 2 years Python.",
        "jd_context": "Essential: Python, REST APIs, SQL. Desirable: Docker.",
        "candidate_id": "C_TEST",
        "role_title": "Junior Software Engineer",
    },
    "candidate_comparison": {
        "role_title": "Data Analyst",
        "rubric_json": '{"essential_skills":["Python","SQL"]}',
        "reports_context": "C001: score 8, SHORTLIST. C002: score 6, HOLD.",
    },
    "communications": {
        "candidate_name": "Jane Smith",
        "role_title": "Data Analyst",
        "outcome": "SHORTLIST",
        "cv_highlight": "Built a Tableau dashboard reducing reporting time by 40%.",
        "rationale": "Strong SQL and Python skills with relevant project experience.",
    },
    "bias_detection": {
        "screening_report_json": '{"candidate_id":"C001","decision":"SHORTLIST","overall_score":8,"rationale":"Strong fit.","essential_skills":[],"desirable_skills":[]}',
        "candidate_id": "C001",
    },
}

JSON_PROMPTS = {"cv_screening","gap_analysis","interview_questions","candidate_comparison","bias_detection"}

def validate_all():
    lines = []
    for name in registry.list():
        lines.append(f"\n{'='*50}")
        lines.append(f"PROMPT: {name}")
        lines.append(f"{'='*50}")
        sample = SAMPLES.get(name, {})
        try:
            msgs = registry.get_messages(name, **sample)
            response = chat(msgs, temp=0)
            if name in JSON_PROMPTS:
                try:
                    clean = response.strip().strip("```json").strip("```").strip()
                    parsed = json.loads(clean)
                    lines.append(f"JSON valid: YES")
                    lines.append(f"Keys: {list(parsed.keys())}")
                except Exception as e:
                    lines.append(f"JSON valid: NO — {e}")
                    lines.append(f"Raw: {response[:200]}")
            else:
                lines.append(f"Output type: plain text")
                lines.append(f"Length: {len(response)} chars")
                lines.append(f"Preview: {response[:150]}")
            lines.append("STATUS: PASS")
        except Exception as e:
            lines.append(f"STATUS: FAIL — {e}")

    output = "\n".join(lines)
    print(output)
    OUT.write_text(output)
    print(f"\nSaved to {OUT}")

if __name__ == "__main__":
    validate_all()