"""Hash-pinned cclib input normalization and conservative batch integrity audits.

This module does not execute quantum chemistry, infer missing methods, or
certify calculation accuracy. Raw log ingestion and reference recomputation
are deliberately separate operations.
"""
import hashlib
import json
import re
from pathlib import Path
from collections import Counter
from .models import Finding, Report
from .independent import git_blob_hash, geometry_hash

MAX_FILE=2_000_000
KINDS={"single_point","optimization","frequency","optimization_frequency","unknown"}
PACKAGES={"ORCA","Gaussian","GAMESS","NWChem"}
SOURCE="https://github.com/cclib/cclib-data"

def load_manifest(path):
    path=Path(path)
    if path.stat().st_size>1_000_000:
        raise ValueError("Manifest exceeds 1 MB.")
    manifest=json.loads(path.read_text())
    if not isinstance(manifest,dict) or manifest.get("schema_version")!=1 or manifest.get("source_repository")!=SOURCE:
        raise ValueError("Expected schema_version 1 and cclib-data source repository.")
    cases=manifest.get("cases")
    if not isinstance(cases,list) or not 1<=len(cases)<=300:
        raise ValueError("Provide 1–300 manifest cases.")
    ids,filenames=set(),set()
    for case in cases:
        if not isinstance(case,dict):
            raise ValueError("Each manifest case must be an object.")
        for key in ("id","filename","source_path","git_blob_sha","expected_package","calculation_type"):
            if not isinstance(case.get(key),str) or not case[key]:
                raise ValueError("Missing manifest field: "+key)
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",case["id"]) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,120}\.(?:out|log|txt)",case["filename"]):
            raise ValueError("Invalid case identifier or cache filename.")
        if case["id"] in ids or case["filename"] in filenames:
            raise ValueError("Duplicate case identifier or filename.")
        ids.add(case["id"]);filenames.add(case["filename"])
        if not re.fullmatch(r"[0-9a-f]{40}",case["git_blob_sha"]) or type(case.get("source_size")) is not int or not 0<case["source_size"]<=MAX_FILE:
            raise ValueError("Invalid source blob digest or size.")
        if case["expected_package"] not in PACKAGES or case["calculation_type"] not in KINDS:
            raise ValueError("Unsupported declared package or calculation type.")
        if case.get("stationary_point") not in (None,"minimum","transition_state"):
            raise ValueError("Invalid stationary-point annotation.")
        if not case["source_path"].startswith(case["expected_package"]+"/") or ".." in case["source_path"].split("/"):
            raise ValueError("Source path/package mismatch.")
    return cases

def cache_path(root,case):
    root=Path(root).resolve()
    path=root/case["filename"]
    if path.is_symlink() or path.resolve().parent!=root:
        raise ValueError("Cache input must be a regular non-symlink file within cache.")
    return path

def verify_blob(path,case):
    if not path.is_file() or path.stat().st_size!=case["source_size"] or path.stat().st_size>MAX_FILE:
        raise ValueError("Missing source or size mismatch.")
    raw=path.read_bytes()
    if git_blob_hash(raw)!=case["git_blob_sha"]:
        raise ValueError("Source Git blob digest mismatch.")
    return raw

def fetch_manifest_logs(manifest_path,cache):
    """Explicit opt-in; only immutable GitHub cclib-data blob endpoints."""
    import base64
    import urllib.request
    root=Path(cache)
    root.mkdir(parents=True,exist_ok=True)
    for case in load_manifest(manifest_path):
        path=cache_path(root,case)
        if path.exists():
            verify_blob(path,case)
            continue
        url="https://api.github.com/repos/cclib/cclib-data/git/blobs/"+case["git_blob_sha"]
        req=urllib.request.Request(url,headers={"Accept":"application/vnd.github+json","User-Agent":"ChemGuard-AI"})
        with urllib.request.urlopen(req,timeout=30) as resp:
            payload=json.loads(resp.read(3_000_000))
        raw=base64.b64decode(payload["content"],validate=False)
        if len(raw)!=case["source_size"] or git_blob_hash(raw)!=case["git_blob_sha"]:
            raise ValueError("Downloaded blob mismatch: "+case["id"])
        with path.open("xb") as f:
            f.write(raw)

