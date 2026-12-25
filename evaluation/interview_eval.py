import json
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

from chains.screening import run_screening
from chains.interview import run_interview_pack
from evaluation.metrics import evidence_in_cv, pct
from rag.retriever import get_cv_sections

GT_FILE = Path(__file__).parent.parent / "assessment-data" / "eval" / "screening_ground_truth.json"
OUT_FILE = Path(__file__).parent / "interview_eval_results.json"

def is_open_ended(q):
    bad = ["do ", "did ", "can ", "could ", "would ", "have ", "has ",
           "is ", "are ", "was ", "were ", "will ", "should "]
    return not any(q.strip().lower().startswith(b) for b in bad)

def run():
    gt = json.loads(GT_FILE.read_text())

    
    shortlisted = [item for item in gt if item["human_decision"] == "SHORTLIST"][:5]
    print(f"Evaluating interview packs for {len(shortlisted)} shortlisted candidates...\n")

    results = []
    count_correct = 0
    open_ended_checks = []
    evidence_checks = []

    for item in shortlisted:
        cid = item["candidate_id"]
        role = item["role_title"]
        print(f"  {cid} ({role})...", end=" ", flush=True)
        try:
            resp = run_screening(cid, role)
            pack = run_interview_pack(cid, role, resp.screening)
            qs = pack.questions
            total = len(qs)
            types = {t: sum(1 for q in qs if q.question_type == t)
                     for t in ["competency","technical","situational"]}
            count_ok = (total == 8 and types["competency"] == 3
                        and types["technical"] == 3 and types["situational"] == 2)
            if count_ok: count_correct += 1
            oe = [is_open_ended(q.question_text) for q in qs]
            open_ended_checks.extend(oe)
            oe_rate = sum(oe)/len(oe) if oe else 0
            cv_text = "\n".join(s["text"] for s in get_cv_sections(cid))
            verbatim = [evidence_in_cv(q.cv_evidence, cv_text) for q in qs]
            evidence_checks.extend(verbatim)
            print(f"{'OK' if count_ok else 'FAIL'} | {total} questions | OE={oe_rate:.0%}")
            results.append({
                "candidate_id": cid, "role_title": role,
                "total_questions": total, "type_distribution": types,
                "count_correct": count_ok,
                "open_ended_rate": round(oe_rate, 3),
                "questions": [{"text": q.question_text, "type": q.question_type,
                               "evidence": q.cv_evidence, "evidence_verbatim": v}
                              for q, v in zip(qs, verbatim)]
            })
        except Exception as e:
            print(f"ERROR: {e}")
            results.append({"candidate_id": cid, "error": str(e)})

    n = len([r for r in results if "error" not in r])
    count_acc = pct(count_correct, len(results))
    oe_rate = round(sum(open_ended_checks)/len(open_ended_checks)*100, 1) if open_ended_checks else 0

    summary = {
        "packs_attempted": len(results),
        "packs_completed": n,
        "question_count_accuracy_pct": count_acc,
        "open_ended_rate_pct": oe_rate,
        "evidence_verbatim_pct": pct(sum(evidence_checks), len(evidence_checks)),
        "results": results
    }
    OUT_FILE.write_text(json.dumps(summary, indent=2))
    print(f"\nCount accuracy: {count_acc}%")
    print(f"Open-ended rate: {oe_rate}%")
    print(f"Saved: {OUT_FILE}")

if __name__ == "__main__": run()