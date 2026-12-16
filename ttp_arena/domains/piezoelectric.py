"""Piezoelectric plugin: largest piezoelectric stress coefficient of lead-free insulators.

* log10 max|e_ij|   head on frozen features (JARVIS-DFT DFPT tensors of crystals whose point group allows the effect)
* piezo_class       symmetry gate: a centrosymmetric crystal has e = 0 exactly, whatever a head says
* band gap          band-gap head (a piezoelectric must hold a field)
* stability         hull and phonons from the same model
"""

from __future__ import annotations

from pathlib import Path

from . import driver
from ._text import MODEL_NOTES, MODELS, tasks
from .base import Domain, Observable, ReferenceData
from .common import mp_candidates

CONTROLS = ["PbTiO3", "BaTiO3", "ZnO", "AlN", "GaN", "LiNbO3", "KNbO3"]


def piezo_allowed(structure) -> float:
    from pymatgen.symmetry.analyzer import SpacegroupAnalyzer

    from ..datasets import piezo_class

    return float(piezo_class(SpacegroupAnalyzer(structure, symprec=0.05).get_space_group_number()))


def candidates(cache_dir: Path) -> list[driver.Candidate]:
    q = {"band_gap": (1.5, 7.0), "energy_above_hull": (0, 0.02), "nsites": (2, 10), "num_elements": (2, 4)}
    pool = mp_candidates("piezoelectric_v1", cache_dir, q, CONTROLS, n=400)
    ctrl, rest = [c for c in pool if c.control], [c for c in pool if not c.control]
    return ctrl + [c for c in rest if piezo_allowed(c.inputs["structure"])][:60]


def evaluate(ctx, inputs: dict, base: dict) -> dict:
    rec, row = ctx.relax(inputs["structure"])
    row.update(ctx.predict(rec["structure"]))
    row["eij_max_C_m2"] = 10 ** row["log10_eij_max"]
    row["piezo_class"] = piezo_allowed(rec["structure"])
    row.update(ctx.phonons(rec["structure"]))
    return row


SCREEN = driver.Screen("piezoelectric", candidates, evaluate, heads=["piezo", "band_gap"], rank=lambda r: r.get("log10_eij_max", -9.0),
                       context="piezoelectric", tolerances={"log10_eij_max": 0.05, "band_gap_eV": 0.05, "min_phonon_freq_meV": 0.5})  # fmt: skip

DOMAIN = driver.wire(Domain(
    name="piezoelectric",
    title="Piezoelectrics",
    purpose="Find stable, lead-free insulators with a large piezoelectric stress coefficient.",
    payoff="Sensors, ultrasound and energy harvesters without lead zirconate titanate.",
    tasks=tasks("piezoelectric", [
        ("response", "relaxed structure", "max |e_ij| from each family's head", "≥ 1 C/m² for every model"),
        ("symmetry", "relaxed structure", "point group", "one of the 20 piezoelectric classes"),
        ("stability", "energy, phonons", "E above hull, min frequency", "≤ 50 meV/atom, no imaginary modes"),
    ], ("DFPT piezoelectric and elastic tensors, d = e·C⁻¹", "max |e_ij| ≥ 1 C/m²"),
       ("poled ceramic or single crystal", "d33, coupling factor, loss")),
    observables=[
        Observable("log10_eij_max", "log10 C/m²", "model", "largest piezoelectric stress coefficient"),
        Observable("piezo_class", "0/1", "model", "point group allows piezoelectricity"),
        Observable("d33_pC_N", "pC/N", "lab", "Berlincourt meter and resonance method"),
    ],
    reference_data=[ReferenceData("JARVIS-DFT piezoelectric tensors", "dft", "https://doi.org/10.6084/m9.figshare.6815699", "train + blind test of the piezo head")],
    targets=["pb_free_piezo_v1"],
    benchmark="log10 max|e_ij| on a held-out fifth of 2,501 JARVIS-DFT crystals in piezoelectric classes.",
    models=MODELS, model_notes=MODEL_NOTES,
    actuation=["DFPT piezo + elastic tensor work order", "poling and d33 protocol"],
    lab_protocol="Phase purity by XRD; density ≥ 95 %; poling field, temperature and time reported; d33 by Berlincourt meter (≥ 5 samples) and cross-checked by "
    "resonance (IEEE 176); tan δ at 1 kHz; depoling temperature.",
    limitations=[
        "The hardest head in the package: e_ij depends on soft modes, which mean-pooled features barely see. Read its benchmark before trusting it.",
        "The stress coefficient e is predicted, not the strain coefficient d33, which also needs the elastic compliance.",
        "Single-crystal intrinsic response; domain-wall contributions (dominant in PZT) are absent.",
    ],
    coverage_needs=["piezo"], primary_metric="jarvis_piezo_v1.mae",
), SCREEN, ["jarvis-piezo-v1"])  # fmt: skip