def normalize_ccdata(data,case,sha256):
    """Extract typed summaries, keeping SCF/MP/CC quantities distinct.

    cclib metadata success indicates reported termination, not proof of SCF
    convergence. Values are parser-reported; missing values remain missing.
    """
    import numpy as np
    meta=data.metadata
    record={"id":case["id"],"source":{"source_path":case["source_path"],
            "git_blob_sha":case["git_blob_sha"],"sha256":sha256,
            "url":"https://api.github.com/repos/cclib/cclib-data/git/blobs/"+case["git_blob_sha"]},
            "expected_package":case["expected_package"],"calculation_type":case["calculation_type"],
            "stationary_point":case.get("stationary_point"),
            "package":str(meta["package"]) if meta.get("package") else None,
            "package_version":str(meta["package_version"]) if meta.get("package_version") else None,
            "methods":list(dict.fromkeys(str(m) for m in meta.get("methods",[]))),
            "basis":str(meta["basis_set"]) if meta.get("basis_set") else None,
            "normal_termination":bool(meta["success"]) if isinstance(meta.get("success"),(bool,np.bool_)) else None,
            "optimization_done":bool(data.optdone) if isinstance(getattr(data,"optdone",None),(bool,np.bool_)) else None,
            "charge":int(data.charge) if isinstance(getattr(data,"charge",None),(int,np.integer)) else None,
            "multiplicity":int(data.mult) if isinstance(getattr(data,"mult",None),(int,np.integer)) else None,
            "atomic_numbers":None,"geometry_sha256":None,"n_geometries":0,
            "energies":{},"frequencies_cm1":None,"gradients":None,"parse_issues":[]}
    def issue(msg):record["parse_issues"].append(msg)
    atoms=getattr(data,"atomnos",None)
    if atoms is not None:
        a=np.asarray(atoms)
        if a.ndim==1 and len(a)>0 and np.issubdtype(a.dtype,np.integer) and np.all((a>=1)&(a<=118)):
            record["atomic_numbers"]=a.tolist()
        else:issue("Invalid atomic-number array.")
    if record["atomic_numbers"] is not None and getattr(data,"natom",len(record["atomic_numbers"])) != len(record["atomic_numbers"]):
        issue("Declared atom count differs from atomic-number array.")
    coords=getattr(data,"atomcoords",None)
    if coords is not None:
        c=np.asarray(coords,dtype=float)
        if record["atomic_numbers"] is not None and c.ndim==3 and c.shape[0]>0 and c.shape[1:]==(len(record["atomic_numbers"]),3) and np.isfinite(c).all():
            record["geometry_sha256"]=geometry_hash(record["atomic_numbers"],c[-1])
            record["n_geometries"]=int(c.shape[0])
        else:issue("Invalid coordinate array or atom alignment.")
    for key,rank in (("scfenergies",1),("mpenergies",2),("ccenergies",1)):
        arr=getattr(data,key,None)
        if arr is not None:
            a=np.asarray(arr,dtype=float)
            if a.ndim==rank and a.size>0 and np.isfinite(a).all():
                record["energies"][key]={"unit":"eV","shape":list(a.shape),"last":a[-1].tolist()}
            else:issue("Invalid energy array: "+key)
    freq=getattr(data,"vibfreqs",None)
    if freq is not None:
        f=np.asarray(freq,dtype=float)
        if f.ndim==1 and f.size>0 and np.isfinite(f).all():
            record["frequencies_cm1"]=f.tolist()
        else:issue("Invalid vibrational-frequency array.")
    grad=getattr(data,"grads",None)
    if grad is not None:
        g=np.asarray(grad,dtype=float)
        if record["atomic_numbers"] is not None and g.ndim==3 and g.shape[0]>0 and g.shape[1:]==(len(record["atomic_numbers"]),3) and np.isfinite(g).all():
            record["gradients"]={"unit":"parser_native_unverified","shape":list(g.shape),"last_max_abs":float(np.abs(g[-1]).max())}
        else:issue("Invalid gradient array or atom alignment.")
    return record

