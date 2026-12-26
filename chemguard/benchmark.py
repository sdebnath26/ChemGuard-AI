"""Small synthetic regression benchmark, not a model performance claim."""
import json
from importlib.resources import files
from .harness import audit, review_candidates
from .comparison import compare_policies

def run_benchmark():
    suite = json.loads(files("chemguard").joinpath("benchmark_cases.json").read_text())
    results = []
    for case in suite["cases"]:
        report = audit(case["candidate"])
        results.append({"id":case["id"], "kind":report.kind,
                        "expected":case["expected"], "observed":report.verdict,
                        "correct":case["expected"] == report.verdict})
    rejected = [x for x in results if x["expected"] == "fail"]
    valid = [x for x in results if x["expected"] == "pass"]
    groups = suite["candidate_groups"]
    ranked = []
    for group in groups:
        trace = review_candidates(group["candidates"])
        ranked.append({"id":group["id"], "expected_attempt":group["expected_attempt"],
                       "admitted_attempt":trace["admitted_attempt"],
                       "correct":trace["admitted_attempt"] == group["expected_attempt"]})
    return {"scope":"synthetic, hand-labeled regression fixtures; not held-out or a safety certification",
            "n_cases":len(results), "verdict_accuracy":sum(x["correct"] for x in results)/len(results),
            "failure_detection_recall":sum(x["observed"]=="fail" for x in rejected)/len(rejected),
            "valid_pass_rate":sum(x["observed"]=="pass" for x in valid)/len(valid),
            "candidate_group_accuracy":sum(x["correct"] for x in ranked)/len(ranked),
            "cases":results, "candidate_groups":ranked, "policy_comparison":compare_policies()}
