import json
from pathlib import Path
import pytest
np=pytest.importorskip("numpy")
from chemguard.experiment import audit_geometry, read_reference_manifest, optimize_diatomic
from chemguard.rmd17 import convert_rmd17

ROOT=Path(__file__).resolve().parents[1]

def test_recorded_experimental_results():
    refs,digest=read_reference_manifest(ROOT/"datasets/nist_diatomic_manifest.json")
    result=json.loads((ROOT/"datasets/nist_diatomic_results.json").read_text())
    assert result["reference_manifest_sha256"]==digest
    assert len(result["cases"])==8
    assert result["counts"]=={"pass":3,"fail":5,"review":0}
    assert {(c["id"],c["candidate"]["method"]) for c in result["cases"]}=={(r["id"],m) for r in refs for m in ("RHF","MP2")}
    for c in result["cases"]:
        assert c["reference"]==next(r for r in refs if r["id"]==c["id"])
        assert c["audit"]==audit_geometry(c["reference"]["reference_angstrom"],c["candidate"]["bond_length_angstrom"])
        assert c["candidate"]["local_curvature_hartree_per_angstrom2"]>0

@pytest.mark.parametrize("candidate,verdict",[(1.01,"pass"),(1.04,"fail"),(float("nan"),"fail"),(-1,"fail")])
def test_bond_length_error(candidate,verdict):
    assert audit_geometry(1.0,candidate)["verdict"]==verdict

def test_fresh_h2_rhf():
    pytest.importorskip("pyscf")
    p=optimize_diatomic("H2","RHF")
    assert p["bond_length_angstrom"]==pytest.approx(.74795,abs=2e-4)

def make_archive(path, **changes):
    arrays=dict(nuclear_charges=np.array([1,8]),coords=np.arange(18,dtype=float).reshape(3,2,3)/10,
                energies=np.array([-10.,-11.,-12.]),forces=np.ones((3,2,3)))
    arrays.update(changes)
    np.savez(path,**arrays)

def test_rmd17_conversion(tmp_path):
    pytest.importorskip("ase")
    from ase import units
    from ase.io import read
    src=tmp_path/"fixture.npz"; dest=tmp_path/"fixture.extxyz"
    make_archive(src)
    report=convert_rmd17(src,dest,start=0,stride=2,count=2)
    frames=read(dest,":")
    assert report["exported_frames"]==2
    assert [a.info["source_index"] for a in frames]==[0,2]
    assert frames[1].get_potential_energy()==pytest.approx(-12*units.kcal/units.mol)
    assert np.allclose(frames[0].get_forces(),units.kcal/units.mol)
    assert frames[0].info["frame_id"]!=frames[1].info["frame_id"]
    with pytest.raises(FileExistsError):
        convert_rmd17(src,dest)

@pytest.mark.parametrize("changes",[{"forces":np.zeros((1,2,3))},{"energies":np.array([0.,np.nan,1.])},{"nuclear_charges":np.array([0,8])}])
def test_rmd17_invalid(tmp_path,changes):
    pytest.importorskip("ase")
    src=tmp_path/"fixture.npz"; dest=tmp_path/"fixture.extxyz"
    make_archive(src,**changes)
    with pytest.raises(ValueError):
        convert_rmd17(src,dest)
    assert not dest.exists()
