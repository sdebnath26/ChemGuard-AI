import copy
import json
from pathlib import Path
import pytest
from chemguard import audit, feedback_review
from chemguard.orca import parse_orca
from chemguard.mlff import evaluate_mlff
from chemguard.comparison import compare_policies
from chemguard.cli import main

ROOT=Path(__file__).resolve().parents[1]
def fixture(name):return json.loads((ROOT/"examples"/(name+".json")).read_text())

def test_orca_parser_provenance():
    d=fixture("orca")
    r,e=parse_orca(d["data"]["text"],"minimum")
    assert r["energy"]==-76.2 and r["converged"] is True
    assert e["line_numbers"]["energy"]==[4]
    assert len(e["sha256"])==64
    assert audit(d).verdict=="pass"

@pytest.mark.parametrize("mutation,expected",[
    (lambda s:s.replace("ORCA TERMINATED NORMALLY","interrupted"),"review"),
    (lambda s:s+s,"fail"),
    (lambda s:s.replace("HAS CONVERGED","HAS NOT CONVERGED"),"fail"),
    (lambda s:s.replace("1595.00","-500.00"),"fail"),
    (lambda s:s.replace("Expectation value of <S**2> : 0.000000",""),"review"),
])
def test_orca_fail_closed(mutation,expected):
    d=fixture("orca");d["data"]["text"]=mutation(d["data"]["text"])
    assert audit(d).verdict==expected

def test_mlff_metric():
    result=evaluate_mlff(fixture("mlff")["data"])
    assert result["n_force_components"]==9
    assert result["energy_ev_per_atom"]["mae"]==pytest.approx(0.01)
    assert result["force_ev_per_angstrom"]["mae"]==pytest.approx(.06/9)
    assert result["force_ev_per_angstrom"]["rmse"]==pytest.approx((.0014/9)**.5)

@pytest.mark.parametrize("change,expected",[
    (lambda d:d.pop("thresholds"),"review"),
    (lambda d:d.update(aligned_geometry_and_reference=False),"fail"),
    (lambda d:d.update(force_unit="hartree/bohr"),"fail"),
    (lambda d:d["frames"].append(copy.deepcopy(d["frames"][0])),"fail"),
    (lambda d:d["frames"][0]["pred_forces"].pop(),"fail"),
    (lambda d:d["frames"][0]["pred_forces"][0].__setitem__(1,float("nan")),"fail"),
    (lambda d:d["thresholds"].update(energy_mae_ev_per_atom=0.0001),"fail"),
])
def test_mlff_schema(change,expected):
    d=fixture("mlff");change(d["data"])
    assert audit(d).verdict==expected

def test_claims():
    d=fixture("claims")
    assert audit(d).verdict=="pass"
    d["data"]["claims"][0]["value"]="H2"
    assert audit(d).verdict=="fail"
    d["data"]["claims"][0]["field"]="missing"
    assert audit(d).verdict=="review"

def test_claim_source_review():
    d=fixture("claims")
    d["data"]["source"]=fixture("orca")
    d["data"]["source"]["data"]["text"]=d["data"]["source"]["data"]["text"].replace("ORCA TERMINATED NORMALLY","interrupted")
    d["data"]["claims"]=[{"finding":"qc.energy","field":"energy","value":-76.2}]
    assert audit(d).verdict=="review"

def test_coordinator():
    candidates=fixture("candidates")
    calls=[]
    def policy(state):
        calls.append(state)
        return state["remaining_ids"][0]
    result=feedback_review(candidates,policy)
    assert result["admitted_id"]==2
    assert calls[1]["feedback"][0]["verdict"]=="fail"
    assert "data" not in json.dumps(calls)
    assert feedback_review(candidates,lambda s:True)["stop_reason"]=="invalid_selector_action"
    assert feedback_review(candidates,lambda s:99)["admitted_id"] is None
    assert feedback_review(candidates,max_attempts=1)["stop_reason"]=="budget_exhausted"
    assert feedback_review(candidates,lambda s:1/0)["stop_reason"]=="selector_error"

def test_comparison():
    m=compare_policies()["metrics"]
    assert m["feedback_search"]["exact_selection_accuracy"]==1
    assert m["unaudited_first"]["false_admission_count"]>0

def test_orca_cli(capsys):
    assert main(["orca",str(ROOT/"examples"/"orca_synthetic.out"),"--stationary-point","minimum"])==0
    assert json.loads(capsys.readouterr().out)["verdict"]=="pass"

def test_external_adapter_mock():
    from types import SimpleNamespace
    from chemguard.llm import openai_selector
    class Responses:
        calls=[]
        def create(self,**kwargs):
            self.calls.append(kwargs)
            return SimpleNamespace(output_text='{"candidate_id":2}')
    response=Responses()
    client=SimpleNamespace(responses=response)
    result=feedback_review(fixture("candidates"),openai_selector("test-model",client))
    assert result["admitted_id"]==2
    assert response.calls[0]["store"] is False
    assert "smiles" not in response.calls[0]["input"]
    assert "reactants" not in response.calls[0]["input"]

def test_external_adapter_bad_json():
    from types import SimpleNamespace
    from chemguard.llm import openai_selector
    class Responses:
        def create(self,**kwargs):
            return SimpleNamespace(output_text='{"candidate_id":true}')
    result=feedback_review(fixture("candidates"),openai_selector("test-model",SimpleNamespace(responses=Responses())))
    assert result["stop_reason"]=="selector_error"

def test_mixed_kind_rejected():
    with pytest.raises(ValueError):
        feedback_review([fixture("orca"),fixture("mlff")])
