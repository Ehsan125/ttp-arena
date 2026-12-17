"""MOF and porous-materials plugin: CO2 working capacity, pore access and framework integrity.

* CO2 capacity     head on frozen features, trained on GCMC uptakes of hypothetical MOFs (hMOF)
* pore-limiting    computed on the MODEL-RELAXED framework (`ttp_arena/porosity.py`): CO2 needs ≥ 3.3 Å
  diameter
* integrity        the framework must keep its volume when the model relaxes it

Candidates are experimentally synthesized MOFs from QMOF, a database no head was trained on.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from . import driver
from ._text import MODEL_NOTES, MODELS, tasks
from .base import Domain, Observable, ReferenceData

N_CANDIDATES, N_CONTROLS, MAX_ATOMS = 50, 10, 110


def candidates(cache_dir: Path) -> list[driver.Candidate]:
    """Cached pool: 50 synthesized QMOF frameworks with CO2-accessible pores + 10 held-out hMOFs with GCMC values."""
    import json

    from pymatgen.core import Structure

    from .. import datasets
    from ..heads import matbench_folds

    f = Path(cache_dir) / "pool_mof_v1.json"
    if not f.exists():
        rows = [d for d in datasets.raw_json("qmof", cache_dir)
                if d["synthesized"] and float(d["pld"]) >= 3.0 and len(d["atoms"]["elements"]) <= MAX_ATOMS]  # fmt: skip
        rows.sort(key=lambda d: d["id"])
        pick = np.sort(np.random.default_rng(0).choice(len(rows), N_CANDIDATES, replace=False))
        pool = [{"id": f"qmof:{rows[i]['id']}", "control": False, "structure": datasets.jarvis_structure(rows[i]["atoms"]),
                 "extra": {"ref_pld_A": float(rows[i]["pld"]), "mof_doi": rows[i]["doi"] or ""}} for i in pick]  # fmt: skip
        ids, st, y = datasets.load("hmof_co2", cache_dir)
        test = np.sort(matbench_folds(len(ids))[0])
        pick = np.sort(np.random.default_rng(1).choice(test, N_CONTROLS, replace=False))
        pool += [{"id": ids[i], "control": True, "structure": st[i], "extra": {"ref_co2_mol_kg": float(y[i])}} for i in pick]
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(pool))
    return [driver.Candidate(d["id"], {"structure": Structure.from_dict(d["structure"])}, d["control"], d["extra"]) for d in json.loads(f.read_text())]


def evaluate(ctx, inputs: dict, base: dict) -> dict:
    from ..porosity import porosity

    rec, row = ctx.relax(inputs["structure"])
    row.update(ctx.predict(rec["structure"]))
    row.update(porosity(rec["structure"]))
    row["volume_change_pct"] = 100 * row["volume_change_relax"]
    return row


SCREEN = driver.Screen("mof", candidates, evaluate, heads=["co2_capacity"], hull=False, context="metal-organic framework CO2", fmax=0.05, steps=300,
                       tolerances={"co2_working_capacity_mol_kg": 0.2, "pld_A": 0.3, "volume_change_pct": 1.0})  # fmt: skip

DOMAIN = driver.wire(Domain(
    name="mof",
    title="MOFs and porous materials",
    purpose="Find synthesized, non-toxic frameworks with a high CO2 working capacity and pores that stay open.",
    payoff="Cheaper carbon capture: a sorbent with twice the working capacity halves the bed and the regeneration heat.",
    tasks=tasks("mof", [
        ("capacity", "relaxed framework", "CO2 working capacity 0.1 → 2.5 bar from each family's head", "≥ 4 mol/kg for every model"),
        ("pores", "relaxed framework", "pore-limiting diameter, void fraction", "PLD ≥ 3.3 Å for every model"),
        ("integrity", "input and relaxed framework", "volume change", "within ±5 % for every model"),
    ], ("GCMC with DFT (DDEC6) charges and a validated CO2 force field; D3-corrected framework relaxation", "≥ 4 mol/kg"),
       ("activated powder", "CO2 isotherms, BET area, water stability")),
    observables=[
        Observable("co2_working_capacity_mol_kg", "mol/kg", "model", "uptake(2.5 bar) − uptake(0.1 bar) at 298 K"),
        Observable("pld_A", "Å", "model", "pore-limiting diameter of the model-relaxed framework"),
        Observable("volume_change_pct", "%", "model", "framework volume change on relaxation"),
        Observable("bet_area_m2_g", "m²/g", "lab", "N2 at 77 K, Rouquerol criteria"),
    ],
    reference_data=[
        ReferenceData("hMOF", "dft", "https://doi.org/10.1021/acs.jpcc.6b08729 (Bobbitt et al. 2016); JARVIS mirror on Figshare", "train + blind test of the CO2 head (GCMC, classical force field)"),
        ReferenceData("QMOF", "dft", "https://doi.org/10.1016/j.matt.2021.02.015 (Rosen et al. 2021)", "synthesized candidate frameworks"),
    ],
    targets=["mof_co2_v1"],
    benchmark="CO2 working capacity (GCMC) on a held-out fifth of 8,000 hypothetical MOFs.",
    models=MODELS, model_notes=MODEL_NOTES,
    actuation=["GCMC + DDEC6 work order", "isotherm and BET protocol"],
    lab_protocol="Phase purity by PXRD against the simulated pattern before AND after activation; activation temperature and vacuum reported; BET area with Rouquerol "
    "criteria; CO2 isotherms at 298 K to 2.5 bar, adsorption and desorption, ≥ 3 batches; PXRD and capacity after 24 h at 80 % relative humidity.",
    limitations=[
        "The reference is GCMC with a classical force field, not measured uptake: open-metal-site chemisorption is missing.",
        "hMOF covers few metals and topologies; QMOF candidates are partly outside that distribution, so errors are larger than the benchmark suggests.",
        "Water stability, kinetics and co-adsorption are not modelled; the potentials have no dispersion correction.",
    ],
    coverage_needs=["co2_capacity"], primary_metric="hmof_co2_v1.mae",
), SCREEN, ["hmof-co2-v1"])  # fmt: skip
