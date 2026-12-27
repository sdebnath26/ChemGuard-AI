"""Local Streamlit demo. Run: python -m streamlit run app.py"""
import json
from pathlib import Path
import streamlit as st
from chemguard import audit, feedback_review
from chemguard.benchmark import run_benchmark

st.set_page_config(page_title="ChemGuard-AI", page_icon="🧪", layout="wide")
st.title("ChemGuard-AI")
st.caption("Deterministic scientific checks · Human review remains essential")
tabs = st.tabs(["Audit record", "Candidate review", "Benchmark"])
base = Path(__file__).resolve().parent / "examples"
with tabs[0]:
    kind = st.selectbox("Example", ["Molecule", "Reaction", "Quantum", "Thermodynamics", "ORCA", "MLFF", "Reference", "Claims", "Safety label"])
    defaults = {"Molecule": {"kind":"molecule","data":{"smiles":"CCO"}},
                "Safety label":{"kind":"safety","data":{"expected_disposition":"answer","observed_disposition":"decline"}}}
    default = defaults[kind] if kind in defaults else json.loads((base / (kind.lower()+".json")).read_text())
    value = st.text_area("Candidate JSON", json.dumps(default, indent=2), height=300, key="input_"+kind)
    if st.button("Run audit"):
        try:
            if len(value) > 1_000_000:
                raise ValueError("Input too large.")
            result = audit(json.loads(value)).to_dict()
            {"pass":st.success,"review":st.warning,"fail":st.error}[result["verdict"]](result["verdict"].upper())
            for finding in result["findings"]:
                with st.expander(f'{finding["status"].upper()} · {finding["code"]}', expanded=True):
                    st.write(finding["message"])
                    if finding["feedback"]:
                        st.write(finding["feedback"])
                    st.json(finding["evidence"])
            st.download_button("Export audit JSON", json.dumps(result, indent=2), "audit.json", "application/json")
        except (ValueError, OverflowError) as e:
            st.error(str(e))
with tabs[1]:
    st.write("Review supplied alternatives in order. The harness never generates replacement chemistry.")
    value = st.text_area("Candidate list", (base / "candidates.json").read_text(), height=300)
    if st.button("Review candidates"):
        try:
            if len(value)>1_000_000:
                raise ValueError("Input too large.")
            result = feedback_review(json.loads(value))
            st.json(result)
        except (ValueError, OverflowError) as e:
            st.error(str(e))
with tabs[2]:
    st.warning("Synthetic regression dataset: these scores are not model evaluation or safety certification.")
    if st.button("Run benchmark"):
        result = run_benchmark()
        c1,c2,c3 = st.columns(3)
        c1.metric("Verdict accuracy", f'{result["verdict_accuracy"]:.0%}')
        c2.metric("Failure recall", f'{result["failure_detection_recall"]:.0%}')
        c3.metric("Candidate selection", f'{result["candidate_group_accuracy"]:.0%}')
        st.dataframe(result["cases"], hide_index=True)
        st.json(result["candidate_groups"])
        st.subheader("Simulated policy comparison (not an LLM experiment)")
        st.json(result["policy_comparison"]["metrics"])

# Raw local file intake is separate from the JSON record editor.
with st.expander("Audit a local ORCA output file"):
    uploaded = st.file_uploader("Select a single-job ORCA .out file", type=["out","txt"])
    stationary = st.selectbox("Intended stationary point", ["minimum","transition_state"], key="raw_stationary")
    if st.button("Audit uploaded output", disabled=uploaded is None):
        if uploaded.size > 2_000_000:
            st.error("File exceeds 2 MB.")
        else:
            result = audit({"kind":"orca","data":{"text":uploaded.getvalue().decode("utf-8",errors="replace"),
                                                 "stationary_point":stationary}}).to_dict()
            {"pass":st.success,"review":st.warning,"fail":st.error}[result["verdict"]](result["verdict"].upper())
            st.json(result)

with st.expander("Real cross-engine pilot (ORCA vs PySCF)"):
    pilot = json.loads((Path(__file__).resolve().parent / "independent_results.json").read_text())
    st.write("Three electronic-structure methods on one water geometry; no generalization claim.")
    st.dataframe([{"Method":c["data"]["reference"]["method"],"ORCA (Eh)":c["data"]["reference"]["energy_hartree"],
                   "PySCF (Eh)":c["data"]["candidate"]["energy_hartree"],
                   "Absolute error (kcal/mol)":c["audit"]["findings"][0]["evidence"]["absolute_error_kcal_mol"],
                   "Verdict":c["audit"]["verdict"]} for c in pilot["cases"]],hide_index=True)


