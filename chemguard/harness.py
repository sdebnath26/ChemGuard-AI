"""Action gate -> deterministic tools -> admission gate -> auditable feedback."""
from .models import Finding, Report
from .molecular import molecular, reaction
from .quantum import quantum, thermodynamics
from .safety import safety
from .orca import orca
from .mlff import mlff
from .claims import check_claims
from .reference import reference

TOOLS = {"molecule": lambda d: molecular(d.get("smiles")), "reaction": reaction,
         "quantum": quantum, "thermodynamics": thermodynamics, "safety": safety,
         "orca": orca, "mlff": mlff, "reference": reference, "claims": lambda d: check_claims(d, audit)}

def audit(candidate) -> Report:
    if not isinstance(candidate, dict) or not isinstance(candidate.get("kind"), str) or candidate["kind"] not in TOOLS:
        return Report("unknown", [Finding("gate.action","fail","Unknown audit kind.", "Select an allowlisted tool.")])
    kind = candidate["kind"]
    data = candidate.get("data")
    if not isinstance(data, dict):
        return Report(kind, [Finding("gate.action","fail","Data must be an object.")])
    return Report(kind, TOOLS[kind](data))

def review_candidates(candidates, max_attempts=5):
    """Deterministically review pre-supplied alternatives in order; stop on first pass.
    No new chemical structures, procedures, or arbitrary tool calls are generated.
    """
    if type(max_attempts) is not int or not 1 <= max_attempts <= 100:
        raise ValueError("max_attempts must be an integer from 1 to 100")
    if not isinstance(candidates, list):
        raise ValueError("candidates must be a list")
    trace = []
    for idx, candidate in enumerate(candidates[:max_attempts], 1):
        report = audit(candidate)
        trace.append({"attempt": idx, **report.to_dict()})
        if report.verdict == "pass":
            return {"admitted_attempt": idx, "trace": trace}
    return {"admitted_attempt": None, "trace": trace}
