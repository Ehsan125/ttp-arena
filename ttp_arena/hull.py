"""Model-consistent convex hull: every competing phase is re-relaxed with the SAME uMLIP.

Mixing MLIP energies with Materials Project DFT energies requires correction schemes and is
easy to get wrong. Here the hull is built only from the model's own energies, so
E_above_hull is internally consistent. Treat it as a screening signal, not as truth:
O2 gas and other molecular references are weak points of every current uMLIP.
"""

from __future__ import annotations

from pymatgen.analysis.phase_diagram import PDEntry, PhaseDiagram
from pymatgen.core import Composition, Structure
from tqdm import tqdm

from .mp_data import fetch_competing_phases


def model_phase_diagram(elements: list[str], relaxer, cache_dir, ehull_max: float = 0.05) -> PhaseDiagram:
    phases = fetch_competing_phases(elements, cache_dir, ehull_max=ehull_max)
    entries = []
    for mpid, structure in tqdm(sorted(phases.items()), desc=f"hull {'-'.join(sorted(elements))}", leave=False):
        if len(structure) > 120:  # skip huge cells; they rarely set the hull
            continue
        rec = relaxer.run(structure, relax=True)
        if rec["ok"]:  # enthalpy = energy at zero pressure; under pressure stability follows H = E + PV
            entries.append(PDEntry(structure.composition, rec.get("enthalpy", rec["energy"]), name=mpid))
    return PhaseDiagram(entries)


def e_above_hull(pd: PhaseDiagram, composition: Composition | str, energy: float) -> tuple[float, str]:
    """Return (E_above_hull in eV/atom, decomposition string). Negative = below the model hull."""
    entry = PDEntry(Composition(composition), energy)
    decomp, ehull = pd.get_decomp_and_e_above_hull(entry, allow_negative=True)
    products = " + ".join(sorted(e.composition.reduced_formula for e in decomp))
    return float(ehull), products


def structure_elements(structure: Structure) -> list[str]:
    return sorted({el.symbol for el in structure.composition.elements})
