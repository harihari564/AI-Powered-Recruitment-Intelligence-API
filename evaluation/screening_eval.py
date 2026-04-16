import json
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

from chains.screening import run_screening

GT_FILE = Path(__file__).parent.parent / "assessment-data" / "eval" / "screening_ground_truth.json"
OUT_FILE = Path(__file__).parent / "screening_eval_results.json"

def run():
    gt = json.loads(GT_FILE.read_text())
    results = []; correct = 0; score_errors = []; db_hits = 0; db_total = 0
    print(f"Evaluating {len(gt)} candidates...\n")
    for item in gt:
        cid = item["candidate_id"]
        role = item["role_title"]
        human_dec = item["human_decision"]
        human_score = item.get("human_score", 5)
        human_db = item.get("deal_breaker_triggered", False)
        print(f"  {cid} ({role})...", end=" ", flush=True)
        try:
            resp = run_screening(cid, role)
            s = resp.screening
            match = s.decision == human_dec
            err = abs(s.overall_score - human_score)
            score_errors.append(err)
            if match: correct += 1
            if human_db:
                db_total += 1
                db_hits += int(s.deal_breaker_triggered)
            reason = f"System:{s.decision}({s.overall_score}) Human:{human_dec}({human_score}) — {s.rationale}" if not match else ""
            print(f"{'MATCH' if match else 'MISMATCH'} ({s.decision})")
            results.append({
                "candidate_id": cid, "role_title": role,
                "system_decision": s.decision, "human_decision": human_dec,
                "system_score": s.overall_score, "human_score": human_score,
                "match": match, "score_error": err,
                "rationale": s.rationale, "mismatch_reason": reason
            })
        except Exception as e:
            print(f"ERROR: {e}")
            results.append({"candidate_id": cid, "error": str(e)})

    n = len([r for r in results if "error" not in r])
    summary = {
        "total": n,
        "decision_accuracy_pct": round(correct/n*100, 1) if n else 0,
        "score_mae": round(sum(score_errors)/len(score_errors), 2) if score_errors else 0,
        "deal_breaker_precision_pct": round(db_hits/db_total*100, 1) if db_total else 100.0,
        "results": results
    }
    OUT_FILE.write_text(json.dumps(summary, indent=2))
    print(f"\nAccuracy: {summary['decision_accuracy_pct']}%")
    print(f"Score MAE: {summary['score_mae']}")
    print(f"Deal-breaker precision: {summary['deal_breaker_precision_pct']}%")
    print(f"Saved: {OUT_FILE}")

if __name__ == "__main__": run()