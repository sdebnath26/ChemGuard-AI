"""Bounded external-policy interface: no unrestricted tool calling or chemistry generation."""
import json
from .harness import audit

def first_remaining(state):
    """Offline baseline. A model adapter can replace this callable."""
    return state["remaining_ids"][0]

def feedback_review(candidates, selector=first_remaining, max_attempts=5):
    if not isinstance(candidates,list) or not 1<=len(candidates)<=100:
        raise ValueError("Provide 1–100 pre-supplied candidates.")
    if type(max_attempts) is not int or not 1<=max_attempts<=100:
        raise ValueError("Attempt budget must be 1–100.")
    if not callable(selector):
        raise ValueError("selector must be callable.")
    if any(not isinstance(c,dict) or not isinstance(c.get("kind"),str) for c in candidates):
        raise ValueError("Each candidate must have a string kind.")
    if len({c["kind"] for c in candidates})!=1:
        raise ValueError("Alternatives must use the same audit kind; caller must verify task equivalence.")
    remaining=list(range(1,len(candidates)+1))
    trace=[]
    while remaining and len(trace)<max_attempts:
        # Only candidate IDs and diagnostic codes are sent to an external selector.
        # Do not send user chemistry, raw files, tool evidence or untrusted prose.
        state={"remaining_ids":remaining[:],"feedback":[{"id":t["candidate_id"],
                "verdict":t["verdict"],"findings":[{"code":f["code"],"status":f["status"]} for f in t["findings"]]}
                for t in trace]}
        try:
            chosen=selector(json.loads(json.dumps(state)))
        except Exception:
            return {"admitted_id":None,"trace":trace,"stop_reason":"selector_error"}
        if type(chosen) is not int or chosen not in remaining:
            return {"admitted_id":None,"trace":trace,"stop_reason":"invalid_selector_action"}
        remaining.remove(chosen)
        report=audit(candidates[chosen-1])
        trace.append({"candidate_id":chosen,**report.to_dict()})
        if report.verdict=="pass":
            return {"admitted_id":chosen,"trace":trace,"stop_reason":"admitted"}
    return {"admitted_id":None,"trace":trace,"stop_reason":"budget_exhausted" if remaining else "no_candidates"}
