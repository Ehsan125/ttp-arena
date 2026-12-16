"""Ferroelectric plugin: double-well depth, polarization, gap and stability of polar crystals.

Every candidate is a site-matched PAIR (polar crystal, non-polar parent). With ONE model:

* double well     E(non-polar) − E(polar) from two relaxations; Lean re-derives it from the raw energies
* polarization    point-charge estimate from the model-relaxed displacements (benchmarked against Berry phases)
* band gap        band-gap head; a ferroelectric must be insulating to be switched
* stability       hull and phonons of the polar phase

The well must be deep enough to survive and shallow enough to switch. Candidates are lead-free isovalent
substitutions into the curated pairs of Smidt et al. (2020); the original pairs are the controls.
"""

from __future__ import annotations

import random
from pathlib import Path

from . import driver
from ._text import MODEL_NOTES, MODELS, tasks
from .base import Domain, Observable, ReferenceData

# isovalent swaps with similar radii: charge balance is kept by construction
SWAPS = {"Pb": ["Ba", "Sr"], "Ti": ["Zr", "Hf", "Sn"], "Zr": ["Ti", "Hf"], "Ba": ["Sr", "Ca"], "Sr": ["Ba", "Ca"], "Ca": ["Sr"], "K": ["Na", "Rb"],
         "Na": ["K", "Li"], "Li": ["Na"], "Nb": ["Ta"], "Ta": ["Nb"], "Bi": ["La"], "La": ["Bi"], "Mg": ["Zn"], "Zn": ["Mg"], "S": ["Se"], "Se": ["S"],
         "Al": ["Ga"], "Ga": ["Al"], "Si": ["Ge"], "Ge": ["Si"], "P": ["V"], "V": ["P"], "Cl": ["Br"], "Br": ["Cl"]}  # fmt: skip
MAX_ATOMS = 20


def candidates(cache_dir: Path) -> list[driver.Candidate]:
    from pymatgen.core import Structure

    from ..ferroelectrics import load_pairs

    ctrl, subs, seen = [], [], set()
    pairs = {k: v for k, v in sorted(load_pairs().items()) if len(v["polar"]["sites"]) <= MAX_ATOMS}
    formulas = {v["formula"] for v in pairs.values()}
    for key, v in pairs.items():
        p, n = Structure.from_dict(v["polar"]), Structure.from_dict(v["nonpolar"])
        ctrl.append(driver.Candidate(f"{key}:control", {"polar": p, "nonpolar": n}, True,
                                     {"ref_double_well_meV": v["double_well_meV_per_atom"], "ref_polarization_uC_cm2": v["polarization_uC_cm2"]}))  # fmt: skip
        for old in sorted({e.symbol for e in p.composition.elements}):
            for new in SWAPS.get(old, []):
                a, b = p.copy(), n.copy()
                a.replace_species({old: new}), b.replace_species({old: new})
                f = a.composition.reduced_formula
                if "Pb" in f or f in formulas or (f, v["polar_spacegroup"]) in seen:
                    continue
                seen.add((f, v["polar_spacegroup"]))
                subs.append(driver.Candidate(f"{key}:{old}->{new}", {"polar": a, "nonpolar": b}))
    rng = random.Random(0)
    textbook: dict[str, driver.Candidate] = {}
    for c in ctrl:
        f = c.id.split(":")[0].split("_")[-1]
        if f in ("BaTiO3", "TiPbO3", "KNbO3", "NaNbO3"):
            textbook.setdefault(f, c)
    known = list(textbook.values())
    rest = [c for c in ctrl if c not in known]
    return known + rng.sample(rest, min(12, len(rest))) + rng.sample(subs, min(60, len(subs)))


def evaluate(ctx, inputs: dict, base: dict) -> dict:
    from ..ferroelectrics import point_charge_polarization, relax_parent

    rec, row = ctx.relax(inputs["polar"])
    parent, e_parent, conv = relax_parent(inputs["nonpolar"], ctx.calc)
    n = len(parent)
    row["e_polar_eV_per_atom"], row["e_nonpolar_eV_per_atom"] = rec["energy"] / n, e_parent / n
    row["double_well_meV"] = 1000 * (e_parent - rec["energy"]) / n
    row["parent_converged"] = conv
    row["polarization_uC_cm2"] = point_charge_polarization(rec["structure"], parent)
    row.update(ctx.predict(rec["structure"]))
    row.update(ctx.phonons(rec["structure"]))
    return row


SCREEN = driver.Screen("ferroelectric", candidates, evaluate, heads=["band_gap"], rank=lambda r: min(r.get("polarization_uC_cm2", 0.0), 60.0) if r.get("double_well_meV", 0) > 1 else -1.0,
                       context="ferroelectric", tolerances={"double_well_meV": 1.0, "polarization_uC_cm2": 3.0, "band_gap_eV": 0.05})  # fmt: skip

DOMAIN = driver.wire(Domain(
    name="ferroelectric",
    title="Ferroelectrics",
    purpose="Find stable, lead-free polar insulators whose polarization is large and can be switched.",
    payoff="Non-volatile memory, low-power logic and capacitors without lead.",
    tasks=tasks("ferroelectric", [
        ("double_well", "polar and non-polar structures", "E(non-polar) − E(polar)", "2–60 meV/atom for every model"),
        ("polarization", "relaxed displacements", "point-charge |P|", "≥ 10 µC/cm² for every model"),
        ("band_gap", "relaxed polar structure", "PBE-scale gap", "≥ 1.5 eV for every model"),
        ("stability", "energy, phonons", "E above hull, min frequency", "≤ 50 meV/atom, no imaginary modes"),
    ], ("Berry-phase polarization and nudged-elastic-band switching path", "|P| ≥ 10 µC/cm²"),
       ("thin film or crystal with electrodes", "P–E loop (PUND), coercive field, T_C")),
    observables=[
        Observable("double_well_meV", "meV/atom", "model", "energy of the non-polar parent above the polar phase"),
        Observable("polarization_uC_cm2", "µC/cm²", "model", "point-charge estimate with nominal oxidation states"),
        Observable("remanent_polarization_uC_cm2", "µC/cm²", "lab", "PUND-corrected remanent polarization"),
    ],
    reference_data=[ReferenceData("Curated ferroelectrics", "dft", "https://doi.org/10.1038/s41597-020-0407-9 (Smidt et al. 2020)", "double-well and polarization benchmarks, templates, controls")],
    targets=["pb_free_ferroelectric_v1"],
    benchmark="Double-well depth and polarization of the curated Smidt et al. pairs, against DFT energies and Berry phases.",
    models=MODELS, model_notes=MODEL_NOTES,
    actuation=["Berry-phase + NEB work order", "PUND hysteresis protocol"],
    lab_protocol="Phase purity and polar space group by XRD + second-harmonic generation; P–E loops with PUND correction at 1 kHz and 100 Hz (leakage excluded); "
    "at least 5 capacitors; coercive field; endurance to 10⁶ cycles; T_C from permittivity.",
    limitations=[
        "The polarization uses nominal charges; Born effective charges in perovskites are about twice as large, so P is underestimated (see the benchmark).",
        "The double-well depth is a uniform-switching energy, not a coercive field: real switching goes through domain walls.",
        "Dispersion and finite temperature are missing; T_C is not predicted.",
    ],
    coverage_needs=["double_well", "polarization"], primary_metric="smidt_double_well_v1.mae",
), SCREEN, ["smidt-double-well-v1", "smidt-polarization-v1"])  # fmt: skip
