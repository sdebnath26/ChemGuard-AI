"""Reproducible pilot using public, hash-pinned ORCA water logs and PySCF.
Raw third-party logs remain outside the distribution. Only known water cases
are recomputed by this driver; there is no arbitrary job execution.
"""
import hashlib
import json
import re
from pathlib import Path
from .reference import reference
from .models import Report

CASES = (
    ("water_mp2.out","MP2","1a88baa98b3699a6270c32e616ffac143f276be0"),
    ("water_ccsd.out","CCSD","9854f8328232f27e14bd601f550c2ce11772abfe"),
    ("water_ccsd_t.out","CCSD(T)","47b88b50bcf953b21b1bd0c5d2c55c5d0c4772e2"),
)
TOLERANCE_HARTREE=1e-5

def git_blob_hash(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def geometry_hash(numbers, coords):
    geometry={"atomic_numbers":[int(x) for x in numbers],"coordinates_angstrom":[[round(float(v),6)+0.0 for v in row] for row in coords]}
    return hashlib.sha256(json.dumps(geometry,sort_keys=True,separators=(",",":")).encode()).hexdigest()

def parse_reference(path, method, blob_sha):
    import cclib
    from cclib.io import ccread
    from cclib.parser.utils import convertor
    if path.stat().st_size>2_000_000:
        raise ValueError("Reference exceeds size limit.")
    raw=path.read_bytes()
    if git_blob_hash(raw)!=blob_sha:
        raise ValueError(f"Blob digest mismatch: {path.name}")
    text=raw.decode("utf-8")
    final=re.findall(r"(?m)^\s*FINAL SINGLE POINT ENERGY\s+([+-]?\d+\.\d+)\s*$",text)
    if len(final)!=1 or text.count("ORCA TERMINATED NORMALLY")!=1 or not re.search(r"SCF CONVERGED AFTER",text):
        raise ValueError("Expected one complete, converged energy calculation.")
    if not re.search(r"chemical core\s*\(2 el\)|NCore=2 chemical core electrons",text):
        raise ValueError("Expected two frozen core electrons.")
    data=ccread(str(path))
    if data is None or data.metadata.get("success") is not True:
        raise ValueError("cclib did not recognize a successful job.")
    meta=data.metadata
    if (meta.get("package")!="ORCA" or meta.get("basis_set","").upper()!="STO-3G" or
        method not in meta.get("methods",[]) or data.charge!=0 or data.mult!=1 or
        list(data.atomnos)!=[8,1,1] or len(data.atomcoords)!=1):
        raise ValueError("Unexpected method, geometry or charge/spin settings.")
    if method=="MP2":
        parsed=float(data.mpenergies[-1][-1])
    else:
        parsed=float(data.ccenergies[-1])
    e=float(final[0])
    parsed_eh=float(convertor(parsed,"eV","hartree"))
    if abs(parsed_eh-e)>1e-7:
        raise ValueError("cclib correlated energy does not match final ORCA energy.")
    coords=data.atomcoords[-1].tolist()
    return {"engine":"ORCA "+meta["package_version"],"source_id":"git:"+blob_sha,
            "source_url":"https://api.github.com/repos/cclib/cclib-data/git/blobs/"+blob_sha,
            "source_sha256":hashlib.sha256(raw).hexdigest(),"method":method,
            "basis":"STO-3G","charge":0,"multiplicity":1,"frozen_core_electrons":2,
            "geometry_sha256":geometry_hash(data.atomnos,coords),"energy_kind":"total_electronic_plus_nuclear",
            "environment":"gas_phase","energy_hartree":e,"converged":True,
            "cclib_version":cclib.__version__,"cclib_energy_hartree":parsed_eh,
            "cclib_error_hartree":abs(e-parsed_eh)},coords

def recompute(coords, method):
    from pyscf import gto,scf,mp,cc,lib,__version__
    lib.num_threads(1)
    mol=gto.M(atom=list(zip(["O","H","H"],coords)),basis="sto-3g",unit="Angstrom",
              charge=0,spin=0,verbose=0)
    mf=scf.RHF(mol).run(conv_tol=1e-12)
    if not mf.converged:
        raise ValueError("PySCF SCF did not converge.")
    if method=="MP2":
        solver=mp.MP2(mf,frozen=1).run()
        energy=solver.e_tot
    elif method in ("CCSD","CCSD(T)"):
        solver=cc.CCSD(mf,frozen=1).run(conv_tol=1e-11,conv_tol_normt=1e-9)
        if not solver.converged:
            raise ValueError("PySCF CCSD did not converge.")
        energy=solver.e_tot+(solver.ccsd_t() if method=="CCSD(T)" else 0)
    else:
        raise ValueError("Unsupported pilot method.")
    return {"engine":"PySCF "+__version__,
            "source_id":"pyscf:"+hashlib.sha256(json.dumps([method,coords,__version__]).encode()).hexdigest(),
            "method":method,"basis":"STO-3G","charge":0,"multiplicity":1,"frozen_core_electrons":2,
            "geometry_sha256":geometry_hash([8,1,1],coords),"energy_kind":"total_electronic_plus_nuclear",
            "environment":"gas_phase","energy_hartree":float(energy),"converged":True,
            "scf_energy_hartree":float(mf.e_tot)}

def run_independent(directory):
    cases=[]
    for name,method,sha in CASES:
        a,coords=parse_reference(Path(directory)/name,method,sha)
        b=recompute(coords,method)
        record={"reference":a,"candidate":b,"tolerance_hartree":TOLERANCE_HARTREE}
        report=Report("reference",reference(record)).to_dict()
        cases.append({"id":name,"atomic_numbers":[8,1,1],"coordinates_angstrom":coords,
                      "data":record,"audit":report})
    return {"scope":"Three real external ORCA calculations on one water geometry compared to independent PySCF recomputation; not a held-out chemistry benchmark.",
            "tolerance_hartree":TOLERANCE_HARTREE,"cases":cases,
            "passed":sum(c["audit"]["verdict"]=="pass" for c in cases),"n_cases":len(cases)}

def fetch_reference_logs(directory):
    """Explicit user opt-in: fetch hash-pinned public blobs into a private local directory."""
    import urllib.request,base64
    dst=Path(directory)
    dst.mkdir(parents=True,exist_ok=True)
    for name,_,sha in CASES:
        path=dst/name
        if path.exists():
            if git_blob_hash(path.read_bytes())!=sha:
                raise ValueError(f"Existing log digest mismatch: {name}")
            continue
        req=urllib.request.Request("https://api.github.com/repos/cclib/cclib-data/git/blobs/"+sha,
                                   headers={"Accept":"application/vnd.github+json","User-Agent":"ChemGuard-AI"})
        with urllib.request.urlopen(req,timeout=30) as f:
            obj=json.loads(f.read(500_000))
        raw=base64.b64decode(obj["content"])
        if git_blob_hash(raw)!=sha:
            raise ValueError("Downloaded blob digest mismatch.")
        with path.open("xb") as f:
            f.write(raw)
