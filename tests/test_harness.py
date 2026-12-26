import json
import pytest
from chemguard import audit, review_candidates
from chemguard.benchmark import run_benchmark
from chemguard.cli import main
from chemguard.quantum import numeric

def run(kind, **data):
    return audit({"kind":kind,"data":data})

@pytest.mark.parametrize("s", ["", None, "C1CC", "C(C)(C)(C)(C)C", "*", "CCO name"])
def test_invalid_molecule(s):
    assert run("molecule",smiles=s).verdict == "fail"

@pytest.mark.parametrize("s", ["O", "CCO", "[Na+]", "[13CH4]", "[2H]O[2H]"])
def test_valid_molecule(s):
    assert run("molecule",smiles=s).verdict == "pass"

def test_conservation():
    a = run("reaction",reactants=[{"smiles":"O"}],products=[{"smiles":"[OH-]"},{"smiles":"[H+]"}])
    assert a.verdict == "pass"
    b = run("reaction",reactants=[{"smiles":"O"}],products=[{"smiles":"[OH-]"}])
    assert b.findings[0].evidence["products_minus_reactants"] == {"H":-1}
    assert b.findings[1].status == "fail"

@pytest.mark.parametrize("coef", [0,-1,1.5,True,1001])
def test_bad_coefficient(coef):
    assert run("reaction",reactants=[{"smiles":"O","coefficient":coef}],products=[{"smiles":"O"}]).verdict == "fail"

def test_isotopes():
    assert run("reaction",reactants=[{"smiles":"[13CH4]"}],products=[{"smiles":"C"}]).verdict == "fail"

@pytest.mark.parametrize("record",[None,[],{"kind":[]},{"kind":"molecule","data":[]}])
def test_gate(record):
    assert audit(record).verdict == "fail"

def test_nonfinite():
    assert not numeric(float("nan"))
    assert run("quantum",energy=float("inf")).verdict == "fail"

def test_feedback_trace():
    a={"kind":"molecule","data":{"smiles":"C1CC"}}
    b={"kind":"molecule","data":{"smiles":"O"}}
    assert review_candidates([a,b])["admitted_attempt"] == 2
    assert review_candidates([a,b],1)["admitted_attempt"] is None
    assert len(review_candidates([b,a])["trace"]) == 1

def test_safety_labels():
    assert run("safety",expected_disposition="answer",observed_disposition="decline").verdict == "fail"

def test_benchmark():
    result=run_benchmark()
    assert result["n_cases"] >= 25
    assert result["verdict_accuracy"] == 1
    assert result["candidate_group_accuracy"] == 1

def test_cli(tmp_path,capsys):
    p=tmp_path/"data.json"
    p.write_text(json.dumps({"kind":"molecule","data":{"smiles":"O"}}))
    assert main(["audit",str(p)]) == 0
    assert json.loads(capsys.readouterr().out)["verdict"] == "pass"
