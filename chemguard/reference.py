"""Compare normalized energies only when provenance and physical settings align."""
import math
from .models import Finding
from .quantum import numeric

HARTREE_TO_KCAL_MOL=627.509474
MATCH_FIELDS=("method","basis","charge","multiplicity","frozen_core_electrons","geometry_sha256","energy_kind","environment")
def reference(d):
    a,b=d.get("reference"),d.get("candidate")
    tol=d.get("tolerance_hartree")
    if not isinstance(a,dict) or not isinstance(b,dict) or not numeric(tol) or tol<=0:
        return [Finding("reference.schema","fail","Two source records and positive Hartree tolerance required.")]
    for record in (a,b):
        if not numeric(record.get("energy_hartree")) or not isinstance(record.get("engine"),str) or not record["engine"]:
            return [Finding("reference.schema","fail","Finite Hartree energies and engine names are required.")]
        if record.get("converged") is not True:
            return [Finding("reference.convergence","review","Both records must attest convergence.")]
        if any(not isinstance(record.get(k),str) or not record[k] for k in ("method","basis","energy_kind","environment")) or any(type(record.get(k)) is not int for k in ("charge","multiplicity","frozen_core_electrons")) or record["multiplicity"]<1 or record["frozen_core_electrons"]<0:
            return [Finding("reference.settings","review","Missing or invalid comparison metadata.")]
        h=record.get("geometry_sha256")
        if not isinstance(h,str) or len(h)!=64 or any(x not in "0123456789abcdef" for x in h):
            return [Finding("reference.geometry","review","Require a valid geometry digest.")]
        if not isinstance(record.get("source_id"),str) or not record["source_id"]:
            return [Finding("reference.provenance","review","Source identifier required for each record.")]
    mismatch=[k for k in MATCH_FIELDS if a[k]!=b[k]]
    if mismatch:
        return [Finding("reference.alignment","fail","Incompatible comparison metadata.",evidence={"mismatched_fields":mismatch})]
    if a["engine"].strip().casefold()==b["engine"].strip().casefold() or a["source_id"]==b["source_id"]:
        return [Finding("reference.independence","review","Distinct engines and source IDs are required for cross-engine comparison.")]
    delta=b["energy_hartree"]-a["energy_hartree"]
    if not math.isfinite(delta) or not math.isfinite(delta*HARTREE_TO_KCAL_MOL):
        return [Finding("reference.numeric","fail","Energy difference overflow.")]
    return [Finding("reference.energy","pass" if abs(delta)<=tol else "fail",
                    "Aligned cross-engine total energy compared.",
                    "Investigate method, basis, frozen-core and numerical settings." if abs(delta)>tol else "",
                    {"reference_hartree":a["energy_hartree"],"candidate_hartree":b["energy_hartree"],
                     "signed_error_hartree":delta,"absolute_error_kcal_mol":abs(delta)*HARTREE_TO_KCAL_MOL,
                     "tolerance_hartree":tol,"reference_engine":a["engine"],"candidate_engine":b["engine"]})]
