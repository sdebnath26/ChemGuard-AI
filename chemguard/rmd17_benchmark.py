"""Real rMD17 original/revised comparison plus controlled data-error challenges."""
import hashlib
from pathlib import Path
from .mlff import mlff
from .models import Report

ENERGY_LIMIT=0.01  # eV/atom per single frame
FORCE_LIMIT=0.05  # eV/angstrom Cartesian component MAE per single frame
PINNED_SHA="c3594a0f93d5992e02f9eb671392fb2e5021b3fa4f902417886966d1e4f64e1e"
PINNED_URL="https://raw.githubusercontent.com/andersx/rmd17-npz/4f6bb0a186822c90d47cd98b7a27991fe0b3173b/rmd17-npz/rmd17_ethanol_test_01.npz"

def fetch_ethanol(destination):
    """Download only the pinned public archive, bounded and checksum verified."""
    from urllib.request import urlopen
    path=Path(destination)
    if path.exists():
        raise ValueError("Destination exists; use the existing file or another path.")
    with urlopen(PINNED_URL,timeout=30) as response:
        content=response.read(2_000_001)
    if len(content)>2_000_000 or hashlib.sha256(content).hexdigest()!=PINNED_SHA:
        raise ValueError("Downloaded archive does not match the pinned digest.")
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as handle:
        handle.write(content)

def run_rmd17_benchmark(path):
    import numpy as np
    from ase import units
    path=Path(path)
    if path.stat().st_size>2_000_000:
        raise ValueError("Expected pinned archive under 2 MB.")
    raw=path.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if digest!=PINNED_SHA:
        raise ValueError("Expected pinned ethanol test split; SHA-256 mismatch.")
    import io
    with np.load(io.BytesIO(raw),allow_pickle=False) as data:
        z,r,e,f,idx,oe,of=[data[k] for k in ("nuclear_charges","coords","energies","forces","old_indices","old_energies","old_forces")]
    if (z.shape!=(9,) or sorted(z.tolist())!=[1]*6+[6]*2+[8] or
        r.shape!=(1000,9,3) or f.shape!=r.shape or of.shape!=r.shape or
        e.shape!=(1000,) or oe.shape!=e.shape or idx.shape!=e.shape or
        idx.dtype.kind not in "iu" or len(set(idx.tolist()))!=1000 or
        not all(np.isfinite(a).all() for a in (r,e,f,oe,of))):
        raise ValueError("Unexpected reference array schema.")
    factor=units.kcal/units.mol
    e,f,oe,of=e*factor,f*factor,oe*factor,of*factor
    # Same composition; fixed anchor, never fit an offset to the test set.
    delta=float(oe[0]-e[0])
    aligned=oe-delta
    energy_error=(aligned-e)/len(z)
    force_error=of-f
    def stats(errors):
        a=np.abs(errors)
        return {"mae":float(a.mean()),"rmse":float(np.sqrt(np.mean(errors**2))),
                "max_abs":float(a.max()),"p95_abs":float(np.percentile(a,95))}
    def audit(i,energy,forces):
        frame={"id":str(int(idx[i])),"atomic_numbers":z.tolist(),
               "ref_energy":float(e[i]),"pred_energy":float(energy),
               "ref_forces":f[i].tolist(),"pred_forces":forces.tolist()}
        return Report("mlff",mlff({"energy_unit":"eV","force_unit":"eV/angstrom",
                  "aligned_geometry_and_reference":True,"frames":[frame],
                  "thresholds":{"energy_mae_ev_per_atom":ENERGY_LIMIT,
                                "force_mae_ev_per_angstrom":FORCE_LIMIT}})).verdict
    methods={"clean_reference": {"expected":"pass","counts":{}},
             "energy_error": {"expected":"fail","counts":{}},
             "force_error": {"expected":"fail","counts":{}},
             "nonfinite_force": {"expected":"fail","counts":{}}}
    actual_counts={"pass":0,"fail":0,"review":0}
    for i in range(len(e)):
        v=audit(i,aligned[i],of[i]); actual_counts[v]+=1
        invalid=f[i].copy();invalid[0,0]=np.nan
        variants={"clean_reference":(e[i],f[i]),
                  "energy_error":(e[i]+0.05*len(z),f[i]),
                  "force_error":(e[i],f[i]+0.2),
                  "nonfinite_force":(e[i],invalid)}
        for name,(energy,forces) in variants.items():
            v=audit(i,energy,forces)
            counts=methods[name]["counts"]
            counts[v]=counts.get(v,0)+1
    n=sum(sum(m["counts"].values()) for m in methods.values())
    correct=sum(m["counts"].get(m["expected"],0) for m in methods.values())
    failures=sum(m["counts"].get("fail",0) for key,m in methods.items() if key!="clean_reference")
    false_alarms=1000-methods["clean_reference"]["counts"].get("pass",0)
    worst=np.argsort(np.mean(np.abs(force_error),axis=(1,2)))[-10:][::-1]
    return {"schema_version":1,"source_sha256":digest,"source_url":PINNED_URL,
            "n_frames":len(e),"n_atoms":len(z),"n_force_components":int(f.size),
            "scope":"Paired original/revised DFT data on the same ethanol snapshots; not MLFF predictions or independent samples.",
            "thresholds":{"energy_mae_ev_per_atom":ENERGY_LIMIT,"force_mae_ev_per_angstrom":FORCE_LIMIT},
            "original_vs_revised":{"raw_energy_ev_per_atom":stats((oe-e)/len(z)),
               "reference_alignment":{"mode":"single fixed first-frame anchor","old_index":int(idx[0]),"removed_offset_ev":delta},
               "relative_energy_ev_per_atom":stats(energy_error),
               "force_ev_per_angstrom":stats(force_error),"frame_verdicts":actual_counts,
               "worst_force_frames":[{"old_index":int(idx[i]),"force_mae_ev_per_angstrom":float(np.abs(force_error[i]).mean())} for i in worst]},
            "controlled_challenges":{"scope":"Deterministic perturbations of real revised DFT arrays; not model outputs or adversarial safety evaluation.",
                "n_cases":n,"verdict_accuracy":correct/n,"failure_detection_recall":failures/3000,
                "clean_false_alarm_rate":false_alarms/1000,"cases_by_type":methods}}
