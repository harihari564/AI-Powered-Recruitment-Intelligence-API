"""
tests/test_api.py — 12 pytest tests for TalentLens.
Run: pytest tests/ -v
"""
import json, pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
API_KEY = "testkey123"
ADMIN_KEY = "adminkey789"
H = {"X-API-Key": API_KEY}
AH = {"X-API-Key": API_KEY, "X-Admin-Key": ADMIN_KEY}

def mock_screening(decision="SHORTLIST", score=8, deal_breaker=False):
    from chains.models import ScreeningReport, BiasAuditReport, ScreeningResponse
    from datetime import datetime
    r = ScreeningReport(
        candidate_id="C001", candidate_name="Priya Nair",
        role_applied="Junior Software Engineer",
        deal_breaker_triggered=deal_breaker,
        deal_breaker_reason="No degree" if deal_breaker else None,
        essential_skills=[], desirable_skills=[],
        overall_score=score,
        decision="REJECT" if deal_breaker else decision,
        rationale="Strong candidate.", screened_at=datetime.utcnow()
    )
    b = BiasAuditReport(screened_report_id="C001", flags=[], overall_risk="none", recommendation="Clean.")
    return ScreeningResponse(screening=r, bias_audit=b)

def mock_pack():
    from chains.models import InterviewPack, InterviewQuestion
    qs = (
        [InterviewQuestion(question_text=f"Tell me about X {i}?", question_type="competency",
                           cv_evidence="Built APIs", scoring_guide="Good.") for i in range(3)] +
        [InterviewQuestion(question_text=f"Walk me through Y {i}?", question_type="technical",
                           cv_evidence="Used Python", scoring_guide="Good.") for i in range(3)] +
        [InterviewQuestion(question_text=f"Given Z {i}, how would you?", question_type="situational",
                           cv_evidence="GitHub project", scoring_guide="Good.") for i in range(2)]
    )
    return InterviewPack(candidate_id="C001", role_title="Junior Software Engineer", questions=qs)


# 1 — index runs and probes pass
def test_index_runs():
    with patch("rag.index.index_all_cvs") as mc, \
         patch("rag.index.index_all_jds"), \
         patch("rag.index.run_probes", return_value=4), \
         patch("app.routers.index.get_indexed_counts", return_value=(25, 5)), \
         patch("app.cache.flush_all"):
        mc.return_value = (MagicMock(), 0)
        r = client.post("/index", json={"target": "all"}, headers=H)
    assert r.status_code == 200
    assert r.json()["status"] == "done"
    assert "probe_results" in r.json()


# 2 — screen returns valid report
def test_screen_valid():
    with patch("app.routers.screen.run_screening", return_value=mock_screening()):
        r = client.post("/screen", json={"candidate_id": "C001", "role_title": "Junior Software Engineer"}, headers=H)
    assert r.status_code == 200
    s = r.json()["screening"]
    assert s["candidate_id"] == "C001"
    assert s["decision"] in ("SHORTLIST", "HOLD", "REJECT")
    assert 1 <= s["overall_score"] <= 10


# 3 — unknown candidate returns 404
def test_screen_unknown_404():
    with patch("app.routers.screen.run_screening", side_effect=ValueError("Candidate ZZZZ not found")):
        r = client.post("/screen", json={"candidate_id": "ZZZZ", "role_title": "Data Analyst"}, headers=H)
    assert r.status_code == 404


# 4 — deal-breaker triggers REJECT
def test_screen_deal_breaker():
    with patch("app.routers.screen.run_screening", return_value=mock_screening(deal_breaker=True)):
        r = client.post("/screen", json={"candidate_id": "C999", "role_title": "Junior Software Engineer"}, headers=H)
    assert r.status_code == 200
    s = r.json()["screening"]
    assert s["deal_breaker_triggered"] is True
    assert s["decision"] == "REJECT"


# 5 — batch screen returns all results
def test_batch_screen():
    def side(cid, role):
        d = "SHORTLIST" if cid == "C001" else ("REJECT" if cid == "C002" else "HOLD")
        return mock_screening(decision=d)
    with patch("app.routers.screen.run_screening", side_effect=side):
        r = client.post("/screen/batch",
                        json={"candidate_ids": ["C001", "C002", "C003"], "role_title": "Data Analyst"},
                        headers=H)
    assert r.status_code == 200
    d = r.json()
    assert len(d["results"]) == 3
    assert d["shortlisted"] == 1
    assert d["rejected"] == 1
    assert d["on_hold"] == 1


# 6 — interview pack returns exactly 8 questions
def test_interview_pack_8_questions():
    with patch("app.routers.interview.run_screening", return_value=mock_screening()), \
         patch("app.routers.interview.run_interview_pack", return_value=mock_pack()):
        r = client.post("/interview-pack",
                        json={"candidate_id": "C001", "role_title": "Junior Software Engineer"},
                        headers=H)
    assert r.status_code == 200
    qs = r.json()["questions"]
    assert len(qs) == 8
    types = [q["question_type"] for q in qs]
    assert types.count("competency") == 3
    assert types.count("technical") == 3
    assert types.count("situational") == 2


