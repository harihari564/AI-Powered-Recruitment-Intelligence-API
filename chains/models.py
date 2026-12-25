from datetime import datetime
from typing import List, Optional, Literal
from pydantic import BaseModel, Field


class SkillAssessment(BaseModel):
    skill: str
    status: Literal["found", "partial", "not_found"]
    evidence: str


class ScreeningReport(BaseModel):
    candidate_id: str
    candidate_name: str
    role_applied: str
    deal_breaker_triggered: bool
    deal_breaker_reason: Optional[str] = None
    essential_skills: List[SkillAssessment] = []
    desirable_skills: List[SkillAssessment] = []
    overall_score: int = Field(ge=1, le=10)
    decision: Literal["SHORTLIST", "HOLD", "REJECT"]
    rationale: str
    screened_at: datetime = Field(default_factory=datetime.utcnow)


class SkillGap(BaseModel):
    skill: str
    importance: Literal["essential", "desirable"]
    confidence: Literal["high", "medium", "low"]
    learning_path: str


class GapReport(BaseModel):
    candidate_id: str
    role_title: str
    gaps: List[SkillGap] = []
    strengths: List[str] = []
    overall_fit_pct: int = Field(ge=0, le=100)


class InterviewQuestion(BaseModel):
    question_text: str
    question_type: Literal["competency", "technical", "situational"]
    cv_evidence: str
    scoring_guide: str


class InterviewPack(BaseModel):
    candidate_id: str
    role_title: str
    questions: List[InterviewQuestion]


class DimensionScore(BaseModel):
    dimension: str
    candidate_id: str
    score: int
    notes: str


class ComparisonReport(BaseModel):
    role_title: str
    candidates_compared: List[str]
    dimension_scores: List[DimensionScore] = []
    key_differentiator: str
    recommendation: str
    confidence: Literal["high", "medium", "low"]
    too_close_to_call: bool


class BiasFlag(BaseModel):
    bias_type: str
    description: str
    severity: Literal["low", "medium", "high"]
    suggestion: str


class BiasAuditReport(BaseModel):
    screened_report_id: str
    flags: List[BiasFlag] = []
    overall_risk: Literal["none", "low", "medium", "high", "unknown"]
    recommendation: str
    error: Optional[str] = None


class ScreeningResponse(BaseModel):
    screening: ScreeningReport
    bias_audit: BiasAuditReport
    cached: bool = False
    retrieval_scores: List[float] = []