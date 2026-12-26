"""Audit normalized QC metadata; does not run or parse electronic structure jobs."""
import math
from .models import Finding

def numeric(v):
    if type(v) not in (float, int):
        return False
    try:
        return math.isfinite(v)
    except OverflowError:
        return False

def quantum(d):
    f = []
    converged = d.get("converged")
    f.append(Finding("qc.convergence", "pass" if converged is True else
                     "fail" if converged is False else "review",
                     "Convergence flag: " + str(converged),
                     "" if converged is True else "Verify the original calculation output."))
    energy, unit = d.get("energy"), d.get("energy_unit")
    f.append(Finding("qc.energy", "pass" if numeric(energy) and unit in
                     ("hartree", "eV", "kcal/mol", "kJ/mol") else "fail",
                     "Energy and explicit unit checked.", "Use a finite value with a supported unit."
                     if not numeric(energy) or unit not in ("hartree", "eV", "kcal/mol", "kJ/mol") else "",
                     {"energy": energy if numeric(energy) else None, "unit": unit if isinstance(unit,str) else None}))
    mult, s2 = d.get("multiplicity"), d.get("s2")
    if type(mult) is not int or not 1 <= mult <= 20:
        f.append(Finding("qc.spin", "fail", "Invalid or missing multiplicity.", "Provide a positive integer multiplicity."))
    elif s2 is None:
        f.append(Finding("qc.spin", "review", "Spin expectation not supplied.", "Check spin diagnostics if applicable."))
    elif not numeric(s2) or s2 < 0:
        f.append(Finding("qc.spin", "fail", "Invalid spin expectation.", "Check the original output."))
    else:
        spin = (mult-1)/2
        target = spin*(spin+1)
        deviation = abs(s2-target)
        questionable = deviation > 0.1
        f.append(Finding("qc.spin", "review" if questionable else "pass",
                         "Spin deviation exceeds heuristic 0.1." if questionable else "Spin expectation within heuristic tolerance.",
                         "Inspect spin contamination; threshold is not universal." if questionable else "",
                         {"expected_s2": target, "observed_s2": s2, "absolute_deviation": deviation}))
    freq, stationary = d.get("frequencies_cm1"), d.get("stationary_point")
    if stationary not in ("minimum", "transition_state"):
        f.append(Finding("qc.frequency", "review", "Stationary point not specified.", "Declare minimum or transition_state."))
    elif not isinstance(freq,list) or not freq or len(freq)>30000 or not all(numeric(x) for x in freq):
        f.append(Finding("qc.frequency", "review", "Missing or invalid frequency list.", "Supply finite vibrational frequencies in cm^-1."))
    else:
        strong = sum(x < -30 for x in freq)
        soft = sum(-30 <= x < 0 for x in freq)
        expected = int(stationary == "transition_state")
        status = "fail" if strong != expected else "review" if soft else "pass"
        f.append(Finding("qc.frequency", status, "Imaginary-mode count checked.",
                         "Inspect normal modes and numerical low-frequency artifacts; TS connectivity requires IRC or equivalent."
                         if status != "pass" or expected else "",
                         {"strong_imaginary":strong, "soft_negative":soft, "expected":expected, "cutoff_cm1":-30}))
    return f

def thermodynamics(d):
    # Compare only values declared to share thermodynamic reference and units.
    keys = ("delta_h", "delta_s", "delta_g", "temperature_k")
    if not all(numeric(d.get(k)) for k in keys) or d["temperature_k"] <= 0:
        return [Finding("thermo.input","fail","Missing/nonfinite value or nonpositive temperature.",
                        "Provide finite ΔH, ΔS, ΔG, and T > 0.")]
    if d.get("energy_unit") != "kJ/mol" or d.get("entropy_unit") != "J/mol/K":
        return [Finding("thermo.units","fail","Unsupported or undeclared units.",
                        "Use kJ/mol for ΔH and ΔG, J/mol/K for ΔS.")]
    if d.get("same_reference") is not True:
        return [Finding("thermo.reference","review","Common reference not attested.",
                        "Check standard state, composition, method and temperature.")]
    calculated = d["delta_h"]-d["temperature_k"]*d["delta_s"]/1000
    difference = abs(calculated-d["delta_g"])
    if not numeric(calculated) or not numeric(difference):
        return [Finding("thermo.input","fail","Calculated value is nonfinite.")]
    return [Finding("thermo.identity","pass" if difference <= 0.1 else "fail",
                    "ΔG = ΔH − TΔS consistency checked.",
                    "Review unit conversions and reference states." if difference > 0.1 else "",
                    {"calculated_delta_g_kj_mol": calculated, "absolute_error_kj_mol":difference, "tolerance":0.1})]
