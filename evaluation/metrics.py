"""Scoring for the evaluation scripts. No model calls, so it can be unit tested.

Two rules keep the numbers honest:
- A candidate that crashed counts as wrong, not as missing.
- A metric with no cases is None, never 100%.
"""

import re
from collections import Counter


def pct(part, whole):
    return round(part / whole * 100, 1) if whole else None


def summarize_screening(results):
    """Each result has human_decision, plus system_* fields or an error."""
    done = [r for r in results if "error" not in r]
    correct = sum(r["system_decision"] == r["human_decision"] for r in done)

    human = Counter(r["human_decision"] for r in results)
    baseline_label, baseline_count = human.most_common(1)[0] if human else (None, 0)
    recall = {
        label: pct(
            sum(
                r["human_decision"] == label and r["system_decision"] == label
                for r in done
            ),
            count,
        )
        for label, count in sorted(human.items())
    }

    # Older saved runs did not record what the system said about deal-breakers.
    known = [r for r in done if "system_deal_breaker" in r]
    flagged = [r for r in known if r["system_deal_breaker"]]
    human_breakers = [r for r in results if r["human_deal_breaker"]]
    hits = sum(r["human_deal_breaker"] for r in flagged)

    errors = [abs(r["system_score"] - r["human_score"]) for r in done]
    return {
        "attempted": len(results),
        "failed": len(results) - len(done),
        "accuracy_pct": pct(correct, len(results)),
        "accuracy_completed_only_pct": pct(correct, len(done)),
        "baseline": f"always {baseline_label}",
        "baseline_accuracy_pct": pct(baseline_count, len(results)),
        "recall_by_decision_pct": recall,
        "deal_breaker_cases": len(human_breakers),
        "deal_breaker_recall_pct": pct(hits, len(human_breakers)),
        "deal_breaker_precision_pct": pct(hits, len(flagged)),
        "score_mae_completed_only": round(sum(errors) / len(errors), 2) if errors else None,
    }


def normalize(text):
    return " ".join(re.findall(r"\w+", text.lower()))


def evidence_in_cv(evidence, cv_text):
    """True when the quoted evidence appears word for word in the CV."""
    wanted = normalize(evidence)
    return bool(wanted) and f" {wanted} " in f" {normalize(cv_text)} "
