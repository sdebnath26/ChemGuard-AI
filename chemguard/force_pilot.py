"""Real numerical force-consistency pilot on fixed benign water geometries.
Analytic versus finite-difference RHF forces are different algorithms in the
same engine, not a learned model or independent electronic-structure method.
"""
from pathlib import Path
import json
from .asepairs import audit_extxyz

def generate_force_pilot(directory):
    import numpy as np
    from ase import Atoms
    from ase.calculators.singlepoint import SinglePointCalculator
    from ase.io import write
    from ase.units import Hartree, Bohr
    from pyscf import gto,scf,lib,__version__
    lib.num_threads(1)
    base=np.array([[0.,0.,0.],[0.757,0.,0.587],[-0.757,0.,0.587]])
    # Small predefined displacements create distinct configurations.
    geometries=[base,base+np.array([[0.,0.,0.],[0.03,0.,0.],[-0.01,0.,0.]]),
        base+np.array([[0.,0.02,0.],[0.,0.,0.03],[0.,0.,-0.02]])]
    h=1e-3 # Angstrom, central difference
    def compute(pos,grad=False):
        mol=gto.M(atom=list(zip(["O","H","H"],pos.tolist())),basis="sto-3g",unit="Angstrom",charge=0,spin=0,verbose=0)
        mf=scf.RHF(mol).run(conv_tol=1e-12)
        if not mf.converged:
            raise ValueError("SCF convergence failed.")
        e=float(mf.e_tot)*Hartree
        return (e,-np.asarray(mf.nuc_grad_method().kernel())*Hartree/Bohr) if grad else e
    reference,candidate=[],[]
    for idx,pos in enumerate(geometries):
        energy,forces=compute(pos,grad=True)
        fd=np.empty_like(pos)
        for i in range(3):
            for j in range(3):
                plus=pos.copy();minus=pos.copy()
                plus[i,j]+=h;minus[i,j]-=h
                fd[i,j]=-(compute(plus)-compute(minus))/(2*h)
        for series,values in ((reference,fd),(candidate,forces)):
            atoms=Atoms("OH2",positions=pos,pbc=False)
            atoms.info["frame_id"]=f"water-{idx+1}"
            atoms.calc=SinglePointCalculator(atoms,energy=energy,forces=values)
            series.append(atoms)
    dst=Path(directory);dst.mkdir(parents=True,exist_ok=True)
    r=dst/"water_fd_reference.extxyz";p=dst/"water_analytic_candidate.extxyz"
    write(r,reference,format="extxyz");write(p,candidate,format="extxyz")
    result=audit_extxyz(r,p,energy_threshold=1e-7,force_threshold=1e-3,same_energy_reference=True)
    result["scope"]="Same-engine RHF/STO-3G analytical vs central-difference force consistency; energy copied identically (not independent energy validation). No MLFF."
    result["pyscf_version"]=__version__
    result["fd_step_angstrom"]=h
    (dst/"force_results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    return result
