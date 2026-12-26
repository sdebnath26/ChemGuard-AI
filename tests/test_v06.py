import hashlib
import json
from pathlib import Path
import pytest
np=pytest.importorskip("numpy")
from chemguard.rmd17_benchmark import run_rmd17_benchmark, PINNED_SHA
from chemguard.qcschema import convert_qcschema

ROOT=Path(__file__).resolve().parents[1]

def test_recorded_benchmark():
    manifest=json.loads((ROOT/"datasets/rmd17_ethanol_manifest.json").read_text())
    r=json.loads((ROOT/"datasets/rmd17_ethanol_results.json").read_text())
    assert manifest["sha256"]==r["source_sha256"]==PINNED_SHA
    assert r["n_frames"]==1000 and r["n_force_components"]==27000
    assert sum(r["original_vs_revised"]["frame_verdicts"].values())==1000
    assert r["original_vs_revised"]["relative_energy_ev_per_atom"]["mae"] < r["original_vs_revised"]["raw_energy_ev_per_atom"]["mae"]
    c=r["controlled_challenges"]
    assert c["n_cases"]==4000 and c["verdict_accuracy"]==1
    assert all(x["counts"]=={x["expected"]:1000} for x in c["cases_by_type"].values())

def test_real_archive_if_cached():
    pytest.importorskip("ase")
    path=ROOT/"reference_cache/rmd17/ethanol_test_01.npz"
    if not path.exists():
        pytest.skip("Optional hash-pinned real dataset not locally cached")
    r=run_rmd17_benchmark(path)
    expected=json.loads((ROOT/"datasets/rmd17_ethanol_results.json").read_text())
    assert r["controlled_challenges"]==expected["controlled_challenges"]
    assert r["original_vs_revised"]["frame_verdicts"]==expected["original_vs_revised"]["frame_verdicts"]
    for key in ("relative_energy_ev_per_atom","force_ev_per_angstrom"):
        assert r["original_vs_revised"][key]["mae"]==pytest.approx(expected["original_vs_revised"][key]["mae"],rel=1e-6)

def test_reject_unpinned_archive(tmp_path):
    pytest.importorskip("ase")
    path=tmp_path/"wrong.npz";path.write_bytes(b"wrong")
    with pytest.raises(ValueError,match="SHA-256"):
        run_rmd17_benchmark(path)

def test_benchmark_algorithm_fixture(tmp_path,monkeypatch):
    pytest.importorskip("ase")
    import chemguard.rmd17_benchmark as mod
    path=tmp_path/"synthetic.npz"
    z=np.array([6,6,8,1,1,1,1,1,1])
    r=np.zeros((1000,9,3));e=np.arange(1000,dtype=float);f=np.zeros_like(r)
    np.savez_compressed(path,nuclear_charges=z,coords=r,energies=e,forces=f,old_indices=np.arange(1000),
                        old_energies=e+50,old_forces=f)
    monkeypatch.setattr(mod,"PINNED_SHA",hashlib.sha256(path.read_bytes()).hexdigest())
    out=run_rmd17_benchmark(path)
    assert out["original_vs_revised"]["frame_verdicts"]=={"pass":1000,"fail":0,"review":0}
    assert out["original_vs_revised"]["relative_energy_ev_per_atom"]["mae"]==pytest.approx(0,abs=1e-12)
    assert out["controlled_challenges"]["n_cases"]==4000
    assert out["controlled_challenges"]["verdict_accuracy"]==1

def fixture():
    return {"schema_name":"qcschema_output","schema_version":1,"success":True,"driver":"gradient","id":"fixture-1",
            "molecule":{"symbols":["O","H","H"],"geometry":[[0,0,0],[1,0,1],[-1,0,1]],
                        "molecular_charge":0,"molecular_multiplicity":1},
            "model":{"method":"HF","basis":"sto-3g"},"properties":{"return_energy":-75.0},
            "return_result":[[0.01,0,0],[-0.005,0,0],[-0.005,0,0]],
            "provenance":{"creator":"synthetic fixture","version":"1"}}

def test_qcschema_units(tmp_path):
    pytest.importorskip("ase")
    from ase.io import read
    from ase import units
    src=tmp_path/"in.json";dst=tmp_path/"out.extxyz"
    src.write_text(json.dumps(fixture()))
    out=convert_qcschema(src,dst)
    a=read(dst)
    assert out["n_frames"]==1 and a.info["source_record_id"]=="fixture-1"
    assert a.positions[1,0]==pytest.approx(units.Bohr,abs=1e-7)
    assert a.get_potential_energy()==pytest.approx(-75*units.Hartree)
    assert a.get_forces()[0,0]==pytest.approx(-.01*units.Hartree/units.Bohr,abs=1e-7)
    with pytest.raises(FileExistsError):
        convert_qcschema(src,dst)

@pytest.mark.parametrize("key,value",[("success",False),("driver","energy"),("schema_version",2),("return_result",[0,0,0]),("return_result",[0,0,0,0,0,0,0,0,float("nan")])])
def test_qcschema_rejects_bad_records(tmp_path,key,value):
    pytest.importorskip("ase")
    src=tmp_path/"in.json";dst=tmp_path/"out.extxyz"
    record=fixture();record[key]=value;src.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        convert_qcschema(src,dst)
    assert not dst.exists()

def test_qcschema_rejects_ghosts(tmp_path):
    pytest.importorskip("ase")
    src=tmp_path/"in.json";dst=tmp_path/"out.extxyz"
    r=fixture();r["molecule"]["real"]=[True,False,True];src.write_text(json.dumps(r))
    with pytest.raises(ValueError,match="ghost"):
        convert_qcschema(src,dst)

def test_qcschema_fresh_pyscf_gradient(tmp_path):
    pytest.importorskip("pyscf");pytest.importorskip("ase")
    from pyscf import gto,scf,lib,__version__
    from ase import units
    from ase.io import read
    lib.num_threads(1)
    mol=gto.M(atom="O 0 0 0; H 0 1.4 1.1; H 0 -1.4 1.1",basis="sto-3g",unit="Bohr",verbose=0)
    mf=scf.RHF(mol).run(conv_tol=1e-11)
    assert mf.converged
    grad=mf.nuc_grad_method().kernel()
    record=fixture()
    record["molecule"]["geometry"]=mol.atom_coords().tolist()
    record["properties"]["return_energy"]=float(mf.e_tot)
    record["return_result"]=grad.tolist()
    record["provenance"]={"creator":"PySCF","version":__version__}
    src=tmp_path/"real.json";dst=tmp_path/"real.extxyz";src.write_text(json.dumps(record))
    convert_qcschema(src,dst)
    atoms=read(dst)
    assert atoms.get_potential_energy()==pytest.approx(mf.e_tot*units.Hartree)
    assert np.allclose(atoms.get_forces(),-grad*units.Hartree/units.Bohr,atol=1e-7)
