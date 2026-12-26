"""Small independent experimental geometry benchmark, not an empirical fit."""
import hashlib
import json
import math
from pathlib import Path
from .models import Finding, Report
from .quantum import numeric

# Fixed benign, neutral singlet pilot; brackets selected before calculations.
CASES={"H2":(["H","H"],(.45,1.4)),"N2":(["N","N"],(.7,1.6)),
       "LiH":(["Li","H"],(.9,2.6)),"Li2":(["Li","Li"],(1.6,4.0))}
DEFAULT_TOLERANCE=0.02
METHODS=("RHF","MP2")

def read_reference_manifest(path):
    path=Path(path)
    if path.stat().st_size>100_000:
        raise ValueError("Manifest too large.")
    raw=path.read_bytes()
    obj=json.loads(raw)
    if not isinstance(obj,dict) or obj.get("schema_version")!=1 or obj.get("unit")!="angstrom" or obj.get("property")!="spectroscopic equilibrium bond length (re)":
        raise ValueError("Expected equilibrium bond-length reference manifest in angstrom.")
    cases=obj.get("cases")
    if not isinstance(cases,list) or len(cases)!=len(CASES) or not all(isinstance(c,dict) and isinstance(c.get("id"),str) for c in cases) or {c.get("id") for c in cases}!=set(CASES):
        raise ValueError("Expected the four curated cases.")
    for c in cases:
        if c.get("symbols")!=CASES[c["id"]][0] or not numeric(c.get("reference_angstrom")) or c["reference_angstrom"]<=0:
            raise ValueError("Invalid case geometry or reference.")
        if not isinstance(c.get("url"),str) or not c["url"].startswith("https://cccbdb.nist.gov/expgeom2x.asp?casno="):
            raise ValueError("Expected individual NIST source URL.")
    return cases,hashlib.sha256(raw).hexdigest()

def audit_geometry(reference,candidate,tolerance=DEFAULT_TOLERANCE):
    """Compare compatible equilibrium distances; no claim about uncertainty."""
    if not all(numeric(v) and v>0 for v in (reference,candidate,tolerance)):
        return Report("experimental_geometry",[Finding("experiment.schema","fail","Finite positive angstrom values required.")]).to_dict()
    err=candidate-reference
    return Report("experimental_geometry",[Finding("experiment.bond_length","pass" if abs(err)<=tolerance else "fail",
        "Computed equilibrium bond length compared with experimental reference.",
        "Investigate method/basis limitations; this threshold is exploratory." if abs(err)>tolerance else "",
        {"reference_angstrom":reference,"candidate_angstrom":candidate,"signed_error_angstrom":err,
         "absolute_error_angstrom":abs(err),"tolerance_angstrom":tolerance})]).to_dict()

def optimize_diatomic(case_id,method):
    """Recompute fixed curated species at all-electron RHF or MP2/cc-pVDZ."""
    from pyscf import gto,scf,mp,lib,__version__
    from scipy.optimize import minimize_scalar
    if case_id not in CASES or method not in METHODS:
        raise ValueError("Unsupported curated case or method.")
    symbols,bounds=CASES[case_id]
    lib.num_threads(1)
    count=0
    def energy(r):
        nonlocal count
        count+=1
        mol=gto.M(atom=[(symbols[0],(0,0,0)),(symbols[1],(0,0,float(r)))],
                  unit="Angstrom",basis="cc-pvdz",charge=0,spin=0,verbose=0)
        mf=scf.RHF(mol).run(conv_tol=1e-11)
        if not mf.converged:
            raise ValueError("SCF did not converge.")
        value=float(mf.e_tot if method=="RHF" else mp.MP2(mf,frozen=0).run().e_tot)
        if not math.isfinite(value):
            raise ValueError("Nonfinite calculated energy.")
        return value
    optimum=minimize_scalar(energy,bounds=bounds,method="bounded",options={"xatol":1e-6,"maxiter":80})
    if not optimum.success or not bounds[0]+.01<optimum.x<bounds[1]-.01:
        raise ValueError("No interior converged minimum in the fixed bracket.")
    x=float(optimum.x);h=.001
    ep,em,e0=energy(x+h),energy(x-h),energy(x)
    slope=(ep-em)/(2*h);curvature=(ep+em-2*e0)/h**2
    if curvature<=0 or abs(slope)>1e-4:
        raise ValueError("Local curvature or stationarity check failed.")
    return {"method":method,"basis":"cc-pVDZ","engine":"PySCF "+__version__,"charge":0,
            "multiplicity":1,"frozen_core_electrons":0,"environment":"gas_phase",
            "property":"electronic_energy_minimum_bond_length","bond_length_angstrom":x,
            "energy_hartree":e0,"bracket_angstrom":list(bounds),"n_energy_evaluations":count,
            "local_slope_hartree_per_angstrom":slope,"local_curvature_hartree_per_angstrom2":curvature}

def run_experiment(manifest,tolerance=DEFAULT_TOLERANCE):
    if not numeric(tolerance) or tolerance<=0:
        raise ValueError("Positive finite tolerance required.")
    references,digest=read_reference_manifest(manifest)
    cases=[]
    for ref in references:
        for method in METHODS:
            try:
                pred=optimize_diatomic(ref["id"],method)
                report=audit_geometry(ref["reference_angstrom"],pred["bond_length_angstrom"],tolerance)
                cases.append({"id":ref["id"],"reference":ref,"candidate":pred,"audit":report})
            except (ValueError,RuntimeError,ArithmeticError) as exc:
                cases.append({"id":ref["id"],"reference":ref,"candidate":{"method":method},
                              "audit":Report("experimental_geometry",[Finding("experiment.calculation","review","Calculation did not establish an interior minimum.",evidence={"error_type":type(exc).__name__})]).to_dict()})
    metrics={}
    for method in METHODS:
        group=[c for c in cases if c["candidate"]["method"]==method]
        errors=[c["audit"]["findings"][0]["evidence"]["absolute_error_angstrom"] for c in group if "absolute_error_angstrom" in c["audit"]["findings"][0]["evidence"]]
        metrics[method]={"n_compared":len(errors),"n_planned":len(group),
                         "mae_angstrom":sum(errors)/len(errors) if errors else None,
                         "rmse_angstrom":math.sqrt(sum(x*x for x in errors)/len(errors)) if errors else None,
                         "max_abs_angstrom":max(errors) if errors else None}
    counts={v:sum(c["audit"]["verdict"]==v for c in cases) for v in ("pass","fail","review")}
    return {"scope":"Four rounded experimental equilibrium distances vs eight fresh gas-phase electronic-energy minima. Small exploratory pilot, not a general accuracy benchmark.",
            "reference_manifest_sha256":digest,"tolerance_angstrom":tolerance,
            "counts":counts,"metrics":metrics,"cases":cases}
