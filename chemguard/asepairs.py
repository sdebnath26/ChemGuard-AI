"""Validate independent energy/force files using ASE extended XYZ ingestion."""
from pathlib import Path
import hashlib
from .mlff import mlff
from .models import Report

def audit_extxyz(reference_path,candidate_path,*,energy_threshold,force_threshold,same_energy_reference=False):
    import numpy as np
    from ase.io import read
    paths=[Path(reference_path),Path(candidate_path)]
    if same_energy_reference is not True:
        raise ValueError("Explicitly attest compatible energy conventions and reference states.")
    if any(p.stat().st_size>20_000_000 for p in paths):
        raise ValueError("Each input must be at most 20 MB.")
    digests=[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
    ref,pred=[read(p,index=":",format="extxyz") for p in paths]
    if not 1<=len(ref)==len(pred)<=1000:
        raise ValueError("Equal nonempty frame counts (max 1000) required.")
    frames=[]
    for a,b in zip(ref,pred):
        aid,bid=a.info.get("frame_id"),b.info.get("frame_id")
        if not isinstance(aid,str) or aid!=bid:
            raise ValueError("Matching explicit frame_id required for each paired frame, in order.")
        if (not np.array_equal(a.numbers,b.numbers) or not np.array_equal(a.pbc,b.pbc) or
            not np.allclose(a.positions,b.positions,rtol=0,atol=1e-6) or
            not np.allclose(a.cell.array,b.cell.array,rtol=0,atol=1e-6)):
            raise ValueError(f"Atom order, Cartesian geometry, cell or PBC mismatch for {aid}.")
        if len(a)>1000:
            raise ValueError("Too many atoms per frame.")
        for x in (a,b):
            if x.calc is None or not {"energy","forces"}<=x.calc.results.keys():
                raise ValueError("Stored total energy and forces are required; no calculator is executed.")
            if not np.isfinite(x.positions).all() or not np.isfinite(x.cell.array).all():
                raise ValueError("Nonfinite coordinates or cell.")
        frames.append({"id":aid,"atomic_numbers":a.numbers.tolist(),
                       "ref_energy":float(a.calc.results["energy"]),"pred_energy":float(b.calc.results["energy"]),
                       "ref_forces":a.calc.results["forces"].tolist(),"pred_forces":b.calc.results["forces"].tolist()})
    result=Report("mlff_extxyz",mlff({"energy_unit":"eV","force_unit":"eV/angstrom","aligned_geometry_and_reference":True,
        "frames":frames,"thresholds":{"energy_mae_ev_per_atom":energy_threshold,"force_mae_ev_per_angstrom":force_threshold}})).to_dict()
    result["provenance"]={"reference_sha256":digests[0],"candidate_sha256":digests[1],"geometry_tolerance_angstrom":1e-6,
                          "scope":"ASE extended XYZ eV/eV per angstrom convention; energy zero attested by caller."}
    return result