# 7 — comms shortlist has no banned phrases
def test_comms_no_banned():
    banned = ["we had many strong candidates", "unfortunately", "at this time", "moving forward with other candidates"]
    email = "Dear Priya,\n\nWe loved your FastAPI project. Priya, we will be in touch soon.\n\nBest,\nTeam"
    mock_result = {"email_body": email, "tone_used": "SHORTLIST", "retry_count": 0}
    sections = [{"text": "CV", "meta": {"candidate_name": "Priya Nair", "role_applied": "Junior Software Engineer"}}]
    with patch("app.routers.comms.get_cv_sections", return_value=sections), \
         patch("app.routers.comms.run_screening", return_value=mock_screening()), \
         patch("app.routers.comms.run_comms", return_value=mock_result):
        r = client.post("/comms", json={"candidate_id": "C001", "outcome": "SHORTLIST"}, headers=H)
    assert r.status_code == 200
    body = r.json()["email_body"].lower()
    for phrase in banned:
        assert phrase not in body


# 8 — chat creates session
def test_chat_creates_session():
    mock_r = {"answer": "Top candidates are C001.", "thought_trace": [], "tools_used": []}
    with patch("chains.agent.run_agent", return_value=mock_r):
        r = client.post("/chat", json={"question": "Who are the top candidates?"}, headers=H)
    assert r.status_code == 200
    assert "session_id" in r.json()
    assert len(r.json()["session_id"]) > 0


# 9 — chat follow-up uses memory
def test_chat_followup():
    history = [{"role": "human", "content": "Tell me about candidates."},
               {"role": "assistant", "content": "C002 is top."}]
    mock_r = {"answer": "C002 had highest score.", "thought_trace": [], "tools_used": []}
    with patch("app.routers.chat.load_session", return_value=history), \
         patch("app.routers.chat.save_session"), \
         patch("chains.agent.run_agent", return_value=mock_r):
        r = client.post("/chat",
                        json={"question": "Which had highest score?", "session_id": "test-123"},
                        headers=H)
    assert r.status_code == 200
    assert r.json()["session_id"] == "test-123"


# 10 — cache hit on repeated screen
def test_cache_hit():
    cached = {
        "screening": {"candidate_id": "C001", "candidate_name": "Priya Nair",
                      "role_applied": "Junior Software Engineer", "deal_breaker_triggered": False,
                      "deal_breaker_reason": None, "essential_skills": [], "desirable_skills": [],
                      "overall_score": 8, "decision": "SHORTLIST", "rationale": "Strong.",
                      "screened_at": "2024-01-01T00:00:00"},
        "bias_audit": {"screened_report_id": "C001", "flags": [], "overall_risk": "none", "recommendation": "Clean."},
        "cached": False, "retrieval_scores": []
    }
    with patch("app.routers.screen.get_cached", return_value=(cached, 300)):
        r = client.post("/screen",
                        json={"candidate_id": "C001", "role_title": "Junior Software Engineer"},
                        headers=H)
    assert r.status_code == 200
    assert r.json()["cached"] is True
    assert r.json()["cache_age_seconds"] == 300


# 11 — cache invalidated after reindex
# 11 — cache invalidated after reindex
def test_cache_invalidated():
    with patch("rag.index.reindex_candidate"), \
         patch("rag.index.run_probes", return_value=4), \
         patch("app.routers.index.get_indexed_counts", return_value=(25, 5)), \
         patch("app.routers.index.invalidate_candidate", return_value=2) as inv:
        r = client.post("/index", json={"target": "C001"}, headers=H)
    assert r.status_code == 200
    inv.assert_called()

    with patch("app.routers.screen.get_cached", return_value=(None, None)), \
         patch("app.routers.screen.run_screening", return_value=mock_screening()), \
         patch("app.routers.screen.set_cached"):
        r = client.post("/screen",
                        json={"candidate_id": "C001", "role_title": "Junior Software Engineer"},
                        headers=H)
    assert r.status_code == 200
    assert r.json()["cached"] is False


# 12 — admin auth
def test_admin_auth():
    r = client.get("/admin/usage")
    assert r.status_code == 401

    r = client.get("/admin/usage", headers={"X-API-Key": API_KEY})
    assert r.status_code == 403

    with patch("app.routers.admin.get_usage", return_value={}), \
         patch("app.routers.admin.get_indexed_counts", return_value=(25, 5)), \
         patch("app.routers.admin._r") as mr:
        mr.return_value.keys.return_value = []
        r = client.get("/admin/usage", headers=AH)
    assert r.status_code == 200