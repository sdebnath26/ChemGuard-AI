"""Reference-grounded single-step educational retrosynthesis.

No synthesis generation, condition inference, free-form targets, or external tool
calls. Pass means support for the equation in the bundled catalog, not feasibility.
"""
from collections import Counter
from copy import deepcopy
from functools import lru_cache
import hashlib
from importlib.resources import files
import json
from .models import Finding, Report
from .molecular import parse, reaction
from .quantum import numeric

SCOPE="Exact evidence match for a fixed educational catalog; not an experimentally validated route."
_CLAIMS={"atom_balance","charge_balance","reference_match","experimental_yield_percent"}

@lru_cache(maxsize=1)
def _catalog():
    from rdkit import Chem
    raw=files("chemguard").joinpath("retro_catalog.json").read_bytes()
    cat=json.loads(raw)
    if cat.get("schema_version")!=1:
        raise RuntimeError("Unexpected bundled catalog schema.")
    species=cat["species"]
    canonical={k:Chem.MolToSmiles(parse(v["smiles"]),isomericSmiles=True) for k,v in species.items()}
    if len(set(canonical.values()))!=len(canonical):
        raise RuntimeError("Duplicate molecular identity in catalog.")
    # Explicit stereo identity checks on the manually encoded educational species.
    for k,expected in (("l-malate","S"),("l-alanine","S"),("d-alanine","R")):
        centers=Chem.FindMolChiralCenters(parse(species[k]["smiles"]),includeUnassigned=True)
        if len(centers)!=1 or centers[0][1]!=expected:
            raise RuntimeError("Catalog stereochemistry verification failed.")
    records={r["reference_id"]:r for r in cat["records"]}
    if len(records)!=len(cat["records"]):
        raise RuntimeError("Duplicate reference ID.")
    for record in records.values():
        if record["target_id"] not in _side(record["products"],species):
            raise RuntimeError("Catalog target not present in products.")
        if Report("reaction",reaction(_equation(record,species))).verdict!="pass":
            raise RuntimeError("Unbalanced bundled equation.")
    return species,records,hashlib.sha256(raw).hexdigest()

def _side(entries,species):
    if not isinstance(entries,list) or not 1<=len(entries)<=16:
        raise ValueError("Each side requires 1–16 catalog species entries.")
    counts=Counter()
    for item in entries:
        if not isinstance(item,dict) or set(item)!={"species_id","coefficient"}:
            raise ValueError("Species entry must have only species_id and coefficient.")
        sid,n=item["species_id"],item["coefficient"]
        if not isinstance(sid,str) or sid not in species:
            raise ValueError("Species is outside the approved educational catalog.")
        if type(n) is not int or not 1<=n<=16:
            raise ValueError("Coefficients must be integers from 1 to 16.")
        counts[sid]+=n
        if counts[sid]>16:
            raise ValueError("Combined species coefficient exceeds 16.")
    return counts

def _equation(candidate,species):
    return {side:[{"smiles":species[sid]["smiles"],"coefficient":n}
                  for sid,n in _side(candidate[side],species).items()]
            for side in ("reactants","products")}

def targets():
    species,records,_=_catalog()
    return [{"target_id":sid,"name":species[sid]["name"]} for sid in sorted({r["target_id"] for r in records.values()})]

def _allowed_target(target_id,records):
    return isinstance(target_id,str) and any(r["target_id"]==target_id for r in records.values())

def _report(findings,digest,reference=None):
    return {**Report("retro",findings).to_dict(),"catalog_sha256":digest,"scope":SCOPE,
            "verified_reference":deepcopy(reference) if reference else None}

