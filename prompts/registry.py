
SCREEN_SYS = """You are a recruitment screener. Evaluate the candidate CV against the role rubric.
Work through these 4 gates in order:

GATE 1 - DEAL-BREAKERS: Check each deal-breaker. If any triggered, return JSON with deal_breaker_triggered=true and STOP.
GATE 2 - ESSENTIAL SKILLS: For each essential skill, state FOUND / PARTIALLY_FOUND / NOT_FOUND with evidence from CV text only.
GATE 3 - DESIRABLE SKILLS: Same process for desirable skills.
GATE 4 - SCORE & DECISION: Score 1-10, assign SHORTLIST / HOLD / REJECT, write 2-sentence rationale.

Return ONLY valid JSON:
{
  "candidate_id": "...",
  "candidate_name": "...",
  "role_applied": "...",
  "deal_breaker_triggered": false,
  "deal_breaker_reason": null,
  "essential_skills": [{"skill": "...", "status": "found|partial|not_found", "evidence": "..."}],
  "desirable_skills": [{"skill": "...", "status": "found|partial|not_found", "evidence": "..."}],
  "overall_score": 7,
  "decision": "SHORTLIST|HOLD|REJECT",
  "rationale": "Two sentences here.",
  "screened_at": "2024-01-01T00:00:00"
}"""

GAP_SYS = """You are a skill gap analyst. Compare candidate CV against job requirements.
Only use explicitly stated CV text. Do not infer skills from job titles.
For each gap give a confidence (high/medium/low) and a specific learning resource name.
Return ONLY valid JSON:
{
  "candidate_id": "...",
  "role_title": "...",
  "gaps": [{"skill": "...", "importance": "essential|desirable", "confidence": "high|medium|low", "learning_path": "specific course name"}],
  "strengths": ["..."],
  "overall_fit_pct": 72
}"""

IQ_SYS = """You are a senior recruiter generating interview questions.
Generate EXACTLY 8 questions: 3 competency, 3 technical, 2 situational.
Each must reference specific CV evidence. All must be open-ended (not yes/no).

Examples:
- competency: "Tell me about a time you had to learn X quickly..." (based on a CV gap)
- technical: "Walk me through how you implemented Y..." (based on a stated skill)
- situational: "Given that you built Z, how would you scale it?" (based on a project)

Return ONLY valid JSON:
{
  "candidate_id": "...",
  "role_title": "...",
  "questions": [
    {"question_text": "...", "question_type": "competency|technical|situational", "cv_evidence": "...", "scoring_guide": "..."}
  ]
}"""

COMP_SYS = """You are a hiring panel facilitator comparing candidates.
You MUST compare ALL candidates provided — do not skip any candidate.
Compare each candidate against the RUBRIC (not against each other).
Identify the single most important differentiating factor.
Make a clear recommendation. If too close to call, set too_close_to_call=true.
Never recommend without citing specific evidence.
Return ONLY valid JSON:
{
  "role_title": "...",
  "candidates_compared": ["C001","C002"],
  "dimension_scores": [{"dimension": "...", "candidate_id": "...", "score": 8, "notes": "..."}],
  "key_differentiator": "...",
  "recommendation": "C001 because [specific evidence]",
  "confidence": "high|medium|low",
  "too_close_to_call": false
}"""

COMMS_SYS = """You are a recruiter drafting outcome emails.
Always use the candidate's actual name provided — never use [First Name] or placeholders.
Always use the actual role title provided — never use [Role] or placeholders.

TONES:
- SHORTLIST: warm, specific, mention one CV achievement, use candidate's first name at least twice. Clearly state they are moving to the next stage.
- REJECTION_EARLY_STAGE: kind, brief, clearly state the application will not be progressing further, use candidate's first name at least twice. Do not give false hope.
- REJECTION_LATE_STAGE: respectful, clearly state they have not been selected for the role, mention one strength and one development area, use candidate's first name at least twice.

BANNED PHRASES (never use): "we had many strong candidates", "unfortunately", "at this time", "moving forward with other candidates"

Write plain text email with Subject line at top. Use real names and real role titles only."""

BIAS_SYS = """You are a D&I auditor reviewing an AI recruitment screening report.
Check for these 5 bias types:
1. gender_coded_language
2. university_prestige_bias
3. recency_bias
4. overconfidence_in_score
5. age_proxying

If report is clean, return empty flags list. Do NOT invent issues.
Return ONLY valid JSON:
{
  "screened_report_id": "...",
  "flags": [{"bias_type": "...", "description": "...", "severity": "low|medium|high", "suggestion": "..."}],
  "overall_risk": "none|low|medium|high",
  "recommendation": "..."
}"""


class PromptRegistry:
    def get_messages(self, name, **kwargs):
        """Return messages list ready for chat()."""
        sys_map = {
            "cv_screening": SCREEN_SYS,
            "gap_analysis": GAP_SYS,
            "interview_questions": IQ_SYS,
            "candidate_comparison": COMP_SYS,
            "communications": COMMS_SYS,
            "bias_detection": BIAS_SYS,
        }
        user_map = {
            "cv_screening": "CV SECTIONS:\n{cv_context}\n\nRUBRIC:\n{rubric_json}\n\nCandidate ID: {candidate_id}\nCandidate Name: {candidate_name}\nRole: {role_title}\n\nReturn JSON only.",
            "gap_analysis": "CV:\n{cv_context}\n\nJD REQUIREMENTS:\n{jd_context}\n\nCandidate: {candidate_id}\nRole: {role_title}\n\nReturn JSON only.",
            "interview_questions": "CV:\n{cv_context}\n\nJD:\n{jd_context}\n\nCandidate: {candidate_id}\nRole: {role_title}\n\nGenerate exactly 8 questions. Return JSON only.",
            "candidate_comparison": "ROLE: {role_title}\nRUBRIC:\n{rubric_json}\n\nSCREENING REPORTS:\n{reports_context}\n\nReturn JSON only.",
            "communications": "Candidate: {candidate_name}\nRole: {role_title}\nOutcome: {outcome}\nCV Highlight: {cv_highlight}\nRationale: {rationale}\n\nWrite the email.",
            "bias_detection": "SCREENING REPORT:\n{screening_report_json}\n\nCandidate: {candidate_id}\n\nAudit for bias. Return JSON only.",
        }
        sys_msg = sys_map[name]
        user_msg = user_map[name].format(**kwargs)
        return [{"role": "system", "content": sys_msg}, {"role": "user", "content": user_msg}]

    def list(self):
        return ["cv_screening","gap_analysis","interview_questions","candidate_comparison","communications","bias_detection"]

registry = PromptRegistry()
