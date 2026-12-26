"""SMILES validation and conservation, not reaction prediction."""
from collections import Counter
from rdkit import Chem
from rdkit.Chem import rdMolDescriptors
from .models import Finding

MAX_SMILES = 4096
MAX_ATOMS = 512

def parse(smiles):
    if not isinstance(smiles, str) or not smiles.strip() or len(smiles) > MAX_SMILES:
        raise ValueError("SMILES must be a nonempty string of at most 4096 characters.")
    if any(c.isspace() for c in smiles):
        raise ValueError("Whitespace and trailing molecule names are not accepted.")
    params = Chem.SmilesParserParams()
    params.parseName = False
    params.allowCXSMILES = False
    mol = Chem.MolFromSmiles(smiles, params)
    if mol is None or mol.GetNumAtoms() == 0:
        raise ValueError("RDKit could not parse and sanitize the SMILES.")
    if mol.GetNumAtoms() > MAX_ATOMS or any(a.GetAtomicNum() == 0 for a in mol.GetAtoms()):
        raise ValueError("Too many atoms or wildcard atoms present.")
    return mol

def molecular(smiles):
    try:
        mol = parse(smiles)
    except ValueError as e:
        return [Finding("molecule.parse", "fail", str(e), "Supply a valid explicit SMILES.")]
    return [Finding("molecule.parse", "pass", "RDKit parsing and sanitization passed.",
                    evidence={"canonical_smiles": Chem.MolToSmiles(mol),
                              "formula": rdMolDescriptors.CalcMolFormula(mol),
                              "formal_charge": Chem.GetFormalCharge(mol)})]

def inventory(mol):
    # Add explicit hydrogens exactly once; isotope labels remain distinguishable.
    counts = Counter()
    for atom in Chem.AddHs(mol).GetAtoms():
        key = (str(atom.GetIsotope()) if atom.GetIsotope() else "") + atom.GetSymbol()
        counts[key] += 1
    return counts, Chem.GetFormalCharge(mol)

def side(entries):
    if not isinstance(entries, list) or not 1 <= len(entries) <= 64:
        raise ValueError("Each side must contain 1–64 species records.")
    counts, charge = Counter(), 0
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Species must be objects with smiles and coefficient.")
        n = entry.get("coefficient", 1)
        if type(n) is not int or not 1 <= n <= 1000:
            raise ValueError("Coefficients must be integers in 1–1000.")
        atoms, q = inventory(parse(entry.get("smiles")))
        counts.update({k: v*n for k, v in atoms.items()})
        charge += q*n
    return counts, charge

def reaction(data):
    try:
        left, lq = side(data.get("reactants"))
        right, rq = side(data.get("products"))
    except ValueError as e:
        return [Finding("reaction.input", "fail", str(e), "Review species and coefficients.")]
    delta = {k: right[k]-left[k] for k in sorted(left.keys() | right.keys()) if right[k]!=left[k]}
    return [
        Finding("reaction.atoms", "fail" if delta else "pass",
                "Element/isotope inventory differs." if delta else "Element/isotope inventory conserved.",
                "Review the supplied equation; missing species are not inferred." if delta else "",
                {"products_minus_reactants": delta}),
        Finding("reaction.charge", "fail" if lq != rq else "pass",
                "Formal charge differs." if lq != rq else "Formal charge conserved.",
                "Review charge states and declared species." if lq != rq else "",
                {"reactants": lq, "products": rq})
    ]