def audit_normalized(r):
    """Audit parser-reported integrity; does not independently verify physics."""
    findings=[]
    def add(code,status,message,evidence=None):
        findings.append(Finding("dataset."+code,status,message,evidence=evidence or {}))
    add("package","pass" if r["package"]==r["expected_package"] else "fail","Parser package matches manifest." if r["package"]==r["expected_package"] else "Unexpected parser package.")
    t=r["normal_termination"]
    add("termination","pass" if t is True else "fail" if t is False else "review","Parser-reported termination (not independent SCF convergence).",{"reported_success":t})
    add("arrays","fail" if r["parse_issues"] else "pass","Reported array shapes and finite values checked.",{"issues":r["parse_issues"]})
    add("geometry","pass" if r["geometry_sha256"] else "review","Final reported geometry digest.",{"n_geometries":r["n_geometries"]})
    q,m,atoms=r["charge"],r["multiplicity"],r["atomic_numbers"]
    if q is None or m is None or atoms is None:
        add("spin","review","Charge, multiplicity or atom identities missing.")
    else:
        ne=sum(atoms)-q
        allowed=ne>=0 and 1<=m<=ne+1 and (ne-(m-1))%2==0
        add("spin","pass" if allowed else "fail","All-electron count/multiplicity parity; inspect parser output for ECP or unusual states.",{"electron_count":ne,"multiplicity":m})
    add("energy","pass" if r["energies"] else "review","Distinct parser-reported SCF, MP and CC energy arrays; not interchangeable.",{"available":list(r["energies"])})
    add("method","pass" if r["methods"] and r["basis"] else "review","Method and basis metadata availability.")
    if r["calculation_type"] in ("optimization","optimization_frequency"):
        t=r["optimization_done"]
        add("optimization","pass" if t is True else "fail" if t is False else "review","Parser-reported optimization completion.",{"reported_done":t})
    if r["calculation_type"] in ("frequency","optimization_frequency"):
        f=r["frequencies_cm1"]
        if f is None:
            add("frequency","review","Expected frequencies missing.")
        elif not r["stationary_point"]:
            add("frequency","review","Frequencies present; no independent stationary-point label supplied.",{"n_modes":len(f),"substantial_negative":sum(x < -30 for x in f)})
        else:
            strong=sum(x < -30 for x in f)
            soft=sum(-30<=x<0 for x in f)
            wanted=int(r["stationary_point"]=="transition_state")
            add("frequency","fail" if strong!=wanted else "review" if soft else "pass","Frequency count checked against supplied label, not proof of stationary point.",{"strong_imaginary":strong,"soft_negative":soft,"expected":wanted})
    return Report("dataset_integrity",findings).to_dict()

def run_dataset(manifest_path,cache):
    import cclib
    from cclib.io import ccread
    from io import StringIO
    results=[]
    for case in load_manifest(manifest_path):
        try:
            path=cache_path(cache,case)
            raw=verify_blob(path,case)
            data=ccread(StringIO(raw.decode('utf-8',errors='replace')))
            if data is None:
                raise ValueError("cclib could not parse this log.")
            record=normalize_ccdata(data,case,hashlib.sha256(raw).hexdigest())
            results.append({"id":case["id"],"record":record,"audit":audit_normalized(record)})
        except Exception as e:
            # Fail closed per file, preserve the batch, avoid publishing raw log content.
            results.append({"id":case["id"],"record":None,"audit":Report("dataset_integrity",[
                Finding("dataset.intake","fail","Source/parse failure.",evidence={"error_type":type(e).__name__})]).to_dict()})
    verdicts=Counter(x["audit"]["verdict"] for x in results)
    packages=Counter(x["record"]["package"] for x in results if x["record"])
    return {"scope":"Real public regression logs; parser/integrity audit only, not independent recomputation or model accuracy.",
            "cclib_version":cclib.__version__,"n_cases":len(results),
            "n_parsed":sum(x["record"] is not None for x in results),
            "verdict_counts":{k:verdicts[k] for k in ("pass","fail","review")},
            "package_counts":dict(packages),"cases":results}