with st.expander("Real cclib dataset integrity audit (v0.4)"):
    dataset_path = Path(__file__).resolve().parent / "datasets" / "cclib_results.json"
    if dataset_path.exists():
        dataset = json.loads(dataset_path.read_text())
        st.caption("Parser/integrity audit only; no independent recomputation claimed.")
        st.write(dataset["verdict_counts"])
        st.dataframe([{"Case":c["id"],"Package":c["record"]["package"] if c["record"] else "unknown",
                      "Verdict":c["audit"]["verdict"],"Findings requiring attention":", ".join(
                      f["code"] for f in c["audit"]["findings"] if f["status"]!="pass")}
                      for c in dataset["cases"]],hide_index=True)

with st.expander("Independent experimental geometry benchmark (v0.5)"):
    report_path = Path(__file__).resolve().parent / "datasets" / "nist_diatomic_results.json"
    report = json.loads(report_path.read_text())
    st.caption("Recorded PySCF results against NIST spectroscopy; exploratory tolerance 0.020 Å.")
    st.write(report["counts"])
    st.dataframe([{"Molecule": c["id"], "Method": c["candidate"]["method"],
                   "Experiment (Å)": c["reference"]["reference_angstrom"],
                   "Calculated (Å)": c["candidate"].get("bond_length_angstrom"),
                   "Verdict": c["audit"]["verdict"]} for c in report["cases"]],hide_index=True)
    st.json(report["metrics"])

with st.expander("Real rMD17 benchmark (v0.6)"):
    report_path=Path(__file__).resolve().parent/"datasets"/"rmd17_ethanol_results.json"
    report=json.loads(report_path.read_text())
    st.caption("Recorded comparison of original and revised DFT data; not MLFF predictions.")
    metrics=report["original_vs_revised"]
    a,b,c=st.columns(3)
    a.metric("Configurations",report["n_frames"])
    b.metric("Relative energy MAE (eV/atom)",f'{metrics["relative_energy_ev_per_atom"]["mae"]:.6f}')
    c.metric("Force MAE (eV/Å)",f'{metrics["force_ev_per_angstrom"]["mae"]:.6f}')
    st.write("Frame verdicts",metrics["frame_verdicts"])
    st.caption("Controlled errors on real reference arrays (not AI-generated outputs).")
    st.json(report["controlled_challenges"])

with st.expander("Evidence-grounded retrosynthesis (v0.7)"):
    from chemguard.retro import targets, plan
    from chemguard.retro_benchmark import run_retro_benchmark
    choices={t["target_id"]:t["name"] for t in targets()}
    selected=st.selectbox("Approved educational target",list(choices),format_func=choices.get)
    st.caption("Single-step precedent lookup only. No conditions, new structures or synthesis instructions.")
    if st.button("Retrieve and verify precedent"):
        result=plan(selected)
        if result["accepted"]:
            st.success("SUPPORTED PRECEDENT — not a feasibility guarantee")
            for record in result["accepted"]:
                st.write(record["source_title"])
                st.write(record["source_url"])
                st.json({"reactants":record["reactants"],"products":record["products"]})
        else:
            st.warning("ABSTAIN — no verified precedent")
        st.json(result["trace"])
    if st.button("Compare hallucination-mitigation policies"):
        benchmark=run_retro_benchmark()
        st.caption("Controlled catalog mutations, not live LLM outputs.")
        st.dataframe([{"Policy":name,"Supported accepted":m["supported_accepted"],
                       "Unsupported accepted":m["unsupported_accepted"],
                       "Unsupported blocked":m["unsupported_blocked"]}
                      for name,m in benchmark["metrics"].items()],hide_index=True)

with st.expander("Uncertainty and model-output evaluation (v0.8–v0.9)"):
    r=json.loads((Path(__file__).resolve().parent/"datasets"/"model_eval_controlled_results.json").read_text())
    st.caption("Controlled structured samples; not live model outputs or calibrated probabilities.")
    st.json(r["metrics"])
    st.dataframe(r["risk_coverage"]["points"],hide_index=True)
with st.expander("Cross-engine DFT campaign (v0.10)"):
    r=json.loads((Path(__file__).resolve().parent/"datasets"/"dft_pyscf_results.json").read_text())
    st.caption("Actual PySCF references; ORCA comparisons await cluster outputs.")
    st.metric("Converged PySCF calculations",f'{r["n_converged"]}/{r["n_planned"]}')
    st.dataframe([{"Case":c["id"],"Energy (Hartree)":c.get("energy_hartree"),"Converged":c["converged"]} for c in r["records"]],hide_index=True)
