"""2D-materials plugin: monolayer semiconductors that can be peeled from a layered crystal.

* exfoliation energy   head on frozen features (Matbench ``matbench_jdft2d``)
* monolayer gap        head trained on JARVIS-DFT monolayers only
* stability            monolayer energy above the model's own bulk hull; monolayer phonons

Candidates are monolayers of the JARVIS-DFT 2D database.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from . import driver
from ._text import MODEL_NOTES, MODELS, tasks
from .base import Domain, Observable, ReferenceData

CONTROLS = ["MoS2", "WSe2", "BN", "C", "InSe", "SnS2", "PtSe2"]


def candidates(cache_dir: Path) -> list[driver.Candidate]:
    import json

    from pymatgen.core import Structure

    from .. import datasets

    f = Path(cache_dir) / "pool_two_d_v1.json"
    if not f.exists():
        rows = {}
        for d in sorted(datasets.raw_json("dft_2d", cache_dir), key=lambda d: (float(d["formation_energy_peratom"]), d["jid"])):
            if len(d["atoms"]["elements"]) <= 8:
                rows.setdefault(d["formula"], d)  # lowest-energy monolayer per formula
        ctrl = [rows[x] for x in CONTROLS if x in rows]
        rest = sorted((d for k, d in rows.items() if k not in CONTROLS), key=lambda d: d["jid"])
        pick = np.sort(np.random.default_rng(0).choice(len(rest), 60, replace=False))
        pool = [{"id": f"{d['jid']}:{d['formula']}", "control": c, "structure": datasets.jarvis_structure(d["atoms"]),
                 "extra": {"ref_gap_dft_eV": float(d["optb88vdw_bandgap"])} if c else {}}
                for c, ds in ((True, ctrl), (False, [rest[i] for i in pick])) for d in ds]  # fmt: skip
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(pool))
    return [driver.Candidate(d["id"], {"structure": Structure.from_dict(d["structure"])}, d["control"], d["extra"]) for d in json.loads(f.read_text())]


def evaluate(ctx, inputs: dict, base: dict) -> dict:
    rec, row = ctx.relax(inputs["structure"])
    row.update(ctx.predict(rec["structure"]))
    row["exfoliation_meV_atom"] = 10 ** row["log10_exfoliation_meV_atom"]
    row.update(ctx.phonons(rec["structure"]))
    return row


SCREEN = driver.Screen("two_d", candidates, evaluate, heads=["exfoliation", "band_gap_2d"],
                       rank=lambda r: -abs(r.get("band_gap_2d_eV", 9.0) - 1.5), context="monolayer",
                       tolerances={"log10_exfoliation_meV_atom": 0.03, "band_gap_2d_eV": 0.05, "min_phonon_freq_meV": 0.8})  # fmt: skip

DOMAIN = driver.wire(Domain(
    name="two_d",
    title="2D materials",
    purpose="Find stable, easily exfoliable monolayer semiconductors with a gap suited to transistor channels.",
    payoff="Transistors that keep scaling after silicon channels become too thick.",
    tasks=tasks("two_d", [
        ("exfoliation", "relaxed monolayer", "exfoliation energy from each family's head", "≤ 100 meV/atom for every model"),
        ("band_gap", "relaxed monolayer", "monolayer gap from each family's head", "0.8–2.5 eV for every model"),
        ("stability", "energy, phonons", "E above the bulk hull, min frequency", "≤ 150 meV/atom, ≥ −2 meV (flexural branch)"),
    ], ("vdW-DFT exfoliation energy, HSE06 gap, effective masses, phonons with 2D Coulomb cut-off", "≤ 100 meV/atom"),
       ("exfoliated or CVD-grown flake", "thickness, Raman/PL, gap, mobility, air stability")),
    observables=[
        Observable("log10_exfoliation_meV_atom", "log10 meV/atom", "model", "energy to peel one layer"),
        Observable("band_gap_2d_eV", "eV", "model", "monolayer band gap, OptB88vdW scale"),
        Observable("mobility_cm2_Vs", "cm²/(V·s)", "lab", "four-probe or Hall field-effect mobility"),
    ],
    reference_data=[
        ReferenceData("Matbench matbench_jdft2d", "dft", "https://matbench.materialsproject.org (Dunn et al. 2020; Choudhary et al. 2017)", "train + blind test of the exfoliation head"),
        ReferenceData("JARVIS-DFT 2D", "dft", "https://doi.org/10.6084/m9.figshare.6815705", "train + blind test of the monolayer gap head, candidates"),
    ],
    targets=["channel_2d_v1"],
    benchmark="Exfoliation energies (Matbench jdft2d fold 0, 128 crystals) and gaps of 221 held-out monolayers.",
    models=MODELS, model_notes=MODEL_NOTES,
    actuation=["vdW-DFT + HSE06 work order", "exfoliation, Raman/PL and transistor protocol"],
    lab_protocol="Monolayer identified by AFM (step height) and Raman/PL; optical gap by PL and absorption; ≥ 5 field-effect devices with contact resistance removed; "
    "PL or Raman retained ≥ 90 % after 24 h in air.",
    limitations=[
        "The committee's potentials are trained on PBE without dispersion, so exfoliation energies come from the head, never from energy differences.",
        "Small training sets (508 and 882 crystals): heads interpolate within known layered chemistries.",
        "Candidates come from the database the gap head was trained on; four fifths of them were in its training set.",
        "Semilocal gaps underestimate quasi-particle gaps by 1 eV or more in monolayers.",
    ],
    coverage_needs=["exfoliation", "band_gap_2d"], primary_metric="matbench_jdft2d_v1.mae",
), SCREEN, ["matbench-jdft2d-v1", "jarvis-2d-gap-v1"])  # fmt: skip
