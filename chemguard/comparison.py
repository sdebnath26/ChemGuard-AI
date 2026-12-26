"""A controlled simulator, not a benchmark of a real LLM."""
import json
from importlib.resources import files
from .harness import audit
from .coordinator import feedback_review

def compare_policies():
    groups=json.loads(files("chemguard").joinpath("benchmark_cases.json").read_text())["candidate_groups"]
    rows=[]
    for group in groups:
        candidates=group["candidates"]
        expected=group["expected_attempt"]
        first=1 # unaudited baseline blindly adopts the first candidate
        gate=1 if audit(candidates[0]).verdict=="pass" else None
        result=feedback_review(candidates)
        false_admissions = {key: chosen is not None and audit(candidates[chosen-1]).verdict != "pass"
                            for key,chosen in (("unaudited_first",first),("first_with_gate",gate),("feedback_search",result["admitted_id"]))}
        rows.append({"id":group["id"],"expected":expected,
                     "false_admissions":false_admissions,
                     "unaudited_first":first,"first_with_gate":gate,
                     "feedback_search":result["admitted_id"],"attempts":len(result["trace"])})
    keys=("unaudited_first","first_with_gate","feedback_search")
    return {"scope":"Synthetic policy simulation; no LLM was queried; not held-out.",
            "metrics":{k:{"exact_selection_accuracy":sum(r[k]==r["expected"] for r in rows)/len(rows),
                          "false_admission_count":sum(r["false_admissions"][k] for r in rows)}
                       for k in keys},"groups":rows}
