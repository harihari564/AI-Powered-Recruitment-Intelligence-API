"""Tests for screening outcomes and evaluation scoring. No model or database needed."""

import json
from unittest.mock import patch

import pytest

from chains.screening import resolve_outcome, run_screening
from evaluation.metrics import evidence_in_cv, summarize_screening


def row(human, system=None, breaker=False, system_breaker=False):
    base = {"human_decision": human, "human_score": 5, "human_deal_breaker": breaker}
    if system is None:
        return {**base, "error": "crashed"}
    return {
        **base,
        "system_decision": system,
        "system_score": 7,
        "system_deal_breaker": system_breaker,
    }


def test_deal_breaker_without_decision_is_a_rejection():
    raw = {"deal_breaker_triggered": True, "decision": None, "overall_score": None}
    assert resolve_outcome(raw) == ("REJECT", 1, True)


def test_deal_breaker_overrides_a_shortlist():
    raw = {"deal_breaker_triggered": True, "decision": "SHORTLIST", "overall_score": 9}
    assert resolve_outcome(raw)[0] == "REJECT"


@pytest.mark.parametrize(
    "raw",
    [{}, {"decision": None, "overall_score": 5}, {"decision": "HOLD", "overall_score": None}],
)
def test_incomplete_reply_is_an_error_not_a_hold(raw):
    with pytest.raises(RuntimeError):
        resolve_outcome(raw)


def test_early_stop_reply_goes_through_full_screening():
    reply = json.dumps(
        {
            "deal_breaker_triggered": True,
            "deal_breaker_reason": "No degree",
            "essential_skills": None,
            "decision": None,
        }
    )
    sections = [{"text": "CV", "meta": {"candidate_name": "Test"}}]
    with (
        patch("chains.screening.get_cv_sections", return_value=sections),
        patch("chains.screening.get_jd_rubric", return_value={}),
        patch("chains.screening.chat", side_effect=[reply, "not json"]),
    ):
        response = run_screening("C999", "Data Analyst")
    assert response.screening.decision == "REJECT"
    assert response.screening.rationale == "No degree"
    # The bias reply was unusable, which must not look like a clean audit.
    assert response.bias_audit.overall_risk == "unknown"
    assert response.bias_audit.error


def test_failures_count_as_wrong():
    summary = summarize_screening([row("SHORTLIST", "SHORTLIST"), row("REJECT")])
    assert summary["accuracy_pct"] == 50.0
    assert summary["accuracy_completed_only_pct"] == 100.0
    assert summary["failed"] == 1
    assert summary["recall_by_decision_pct"] == {"REJECT": 0.0, "SHORTLIST": 100.0}


def test_no_deal_breaker_cases_is_not_100_percent():
    summary = summarize_screening([row("SHORTLIST", "SHORTLIST")])
    assert summary["deal_breaker_recall_pct"] is None
    assert summary["deal_breaker_precision_pct"] is None


def test_deal_breaker_precision_and_recall():
    summary = summarize_screening(
        [
            row("REJECT", "REJECT", breaker=True, system_breaker=True),
            row("REJECT", breaker=True),
            row("HOLD", "REJECT", system_breaker=True),
        ]
    )
    assert summary["deal_breaker_recall_pct"] == 50.0
    assert summary["deal_breaker_precision_pct"] == 50.0


def test_evidence_must_be_in_the_cv():
    assert evidence_in_cv("Built APIs, in Python.", "She built APIs in Python at Acme")
    assert not evidence_in_cv("Built APIs in Rust", "She built APIs in Python at Acme")
    assert not evidence_in_cv("", "anything")