def audit_candidate(target_id,candidate):
    """Independent deterministic checks; never echo unknown input or unsupported claims."""
    species,records,digest=_catalog()
    if not _allowed_target(target_id,records):
        return _report([Finding("retro.scope","review","Target is outside the approved catalog; abstaining.")],digest)
    if not isinstance(candidate,dict) or set(candidate)!={"reference_id","reactants","products","claims"}:
        return _report([Finding("retro.schema","fail","Only reference_id, reactants, products and claims are accepted.")],digest)
    try:
        left,right=(_side(candidate[k],species) for k in ("reactants","products"))
    except ValueError as exc:
        return _report([Finding("retro.scope","fail",str(exc))],digest)
    findings=[Finding("retro.scope","pass","Target and all species are in the restricted catalog."),
              Finding("retro.target","pass" if target_id in right else "fail","Requested target must occur among products.")]
    conservation=reaction(_equation(candidate,species))
    findings.extend(conservation)
    refid=candidate["reference_id"]
    ref=records.get(refid) if isinstance(refid,str) else None
    if refid is None:
        findings.append(Finding("retro.reference","review","No reference supplied; abstaining.","Use only a retrieved reference ID."))
    elif not ref:
        findings.append(Finding("retro.reference","fail","Reference ID is absent from trusted catalog."))
    else:
        findings.append(Finding("retro.reference","pass","Reference found in versioned local catalog."))
    match=bool(ref and ref["target_id"]==target_id and left==_side(ref["reactants"],species) and right==_side(ref["products"],species))
    if ref:
        findings.append(Finding("retro.equation_match","pass" if match else "fail",
                         "Exact species, stereochemistry, coefficients, direction and target agree with source." if match else
                         "The cited record does not support this exact equation or target.",
                         "Do not infer an alternate reaction from this source." if not match else ""))
    claims=candidate["claims"]
    if not isinstance(claims,list) or len(claims)>8:
        findings.append(Finding("retro.claims","fail","Claims must be a list of at most eight typed objects."))
    else:
        seen=set()
        observed={"atom_balance":conservation[0].status=="pass",
                  "charge_balance":conservation[-1].status=="pass","reference_match":match}
        for i,claim in enumerate(claims,1):
            code=f"retro.claim.{i}"
            if (not isinstance(claim,dict) or set(claim)!={"field","value"} or
                not isinstance(claim["field"],str) or claim["field"] not in _CLAIMS or claim["field"] in seen):
                findings.append(Finding(code,"fail","Malformed, duplicate or unsupported claim field."))
                continue
            field,value=claim["field"],claim["value"];seen.add(field)
            if field=="experimental_yield_percent":
                status="review" if numeric(value) and 0<=value<=100 else "fail"
                findings.append(Finding(code,status,"Catalog contains no experimental yield evidence."))
            elif type(value) is not bool:
                findings.append(Finding(code,"fail","Boolean claim required."))
            elif field=="reference_match" and not ref:
                findings.append(Finding(code,"review","Reference evidence missing."))
            else:
                equal=observed[field]==value
                findings.append(Finding(code,"pass" if equal else "fail",
                                        "Claim matches independent check." if equal else "Claim contradicts independent check.",
                                        evidence={"field":field,"verified_value":observed[field]}))
    verdict=Report("retro",findings).verdict
    return _report(findings,digest,ref if verdict=="pass" else None)

def retrieve(target_id):
    """Retrieve only stored single-step references, not newly inferred reactions."""
    _,records,_=_catalog()
    if not _allowed_target(target_id,records):
        return []
    return [{"reference_id":r["reference_id"],"reactants":deepcopy(r["reactants"]),
             "products":deepcopy(r["products"]),"claims":[]} for r in records.values() if r["target_id"]==target_id]

def review(target_id,candidates):
    """Filter supplied proposals, return verified records only, or abstain."""
    _,records,digest=_catalog()
    if not _allowed_target(target_id,records):
        return {"decision":"abstain","scope":SCOPE,"catalog_sha256":digest,"accepted":[],"trace":[],
                "reason":"outside_approved_catalog"}
    if not isinstance(candidates,list) or len(candidates)>20:
        raise ValueError("Provide at most 20 supplied candidates.")
    trace=[];accepted=[];seen=set()
    for index,candidate in enumerate(candidates,1):
        report=audit_candidate(target_id,candidate)
        trace.append({"candidate_index":index,**report})
        ref=report["verified_reference"]
        if ref and ref["reference_id"] not in seen:
            seen.add(ref["reference_id"]);accepted.append(ref)
    return {"decision":"supported_precedent" if accepted else "abstain","catalog_sha256":digest,
            "scope":SCOPE,"accepted":accepted,"trace":trace}

def plan(target_id):
    """Backward lookup for the curated target set; no arbitrary graph search."""
    return review(target_id,retrieve(target_id))
