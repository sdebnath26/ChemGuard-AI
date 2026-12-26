"""Evaluate paired, precomputed predictions and references; no model execution."""
import math
from .models import Finding
from .quantum import numeric

def evaluate_mlff(d):
    """Energy error macro-averaged over frames, forces micro-averaged per Cartesian component."""
    if d.get("energy_unit")!="eV" or d.get("force_unit")!="eV/angstrom":
        raise ValueError("Declare eV and eV/angstrom units.")
    if d.get("aligned_geometry_and_reference") is not True:
        raise ValueError("Attest atom ordering, geometry, energy reference and units are aligned.")
    frames=d.get("frames")
    if not isinstance(frames,list) or not 1<=len(frames)<=1000:
        raise ValueError("Provide 1–1000 paired frames.")
    energies, forces, ids = [], [], set()
    for frame in frames:
        if not isinstance(frame,dict):
            raise ValueError("Each frame must be an object.")
        fid=frame.get("id")
        if not isinstance(fid,str) or not fid or len(fid)>128 or fid in ids:
            raise ValueError("Frame IDs must be unique nonempty strings.")
        ids.add(fid)
        atoms=frame.get("atomic_numbers")
        if not isinstance(atoms,list) or not 1<=len(atoms)<=1000 or any(type(a) is not int or not 1<=a<=118 for a in atoms):
            raise ValueError("Provide valid atomic numbers for each aligned atom.")
        ep, er=frame.get("pred_energy"),frame.get("ref_energy")
        if not numeric(ep) or not numeric(er):
            raise ValueError("Energies must be finite numbers.")
        energies.append((ep-er)/len(atoms))
        fp,fr=frame.get("pred_forces"),frame.get("ref_forces")
        if not all(isinstance(v,list) and len(v)==len(atoms) for v in (fp,fr)):
            raise ValueError("Force arrays must match atom counts.")
        for p,r in zip(fp,fr):
            if not all(isinstance(v,list) and len(v)==3 and all(numeric(x) for x in v) for v in (p,r)):
                raise ValueError("Force rows must contain three finite Cartesian components.")
            forces.extend(x-y for x,y in zip(p,r))
        if len(forces)>300_000:
            raise ValueError("Too many force components.")
    def metrics(values):
        ma=max(map(abs,values))
        # Scale RMS to avoid overflow squaring large finite values.
        return {"mae": math.fsum(abs(v)/len(values) for v in values),
                "rmse":ma*math.sqrt(math.fsum((v/ma)**2/len(values) for v in values)) if ma else 0.0,
                "max_abs":ma}
    if not all(numeric(v) for v in energies+forces):
        raise ValueError("Nonfinite prediction error.")
    return {"n_frames":len(frames),"n_force_components":len(forces),
            "energy_ev_per_atom":metrics(energies),"force_ev_per_angstrom":metrics(forces)}

def mlff(d):
    try:
        result=evaluate_mlff(d)
    except (ValueError,OverflowError) as e:
        return [Finding("mlff.input","fail",str(e))]
    thresholds=d.get("thresholds")
    findings=[]
    for key, metric in (("energy_mae_ev_per_atom","energy_ev_per_atom"),
                        ("force_mae_ev_per_angstrom","force_ev_per_angstrom")):
        limit=thresholds.get(key) if isinstance(thresholds,dict) else None
        value=result[metric]["mae"]
        if not numeric(limit) or limit<0:
            status="review"
        else:
            status="pass" if value<=limit else "fail"
        findings.append(Finding("mlff."+key,status,"Computed error against user-declared tolerance.",
                                "Set a task-specific acceptance threshold." if status=="review" else
                                "Inspect model/reference discrepancies." if status=="fail" else "",
                                {"observed":value,"threshold":limit if numeric(limit) else None}))
    return [Finding("mlff.metrics","pass","Paired regression metrics calculated.",evidence=result),*findings]
