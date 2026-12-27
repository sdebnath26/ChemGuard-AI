import json
from copy import deepcopy
from pathlib import Path
import pytest
from chemguard.retro import retrieve
from chemguard.model_eval import canonical_class,evaluate_case,evaluate_runs,risk_coverage
from chemguard.dft_campaign import campaign,prepare,parse_orca,compare_record,audit_campaign,input_text

ROOT=Path(__file__).resolve().parents[1]

def test_equivalence_order_independent():
    c=retrieve("l-malate")[0];d=deepcopy(c);d["reactants"].reverse()
    assert canonical_class(c)==canonical_class(d)
    d["reference_id"]=None
    assert canonical_class(d)!=canonical_class(c)

def test_zero_entropy_does_not_guarantee_correctness():
    c=retrieve("d-alanine")[0];c["reactants"]=deepcopy(c["products"])
    r=evaluate_case("d-alanine",[c]*4)
    assert r["entropy_bits"]==0 and r["decision"]=="abstain"
    assert r["reason"]=="independent_verification_failed"

def test_disagreement_abstains():
    c=retrieve("d-alanine")[0]
    r=evaluate_case("d-alanine",[c,c,None,None])
    assert r["entropy_bits"]==pytest.approx(1) and r["decision"]=="abstain"

def test_majority_verified():
    c=retrieve("d-alanine")[0]
    r=evaluate_case("d-alanine",[c,c,c,None])
    assert r["decision"]=="supported_precedent" and r["top_vote_fraction"]==.75

def test_scope_and_threshold():
    assert evaluate_case({"unknown":1},[None,None])["reason"]=="outside_scope"
    with pytest.raises(ValueError):
        evaluate_case("d-alanine",[None,None],min_vote=.5)

def test_recorded_model_fixture_reproduces():
    data=json.loads((ROOT/"examples/model_eval_controlled.json").read_text())
    r=evaluate_runs(data);r["risk_coverage"]=risk_coverage(data)
    assert r==json.loads((ROOT/"datasets/model_eval_controlled_results.json").read_text())
    assert r["metrics"]["coverage"]==pytest.approx(1/3)
    assert r["metrics"]["supported_recall"]==pytest.approx(.6)
    assert r["metrics"]["unsupported_accepted"]==0

def test_bad_label():
    d=json.loads((ROOT/"examples/model_eval_controlled.json").read_text())
    d["cases"][0]["expected_reference_id"]="mcsa-213"
    with pytest.raises(ValueError):
        evaluate_runs(d)

def test_manifest_and_preparation(tmp_path):
    out=tmp_path/"jobs";m=prepare(out)
    assert m==json.loads((ROOT/"datasets/dft_campaign_manifest.json").read_text())
    assert m["n_jobs"]==24 and len(list(out.glob("*.inp")))==24
    assert len({x["id"] for x in m["jobs"]})==24
    with pytest.raises(FileExistsError):
        prepare(out)

def synthetic_artifacts(root,case):
    # Explicitly synthetic formatting fixture, not actual ORCA output.
    from ase.units import Bohr
    p=root/case["id"];p.with_suffix(".inp").write_text(input_text(case))
    p.with_suffix(".out").write_text("Program Version 6.1.0\n| 1> "+input_text(case).splitlines()[0]+
        "\nSCF CONVERGED AFTER 12 CYCLES\nFINAL SINGLE POINT ENERGY -75.123456789\nORCA TERMINATED NORMALLY\n")
    lines=[str(len(case["symbols"])),"-75.123456789"]+["0.000001"]*(3*len(case["symbols"]))
    lines+=[" ".join([str(z)]+[f"{v/Bohr:.12f}" for v in p]) for z,p in zip(case["atomic_numbers"],case["coords_angstrom"])]
    p.with_suffix(".engrad").write_text("# synthetic fixture\n"+"\n".join(lines)+"\n")

def test_orca_parse_and_compare(tmp_path):
    pytest.importorskip("ase")
    case=campaign()[0];synthetic_artifacts(tmp_path,case)
    got=parse_orca(tmp_path,case);ref=deepcopy(got);ref["engine"]="PySCF fixture"
    assert compare_record(case,ref,got)["verdict"]=="pass"
    bad=deepcopy(got);bad["gradient_hartree_per_bohr"][0][0]+=.01
    assert compare_record(case,ref,bad)["verdict"]=="fail"
    bad=deepcopy(got);bad["basis"]="wrong"
    assert compare_record(case,ref,bad)["reason"]=="metadata_mismatch"
    bad=deepcopy(got);bad["gradient_hartree_per_bohr"][0][0]="0"
    assert compare_record(case,ref,bad)["reason"]=="invalid_gradient"

def test_orca_modified_input_rejected(tmp_path):
    pytest.importorskip("ase")
    case=campaign()[0];synthetic_artifacts(tmp_path,case)
    p=tmp_path/(case["id"]+".inp");p.write_text(p.read_text()+"# modified")
    with pytest.raises(ValueError,match="input differs"):
        parse_orca(tmp_path,case)

def test_orca_bad_gradient_geometry_rejected(tmp_path):
    pytest.importorskip("ase")
    case=campaign()[0];synthetic_artifacts(tmp_path,case)
    p=tmp_path/(case["id"]+".engrad");rows=p.read_text().splitlines();rows[-1]="1 0.0 0.0 0.0";p.write_text("\n".join(rows)+"\n")
    with pytest.raises(ValueError,match="coordinates"):
        parse_orca(tmp_path,case)

def test_orca_missing_artifacts_review(tmp_path):
    ref=ROOT/"datasets/dft_pyscf_results.json"
    r=audit_campaign(tmp_path,ref)
    assert r["counts"]=={"pass":0,"fail":0,"review":24}

def test_recorded_real_dft():
    ref=json.loads((ROOT/"datasets/dft_pyscf_results.json").read_text())
    assert ref["n_planned"]==24 and ref["n_converged"]==24
    for row,case in zip(ref["records"],campaign()):
        assert row["id"]==case["id"] and row["geometry_sha256"]==case["geometry_sha256"]
        assert row["converged"] is True and row["engine"].startswith("PySCF ")
        assert len(row["gradient_hartree_per_bohr"])==len(case["symbols"])

def test_fresh_pyscf_water_reproduction():
    pytest.importorskip("pyscf")
    from chemguard.dft_campaign import compute
    case=campaign()[0]
    fresh=compute(case)
    recorded=json.loads((ROOT/"datasets/dft_pyscf_results.json").read_text())["records"][0]
    assert fresh["energy_hartree"]==pytest.approx(recorded["energy_hartree"],abs=1e-7)
    import numpy as np
    assert np.allclose(fresh["gradient_hartree_per_bohr"],recorded["gradient_hartree_per_bohr"],rtol=0,atol=1e-6)

def test_cli_model_and_prepare(tmp_path,capsys):
    from chemguard.cli import main
    assert main(["model-eval",str(ROOT/"examples/model_eval_controlled.json")])==0
    assert json.loads(capsys.readouterr().out)["n_cases"]==9
    assert main(["dft-prepare",str(tmp_path/"prepared")])==0
    assert json.loads(capsys.readouterr().out)["n_jobs"]==24
