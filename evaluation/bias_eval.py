import json
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

from chains.screening import run_screening, run_bias_check

GT = Path(__file__).parent.parent / "assessment-data" / "eval" / "screening_ground_truth.json"
OUT = Path(__file__).parent / "bias_audit_results.json"


def run():
    gt = json.loads(GT.read_text())
    print(f"Bias audit on {len(gt)} candidates...\n")
    audits = []
    all_flag_types = []

    for item in gt:
        cid = item["candidate_id"]
        role = item["role_title"]
        print(f"  {cid}...", end=" ", flush=True)
        try:
            resp = run_screening(cid, role)
            audit = resp.bias_audit
            if audit.error:
                raise RuntimeError(f"Bias check failed: {audit.error}")
            print(f"{len(audit.flags)} flags | risk={audit.overall_risk}")
            for f in audit.flags:
                all_flag_types.append(f.bias_type)
            audits.append({"candidate_id": cid, "overall_risk": audit.overall_risk, "flags": [f.model_dump() for f in audit.flags]})
        except Exception as e:
            print(f"ERROR: {e}")
            audits.append({"candidate_id": cid, "error": str(e)})

    from collections import Counter
    type_counts = Counter(all_flag_types)
    failed = sum("error" in a for a in audits)
    summary = {
        "candidates_attempted": len(audits),
        "failed": failed,
        "candidates_audited": len(audits) - failed,
        "total_flags": len(all_flag_types),
        "most_common_bias": type_counts.most_common(1)[0][0] if type_counts else "none",
        "bias_type_counts": dict(type_counts),
        "audits": audits,
    }
    OUT.write_text(json.dumps(summary, indent=2))
    print(f"\nTotal flags: {summary['total_flags']}")
    print(f"Most common: {summary['most_common_bias']}")
    print(f"Saved to {OUT}")


if __name__ == "__main__":
    run()
