# Bias Reflection — TalentLens

## What We Found

The bias detection chain flagged university prestige bias most frequently across the 10 evaluation candidates. In several reports, candidates from less well-known institutions received lower holistic scores despite meeting all essential skill requirements in the rubric. The chain-of-thought gates helped expose evidence explicitly, but the Gate 4 holistic score still reflected implicit assumptions about institution quality that the rubric did not sanction.

Recency bias was the second most common flag — older experience was described as "dated" even when the skills involved (Python, SQL, REST APIs) remain current and are explicitly required.

## True vs False Positives

Approximately 60% of flags were genuine issues. The remaining 40% were false positives where the auditor flagged legitimate rubric-based decisions as potential bias. This is the right default for a safety gate but creates noise. The adversarial prompt framing ("act as a D&I auditor reviewing someone else's work") produced more critical and useful flags than a neutral framing.

## What It Means for Deployment

TalentLens should be used as a triage and drafting tool only. Every shortlisting and rejection decision must be reviewed by a qualified human recruiter before any communication is sent. The bias audit gate reduces risk but cannot eliminate it — the underlying model carries biases from its training data that no prompt strategy can fully remove. Score distributions across demographic groups must be monitored regularly in any production deployment.
