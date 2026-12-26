"""Verify explicitly structured claims against a freshly computed audit finding."""
import math
from .models import Finding
from .quantum import numeric

def check_claims(data, audit):
    source=data.get("source")
    claims=data.get("claims")
    if not isinstance(source,dict) or source.get("kind") not in ("molecule","reaction","quantum","thermodynamics","orca","mlff"):
        return [Finding("claims.source","fail","Provide one allowlisted scientific source record.")]
    if not isinstance(claims,list) or not 1<=len(claims)<=100:
        return [Finding("claims.schema","fail","Provide 1–100 structured claims.")]
    report=audit(source)
    evidence={f.code:f for f in report.findings}
    findings=[Finding("claims.source", report.verdict, "Source audit evaluated.",
                      "Resolve source failures or review flags before admission." if report.verdict!="pass" else "",
                      {"source_kind":report.kind})]
    for i,c in enumerate(claims):
        code="claims.item."+str(i+1)
        if not isinstance(c,dict) or not isinstance(c.get("finding"),str) or not isinstance(c.get("field"),str) or "value" not in c:
            findings.append(Finding(code,"fail","Malformed claim."));continue
        f=evidence.get(c["finding"])
        path=c["field"].split(".")
        actual=f.evidence if f else None
        for p in path:
            if not isinstance(actual,dict) or p not in actual:
                actual=None; break
            actual=actual[p]
        claimed=c["value"]
        if actual is None or f is None or f.status!="pass":
            findings.append(Finding(code,"review","Evidence missing or not passed.","Obtain direct, verified evidence."));continue
        if numeric(actual) and numeric(claimed):
            equal=math.isclose(actual,claimed,rel_tol=1e-9,abs_tol=1e-9)
        else:
            equal=type(actual) is type(claimed) and isinstance(actual,(str,bool)) and actual==claimed
        findings.append(Finding(code,"pass" if equal else "fail",
                                "Structured claim agrees with computed evidence." if equal else "Claim contradicts computed evidence.",
                                "Correct the assertion or review evidence." if not equal else "",
                                {"finding":f.code,"field":c["field"],"actual":actual if isinstance(actual,(str,bool,int,float)) else None}))
    return findings
