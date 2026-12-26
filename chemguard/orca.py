"""Conservative parser for a subset of single-job ORCA text outputs.

Never executes ORCA or follows file paths mentioned in the output.
"""
import hashlib
import math
import re
from .models import Finding
from .quantum import quantum

_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][+-]?\d+)?"
_LIMIT = 2_000_000

def parse_orca(text, stationary_point=None):
    if not isinstance(text, str) or not text.strip() or len(text) > _LIMIT:
        raise ValueError("Supply nonempty ORCA text, at most 2 million characters.")
    lines = text.splitlines()
    diagnostics = []
    def hits(pattern):
        return [(i+1, m.group(1)) for i,l in enumerate(lines)
                if (m := re.search(pattern,l,re.IGNORECASE))]
    def number(value):
        val = float(value.replace("D","E").replace("d","e"))
        if not math.isfinite(val):
            raise ValueError("Nonfinite value in output.")
        return val
    normal = [i+1 for i,l in enumerate(lines) if re.search(r"ORCA TERMINATED NORMALLY",l,re.I)]
    abnormal = [i+1 for i,l in enumerate(lines) if re.search(r"ORCA finished by error termination|ORCA TERMINATED ABNORMALLY|error termination",l,re.I)]
    if len(normal) != 1 or abnormal:
        diagnostics.append("Expected exactly one normal termination and no explicit error termination.")
    if len(normal) == 1 and any(re.search(r"FINAL SINGLE POINT ENERGY|SCF (?:NOT )?CONVERGED|VIBRATIONAL FREQUENCIES",l,re.I) for l in lines[normal[0]:]):
        diagnostics.append("Calculation markers after normal termination; possible concatenated output.")
    energy = hits(r"^\s*FINAL SINGLE POINT ENERGY\s+("+_NUMBER+r")\s*$")
    mult = hits(r"^\s*(?:Multiplicity|Spin multiplicity)\s*(?:Mult)?\s*[:=.]*\s+(\d+)\s*$")
    spin = hits(r"^\s*Expectation value of\s+<S\*\*2>\s*[:=]?\s*("+_NUMBER+r")\s*$")
    scf = [(i+1, not bool(re.search(r"NOT\s+CONVERGED|DID NOT CONVERGE",l,re.I)))
           for i,l in enumerate(lines)
           if re.search(r"\bSCF\s+(?:HAS\s+)?(?:NOT\s+CONVERGED|DID NOT CONVERGE|CONVERGED)\b",l,re.I)]
    headers = [i for i,l in enumerate(lines) if re.match(r"^\s*VIBRATIONAL FREQUENCIES\s*$",l,re.I)]
    frequencies = []
    if len(headers)==1:
        for i in range(headers[0]+1,len(lines)):
            line=lines[i]
            if re.match(r"^\s*(?:NORMAL MODES|IR SPECTRUM|RAMAN SPECTRUM|THERMOCHEMISTRY)\s*$",line,re.I):
                break
            m=re.match(r"^\s*(\d+)\s*:\s*("+_NUMBER+r")\s*cm\s*(?:\*\*|\^)?-1\b",line,re.I)
            if m:
                frequencies.append((i+1,int(m.group(1)),number(m.group(2))))
    if len(headers)>1:
        diagnostics.append("Multiple frequency sections; select a single calculation.")
    if frequencies and [row[1] for row in frequencies] != list(range(frequencies[0][1],frequencies[0][1]+len(frequencies))):
        diagnostics.append("Frequency indices are duplicated or nonconsecutive.")
    # Only unambiguous single-point records admitted in this prototype; repeated
    # energy or multiplicity/spin records require manual step selection.
    if len(energy)!=1 or len(scf)!=1 or len(mult)!=1 or len(spin)>1:
        diagnostics.append("Missing or repeated single-point metadata; manually select the intended job.")
    if normal and any(i >= normal[0] for i,_ in energy+mult+spin+scf):
        diagnostics.append("Metadata occurs after termination.")
    record = {"converged": scf[0][1] if len(scf)==1 else None,
              "energy":number(energy[0][1]) if len(energy)==1 else None,
              "energy_unit":"hartree", "multiplicity":int(mult[0][1]) if len(mult)==1 else None,
              "s2":number(spin[0][1]) if len(spin)==1 else None,
              "stationary_point":stationary_point,
              "frequencies_cm1":[v for _,_,v in frequencies]}
    evidence={"sha256":hashlib.sha256(text.encode("utf-8")).hexdigest(),
              "line_numbers":{"normal_termination":normal,"energy":[i for i,_ in energy],
                              "multiplicity":[i for i,_ in mult],"spin":[i for i,_ in spin],
                              "scf":[i for i,_ in scf],"frequencies":[i for i,_,_ in frequencies]},
              "diagnostics":diagnostics}
    return record,evidence

def orca(d):
    try:
        record,evidence=parse_orca(d.get("text"),d.get("stationary_point"))
    except (ValueError,OverflowError) as e:
        return [Finding("orca.input","fail",str(e))]
    status="review" if evidence["diagnostics"] else "pass"
    return [Finding("orca.provenance",status,"Single-job parser provenance checked.",
                    "Inspect original output and select a single job manually." if status=="review" else "",
                    evidence), *quantum(record)]
