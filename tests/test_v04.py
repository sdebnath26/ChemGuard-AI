import copy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from chemguard.dataset import (audit_normalized, load_manifest, normalize_ccdata,
                               run_dataset, verify_blob, cache_path, git_blob_hash)

ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/"datasets/cclib_manifest.json"
RESULTS=ROOT/"datasets/cclib_results.json"

def get_results():return json.loads(RESULTS.read_text())

def test_real_dataset_manifest_matches_reports():
    cases=load_manifest(MANIFEST)
    report=get_results()
    assert len(cases)==report["n_parsed"]==report["n_cases"]==11
    assert report["verdict_counts"]=={"pass":6,"fail":1,"review":4}
    assert set(report["package_counts"])=={"ORCA","Gaussian","GAMESS","NWChem"}
    for c,r in zip(cases,report["cases"]):
        assert c["id"]==r["id"] and c["git_blob_sha"]==r["record"]["source"]["git_blob_sha"]
        assert audit_normalized(r["record"])==r["audit"]

def test_correlated_energies_kept_distinct():
    r=get_results()["cases"][1]["record"]
    assert {"ccenergies","mpenergies","scfenergies"}<=r["energies"].keys()
    assert r["energies"]["ccenergies"]["unit"]=="eV"
    assert r["energies"]["ccenergies"]["last"]!=r["energies"]["scfenergies"]["last"]

def test_real_parsed_multiplicity_inconsistency():
    c=next(x for x in get_results()["cases"] if x["id"]=="nwchem-hydrogen-rohf")
    assert c["audit"]["verdict"]=="fail"
    f=next(f for f in c["audit"]["findings"] if f["code"]=="dataset.spin")
    assert f["evidence"]=={"electron_count":1,"multiplicity":3}

def test_missing_frequency_annotations_trigger_review():
    c=next(x for x in get_results()["cases"] if x["id"]=="gaussian16-water-opt-freq")
    assert c["audit"]["verdict"]=="review"
    assert c["record"]["frequencies_cm1"]

def test_invalid_manifests(tmp_path):
    manifest=json.loads(MANIFEST.read_text())
    manifest["cases"][0]["filename"]="../escape.out"
    p=tmp_path/"manifest.json";p.write_text(json.dumps(manifest))
    with pytest.raises(ValueError,match="Invalid case"):load_manifest(p)

def test_source_digest(tmp_path):
    raw=b"test data"
    p=tmp_path/"x.out";p.write_bytes(raw)
    c={"source_size":len(raw),"git_blob_sha":git_blob_hash(raw)}
    assert verify_blob(p,c)==raw
    c["git_blob_sha"]="0"*40
    with pytest.raises(ValueError,match="digest"):verify_blob(p,c)

def test_symlink_rejected(tmp_path):
    p=tmp_path/"x.out";p.symlink_to(MANIFEST)
    with pytest.raises(ValueError,match="symlink"):cache_path(tmp_path,{"filename":"x.out"})

def test_normalization_numeric_fail_closed():
    np=pytest.importorskip("numpy")
    case=load_manifest(MANIFEST)[0]
    d=SimpleNamespace(metadata={"package":"ORCA","success":True,"methods":["MP2"],"basis_set":"STO-3G"},
        atomnos=np.array([8,1,1]),atomcoords=np.zeros((1,3,3)),charge=0,mult=1,
        scfenergies=np.array([float("nan")]))
    r=normalize_ccdata(d,case,"0"*64)
    assert r["parse_issues"] and audit_normalized(r)["verdict"]=="fail"
    json.dumps(r,allow_nan=False)

def test_missing_cache_batch_fails_closed(tmp_path):
    pytest.importorskip("cclib")
    r=run_dataset(MANIFEST,tmp_path)
    assert r["n_parsed"]==0 and r["verdict_counts"]["fail"]==11

def test_case_failure_does_not_drop_other_records(tmp_path,monkeypatch):
    pytest.importorskip("cclib")
    import cclib.io
    manifest=json.loads(MANIFEST.read_text());manifest["cases"]=manifest["cases"][:2]
    c=manifest["cases"][0];raw=b"example"
    c["source_size"]=len(raw);c["git_blob_sha"]=git_blob_hash(raw)
    (tmp_path/c["filename"]).write_bytes(raw)
    p=tmp_path/"manifest.json";p.write_text(json.dumps(manifest))
    np=pytest.importorskip("numpy")
    monkeypatch.setattr(cclib.io,"ccread",lambda _:SimpleNamespace(metadata={"package":"ORCA","success":True,"methods":["MP2"],"basis_set":"STO-3G"},
        atomnos=np.array([8,1,1]),atomcoords=np.zeros((1,3,3)),charge=0,mult=1,scfenergies=np.array([-15.])))
    r=run_dataset(p,tmp_path)
    assert r["n_parsed"]==1 and r["verdict_counts"]=={"pass":1,"fail":1,"review":0}

def test_explicit_fetch_pinned_blob(tmp_path,monkeypatch):
    import base64,io,urllib.request
    from chemguard.dataset import fetch_manifest_logs
    manifest=json.loads(MANIFEST.read_text());manifest["cases"]=manifest["cases"][:1]
    case=manifest["cases"][0];raw=b"mock public log"
    case["source_size"]=len(raw);case["git_blob_sha"]=git_blob_hash(raw)
    p=tmp_path/"manifest.json";p.write_text(json.dumps(manifest))
    calls=[]
    def response(req,timeout):
        calls.append(req.full_url)
        return io.BytesIO(json.dumps({"content":base64.b64encode(raw).decode()}).encode())
    monkeypatch.setattr(urllib.request,"urlopen",response)
    cache=tmp_path/"cache"
    fetch_manifest_logs(p,cache)
    assert (cache/case["filename"]).read_bytes()==raw
    assert calls==["https://api.github.com/repos/cclib/cclib-data/git/blobs/"+case["git_blob_sha"]]
    fetch_manifest_logs(p,cache)
    assert len(calls)==1
    (cache/case["filename"]).write_bytes(b"tampered")
    with pytest.raises(ValueError):
        fetch_manifest_logs(p,cache)

def test_dataset_cli_preserves_failures(tmp_path,capsys):
    pytest.importorskip("cclib")
    from chemguard.cli import main
    output=tmp_path/"report.json"
    assert main(["dataset",str(MANIFEST),str(tmp_path),"--output",str(output)])==1
    assert json.loads(output.read_text())["verdict_counts"]["fail"]==11
