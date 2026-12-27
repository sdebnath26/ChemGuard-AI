"""Fixed benign molecular DFT reference campaign; no reaction-path generation."""
import hashlib
import json
import math
from pathlib import Path
import re
from .independent import geometry_hash
from .quantum import numeric

# Fixed approximate geometries, not optimized minima or experimental structures.
BASE={
 "water":(["O","H","H"],[(0,0,0),(.757,0,.587),(-.757,0,.587)]),
 "carbon-dioxide":(["C","O","O"],[(0,0,0),(0,0,1.16),(0,0,-1.16)]),
 "ammonia":(["N","H","H","H"],[(0,0,.115),(.94,0,-.27),(-.47,.814,-.27),(-.47,-.814,-.27)]),
 "methane":(["C","H","H","H","H"],[(0,0,0),(.63,.63,.63),(-.63,-.63,.63),(-.63,.63,-.63),(.63,-.63,-.63)])
}
BASES=("def2-SVP","def2-TZVP")
ENERGY_TOL=1e-4  # Hartree, exploratory cross-engine numerical comparison
GRAD_TOL=1e-4  # Hartree/bohr, maximum absolute component
Z={"H":1,"C":6,"N":7,"O":8}

def campaign():
    cases=[]
    for name,(symbols,base) in BASE.items():
        for variant in ("base","xplus","zminus"):
            pos=[list(p) for p in base]
            if variant=="xplus":pos[-1][0]+=.04
            if variant=="zminus":pos[-1][2]-=.03
            for basis in BASES:
                ident=f"{name}-{variant}-{basis.lower()}"
                numbers=[Z[s] for s in symbols]
                cases.append({"id":ident,"molecule":name,"variant":variant,"symbols":symbols,"atomic_numbers":numbers,
                    "coords_angstrom":pos,"geometry_sha256":geometry_hash(numbers,pos),"method":"PBE","basis":basis,
                    "charge":0,"multiplicity":1,"environment":"gas_phase","dispersion":"none","ri":False})
    return cases

def input_text(case):
    lines=[f"! PBE {case['basis']} TightSCF DEFGRID3 NoRI EnGrad","%pal nprocs 4 end","%maxcore 1000","* xyz 0 1"]
    lines.extend(f"{s} {p[0]:.8f} {p[1]:.8f} {p[2]:.8f}" for s,p in zip(case["symbols"],case["coords_angstrom"]))
    return "\n".join(lines+["*",""])

def _digest(raw):return hashlib.sha256(raw).hexdigest()

