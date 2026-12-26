"""Restricted offline QCSchema v1 gradient-to-ASE adapter."""
import hashlib
import json
from pathlib import Path
from .quantum import numeric

def convert_qcschema(source,destination):
    import numpy as np
    from ase import Atoms, units
    from ase.data import atomic_numbers
    from ase.calculators.singlepoint import SinglePointCalculator
    from ase.io import write
    source,destination=Path(source),Path(destination)
    if source.resolve()==destination.resolve() or destination.suffix!=".extxyz":
        raise ValueError("Use a distinct .extxyz destination.")
    if source.stat().st_size>20_000_000:
        raise ValueError("Input exceeds 20 MB.")
    raw=source.read_bytes();sha=hashlib.sha256(raw).hexdigest()
    if source.suffix==".jsonl":
        records=[json.loads(line) for line in raw.splitlines() if line.strip()]
    else:
        parsed=json.loads(raw)
        records=parsed if isinstance(parsed,list) else [parsed]
    if not 1<=len(records)<=1000:
        raise ValueError("Expected 1–1000 gradient results.")
    frames=[]
    for i,record in enumerate(records):
        if not isinstance(record,dict) or record.get("schema_name")!="qcschema_output" or record.get("schema_version")!=1 or record.get("driver")!="gradient" or record.get("success") is not True:
            raise ValueError(f"Record {i}: successful v1 gradient output required.")
        mol,model,props,prov=(record.get(k) for k in ("molecule","model","properties","provenance"))
        if not all(isinstance(x,dict) for x in (mol,model,props,prov)):
            raise ValueError(f"Record {i}: required metadata missing.")
        symbols=mol.get("symbols")
        if not isinstance(symbols,list) or not 1<=len(symbols)<=256 or any(not isinstance(s,str) or s not in atomic_numbers or atomic_numbers[s]<1 for s in symbols):
            raise ValueError(f"Record {i}: invalid elements.")
        n=len(symbols)
        real=mol.get("real",[True]*n)
        if not isinstance(real,list) or len(real)!=n or any(x is not True for x in real):
            raise ValueError(f"Record {i}: ghost atoms unsupported.")
        charge,multiplicity=mol.get("molecular_charge"),mol.get("molecular_multiplicity")
        if not numeric(charge) or int(charge)!=charge or type(multiplicity) is not int or multiplicity<1:
            raise ValueError(f"Record {i}: explicit integral charge and multiplicity required.")
        electrons=sum(atomic_numbers[s] for s in symbols)-int(charge)
        if electrons<0 or multiplicity-1>electrons or (electrons-(multiplicity-1))%2:
            raise ValueError(f"Record {i}: incompatible electron count and multiplicity.")
        def array(value):
            if not isinstance(value,list):
                raise ValueError(f"Record {i}: invalid Cartesian array.")
            if len(value)==3*n and all(numeric(x) for x in value):
                items=value
            elif len(value)==n and all(isinstance(v,list) and len(v)==3 for v in value):
                items=[x for row in value for x in row]
            else:
                raise ValueError(f"Record {i}: invalid Cartesian array shape.")
            if len(items)!=3*n or not all(numeric(v) for v in items):
                raise ValueError(f"Record {i}: invalid Cartesian values.")
            return np.array(items,dtype=float).reshape(n,3)
        geometry=array(mol.get("geometry"))*units.Bohr
        forces=-array(record.get("return_result"))*units.Hartree/units.Bohr
        energy=props.get("return_energy")
        if not numeric(energy):
            raise ValueError(f"Record {i}: missing finite total energy.")
        if not np.isfinite(geometry).all() or not np.isfinite(forces).all() or not np.isfinite(energy*units.Hartree):
            raise ValueError(f"Record {i}: conversion overflow.")
        if not all(isinstance(x,str) and x.strip() for x in (model.get("method"),model.get("basis"),prov.get("creator"),prov.get("version"))):
            raise ValueError(f"Record {i}: named method, basis, engine and version required.")
        atoms=Atoms(symbols=symbols,positions=geometry,pbc=False)
        atoms.info.update(frame_id=f"{sha[:16]}-{i}",source_sha256=sha,source_index=i,
                          charge=int(charge),multiplicity=multiplicity,method=model["method"],basis=model["basis"],
                          engine=prov["creator"],engine_version=prov["version"])
        if isinstance(record.get("id"),(str,int)) and not isinstance(record.get("id"),bool):
            atoms.info["source_record_id"]=str(record["id"])
        atoms.calc=SinglePointCalculator(atoms,energy=float(energy)*units.Hartree,forces=forces)
        frames.append(atoms)
    with destination.open("x") as handle:
        write(handle,frames,format="extxyz")
    return {"source_sha256":sha,"n_frames":len(frames),"energy_unit":"eV","force_unit":"eV/angstrom",
            "scope":"Local QCSchema v1 gradient conversion only; no QCArchive origin or electronic-structure consistency authentication."}
