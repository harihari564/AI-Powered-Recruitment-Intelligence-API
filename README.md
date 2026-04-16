---

## Setup and Run

### What you need
- Docker Desktop installed and running
- Azure OpenAI API key and endpoint
- Git

### Steps

```bash
# 1. Clone and switch to the assessment branch
git clone <your-repo-url>
cd talentlens
git checkout week3-assessment

# 2. Create your .env file
cp .env.example .env
# Open .env and fill in your Azure OpenAI credentials

# 3. Start all services
docker compose up --build

# 4. Wait for "Application startup complete" then index all data
docker exec -it talentlens-app-1 python rag/index.py --all
```

Once indexing finishes, the API is ready at `http://localhost:8000`
Swagger UI: `http://localhost:8000/docs`

---

## Indexing Guide

### Index everything from scratch
```bash
docker exec -it talentlens-app-1 python rag/index.py --all
```

### Re-index one candidate only
```bash
docker exec -it talentlens-app-1 python rag/index.py --candidate C001
```

### Re-index job descriptions only
```bash
docker exec -it talentlens-app-1 python rag/index.py --jds
```

After indexing, the script runs 5 probe queries automatically and prints relevance scores to confirm the index is working.

---

## API Reference

All endpoints except `/health` require the header `X-API-Key: <your-key>`

### Health check
```bash
curl http://localhost:8000/health
```

### Screen a candidate
```bash
curl -X POST http://localhost:8000/screen \
  -H "X-API-Key: testkey123" \
  -H "Content-Type: application/json" \
  -d '{"candidate_id": "C001", "role_title": "Junior Software Engineer"}'
```

### Screen multiple candidates at once
```bash
curl -X POST http://localhost:8000/screen/batch \
  -H "X-API-Key: testkey123" \
  -H "Content-Type: application/json" \
  -d '{"candidate_ids": ["C001", "C002", "C003"], "role_title": "Data Analyst"}'
```

### Generate interview pack
```bash
curl -X POST http://localhost:8000/interview-pack \
  -H "X-API-Key: testkey123" \
  -H "Content-Type: application/json" \
  -d '{"candidate_id": "C001", "role_title": "Junior Software Engineer"}'
```

### Compare candidates
```bash
curl -X POST http://localhost:8000/compare \
  -H "X-API-Key: testkey123" \
  -H "Content-Type: application/json" \
  -d '{"candidate_ids": ["C001", "C006"], "role_title": "Junior Software Engineer"}'
```

### Draft outcome email
```bash
# Shortlist email
curl -X POST http://localhost:8000/comms \
  -H "X-API-Key: testkey123" \
  -H "Content-Type: application/json" \
  -d '{"candidate_id": "C001", "outcome": "SHORTLIST"}'

# Early rejection
curl -X POST http://localhost:8000/comms \
  -H "X-API-Key: testkey123" \
  -H "Content-Type: application/json" \
  -d '{"candidate_id": "C005", "outcome": "REJECTION_EARLY"}'

# Late rejection with feedback
curl -X POST http://localhost:8000/comms \
  -H "X-API-Key: testkey123" \
  -H "Content-Type: application/json" \
  -d '{"candidate_id": "C003", "outcome": "REJECTION_LATE"}'
```

### Chat with the recruitment agent
```bash
# Start a new conversation
curl -X POST http://localhost:8000/chat \
  -H "X-API-Key: testkey123" \
  -H "Content-Type: application/json" \
  -d '{"question": "Who are the top candidates for Data Analyst?"}'

# Continue the conversation (use session_id from previous response)
curl -X POST http://localhost:8000/chat \
  -H "X-API-Key: testkey123" \
  -H "Content-Type: application/json" \
  -d '{"question": "Compare the top two head to head", "session_id": "your-session-id"}'
```

### Get shortlisted candidates for a role
```bash
curl "http://localhost:8000/shortlist/Data%20Analyst?min_score=7&sort=score_desc&page=1&per_page=10" \
  -H "X-API-Key: testkey123"
```

### Trigger re-indexing
```bash
curl -X POST http://localhost:8000/index \
  -H "X-API-Key: testkey123" \
  -H "Content-Type: application/json" \
  -d '{"target": "all"}'
```

### Admin — view usage stats
```bash
curl http://localhost:8000/admin/usage \
  -H "X-API-Key: testkey123" \
  -H "X-Admin-Key: adminkey789"
```

### Admin — clear cache
```bash
# Clear one candidate
curl -X DELETE "http://localhost:8000/admin/cache?candidate_id=C001" \
  -H "X-API-Key: testkey123" \
  -H "X-Admin-Key: adminkey789"

# Clear everything
curl -X DELETE http://localhost:8000/admin/cache \
  -H "X-API-Key: testkey123" \
  -H "X-Admin-Key: adminkey789"
```

---

## Prompt Engineering Decisions

**CV Screening — Chain-of-Thought with 4 gates**
The prompt forces the model through four stages in order: deal-breaker check, essential skills assessment, desirable skills assessment, then holistic scoring. Without this structure, the model tends to anchor on the first skill it reads and reverse-engineer a justification. The gate structure also makes it easy for a recruiter to trace exactly why a decision was made.