def prepare(directory):
    """Write standalone ORCA inputs and a checksum-pinned submission manifest."""
    root=Path(directory)
    root.mkdir(parents=True,exist_ok=False)
    rows=[]
    for case in campaign():
        text=input_text(case)
        (root/(case["id"]+".inp")).write_text(text)
        rows.append({**case,"input_sha256":_digest(text.encode()),"output":case["id"]+".out","engrad":case["id"]+".engrad"})
    manifest={"schema_version":1,"scope":"Fixed geometries; no optimizations, reaction energetics or TS claims.",
              "n_jobs":len(rows),"jobs":rows}
    (root/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    return manifest

def compute(case):
    from pyscf import gto,dft,lib,__version__
    import numpy as np
    lib.num_threads(1)
    mol=gto.M(atom=list(zip(case["symbols"],case["coords_angstrom"])),unit="Angstrom",basis=case["basis"],
              charge=0,spin=0,verbose=0,cart=False)
    mf=dft.RKS(mol);mf.xc="pbe,pbe";mf.grids.level=5;mf.grids.prune=None
    mf.conv_tol=1e-11;mf.max_cycle=100
    energy=float(mf.kernel())
    if not mf.converged or not math.isfinite(energy):
        raise ValueError("SCF did not converge.")
    grad=np.asarray(mf.nuc_grad_method().kernel())
    if grad.shape!=(len(case["symbols"]),3) or not np.isfinite(grad).all():
        raise ValueError("Invalid analytic gradient.")
    return {"id":case["id"],"geometry_sha256":case["geometry_sha256"],"method":"PBE","basis":case["basis"],
            "charge":0,"multiplicity":1,"environment":"gas_phase","dispersion":"none","ri":False,
            "engine":"PySCF "+__version__,"grid_level":5,"grid_pruning":False,"converged":True,
            "energy_hartree":energy,"gradient_hartree_per_bohr":grad.tolist()}

def run_local():
    rows=[]
    for case in campaign():
        try: rows.append(compute(case))
        except (ValueError,RuntimeError,ArithmeticError) as exc:
            rows.append({"id":case["id"],"converged":False,"error_type":type(exc).__name__})
    return {"schema_version":1,"scope":"Fresh PySCF PBE numerical reference values, not experimental validation.",
            "n_planned":len(rows),"n_converged":sum(x["converged"] for x in rows),"records":rows}

def _parse_engrad(raw,case):
    from ase.units import Bohr
    import numpy as np
    tokens=" ".join(l.split("#",1)[0] for l in raw.decode("ascii").splitlines()).split()
    n=len(case["symbols"])
    if len(tokens)!=2+7*n or int(tokens[0])!=n:
        raise ValueError("Unexpected engrad size or atom count.")
    values=np.array([float(t.replace("D","E")) for t in tokens[1:]])
    if not np.isfinite(values).all():
        raise ValueError("Nonfinite engrad values.")
    xyz=values[1+3*n:].reshape(n,4)
    if not np.array_equal(xyz[:,0],case["atomic_numbers"]) or not np.allclose(xyz[:,1:]*Bohr,case["coords_angstrom"],atol=2e-6,rtol=0):
        raise ValueError("Engrad atomic order or coordinates differ from campaign.")
    return float(values[0]),values[1:1+3*n].reshape(n,3).tolist()

def _read_bounded(path,limit):
    if path.stat().st_size>limit:
        raise ValueError("Artifact exceeds size limit.")
    return path.read_bytes()

def parse_orca(directory,case):
    """Require submitted input, echoed exact settings, convergence, energy and aligned engrad.

    Conservative parser for this fixed input; not a general ORCA output validator.
    """
    root=Path(directory);p=root/case["id"]
    inp=_read_bounded(p.with_suffix(".inp"),100_000)
    if inp!=input_text(case).encode():
        raise ValueError("Submitted input differs from the generated campaign input.")
    raw=_read_bounded(p.with_suffix(".out"),5_000_000)
    text=raw.decode("utf-8",errors="replace")
    keyword=input_text(case).splitlines()[0]
    # ORCA echoes each input line with a numbered delimiter.
    if not re.search(r"(?mi)^\s*(?:\|\s*\d+\s*>\s*)?"+re.escape(keyword)+r"\s*$",text):
        raise ValueError("Exact input keyword echo absent.")
    if text.count("ORCA TERMINATED NORMALLY")!=1 or not re.search(r"SCF CONVERGED AFTER",text) or re.search(r"SCF NOT CONVERGED|SCF DID NOT CONVERGE",text,re.I):
        raise ValueError("Normal termination and explicit convergence required.")
    version=re.search(r"Program Version\s+([0-9]+(?:\.[0-9]+)+)",text)
    energy=re.findall(r"(?m)^\s*FINAL SINGLE POINT ENERGY\s+([+-]?[0-9]+\.[0-9]+)\s*$",text)
    if not version or len(energy)!=1:
        raise ValueError("Expected one final energy and program version.")
    engrad=_read_bounded(p.with_suffix(".engrad"),100_000)
    value,grad=_parse_engrad(engrad,case)
    if abs(value-float(energy[0]))>1e-7:
        raise ValueError("Output/engrad total energy mismatch.")
    return {"id":case["id"],"geometry_sha256":case["geometry_sha256"],"method":"PBE","basis":case["basis"],
            "charge":0,"multiplicity":1,"environment":"gas_phase","dispersion":"none","ri":False,
            "engine":"ORCA "+version[1],"converged":True,"energy_hartree":value,
            "gradient_hartree_per_bohr":grad,"input_sha256":_digest(inp),"output_sha256":_digest(raw),"engrad_sha256":_digest(engrad)}

def compare_record(case,ref,candidate):
    """Compare total energies and full Cartesian gradients in atomic units."""
    import numpy as np
    fields=("id","geometry_sha256","method","basis","charge","multiplicity","environment","dispersion","ri")
    if not isinstance(ref,dict) or not isinstance(candidate,dict) or any(ref.get(k)!=case[k] or candidate.get(k)!=case[k] for k in fields):
        return {"verdict":"fail","reason":"metadata_mismatch"}
    if ref.get("converged") is not True or candidate.get("converged") is not True:
        return {"verdict":"review","reason":"missing_convergence"}
    if not str(ref.get("engine","")).startswith("PySCF ") or not str(candidate.get("engine","")).startswith("ORCA "):
        return {"verdict":"review","reason":"expected_distinct_engines"}
    if not all(numeric(x.get("energy_hartree")) for x in (ref,candidate)):
        return {"verdict":"fail","reason":"invalid_energy"}
    try:
        def checked_gradient(record):
            g=record["gradient_hartree_per_bohr"]
            if not isinstance(g,list) or len(g)!=len(case["symbols"]) or any(not isinstance(row,list) or len(row)!=3 or not all(numeric(x) for x in row) for row in g):
                raise ValueError("Invalid gradient values")
            return np.asarray(g,dtype=float)
        a,b=(checked_gradient(x) for x in (ref,candidate))
        if a.shape!=b.shape or a.shape!=(len(case["symbols"]),3) or not np.isfinite(a).all() or not np.isfinite(b).all():
            raise ValueError()
        delta=b-a;de=candidate["energy_hartree"]-ref["energy_hartree"]
        if not math.isfinite(de) or not np.isfinite(delta).all():
            raise ValueError()
        gm=float(np.abs(delta).max())
    except (ValueError,TypeError,KeyError,OverflowError):
        return {"verdict":"fail","reason":"invalid_gradient"}
    return {"verdict":"pass" if abs(de)<=ENERGY_TOL and gm<=GRAD_TOL else "fail",
            "signed_energy_error_hartree":de,"gradient_mae_hartree_per_bohr":float(np.abs(delta).mean()),
            "gradient_max_abs_hartree_per_bohr":gm,"energy_tolerance_hartree":ENERGY_TOL,
            "gradient_max_tolerance_hartree_per_bohr":GRAD_TOL}

def audit_campaign(directory,reference_path):
    raw=_read_bounded(Path(reference_path),2_000_000)
    ref=json.loads(raw)
    if not isinstance(ref,dict) or ref.get("schema_version")!=1 or not isinstance(ref.get("records"),list):
        raise ValueError("Expected local reference report.")
    rows=ref["records"]
    if any(not isinstance(x,dict) or not isinstance(x.get("id"),str) for x in rows):
        raise ValueError("Invalid local reference record.")
    lookup={x["id"]:x for x in rows}
    if len(lookup)!=len(rows) or set(lookup)!={c["id"] for c in campaign()}:
        raise ValueError("Reference report must contain exactly the planned case IDs.")
    results=[]
    for case in campaign():
        try:
            candidate=parse_orca(directory,case)
            audit=compare_record(case,lookup[case["id"]],candidate)
            results.append({"id":case["id"],"audit":audit,"candidate":candidate})
        except (OSError,ValueError,UnicodeError,OverflowError) as exc:
            results.append({"id":case["id"],"audit":{"verdict":"review","reason":"missing_or_unverified_orca_artifact","error_type":type(exc).__name__}})
    return {"scope":"Cross-engine PBE consistency, not experimental accuracy or synthesis feasibility.",
            "reference_sha256":_digest(raw),"counts":{v:sum(x["audit"]["verdict"]==v for x in results) for v in ("pass","fail","review")},
            "cases":results}
