import copy
import json
from pathlib import Path
import pytest
from chemguard import audit
from chemguard.independent import git_blob_hash, geometry_hash, CASES
from chemguard.cli import main
ROOT=Path(__file__).resolve().parents[1]
def load_real():return json.loads((ROOT/"independent_results.json").read_text())
def check(data):return audit({"kind":"reference","data":data})

def test_real_record_digests_and_agreement():
    for row,(_,method,sha) in zip(load_real()["cases"],CASES):
        d=row["data"]
        assert d["reference"]["source_id"]=="git:"+sha
        assert d["reference"]["method"]==method
        assert d["reference"]["geometry_sha256"]==geometry_hash(row["atomic_numbers"],row["coordinates_angstrom"])
        assert check(d).verdict=="pass"
        assert d["reference"]["cclib_error_hartree"]<1e-7

@pytest.mark.parametrize("field,value",[
    ("method","HF"),("basis","cc-pVDZ"),("charge",1),("multiplicity",2),
    ("frozen_core_electrons",0),("geometry_sha256","0"*64),("energy_kind","free_energy"),("environment","water")])
def test_real_data_mismatched_settings(field,value):
    d=copy.deepcopy(load_real()["cases"][0]["data"])
    d["candidate"][field]=value
    assert check(d).verdict=="fail"

def test_corrupted_energy_and_duplicate_engine():
    d=copy.deepcopy(load_real()["cases"][0]["data"])
    d["candidate"]["energy_hartree"]+=0.001
    assert check(d).verdict=="fail"
    d["candidate"]["engine"]=d["reference"]["engine"]
    assert check(d).verdict=="review"

def test_git_blob_digest():
    assert git_blob_hash(b"hello\n")=="ce013625030ba8dba906f756967f9e9ca394464a"

def test_real_force_pair():
    pytest.importorskip("ase")
    from chemguard.asepairs import audit_extxyz
    p=ROOT/"examples"/"real_force_pilot"
    r=audit_extxyz(p/"water_fd_reference.extxyz",p/"water_analytic_candidate.extxyz",
                   energy_threshold=1e-7,force_threshold=.001,same_energy_reference=True)
    assert r["verdict"]=="pass"
    assert r["findings"][0]["evidence"]["n_force_components"]==27
    assert r["findings"][0]["evidence"]["force_ev_per_angstrom"]["mae"]<1e-4

def test_force_geometry_mismatch(tmp_path):
    pytest.importorskip("ase")
    from ase.io import read,write
    from chemguard.asepairs import audit_extxyz
    p=ROOT/"examples"/"real_force_pilot"
    a=read(p/"water_analytic_candidate.extxyz",index=":",format="extxyz")
    a[0].positions[0,0]+=.01
    dest=tmp_path/"changed.extxyz";write(dest,a,format="extxyz")
    with pytest.raises(ValueError,match="geometry"):
        audit_extxyz(p/"water_fd_reference.extxyz",dest,energy_threshold=1e-7,force_threshold=.001,same_energy_reference=True)

def test_force_requires_reference_attestation():
    pytest.importorskip("ase")
    from chemguard.asepairs import audit_extxyz
    with pytest.raises(ValueError,match="attest"):
        audit_extxyz("not-opened","not-opened",energy_threshold=1,force_threshold=1)