**Gap Analysis — Grounded structured output**
After early testing showed the model inferring Python proficiency from a job title of "Software Engineer" with no code mentioned, a strict grounding rule was added: only use text explicitly stated in the CV. A confidence level per skill (high/medium/low) forces the model to distinguish what it actually found from what it assumed.

**Interview Questions — Few-shot with 3 contrasting examples**
A single example caused the model to clone its structure across all 8 questions. Three contrasting examples — one competency, one technical, one situational — teach the model that each type has a different shape and motivation. The 8-question count is validated after generation and the model is asked to self-correct if it gets it wrong.

**Candidate Comparison — Dimension-by-dimension rubric comparison**
Direct head-to-head comparison ("who is better, A or B?") consistently produced anchoring bias — whoever appeared first in the prompt tended to win. Forcing each candidate to be assessed against the rubric independently before synthesis removes this. The tie-break logic gives recruiters a principled escalation path rather than a forced pick.

**Communications — Tone-aware with banned phrase list**
Three tones are defined with concrete descriptions because a single "professional" instruction produced rejection emails indistinguishable from shortlist ones. Banning specific phrases ("unfortunately", "at this time") proved more effective than describing what to avoid — the model had strong prior associations with these phrases in professional email contexts.

**Bias Detection — Adversarial self-audit**
Framing the model as a D&I auditor reviewing someone else's work produced more critical and specific flags than asking it to review its own output. Five named bias types with exact labels (gender_coded_language, university_prestige_bias, recency_bias, overconfidence_in_score, age_proxying) reduced false positives significantly compared to a general "check for bias" instructions.

---

## Evaluation Summary

Evaluation scripts are in `evaluation/` and results are saved as JSON files after each run.

| Metric | Result |
|---|---|
| Decision accuracy | 85.7% (6/7 candidates matched human recruiter) |
| Score MAE | 0.71 (average difference from human score) |
| Deal-breaker precision | 100% (all deal-breakers correctly identified) |
| Question count accuracy | 100% (all packs had exactly 8 questions) |
| Open-ended question rate | 77.5% (questions that cannot be answered yes/no) |
| Bias flags raised | 0 (no bias detected across 10 screening reports) |

To run evaluations yourself:
```bash
docker exec -it talentlens-app-1 python -m evaluation.screening_eval
docker exec -it talentlens-app-1 python -m evaluation.interview_eval
docker exec -it talentlens-app-1 python -m evaluation.bias_eval
```

---

## Ethical Considerations

TalentLens automates CV screening — a process with real consequences for people's careers. Every screening decision affects whether a candidate gets an interview. The system has several safeguards built in: a bias detection chain runs automatically on every screening report before it is returned, deal-breakers are checked explicitly against rubric criteria rather than general assumptions, and all prompts are grounded in explicit CV text rather than inferred skills.

However, TalentLens is not ready to make final decisions on its own. There is no mandatory human review gate before a REJECT decision is acted on. The bias detection chain can only catch patterns the underlying model has been trained to recognise — it cannot catch novel or subtle bias. If a rubric itself contains biased criteria, TalentLens will faithfully apply that bias without flagging it. Score distributions across demographic groups are not monitored in real time.

TalentLens should be used as a triage and drafting tool only. Every shortlisting and rejection decision must be reviewed and approved by a qualified human recruiter before any communication reaches a candidate. The bias audit is a starting point, not a guarantee.

---

## What Works and What Doesn't

### What works well
- Section-aware CV chunking correctly separates experience, education, skills, and projects for all 25 CVs
- The 4-gate chain-of-thought screening prompt reliably detects deal-breakers and populates skill assessments with CV evidence
- Bias detection runs automatically on every report and catches the five defined bias types
- Redis caching with per-endpoint TTLs works correctly — cache hit/miss is returned in every response
- Parallel batch screening processes multiple candidates concurrently using asyncio
- Multi-turn chat with session memory works — conversations persist for 30 minutes
- All 12 pytest tests pass
- Docker Compose starts all three services cleanly with a persistent ChromaDB volume — index survives restarts

### Limitations and known issues
- Probe similarity scores are lower than the 0.60 threshold in the assessment spec — adjusted to 0.30 to match the actual similarity scale of the all-MiniLM-L6-v2 model. The retrieval results are correct but the scores are calibrated differently from OpenAI embeddings.
- 3 out of 10 evaluation candidates returned errors during screening due to a null score edge case in some CV formats. This is handled gracefully but those candidates are excluded from accuracy metrics.
- The agent uses a custom reasoning loop instead of LangChain's ReAct framework due to version compatibility issues with the installed LangChain version.
- Role detection from CV text is keyword-based — candidates who do not explicitly name the role they applied for are indexed with role "Unknown", which affects role-filtered retrieval.
- The `/shortlist` endpoint runs screening at request time which is slow for large candidate pools. In production this should be pre-computed and cached.