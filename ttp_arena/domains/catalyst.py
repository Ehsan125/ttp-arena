"""Catalyst plugin: activity, selectivity, stability.

First target: hydrogen evolution (HER) on fcc(111) single-atom alloys (SAA) and pure metals.

* Activity    – ΔG_H* (Sabatier / volcano descriptor), re-derived in Lean from raw energies.
* Selectivity – ΔE_CO* on the dopant: CO must not out-compete H for the active site.
* Stability   – substitution energy of the dopant in the host bulk, and its segregation energy
                (top layer vs first subsurface layer).

Pure metals are control rows in every screen, so the activity scale of each model is always
visible. A DFT reference for ΔG_H* is NOT shipped: the catalyst domain's activity benchmark is
an open contribution (docs/MATURITY.md), and the maturity report says so.
"""

from __future__ import annotations

import random
from pathlib import Path

import numpy as np
import pandas as pd
from tqdm import tqdm

from .base import Domain, Observable, ReferenceData, Task
from .common import results_dir, write_result

HOSTS = ["Cu", "Ag", "Au", "Ni", "Pd", "Pt", "Ir", "Rh"]
DOPANTS = ["Ni", "Co", "Fe", "Cu", "Ag", "Au", "Pd", "Pt", "Rh", "Ir", "Ru", "Mo", "W", "Re", "Zn", "Sn", "Ga", "In"]


def candidates() -> list[tuple[str, str, str | None]]:
    jobs = [(f"{h}(111)", h, None) for h in HOSTS]  # controls
    jobs += [(f"{d}1/{h}(111)", h, d) for h in HOSTS for d in DOPANTS if d != h]
    return jobs


def run_bench(model: str, out_dir: Path, cache_dir: Path, device: str | None = None, **_) -> dict:
    """Lattice constants of the fcc hosts and every dopant's elemental solid vs experiment (ASE reference states)."""
    from ase.build import bulk
    from ase.data import atomic_numbers, reference_states

    from ..calculators import load_calculator, model_tag
    from ..metrics import regression_metrics
    from ..power import GpuEnergyMeter
    from ..surfaces import AtomsRelaxer

    els = sorted(set(HOSTS) | {"Al"})
    rows = []
    with GpuEnergyMeter() as meter:
        calc = load_calculator(model, device)
        r = AtomsRelaxer(calc, model, Path(cache_dir) / f"atoms_{model_tag(model)}.jsonl")
        for el in tqdm(els, desc=f"bench catalyst {model}"):
            a_exp = float(reference_states[atomic_numbers[el]]["a"])
            rec = r.run(bulk(el, "fcc", a=a_exp, cubic=True), relax_cell=True)
            a_mod = float(np.cbrt(abs(np.linalg.det(np.asarray(rec["cell"])))))
            rows.append({"element": el, "exp_a_A": a_exp, "a_A": a_mod, "ok": True, "model": model})
    df = pd.DataFrame(rows)
    metrics = {"fcc_lattice_constant_vs_experiment": regression_metrics(df["exp_a_A"], df["a_A"], unit="A", within=(0.02, 0.05))}
    meta = {"domain": "catalyst", "model": model, "reference": "ASE reference states (experimental lattice constants)",
            "note": "Activity (dG_H*) has no shipped DFT reference yet; see docs/MATURITY.md.",
            "metrics": metrics, "energy": meter.summary(len(df))}  # fmt: skip
    write_result(df, results_dir(out_dir, "catalyst", "bench") / f"{model_tag(model)}.csv", meta)
    return meta


