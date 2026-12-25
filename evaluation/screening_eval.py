import json
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from chains.screening import run_screening
from evaluation.metrics import summarize_screening

GT_FILE = Path(__file__).parent.parent / "assessment-data" / "eval" / "screening_ground_truth.json"
OUT_FILE = Path(__file__).parent / "screening_eval_results.json"


def run():
    ground_truth = json.loads(GT_FILE.read_text(encoding="utf-8"))
    results = []
    print(f"Evaluating {len(ground_truth)} candidates...\n")
    for item in ground_truth:
        row = {
            "candidate_id": item["candidate_id"],
            "role_title": item["role_title"],
            "human_decision": item["human_decision"],
            "human_score": item["human_score"],
            "human_deal_breaker": item["deal_breaker_triggered"],
        }
        try:
            report = run_screening(item["candidate_id"], item["role_title"]).screening
            row.update(
                system_decision=report.decision,
                system_score=report.overall_score,
                system_deal_breaker=report.deal_breaker_triggered,
                match=report.decision == item["human_decision"],
                rationale=report.rationale,
            )
            verdict = "MATCH" if row["match"] else "MISMATCH"
            print(f"  {row['candidate_id']}: {verdict} ({report.decision})")
        except Exception as e:
            row["error"] = str(e)
            print(f"  {row['candidate_id']}: ERROR {e}")
        results.append(row)

    summary = summarize_screening(results)
    OUT_FILE.write_text(json.dumps({**summary, "results": results}, indent=2), encoding="utf-8")
    print()
    for name, value in summary.items():
        print(f"{name}: {'not measured' if value is None else value}")
    print(f"Saved: {OUT_FILE}")


if __name__ == "__main__":
    run()
