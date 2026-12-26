"""Offline adapter for user-supplied revised MD17 reference archives."""
import hashlib
from pathlib import Path
import zipfile

def convert_rmd17(source, destination, *, start=0, stride=1, count=100):
    import numpy as np
    from ase import Atoms, units
    from ase.calculators.singlepoint import SinglePointCalculator
    from ase.io import write

    source, destination = Path(source), Path(destination)
    if source.resolve() == destination.resolve() or destination.suffix != ".extxyz":
        raise ValueError("Use a distinct .extxyz destination.")
    if any(type(x) is not int for x in (start,stride,count)) or start<0 or stride<1 or not 1<=count<=10000:
        raise ValueError("Invalid selection; count must be 1–10000.")
    keys={"nuclear_charges","coords","energies","forces"}
    with zipfile.ZipFile(source) as archive:
        members=archive.infolist()
        if len(members)>32 or sum(m.file_size for m in members)>1_000_000_000:
            raise ValueError("Archive exceeds local adapter limits.")
        if len({m.filename for m in members})!=len(members) or not {k+".npy" for k in keys} <= {m.filename for m in members}:
            raise ValueError("Missing or duplicate NPZ members.")
    digest=hashlib.sha256()
    with source.open("rb") as handle:
        for block in iter(lambda:handle.read(1024*1024),b""):
            digest.update(block)
    sha=digest.hexdigest()
    with np.load(source,allow_pickle=False) as data:
        z,r,e,f=(data[k] for k in ("nuclear_charges","coords","energies","forces"))
    if z.ndim!=1 or not 1<=len(z)<=256 or z.dtype.kind not in "iu" or np.any((z<1)|(z>118)):
        raise ValueError("Invalid atomic numbers.")
    if r.ndim!=3 or r.shape[1:]!=(len(z),3) or f.shape!=r.shape or e.shape not in ((len(r),),(len(r),1)):
        raise ValueError("Invalid rMD17 array dimensions.")
    if any(a.dtype.kind not in "fiu" or not np.isfinite(a).all() for a in (r,e,f)):
        raise ValueError("Nonfinite or nonnumeric archive values.")
    if start>=len(r):
        raise ValueError("Selection is empty.")
    indices=range(start,min(len(r),start+stride*count),stride)
    factor=units.kcal/units.mol
    e=e.reshape(-1)
    def frames():
        for i in indices:
            atoms=Atoms(numbers=z,positions=r[i],pbc=False)
            atoms.info.update(frame_id=f"{sha[:16]}-{i}",source_sha256=sha,source_index=i)
            atoms.calc=SinglePointCalculator(atoms,energy=float(e[i])*factor,forces=f[i]*factor)
            yield atoms
    # Exclusive creation avoids accidentally replacing a reference dataset.
    with destination.open("x") as handle:
        write(handle,frames(),format="extxyz")
    return {"source_sha256":sha,"source_frames":len(r),"exported_frames":len(indices),
            "start":start,"stride":stride,"energy_unit":"eV","force_unit":"eV/angstrom",
            "source_energy_unit":"kcal/mol","source_force_unit":"kcal/mol/angstrom",
            "scope":"Local conversion only; no provenance authentication or model independence claim."}