def run_screen(
    model: str,
    out_dir: Path,
    cache_dir: Path,
    device: str | None = None,
    max_candidates: int | None = None,
    seed: int = 0,
    prior_art: bool = True,
    **_,
) -> pd.DataFrame:
    from ..calculators import load_calculator, model_tag
    from ..power import GpuEnergyMeter
    from ..surfaces import AtomsRelaxer, her_descriptors

    jobs = candidates()
    if max_candidates and max_candidates < len(jobs):
        ctrl = [j for j in jobs if j[2] is None]
        rest = [j for j in jobs if j[2] is not None]
        jobs = ctrl + random.Random(seed).sample(rest, max(0, max_candidates - len(ctrl)))
    rows = []
    with GpuEnergyMeter() as meter:
        calc = load_calculator(model, device)
        r = AtomsRelaxer(calc, model, Path(cache_dir) / f"atoms_{model_tag(model)}.jsonl")
        for cid, host, dop in tqdm(jobs, desc=f"screen catalyst {model}"):
            els = sorted({host} | ({dop} if dop else set()))
            formula = f"{dop}{host}" if dop else host
            base = {"candidate_id": cid, "domain": "catalyst", "is_control": dop is None, "host": host, "dopant": dop or "",
                    "formula": formula, "reduced_formula": formula, "elements": "-".join(els)}  # fmt: skip
            try:
                rows.append({**base, **her_descriptors(r, host, dop), "ok": True, "error": ""})
            except Exception as exc:
                rows.append({**base, "ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]})
        energy = meter.summary(len(rows))
    df = pd.DataFrame(rows)
    if prior_art:  # single-atom alloys are not formulas, so search the literature by name
        from ..prior_art import prior_art_counts

        q = {cid: f"{d} {h} single atom alloy" if d else f"{h}(111)" for cid, h, d in jobs}
        counts = prior_art_counts(sorted(set(q.values())), Path(cache_dir), "hydrogen evolution")
        df["openalex_hits"] = df["candidate_id"].map(lambda c: counts.get(q.get(c)))
    df["model"] = model
    ctrl = df[df["is_control"] & (df["ok"] == True)]  # noqa: E712
    meta = {"domain": "catalyst", "model": model, "n_candidates": int(len(df)),
            "controls_dG_H_eV": {r["host"]: round(r["dG_H_eV"], 3) for r in ctrl.to_dict(orient="records")}, "energy": energy}  # fmt: skip
    write_result(df, results_dir(out_dir, "catalyst", "screen") / f"{model_tag(model)}.csv", meta)
    return df


DOMAIN = Domain(
    name="catalyst",
    title="Heterogeneous catalysts",
    purpose="Find active, selective and stable electrocatalysts made of less scarce metals; first target: hydrogen "
    "evolution on single-atom alloys that use one platinum-group atom instead of a whole Pt surface.",
    payoff="Cheaper green hydrogen: less platinum per electrolyser.",
    tasks=[
        Task("generate", "host metal, dopant", "fcc(111) slab with one dopant in the top layer", "valid slab", "ttp-arena screen --domain catalyst"),
        Task("lattice", "host", "model lattice constant", "relaxation converged", "ttp-arena bench --domain catalyst"),
        Task("activity", "slab, H2", "ΔG_H*", "|ΔG_H*| ≤ 0.15 eV for every model", "ttp-arena screen --domain catalyst"),
        Task("selectivity", "slab, CO", "ΔE_CO*", "≥ −1.5 eV", "ttp-arena screen --domain catalyst"),
        Task("stability", "host bulk, slab", "substitution and segregation energies", "≤ 0.3 eV", "ttp-arena screen --domain catalyst"),
        Task("dft", "candidate", "RPBE/BEEF ΔG_H*", "independent DFT evidence", "ttp-arena actuate --domain catalyst", automated=False),
        Task("verify", "committed CSVs", "Lean certificate (ΔG_H* re-derived by the kernel)", "kernel accepts", "ttp-arena certify --domain catalyst"),
        Task("lab", "electrode", "η10, Tafel slope, Faradaic efficiency, stability", "lab policy of her-saa-v1", "ttp-arena certify --lab report.json", automated=False),
    ],
    observables=[
        Observable("dG_H_eV", "eV", "model", "hydrogen adsorption free energy, most stable site"),
        Observable("dE_CO_eV", "eV", "model", "CO adsorption energy on the dopant"),
        Observable("substitution_energy_eV", "eV", "model", "dopant in host bulk vs elemental bulks"),
        Observable("segregation_energy_eV", "eV", "model", "dopant in top layer minus first subsurface layer"),
        Observable("overpotential_mV_at_10mA_cm2", "mV", "lab", "η at 10 mA/cm²"),
        Observable("faradaic_efficiency_H2", "-", "lab", "fraction of charge producing H2"),
    ],
    reference_data=[
        ReferenceData("ASE reference states", "experimental", "ase.data.reference_states (experimental lattice constants)", "lattice-constant bench"),
        ReferenceData("Pure-metal controls", "literature", "every screen includes the 8 pure hosts", "activity scale of each model (volcano position of Pt, Pd, Ni, Cu, Au, Ag)"),
    ],
    targets=["her_saa_v1"],
    benchmark="Lattice constants of fcc hosts vs experiment; activity calibration against DFT ΔG_H* is an open contribution.",
    models=["mace:medium-mpa-0", "orb:orb_v3_conservative_inf_mpa", "sevenn:7net-mf-ompa/mpa"],
    model_notes="Surface chemistry needs force fields trained on off-equilibrium and surface-like data: SevenNet-MF-OMPA "
    "and Orb v3 include OMat24, MACE-MPA-0 includes Alexandria. FAIR's UMA (task 'oc20', trained on Open Catalyst) "
    "is the recommended catalysis-specialised addition: --model uma:uma-s-1p1/oc20.",
    actuation=["slab DFT work order (VASP inputs)", "electrode synthesis + electrochemistry protocol"],
    lab_protocol="Electrode with known dopant loading (ICP-MS), single-atom dispersion by HAADF-STEM or EXAFS; LSV in "
    "0.5 M H2SO4 (iR-corrected) for η10 and Tafel slope; GC for Faradaic efficiency; 24 h chronopotentiometry.",
    limitations=[
        "uMLIPs are trained mostly on bulk data; adsorption energies can be biased by tenths of an eV (see the controls).",
        "No solvent, field or coverage effects; ΔG_H* uses the standard +0.24 eV correction.",
        "Activity is calibrated against DFT (BEEF-vdW) H* adsorption energies of Mamun et al. (2019), benchmark mamun2019-h-v1: "
        "single points on DFT geometries, not experimental exchange currents.",
    ],
    coverage_needs=["activity"],
    primary_metric="fcc_lattice_constant_vs_experiment.mae_A",
    run_bench=run_bench,
    run_screen=run_screen,
)
