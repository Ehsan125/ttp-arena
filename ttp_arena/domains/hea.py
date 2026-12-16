"""High-entropy-alloy plugin: mixing thermodynamics, density and elasticity of refractory alloys.

Everything is native interatomic-potential physics (`ttp_arena/alloys.py`), no trained head, and the
benchmarks are MEASURED: densities and Young's moduli of single-phase alloys (Borg et al. 2020).

* ΔH_mix and ΔG_mix(1273 K)   Lean re-derives ΔG = ΔH − TΔS from the raw values
* density, Pugh ratio G/K     light and not brittle
* bcc vs fcc                  the predicted lattice must be the more stable one
"""

from __future__ import annotations

import random
from itertools import combinations
from pathlib import Path

from . import driver
from ._text import MODEL_NOTES, MODELS, tasks
from .base import Domain, Observable, ReferenceData

ELEMENTS = ["Al", "Ti", "V", "Cr", "Nb", "Mo", "Zr", "Hf", "Ta", "W"]
CONTROLS = {"Hf1 Nb1 Ta1 Ti1 Zr1": (9.89, 92.1), "Mo1 Nb1 Ta1 W1": (13.6, None), "Mo1 Nb1 Ta1 V1 W1": (12.29, None), "Nb1 Ti1 Zr1": (6.63, 88.0),
            "Al1 Mo1 Nb1 Ti1": (6.46, None), "Hf1 Nb1 Ti1 Zr1": (None, 69.7)}  # measured (g/cm³, GPa), Borg et al. 2020  # fmt: skip
T_K = 1273.0


def _pair(formula: str) -> dict:
    from pymatgen.io.ase import AseAtomsAdaptor

    from ..alloys import random_alloy

    return {k: AseAtomsAdaptor.get_structure(random_alloy(formula, k)) for k in ("bcc", "fcc")}


def candidates(cache_dir: Path) -> list[driver.Candidate]:
    import math

    out = [driver.Candidate(f"hea:{f.replace(' ', '')}", _pair(f), True,
                            {"alloy": f, "ref_density_g_cm3": d or math.nan, "ref_youngs_GPa": e or math.nan}) for f, (d, e) in CONTROLS.items()]  # fmt: skip
    space = [" ".join(f"{e}1" for e in c) for n in (4, 5) for c in combinations(sorted(ELEMENTS), n)]
    space = [f for f in space if f not in CONTROLS]
    return out + [driver.Candidate(f"hea:{f.replace(' ', '')}", _pair(f), False, {"alloy": f}) for f in sorted(random.Random(0).sample(space, 50))]


def evaluate(ctx, inputs: dict, base: dict) -> dict:
    from collections import Counter

    from pymatgen.io.ase import AseAtomsAdaptor

    from ..alloys import density_g_cm3, elastic_moduli, entropy_term_eV
    from ..surfaces import elemental_energy_per_atom

    rec, row = ctx.relax(inputs["bcc"])
    fcc = ctx.relaxer.run(inputs["fcc"], relax=True)
    atoms = AseAtomsAdaptor.get_atoms(rec["structure"])
    n = len(atoms)
    frac = {e: k / n for e, k in Counter(atoms.get_chemical_symbols()).items()}
    e_ref = sum(x * elemental_energy_per_atom(ctx.atoms_relaxer, e) for e, x in frac.items())
    row["h_mix_eV_per_atom"] = rec["energy_per_atom"] - e_ref
    row["ts_mix_1273K_eV_per_atom"] = entropy_term_eV(frac, T_K)
    row["g_mix_1273K_eV_per_atom"] = row["h_mix_eV_per_atom"] - row["ts_mix_1273K_eV_per_atom"]
    row["e_bcc_eV_per_atom"], row["e_fcc_eV_per_atom"] = rec["energy_per_atom"], fcc["energy_per_atom"]
    row["density_g_cm3"] = density_g_cm3(atoms)
    row.update(elastic_moduli(atoms, ctx.calc, ctx.atoms_relaxer))
    return row


SCREEN = driver.Screen("hea", candidates, evaluate, hull=False, context="high-entropy alloy", fmax=0.03, steps=300,
                       tolerances={"h_mix_eV_per_atom": 0.003, "density_g_cm3": 0.05, "youngs_modulus_GPa": 5.0, "pugh_G_over_K": 0.03})  # fmt: skip

DOMAIN = driver.wire(Domain(
    name="hea",
    title="High-entropy alloys",
    purpose="Find refractory bcc high-entropy alloys that are entropy-stabilized, light and ductile by the Pugh criterion.",
    payoff="Turbines and reactors that run hotter than nickel superalloys allow.",
    tasks=tasks("hea", [
        ("mixing", "quasi-random bcc supercell, elements", "ΔH_mix, ΔG_mix(1273 K)", "−0.155 ≤ ΔH ≤ 0.052 eV/atom and ΔG ≤ −0.05 eV/atom for every model"),
        ("lattice", "bcc and fcc supercells", "E(bcc) − E(fcc)", "bcc lower for every model"),
        ("mechanics", "stresses at ±0.5 % strain", "C11, C12, C44 → K, G, E", "G/K ≤ 0.57 for every model"),
        ("density", "relaxed supercell", "density", "≤ 8.5 g/cm³ for every model"),
    ], ("SQS supercells with PBE; CALPHAD phase diagram including intermetallics", "single bcc phase above 1273 K"),
       ("arc-melted, homogenized button", "phases, density, E, compression at 298 and 1273 K")),
    observables=[
        Observable("h_mix_eV_per_atom", "eV/atom", "model", "mixing enthalpy against elemental ground states"),
        Observable("g_mix_1273K_eV_per_atom", "eV/atom", "model", "ΔH − TΔS with ideal configurational entropy"),
        Observable("density_g_cm3", "g/cm³", "model", "density of the relaxed supercell"),
        Observable("youngs_modulus_GPa", "GPa", "model", "Voigt–Reuss–Hill Young's modulus"),
        Observable("compressive_yield_MPa", "MPa", "lab", "0.2 % offset yield strength"),
    ],
    reference_data=[ReferenceData("MPEA dataset", "experimental", "https://doi.org/10.1038/s41597-020-00768-9 (Borg et al. 2020)", "measured density and Young's modulus benchmarks, controls")],
    targets=["refractory_hea_v1"],
    benchmark="MEASURED densities (22 alloys) and Young's moduli (32 alloys) of single-phase bcc/fcc alloys.",
    models=MODELS, model_notes=MODEL_NOTES,
    actuation=["SQS + CALPHAD work order", "arc-melting, XRD and compression protocol"],
    lab_protocol="Arc-melt ≥ 5 times, homogenize ≥ 24 h at ≥ 1473 K under Ar; XRD + SEM/EDS for a single bcc phase; Archimedes density; Young's modulus by "
    "resonant ultrasound or nano-indentation; compression at 298 and 1273 K, ≥ 3 specimens each; O, N, C content reported.",
    limitations=[
        "The free energy ignores competing intermetallics, short-range order and vibrational entropy: it is a necessary condition only.",
        "One seeded quasi-random cell per alloy; the spread over decorations is not propagated.",
        "Pugh's ratio is an empirical ductility indicator. Magnetic 3d alloys are treated without spin.",
    ],
    coverage_needs=["density", "elasticity"], primary_metric="hea_density_exp_v1.mae",
), SCREEN, ["hea-density-exp-v1", "hea-youngs-exp-v1"])  # fmt: skip
