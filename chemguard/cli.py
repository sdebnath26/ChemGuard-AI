import argparse
import json
import zipfile
from pathlib import Path
from .harness import audit, review_candidates
from .benchmark import run_benchmark
from .coordinator import feedback_review

def main(argv=None):
    parser = argparse.ArgumentParser(description="Audit structured chemistry records.")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("audit", "review", "feedback"):
        p = sub.add_parser(name)
        p.add_argument("file", type=Path)
        if name == "feedback":
            p.add_argument("--model", help="Opt in to an OpenAI API selector (requires llm extra and API key)")
    p = sub.add_parser("orca")
    p.add_argument("file", type=Path)
    p.add_argument("--stationary-point", choices=["minimum","transition_state"], required=True)
    p = sub.add_parser("extxyz")
    p.add_argument("reference", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("--energy-threshold", type=float, required=True)
    p.add_argument("--force-threshold", type=float, required=True)
    p.add_argument("--same-energy-reference", action="store_true")
    p = sub.add_parser("force-pilot")
    p.add_argument("directory", type=Path)
    p = sub.add_parser("independent")
    p.add_argument("directory", type=Path)
    p.add_argument("--fetch", action="store_true", help="Download three hash-pinned public logs")
    p.add_argument("--output", type=Path)
    p = sub.add_parser("dataset")
    p.add_argument("manifest",type=Path)
    p.add_argument("cache",type=Path)
    p.add_argument("--fetch",action="store_true",help="Explicitly download pinned cclib-data blobs")
    p.add_argument("--output",type=Path)
    p = sub.add_parser("experiment")
    p.add_argument("manifest", type=Path)
    p.add_argument("--output", type=Path)
    p = sub.add_parser("rmd17")
    p.add_argument("source", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--stride", type=int, default=1)
    p.add_argument("--count", type=int, default=100)
    p = sub.add_parser("rmd17-benchmark")
    p.add_argument("source",type=Path)
    p.add_argument("--fetch",action="store_true")
    p.add_argument("--output",type=Path)
    p = sub.add_parser("qcschema")
    p.add_argument("source",type=Path)
    p.add_argument("destination",type=Path)
    p = sub.add_parser("retro-plan")
    p.add_argument("target_id", help="Approved educational target ID")
    p = sub.add_parser("retro-review")
    p.add_argument("file",type=Path)
    p = sub.add_parser("retro-benchmark")
    p.add_argument("--output",type=Path)
    p = sub.add_parser("model-eval")
    p.add_argument("file",type=Path)
    p.add_argument("--min-vote",type=float,default=0.75)
    p.add_argument("--max-entropy",type=float,default=0.82)
    p.add_argument("--sweep",action="store_true")
    p.add_argument("--output",type=Path)
    p = sub.add_parser("dft-prepare")
    p.add_argument("directory",type=Path)
    p = sub.add_parser("dft-local")
    p.add_argument("--output",type=Path)
    p = sub.add_parser("dft-audit")
    p.add_argument("directory",type=Path)
    p.add_argument("reference",type=Path)
    p.add_argument("--output",type=Path)
    p = sub.add_parser("benchmark")
    p.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "model-eval":
            from .model_eval import evaluate_runs,risk_coverage
            if args.file.stat().st_size>2_000_000:
                raise ValueError("Model evaluation file exceeds 2 MB.")
            data=json.loads(args.file.read_text())
            result=evaluate_runs(data,min_vote=args.min_vote,max_entropy=args.max_entropy)
            if args.sweep:
                result["risk_coverage"]=risk_coverage(data)
            code=0
            if args.output:
                args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        elif args.command == "dft-prepare":
            from .dft_campaign import prepare
            result=prepare(args.directory)
            code=0
        elif args.command == "dft-local":
            from .dft_campaign import run_local
            result=run_local()
            code=int(result["n_converged"]!=result["n_planned"])
            if args.output:
                args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        elif args.command == "dft-audit":
            from .dft_campaign import audit_campaign
            result=audit_campaign(args.directory,args.reference)
            code=1 if result["counts"]["fail"] else 2 if result["counts"]["review"] else 0
            if args.output:
                args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        elif args.command == "retro-plan":
            from .retro import plan
            result=plan(args.target_id)
            code=0 if result["decision"]=="supported_precedent" else 2
        elif args.command == "retro-review":
            from .retro import review
            if args.file.stat().st_size>100_000:
                raise ValueError("Retrosynthesis input exceeds 100 KB.")
            data=json.loads(args.file.read_text())
            if not isinstance(data,dict) or set(data)!={"target_id","candidates"}:
                raise ValueError("Expected target_id and candidates only.")
            result=review(data["target_id"],data["candidates"])
            code=0 if result["decision"]=="supported_precedent" else 2
        elif args.command == "retro-benchmark":
            from .retro_benchmark import run_retro_benchmark
            result=run_retro_benchmark()
            code=int(result["verdict_accuracy"]!=1.0)
            if args.output:
                args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        elif args.command == "rmd17-benchmark":
            from .rmd17_benchmark import fetch_ethanol,run_rmd17_benchmark
            if args.fetch:
                fetch_ethanol(args.source)
            result=run_rmd17_benchmark(args.source)
            code=int(result["controlled_challenges"]["verdict_accuracy"]!=1.0)
            if args.output:
                args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        elif args.command == "qcschema":
            from .qcschema import convert_qcschema
            result=convert_qcschema(args.source,args.destination)
            code=0
        elif args.command == "experiment":
            from .experiment import run_experiment
            result=run_experiment(args.manifest)
            code=1 if result["counts"]["fail"] else 2 if result["counts"]["review"] else 0
            if args.output:
                args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        elif args.command == "rmd17":
            from .rmd17 import convert_rmd17
            result=convert_rmd17(args.source,args.destination,start=args.start,stride=args.stride,count=args.count)
            code=0
        elif args.command == "dataset":
            from .dataset import run_dataset,fetch_manifest_logs
            if args.fetch:
                fetch_manifest_logs(args.manifest,args.cache)
            result=run_dataset(args.manifest,args.cache)
            code=1 if result["verdict_counts"]["fail"] else 2 if result["verdict_counts"]["review"] else 0
            if args.output:
                args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        elif args.command == "extxyz":
            from .asepairs import audit_extxyz
            result=audit_extxyz(args.reference,args.candidate,energy_threshold=args.energy_threshold,force_threshold=args.force_threshold,same_energy_reference=args.same_energy_reference)
            code={"pass":0,"fail":1,"review":2}[result["verdict"]]
        elif args.command == "force-pilot":
            from .force_pilot import generate_force_pilot
            result=generate_force_pilot(args.directory)
            code={"pass":0,"fail":1,"review":2}[result["verdict"]]
        elif args.command == "independent":
            from .independent import run_independent, fetch_reference_logs
            if args.fetch:
                fetch_reference_logs(args.directory)
            result=run_independent(args.directory)
            code=int(result["passed"]!=result["n_cases"])
            if args.output:
                args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
        elif args.command == "benchmark":
            result = run_benchmark()
            code = int(result["verdict_accuracy"] != 1.0 or result["candidate_group_accuracy"] != 1.0)
            if args.output:
                args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
        elif args.command == "orca":
            if args.file.stat().st_size > 2_000_000:
                raise ValueError("ORCA file exceeds 2 MB")
            result = audit({"kind":"orca","data":{"text":args.file.read_text(errors="replace"),"stationary_point":args.stationary_point}}).to_dict()
            code = {"pass":0,"fail":1,"review":2}[result["verdict"]]
        else:
            if args.file.stat().st_size > 1_000_000:
                raise ValueError("JSON file exceeds 1 MB")
            data = json.loads(args.file.read_text())
            if args.command == "audit":
                result = audit(data).to_dict()
                code = {"pass":0, "fail":1, "review":2}[result["verdict"]]
            elif args.command == "feedback":
                if args.model:
                    from .llm import openai_selector
                    result = feedback_review(data, openai_selector(args.model))
                else:
                    result = feedback_review(data)
                code = 0 if result["admitted_id"] is not None else 1
            else:
                result = review_candidates(data)
                code = 0 if result["admitted_attempt"] is not None else 1
        print(json.dumps(result, indent=2, allow_nan=False))
        return code
    except (ValueError, OSError, OverflowError, ImportError, zipfile.BadZipFile) as e:
        parser.exit(3, f"Input error: {e}\n")

if __name__ == "__main__":
    raise SystemExit(main())
