"""Photovoltaic plugin: spectroscopic limited maximum efficiency (SLME), gap and stability.

`semiconductor` asks "is the gap in the solar window?". This domain asks the sharper question "how much
sunlight could a thin film convert?": SLME (Yu & Zunger, PRL 108, 068701 (2012)) folds the gap, its
direct or indirect character and the absorption spectrum into one efficiency. Each family predicts it with
a head trained on 9,743 JARVIS-DFT TBmBJ values; phonons and the hull come from the same model.
"""

from __future__ import annotations

from pathlib import Path

from . import driver
from ._text import MODEL_NOTES, MODELS, tasks
from .base import Domain, Observable, ReferenceData
from .common import mp_candidates

CONTROLS = ["GaAs", "CdTe", "InP", "Si", "CuInSe2", "Sb2Se3", "Zn3P2"]


def candidates(cache_dir: Path) -> list[driver.Candidate]:
    q = {"band_gap": (0.3, 1.8), "energy_above_hull": (0, 0.02), "nsites": (2, 12), "num_elements": (2, 4)}
    return mp_candidates("photovoltaic_v1", cache_dir, q, CONTROLS, n=60)


def evaluate(ctx, inputs: dict, base: dict) -> dict:
    rec, row = ctx.relax(inputs["structure"])
    row.update(ctx.predict(rec["structure"]))
    row.update(ctx.phonons(rec["structure"]))
    return row


SCREEN = driver.Screen("photovoltaic", candidates, evaluate, heads=["slme", "band_gap"], rank=lambda r: r.get("slme_pct", -1.0),
                       context="solar cell absorber", tolerances={"slme_pct": 1.0, "band_gap_eV": 0.05, "min_phonon_freq_meV": 0.5})  # fmt: skip

DOMAIN = driver.wire(Domain(
    name="photovoltaic",
    title="Photovoltaics",
    purpose="Find stable, non-toxic thin-film absorbers with a high spectroscopic limited maximum efficiency.",
    payoff="Cheaper, lighter solar cells without lead, cadmium or scarce tellurium.",
    tasks=tasks("photovoltaic", [
        ("efficiency", "relaxed structure", "SLME from each family's head", "≥ 20 % for every model"),
        ("band_gap", "relaxed structure", "PBE-scale gap from the band-gap head", "0.3–1.7 eV for every model"),
        ("stability", "energy, phonons", "E above hull, min frequency", "≤ 50 meV/atom, no imaginary modes"),
    ], ("HSE06 + SOC gap, absorption spectrum, defect levels", "SLME recomputed ≥ 20 %"),
       ("thin film and test device", "EQE, J–V under AM1.5G, 100 h stability")),
    observables=[
        Observable("slme_pct", "%", "model", "spectroscopic limited maximum efficiency, TBmBJ scale"),
        Observable("band_gap_eV", "eV", "model", "PBE-scale band gap"),
        Observable("pce_pct", "%", "lab", "power conversion efficiency under AM1.5G, masked area"),
    ],
    reference_data=[ReferenceData("JARVIS-DFT SLME", "dft", "https://doi.org/10.6084/m9.figshare.6815699", "train + blind test of the SLME head")],
    targets=["pv_slme_v1"],
    benchmark="SLME on a held-out fifth of 9,743 JARVIS-DFT crystals (TBmBJ).",
    models=MODELS, model_notes=MODEL_NOTES,
    actuation=["HSE06 + SOC optics work order", "thin-film device protocol"],
    lab_protocol="Phase purity by XRD; optical gap by UV–vis (Tauc) and EQE edge; at least 8 devices from 2 batches; J–V in both scan directions under "
    "calibrated AM1.5G with a mask; J_sc cross-checked against EQE (≤ 5 %); 100 h at maximum power point.",
    limitations=[
        "SLME is an upper bound for a radiative device; defects, contacts and transport are ignored.",
        "The head learns TBmBJ SLME values, not measured efficiencies; no experimental benchmark is registered yet.",
        "Spin–orbit coupling and excitons are only as good as the TBmBJ reference.",
    ],
    coverage_needs=["efficiency"], primary_metric="jarvis_slme_v1.mae",
), SCREEN, ["jarvis-slme-v1"])  # fmt: skip
