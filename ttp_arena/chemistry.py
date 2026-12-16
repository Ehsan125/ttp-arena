"""Chemistry tables shared by the Python gates and the Lean checker.

The two tables below are mirrored in ``ttp_arena/lean/TtpArena/Basic.lean``. A unit test
(``tests/test_lean_sync.py``) fails if they ever drift apart, so the Python and Lean
implementations always judge a claim by the same rules.
"""

from __future__ import annotations

from pymatgen.core import Composition

# Standard atomic weights, mg/mol (IUPAC conventional values, rounded to 1 mg/mol).
MASS_MG: dict[str, int] = {
    "Na": 22990, "K": 39098, "Li": 6940, "Mg": 24305, "Ca": 40078, "Zn": 65380, "Al": 26982,
    "Ti": 47867, "V": 50942, "Cr": 51996, "Mn": 54938, "Fe": 55845, "Co": 58933, "Ni": 58693,
    "Cu": 63546, "Nb": 92906, "Mo": 95950, "W": 183840,
    "O": 15999, "S": 32060, "Se": 78971, "F": 18998, "Cl": 35450, "P": 30974,
    "Si": 28085, "B": 10810, "C": 12011, "N": 14007, "H": 1008,
}  # fmt: skip

# Allowed range of the AVERAGE oxidation state of each element in a cathode (lo, hi).
# Deliberately conservative: e.g. Fe4+ and Cu3+ are excluded, O is always -2 (no anion redox).
OX_RANGE: dict[str, tuple[int, int]] = {
    "Na": (1, 1), "K": (1, 1), "Li": (1, 1), "Mg": (2, 2), "Ca": (2, 2), "Zn": (2, 2), "Al": (3, 3),
    "Ti": (2, 4), "V": (2, 5), "Cr": (2, 6), "Mn": (2, 4), "Fe": (2, 3), "Co": (2, 4), "Ni": (2, 4),
    "Cu": (1, 2), "Nb": (3, 5), "Mo": (3, 6), "W": (4, 6),
    "O": (-2, -2), "S": (-2, 6), "Se": (-2, 4), "F": (-1, -1), "Cl": (-1, -1), "P": (5, 5),
    "Si": (4, 4), "B": (3, 3), "C": (-4, 4), "N": (-3, 5), "H": (1, 1),
}  # fmt: skip

# Model families, numbered for the Lean checker. Two results count as independent
# only if they come from different families.
# Elements the Materials Project computes with GGA+U in oxides and fluorides. Potentials trained on MP
# data learn the +U energy scale whenever O is near these metals, so O-containing adsorbates on their
# metallic surfaces fall outside the training distribution (measured: benchmark mamun2019-o-v1).
MP_PLUS_U_ELEMENTS = frozenset({"Co", "Cr", "Fe", "Mn", "Mo", "Ni", "V", "W"})

MODEL_FAMILY_ID: dict[str, int] = {"mace": 1, "orb": 2, "sevenn": 3, "mattersim": 4, "uma": 5, "chgnet": 6}


def supported(comp: Composition) -> bool:
    return all(el.symbol in MASS_MG for el in Composition(comp).elements)


def charge_balance_feasible(comp: Composition) -> bool:
    """True if average oxidation states inside OX_RANGE can sum to zero.

    For continuous ranges this is exact: feasible  <=>  sum(n*lo) <= 0 <= sum(n*hi).
    Unknown elements make the check fail (conservative).
    """
    comp = Composition(comp)
    if not supported(comp):
        return False
    lo = sum(amt * OX_RANGE[el.symbol][0] for el, amt in comp.items())
    hi = sum(amt * OX_RANGE[el.symbol][1] for el, amt in comp.items())
    return lo <= 1e-9 and hi >= -1e-9
