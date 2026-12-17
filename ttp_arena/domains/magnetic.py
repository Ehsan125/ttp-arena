"""Magnetic-materials plugin: saturation magnetization of rare-earth-free hard-magnet candidates.

* µ0·M_s          head on frozen features (JARVIS-DFT, ferromagnetic cells, OptB88vdW)
* uniaxial        a permanent magnet needs a unique easy axis: hexagonal, trigonal or tetragonal (checked by symmetry)
* stability       hull and phonons from the same model

Magnetocrystalline anisotropy (K1), Curie temperature and coercivity are NOT predicted. They are lab and DFT
gates, because no interatomic potential in the committee contains spin–orbit physics.
"""

from __future__ import annotations

from pathlib import Path

from . import driver
from ._text import MODEL_NOTES, MODELS, tasks
from .base import Domain, Observable, ReferenceData
from .common import mp_candidates

CONTROLS = ["Fe", "Co", "FePt", "MnBi", "MnAl", "Fe2B", "FeNi", "SmCo5"]
RARE_EARTHS = {"La", "Ce", "Pr", "Nd", "Sm", "Eu", "Gd", "Tb", "Dy", "Ho", "Er", "Tm", "Yb", "Lu", "Y", "Sc"}
BARRED = RARE_EARTHS | {"Pt", "Pd", "Ir", "Rh", "Ru", "Os", "Au", "Re", "O", "F", "Cl", "Br", "I", "H", "S", "Se", "Te"}


def candidates(cache_dir: Path) -> list[driver.Candidate]:
    out: list[driver.Candidate] = []
    for el, n in (("Fe", 35), ("Mn", 25)):  # metallic Fe- and Mn-based compounds
        q = {"elements": [el], "energy_above_hull": (0, 0.03), "nsites": (2, 12), "num_elements": (2, 3), "is_metal": True}
        have = {c.extra["formula_key"] for c in out}
        out += [c for c in mp_candidates(f"magnetic_{el.lower()}_v1", cache_dir, q, CONTROLS if el == "Fe" else [], n=n,
                                         keep=lambda d: not {str(e) for e in d["elements"]} & BARRED)
                if c.extra["formula_key"] not in have]  # fmt: skip
    return out


def is_uniaxial(structure) -> float:
    from pymatgen.symmetry.analyzer import SpacegroupAnalyzer

    return float(SpacegroupAnalyzer(structure, symprec=0.05).get_crystal_system() in ("hexagonal", "trigonal", "tetragonal"))


def evaluate(ctx, inputs: dict, base: dict) -> dict:
    rec, row = ctx.relax(inputs["structure"])
    row.update(ctx.predict(rec["structure"]))
    row["uniaxial"] = is_uniaxial(rec["structure"])
    row["bh_max_limit_kJ_m3"] = row["mu0_Ms_T"] ** 2 / (4 * 4e-7 * 3.141592653589793) / 1e3  # µ0M_s²/4: the theoretical ceiling
    row.update(ctx.phonons(rec["structure"]))
    return row


SCREEN = driver.Screen("magnetic", candidates, evaluate, heads=["magnetization"], rank=lambda r: r.get("mu0_Ms_T", -1.0) + 2 * r.get("uniaxial", 0.0),
                       context="permanent magnet", tolerances={"mu0_Ms_T": 0.05, "uniaxial": 0.0, "min_phonon_freq_meV": 0.5})  # fmt: skip

DOMAIN = driver.wire(Domain(
    name="magnetic",
    title="Magnetic materials",
    purpose="Find stable, rare-earth-free, uniaxial ferromagnets with a saturation magnetization of at least 1 T.",
    payoff="Motors and wind turbines without rare-earth supply risk.",
    tasks=tasks("magnetic", [
        ("magnetization", "relaxed structure", "µ0·M_s from each family's head", "≥ 1.0 T for every model"),
        ("symmetry", "relaxed structure", "crystal system", "hexagonal, trigonal or tetragonal"),
        ("stability", "energy, phonons", "E above hull, min frequency", "≤ 50 meV/atom, no imaginary modes"),
    ], ("collinear ground state (FM vs AFM), K1 with spin–orbit coupling, exchange constants → T_C", "FM ground state, K1 ≥ 1 MJ/m³"),
       ("aligned powder or single crystal", "M_s, anisotropy field, T_C")),
    observables=[
        Observable("mu0_Ms_T", "T", "model", "saturation magnetization of the ferromagnetic cell"),
        Observable("bh_max_limit_kJ_m3", "kJ/m³", "model", "theoretical ceiling µ0M_s²/4 of the energy product"),
        Observable("anisotropy_K1_MJ_m3", "MJ/m³", "lab", "from the anisotropy field or torque magnetometry"),
        Observable("curie_temperature_K", "K", "lab", "from M(T)"),
    ],
    reference_data=[ReferenceData("JARVIS-DFT magnetic moments", "dft", "https://doi.org/10.6084/m9.figshare.6815699", "train + blind test of the magnetization head")],
    targets=["re_free_magnet_v1"],
    benchmark="µ0·M on a held-out fifth of 14,000 JARVIS-DFT crystals (70 % magnetic).",
    models=MODELS, model_notes=MODEL_NOTES,
    actuation=["FM/AFM + spin–orbit K1 work order", "VSM / SQUID protocol"],
    lab_protocol="Phase purity by XRD (Rietveld ≥ 95 %); M(H) to ≥ 7 T on aligned powder along and across the easy axis (law of approach to saturation); "
    "T_C from M(T) in a low field; at least 2 independent samples.",
    limitations=[
        "The head predicts the moment of a FERROMAGNETIC cell; an antiferromagnetic ground state would give zero net magnetization. DFT must check the order.",
        "Anisotropy, Curie temperature and coercivity are not predicted: passing this target is necessary, not sufficient.",
        "Moments are 0 K semilocal-DFT values without Hubbard U.",
    ],
    coverage_needs=["magnetization"], primary_metric="jarvis_magnetization_v1.mae",
), SCREEN, ["jarvis-magnetization-v1"])  # fmt: skip
