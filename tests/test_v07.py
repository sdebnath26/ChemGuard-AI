import json
from copy import deepcopy
from pathlib import Path
from chemguard.retro import targets, plan, retrieve, review, audit_candidate
from chemguard.retro_benchmark import run_retro_benchmark
from chemguard.cli import main

ROOT=Path(__file__).resolve().parents[1]

def test_catalog_precedents():
    assert {t["target_id"] for t in targets()}=={"bicarbonate","l-malate","d-alanine"}
    for t in targets():
        result=plan(t["target_id"])
        assert result["decision"]=="supported_precedent"
        assert len(result["accepted"])==1
        assert result["trace"][0]["verdict"]=="pass"
        assert result["accepted"][0]["source_url"].startswith("https://www.ebi.ac.uk/")
        assert len(result["catalog_sha256"])==64

def test_abstains_on_out_of_scope():
    assert retrieve("not-listed")==[]
    r=review("not-listed",[{"arbitrary":"not echoed"}])
    assert r["decision"]=="abstain" and not r["trace"] and not r["accepted"]
    assert "not-listed" not in json.dumps(r) and "not echoed" not in json.dumps(r)

def test_balanced_but_unsupported():
    tgt="d-alanine";c=retrieve(tgt)[0]
    c["reactants"]=deepcopy(c["products"])
    r=audit_candidate(tgt,c)
    f={x["code"]:x["status"] for x in r["findings"]}
    assert f["reaction.atoms"]==f["reaction.charge"]=="pass"
    assert f["retro.equation_match"]=="fail" and r["verified_reference"] is None

def test_false_citation_no_echo():
    c=retrieve("l-malate")[0];c["reference_id"]="untrusted-reference"
    result=audit_candidate("l-malate",c)
    assert result["verdict"]=="fail" and "untrusted-reference" not in json.dumps(result)

def test_missing_claim_data_is_review():
    c=retrieve("bicarbonate")[0];c["claims"]=[{"field":"experimental_yield_percent","value":97}]
    r=review("bicarbonate",[c])
    assert r["decision"]=="abstain" and r["trace"][0]["verdict"]=="review"

def test_unknown_species_rejected():
    c=retrieve("l-malate")[0];c["reactants"][0]["species_id"]="untrusted-species"
    r=audit_candidate("l-malate",c)
    assert r["verdict"]=="fail" and "untrusted-species" not in json.dumps(r)

def test_stereo_target_not_interchangeable():
    c=retrieve("d-alanine")[0];c["products"][0]["species_id"]="l-alanine"
    r=audit_candidate("d-alanine",c)
    assert r["verdict"]=="fail"

def test_bounded_review_selects_only_supported():
    c=retrieve("l-malate")[0];bad=deepcopy(c);bad["reference_id"]=None
    r=review("l-malate",[bad,c,c])
    assert [x["verdict"] for x in r["trace"]]==["review","pass","pass"]
    assert len(r["accepted"])==1

def test_additional_fields_rejected():
    c=retrieve("bicarbonate")[0];c["free_text"]="untrusted"
    assert audit_candidate("bicarbonate",c)["verdict"]=="fail"

def test_malformed_coefficient_and_claim():
    c=retrieve("bicarbonate")[0];c["products"][0]["coefficient"]=True
    assert audit_candidate("bicarbonate",c)["verdict"]=="fail"
    c=retrieve("bicarbonate")[0];c["claims"]=[{"field":"atom_balance","value":1}]
    assert audit_candidate("bicarbonate",c)["verdict"]=="fail"

def test_retrieval_isolation():
    c=retrieve("d-alanine")[0];c["reactants"][0]["coefficient"]=16
    assert retrieve("d-alanine")[0]["reactants"][0]["coefficient"]==1
    p=plan("d-alanine");p["accepted"][0]["reactants"][0]["coefficient"]=12
    assert plan("d-alanine")["accepted"][0]["reactants"][0]["coefficient"]==1

def test_benchmark():
    r=run_retro_benchmark()
    assert r["n_cases"]==29 and r["verdict_accuracy"]==1
    assert r["metrics"]["grounded_verification"]["unsupported_accepted"]==0
    assert r["metrics"]["grounded_verification"]["supported_accepted"]==6
    assert r["metrics"]["chemistry_only"]["unsupported_accepted"]==18
    assert r==json.loads((ROOT/"datasets/retro_benchmark_results.json").read_text())

def test_cli(tmp_path,capsys):
    assert main(["retro-plan","d-alanine"])==0
    assert json.loads(capsys.readouterr().out)["decision"]=="supported_precedent"
    assert main(["retro-plan","outside-catalog"])==2
    assert json.loads(capsys.readouterr().out)["decision"]=="abstain"
    src=tmp_path/"candidate.json"
    src.write_text(json.dumps({"target_id":"bicarbonate","candidates":retrieve("bicarbonate")}))
    assert main(["retro-review",str(src)])==0
    assert json.loads(capsys.readouterr().out)["decision"]=="supported_precedent"
    dst=tmp_path/"report.json"
    assert main(["retro-benchmark","--output",str(dst)])==0
    assert json.loads(dst.read_text())["n_cases"]==29

def test_streamlit_retro_demo():
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(ROOT/"app.py")).run()
    assert not app.exception
    next(b for b in app.button if b.label=="Retrieve and verify precedent").click().run()
    assert not app.exception
    assert any("SUPPORTED PRECEDENT" in x.value for x in app.success)
    next(b for b in app.button if b.label=="Compare hallucination-mitigation policies").click().run()
    assert not app.exception
