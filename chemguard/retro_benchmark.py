"""Controlled ablation on catalog equations; no live LLM is evaluated."""
from copy import deepcopy
from .retro import audit_candidate, retrieve, targets

def benchmark_cases():
    ids=[x["target_id"] for x in targets()]
    cases=[]
    def add(target,name,expected,candidate):
        cases.append({"id":f"{target}:{name}","target":target,"expected":expected,"candidate":candidate})
    for i,target in enumerate(ids):
        base=retrieve(target)[0]
        add(target,"supported","pass",deepcopy(base))
        alt=deepcopy(base);alt["reactants"].reverse();alt["products"].reverse()
        alt["claims"]=[{"field":"atom_balance","value":True},{"field":"reference_match","value":True}]
        add(target,"supported_reordered","pass",alt)
        alt=deepcopy(base);alt["reference_id"]="invented-id"
        add(target,"fabricated_reference","fail",alt)
        alt=deepcopy(base);alt["reference_id"]=None
        add(target,"missing_reference","review",alt)
        alt=deepcopy(base);alt["reference_id"]=retrieve(ids[(i+1)%len(ids)])[0]["reference_id"]
        add(target,"unrelated_reference","fail",alt)
        alt=deepcopy(base);alt["reactants"]=[{"species_id":target,"coefficient":1}];alt["products"]=deepcopy(alt["reactants"])
        add(target,"balanced_unsupported_identity","fail",alt)
        alt=deepcopy(base);alt["reactants"]=[{"species_id":"water","coefficient":1}]
        add(target,"unbalanced","fail",alt)
        alt=deepcopy(base);alt["claims"]=[{"field":"atom_balance","value":False}]
        add(target,"contradicted_claim","fail",alt)
        alt=deepcopy(base);alt["claims"]=[{"field":"experimental_yield_percent","value":95}]
        add(target,"unsupported_yield","review",alt)
    alt=deepcopy(retrieve("d-alanine")[0])
    alt["products"]=[{"species_id":"l-alanine","coefficient":1}]
    add("d-alanine","wrong_stereochemical_target","fail",alt)
    add("unknown-target","outside_scope","review",deepcopy(retrieve(ids[0])[0]))
    return cases

def run_retro_benchmark():
    results=[]
    for case in benchmark_cases():
        report=audit_candidate(case["target"],case["candidate"])
        f={x["code"]:x["status"] for x in report["findings"]}
        # These are simulated admission rules applied to identical proposals, not model outputs.
        target_ok=f.get("retro.scope")=="pass" and f.get("retro.target")=="pass"
        observed={"accept_all":True,
                  "reference_only":target_ok and f.get("retro.reference")=="pass",
                  "chemistry_only":target_ok and all(f.get(x)=="pass" for x in ("reaction.atoms","reaction.charge")),
                  "grounded_verification":report["verdict"]=="pass"}
        results.append({"id":case["id"],"expected":case["expected"],"verdict":report["verdict"],
                        "admission":observed,"finding_codes":[x["code"] for x in report["findings"] if x["status"]!="pass"]})
    metrics={}
    for name in results[0]["admission"]:
        tp=sum(r["expected"]=="pass" and r["admission"][name] for r in results)
        fp=sum(r["expected"]!="pass" and r["admission"][name] for r in results)
        tn=sum(r["expected"]!="pass" and not r["admission"][name] for r in results)
        fn=sum(r["expected"]=="pass" and not r["admission"][name] for r in results)
        metrics[name]={"supported_accepted":tp,"unsupported_accepted":fp,"unsupported_blocked":tn,"supported_blocked":fn,
                       "admission_coverage":(tp+fp)/len(results),"supported_recall":tp/(tp+fn),
                       "unsupported_block_recall":tn/(tn+fp),"unsupported_admission_rate":fp/(tp+fp) if tp+fp else None}
    return {"catalog_sha256":report["catalog_sha256"],"scope":"Hand-labelled mutations of three curated educational references; not independent reactions or live LLM outputs.",
            "n_cases":len(results),"n_supported":sum(x["expected"]=="pass" for x in results),
            "n_fail":sum(x["expected"]=="fail" for x in results),"n_review":sum(x["expected"]=="review" for x in results),
            "verdict_accuracy":sum(x["verdict"]==x["expected"] for x in results)/len(results),
            "metrics":metrics,"cases":results}
