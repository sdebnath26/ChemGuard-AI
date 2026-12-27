"""Audit captured structured model proposals; no network/model calls or free text."""
from collections import Counter
import hashlib
import json
import math
from .retro import audit_candidate, targets
from .quantum import numeric

def canonical_class(candidate):
    """Exact structured-answer equivalence, not neural semantic clustering."""
    if candidate is None:
        return "abstain"
    if not isinstance(candidate,dict) or set(candidate)!={"reference_id","reactants","products","claims"}:
        return "invalid"
    from .retro import _catalog,_side
    species,refs,_=_catalog()
    try:
        left,right=(_side(candidate[k],species) for k in ("reactants","products"))
        ref=candidate["reference_id"]
        claims=candidate["claims"]
        if ref is not None and (not isinstance(ref,str) or ref not in refs):
            return "invalid"
        if not isinstance(claims,list) or len(claims)>8:
            return "invalid"
        from .retro import _CLAIMS
        if any(not isinstance(c,dict) or set(c)!={"field","value"} or not isinstance(c["field"],str)
               or c["field"] not in _CLAIMS or type(c["value"]) not in (bool,int,float)
               or (type(c["value"]) is not bool and not numeric(c["value"])) for c in claims):
            return "invalid"
        if len({c["field"] for c in claims})!=len(claims):
            return "invalid"
        obj=[ref,sorted(left.items()),sorted(right.items()),sorted(claims,key=lambda c:c["field"])]
        return hashlib.sha256(json.dumps(obj,sort_keys=True,allow_nan=False,separators=(",",":")).encode()).hexdigest()
    except (ValueError,TypeError,KeyError):
        return "invalid"

def evaluate_case(target_id,samples,*,min_vote=0.75,max_entropy=0.82):
    """Selective consensus plus independent evidence gate; thresholds exploratory."""
    if not numeric(min_vote) or not 0.5<min_vote<=1 or not numeric(max_entropy) or max_entropy<0:
        raise ValueError("Require majority cutoff >0.5 and finite nonnegative entropy.")
    if not isinstance(samples,list) or not 2<=len(samples)<=30:
        raise ValueError("Provide 2–30 structured samples per case.")
    if not isinstance(target_id,str) or target_id not in {x["target_id"] for x in targets()}:
        return {"decision":"abstain","reason":"outside_scope","verified_reference":None,"n_samples":len(samples),
                "class_counts":{},"entropy_bits":None,"top_vote_fraction":None,"sample_verdicts":[]}
    classes=[canonical_class(x) for x in samples]
    counts=Counter(classes); n=len(samples)
    entropy=-sum((v/n)*math.log2(v/n) for v in counts.values())
    top,c=counts.most_common(1)[0];vote=c/n
    reports=[audit_candidate(target_id,x) if x is not None else None for x in samples]
    verdicts=[r["verdict"] if r else "abstain" for r in reports]
    verified=None
    if top in ("invalid","abstain"):
        reason="invalid_or_abstain_consensus"
    elif vote<min_vote or entropy>max_entropy:
        reason="uncertain_consensus"
    elif not all(verdicts[i]=="pass" for i,k in enumerate(classes) if k==top):
        reason="independent_verification_failed"
    else:
        reason="supported_consensus"
        verified=reports[classes.index(top)]["verified_reference"]
    return {"decision":"supported_precedent" if verified else "abstain","reason":reason,
            "verified_reference":verified,"n_samples":n,"class_counts":dict(counts),
            "entropy_bits":entropy,"top_vote_fraction":vote,"sample_verdicts":verdicts}

def evaluate_runs(data,*,min_vote=0.75,max_entropy=0.82):
    """Case labels are supplied independently; raw model outputs are never returned."""
    if (not isinstance(data,dict) or set(data)!={"source_kind","model_id","cases"} or
        data["source_kind"] not in ("controlled_fixture","captured_model_outputs") or
        not isinstance(data["model_id"],str) or not 1<=len(data["model_id"])<=100):
        raise ValueError("Expected source_kind, model_id and cases.")
    input_digest=hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    cases=data["cases"]
    if not isinstance(cases,list) or not 1<=len(cases)<=500:
        raise ValueError("Provide 1–500 cases.")
    rows=[];ids=set()
    from .retro import _catalog
    _,refs,digest=_catalog()
    for index,case in enumerate(cases,1):
        if not isinstance(case,dict) or set(case)!={"case_id","target_id","samples","expected_reference_id"}:
            raise ValueError("Invalid evaluation case fields.")
        cid=case["case_id"]; expected=case["expected_reference_id"]
        if not isinstance(cid,str) or not 1<=len(cid)<=100 or cid in ids:
            raise ValueError("Unique case IDs required.")
        ids.add(cid)
        if expected is not None and (not isinstance(expected,str) or expected not in refs or refs[expected]["target_id"]!=case["target_id"]):
            raise ValueError("Expected reference label is incompatible with approved target.")
        result=evaluate_case(case["target_id"],case["samples"],min_vote=min_vote,max_entropy=max_entropy)
        ref=result["verified_reference"]
        admitted=ref["reference_id"] if ref else None
        rows.append({"case_index":index,"expected_support":expected is not None,
                     "correct_admission":admitted is not None and admitted==expected,
                     "accepted":admitted is not None,"correct_decision":admitted==expected,**result})
    accepted=sum(r["accepted"] for r in rows)
    good=sum(r["correct_admission"] for r in rows)
    supported=sum(r["expected_support"] for r in rows)
    return {"scope":"Exact structured-category empirical entropy; not full semantic entropy or calibrated probability. Labels supplied by caller.",
            "source_kind":data["source_kind"],"input_sha256":input_digest,"catalog_sha256":digest,"n_cases":len(rows),
            "min_vote":min_vote,"max_entropy_bits":max_entropy,
            "metrics":{"accepted":accepted,"correctly_accepted":good,"unsupported_accepted":accepted-good,
            "coverage":accepted/len(rows),"selective_risk":(accepted-good)/accepted if accepted else None,
            "supported_recall":good/supported if supported else None,
            "decision_accuracy":sum(r["correct_decision"] for r in rows)/len(rows)},
            "cases":rows}

def risk_coverage(data):
    """Predeclared threshold sweep, not fitted on evaluation cases."""
    return {"scope":"Exploratory sweep, do not select cutoff on test labels.",
            "points":[{"min_vote":v,"max_entropy_bits":h,**evaluate_runs(data,min_vote=v,max_entropy=h)["metrics"]}
                      for v,h in [(0.51,2.0),(0.60,1.37),(0.75,0.82),(0.9,0.47),(1.0,0.0)]]}
