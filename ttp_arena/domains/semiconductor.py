"""Semiconductor plugin: band gap, mobility, stability.

Neural layer: band-gap heads trained on frozen MACE / Orb / SevenNet features (``ttp_arena.heads``),
benchmarked on the public Matbench ``matbench_mp_gap`` task. Each family is an independent
gap predictor, so a gap claim needs at least two families that agree.

Stability comes from the same backbones as force fields: the model-consistent convex hull and
finite-displacement phonons (dynamical stability). Mobility needs electron–phonon scattering
and effective masses that no current uMLIP provides, so it is a LAB gate (Hall mobility) of
`pv-absorber-v1`, not a model gate.

Discovery space: lead-free halide double perovskites A2B(I)B(III)X6, with single perovskites
and zincblende compounds as known controls.
"""

from __future__ import annotations

import math
import random
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from pymatgen.core import Lattice, Structure
from tqdm import tqdm

from .base import Domain, Observable, ReferenceData, Task
from .common import add_hull, add_novelty, elements_of, results_dir, write_result

HALIDE_A = {"Cl": 5.6, "Br": 5.9, "I": 6.3}  # cubic perovskite lattice guesses (Å); relaxation refines them


def zincblende(a_el: str, b_el: str) -> Structure:
    from ase.data import atomic_numbers, covalent_radii

    a = 4 / math.sqrt(3) * (covalent_radii[atomic_numbers[a_el]] + covalent_radii[atomic_numbers[b_el]])
    return Structure.from_spacegroup("F-43m", Lattice.cubic(a), [a_el, b_el], [[0, 0, 0], [0.25, 0.25, 0.25]]).get_primitive_structure()


def perovskite(a_el: str, b_el: str, x: str) -> Structure:
    """Cubic ABX3 (Pm-3m)."""
    return Structure.from_spacegroup("Pm-3m", Lattice.cubic(HALIDE_A[x]), [b_el, a_el, x], [[0, 0, 0], [0.5, 0.5, 0.5], [0.5, 0, 0]])


def double_perovskite(a_el: str, b1: str, b3: str, x: str) -> Structure:
    """Rock-salt ordered A2B(I)B(III)X6 (Fm-3m), the Cs2AgBiBr6 structure, primitive 10-atom cell."""
    s = Structure.from_spacegroup(
        "Fm-3m", Lattice.cubic(2 * HALIDE_A[x]), [a_el, b1, b3, x], [[0.25, 0.25, 0.25], [0, 0, 0], [0.5, 0.5, 0.5], [0.25, 0, 0]]
    )
    return s.get_primitive_structure()


def candidates() -> list[tuple[str, Structure, bool]]:
    """(candidate_id, structure, is_control)."""
    jobs = []
    for a, b in [("Ga", "As"), ("Ga", "P"), ("In", "P"), ("Al", "P"), ("Zn", "Se"), ("Zn", "S"), ("Cd", "Te"), ("Cu", "I"), ("Si", "C")]:
        jobs.append((f"zincblende:{a}{b}", zincblende(a, b), True))
    for a, b, x in [("Cs", "Pb", "I"), ("Cs", "Sn", "I"), ("Cs", "Pb", "Br"), ("Cs", "Sn", "Br"), ("Cs", "Ge", "I")]:
        jobs.append((f"perovskite:{a}{b}{x}3", perovskite(a, b, x), True))
    jobs.append(("double-perovskite:Cs2AgBiBr6", double_perovskite("Cs", "Ag", "Bi", "Br"), True))
    for a, b1, b3, x in product(["Cs", "Rb"], ["Ag", "Cu", "Na", "Au"], ["Bi", "Sb", "In", "Ga", "Sc", "Y"], ["Cl", "Br", "I"]):
        cid = f"double-perovskite:{a}2{b1}{b3}{x}6"
        if cid != "double-perovskite:Cs2AgBiBr6":
            jobs.append((cid, double_perovskite(a, b1, b3, x), False))
    return jobs


def mp_reference_gaps(formulas: list[str], cache_dir: Path) -> dict[str, float]:
    """PBE gap of the lowest-energy Materials Project entry per formula (controls only)."""
    import json

    cache = Path(cache_dir) / "mp_gap_lookup.json"
    store = json.loads(cache.read_text()) if cache.exists() else {}
    missing = [f for f in formulas if f not in store]
    if missing:
        from ..mp_data import get_mpr

        with get_mpr() as mpr:
            docs = mpr.materials.summary.search(formula=missing, fields=["formula_pretty", "band_gap", "energy_above_hull"])
        best: dict[str, tuple[float, float]] = {}
        for d in docs:
            if d.formula_pretty not in best or d.energy_above_hull < best[d.formula_pretty][0]:
                best[d.formula_pretty] = (d.energy_above_hull, d.band_gap)
        for f in missing:
            store[f] = best[f][1] if f in best else None
        cache.write_text(json.dumps(store, indent=1))
    return {f: store.get(f) for f in formulas}


# ----------------------------------------------------------------------------- bench
def run_bench(model: str, out_dir: Path, cache_dir: Path, device: str | None = None, limit: int | None = None, seed: int = 0, **_) -> dict:
    """Band-gap head on the held-out Matbench fold-0 test set (never used in training)."""
    from ..calculators import model_tag
    from ..heads import featurize, head_path, load_matbench, matbench_folds, predict_matrix
    from ..metrics import regression_metrics
    from ..power import GpuEnergyMeter

    ids, structures, y = load_matbench("matbench_mp_gap", cache_dir)
    test = np.sort(matbench_folds(len(ids))[0])
    if limit and limit < len(test):
        test = np.sort(np.random.default_rng(seed).choice(test, limit, replace=False))
    with GpuEnergyMeter() as meter:
        X = featurize(model, [structures[i] for i in test], [ids[i] for i in test],
                      Path(cache_dir) / "features" / f"{model_tag(model)}__matbench_mp_gap.npz", device)  # fmt: skip
    pred = predict_matrix(head_path(model), X)
    df = pd.DataFrame({"mbid": [ids[i] for i in test], "mp_gap_eV": y[test], "band_gap_eV": pred, "ok": True, "model": model})
    metals = df["mp_gap_eV"] == 0
    metrics = {
        "gap_vs_mp_pbe": regression_metrics(df["mp_gap_eV"], df["band_gap_eV"], unit="eV", within=(0.3, 0.5)),
        "nonmetals_only": regression_metrics(df.loc[~metals, "mp_gap_eV"], df.loc[~metals, "band_gap_eV"], unit="eV", within=(0.3, 0.5)),
        "metal_recall_at_0.1eV": round(float((df.loc[metals, "band_gap_eV"] < 0.1).mean()), 4),
    }
    meta = {
        "domain": "semiconductor", "model": model, "head": str(head_path(model).name),
        "reference": "Matbench matbench_mp_gap, fold 0 test set (KFold 5, shuffle, seed 18012019)",
        "metrics": metrics, "energy": meter.summary(len(df)),
    }  # fmt: skip
    write_result(df, results_dir(out_dir, "semiconductor", "bench") / f"{model_tag(model)}.csv", meta)
    return meta


# ----------------------------------------------------------------------------- screen
def run_screen(
    model: str,
    out_dir: Path,
    cache_dir: Path,
    device: str | None = None,
    max_candidates: int | None = None,
    seed: int = 0,
    hull_top: int = 30,
    prior_art: bool = True,
    phonons: bool = True,
    **_,
) -> pd.DataFrame:
    from pymatgen.io.ase import AseAtomsAdaptor

    from ..calculators import model_tag
    from ..heads import PropertyHead
    from ..phonons import phonon_properties
    from ..power import GpuEnergyMeter
    from ..relax import Relaxer

    jobs = candidates()
    if max_candidates and max_candidates < len(jobs):
        ctrl = [j for j in jobs if j[2]]
        rest = [j for j in jobs if not j[2]]
        jobs = ctrl + random.Random(seed).sample(rest, max(0, max_candidates - len(ctrl)))
    rows = []
    with GpuEnergyMeter() as meter:
        head = PropertyHead(model, "band_gap", device)
        calc = head.calc  # one backbone in GPU memory: features for the head AND forces for relaxations
        relaxer = Relaxer(calc, model, fmax=0.02, steps=400, cache_path=Path(cache_dir) / f"relax_{model_tag(model)}.jsonl")
        for cid, s, is_control in tqdm(jobs, desc=f"screen semiconductor {model}"):
            rf = s.composition.reduced_formula
            base = {"candidate_id": cid, "domain": "semiconductor", "is_control": is_control, "formula": rf,
                    "reduced_formula": rf, "elements": elements_of(s)}  # fmt: skip
            try:
                rec = relaxer.run(s, relax=True)
                atoms = AseAtomsAdaptor.get_atoms(rec["structure"])
                row = {**base, "band_gap_eV": head.predict_atoms(atoms), "ok": bool(rec["ok"]), "converged": rec["converged"],
                       "energy_per_atom_eV": rec["energy_per_atom"], "error": "", "_relaxed": rec["structure"], "_enthalpy": rec["energy"]}  # fmt: skip
                if phonons:
                    ph = phonon_properties(atoms, calc, model, cache_dir)
                    row.update(min_phonon_freq_meV=ph["min_phonon_freq_meV"], theta_D_K=ph["theta_D_K"])
                rows.append(row)
            except Exception as exc:
                rows.append({**base, "ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]})
        df = pd.DataFrame(rows)
        if "min_phonon_freq_meV" not in df:
            df["min_phonon_freq_meV"] = math.nan
        in_window = df.get("band_gap_eV", pd.Series(math.nan, index=df.index)).between(0.7, 1.7)
        df["_rank"] = (-(df.get("band_gap_eV", 0) - 1.2).abs()).where(in_window, -9.0)
        df = add_hull(df, relaxer, Path(cache_dir), rank_col="_rank", top=hull_top)
        energy = meter.summary(len(df))
    try:
        ref = mp_reference_gaps(sorted(set(df.loc[df["is_control"], "reduced_formula"])), Path(cache_dir))
        df["mp_gap_eV"] = df["reduced_formula"].map(ref).where(df["is_control"])
    except BaseException as exc:
        if isinstance(exc, KeyboardInterrupt):
            raise
        df["mp_gap_eV"] = math.nan
    df = add_novelty(df, Path(cache_dir), prior_art, context="semiconductor band gap")
    df["model"] = model
    ctrl = df[df["is_control"] & df["mp_gap_eV"].notna() & (df["ok"] == True)]  # noqa: E712
    meta = {
        "domain": "semiconductor", "model": model, "n_candidates": int(len(df)),
        "control_gap_mae_eV": round(float((ctrl["band_gap_eV"] - ctrl["mp_gap_eV"].astype(float)).abs().mean()), 4) if len(ctrl) else None,
        "head": head.meta, "energy": energy,
    }  # fmt: skip
    write_result(df.drop(columns=["_rank"]), results_dir(out_dir, "semiconductor", "screen") / f"{model_tag(model)}.csv", meta)
    return df


DOMAIN = Domain(
    name="semiconductor",
    title="Semiconductor materials",
    purpose="Find stable, non-toxic semiconductors with a target band gap and high carrier mobility; first target: "
    "lead-free photovoltaic absorbers.",
    payoff="Cheaper, safer solar cells, LEDs and power electronics without lead or cadmium.",
    tasks=[
        Task("generate", "prototype + elements", "candidate structures", "charge-balanced perovskite / zincblende cells", "ttp-arena screen --domain semiconductor"),
        Task("relax", "structure", "relaxed structure", "converged", "ttp-arena screen --domain semiconductor"),
        Task("band_gap", "relaxed structure", "PBE-scale gap from each family's head", "inside the window, heads agree", "ttp-arena screen --domain semiconductor"),
        Task("stability", "energy, competing phases", "E above hull", "≤ 50 meV/atom", "ttp-arena screen --domain semiconductor --hull-top N"),
        Task("phonons", "relaxed structure", "min frequency", "no imaginary modes", "ttp-arena screen --domain semiconductor"),
        Task("hybrid_dft", "candidate", "HSE06 gap", "independent DFT evidence", "ttp-arena actuate --domain semiconductor", automated=False),
        Task("verify", "committed CSVs", "Lean certificate", "kernel accepts", "ttp-arena certify --domain semiconductor"),
        Task("lab", "thin film / crystal", "optical gap, Hall mobility, stability", "lab policy of pv-absorber-v1", "ttp-arena certify --lab report.json", automated=False),
    ],
    observables=[
        Observable("band_gap_eV", "eV", "model", "PBE-scale band gap from a head on frozen uMLIP features"),
        Observable("e_above_hull_eV_per_atom", "eV/atom", "model", "energy above the model's own hull"),
        Observable("min_phonon_freq_meV", "meV", "model", "lowest phonon frequency; negative = imaginary"),
        Observable("optical_gap_eV", "eV", "lab", "Tauc / absorption-edge gap"),
        Observable("hall_mobility_cm2_per_Vs", "cm²/(V·s)", "lab", "Hall mobility at room temperature"),
        Observable("stability_hours", "h", "lab", "time to 10 % loss of absorption in air"),
    ],
    reference_data=[
        ReferenceData("Matbench matbench_mp_gap", "dft", "https://matbench.materialsproject.org (Dunn et al., npj Comput. Mater. 6, 138 (2020))", "train + blind test of the gap heads"),
        ReferenceData("Materials Project band gaps", "dft", "https://materialsproject.org", "control rows and competing phases", needs_key=True),
    ],
    targets=["pv_absorber_v1"],
    benchmark="Band-gap MAE on the held-out Matbench fold-0 test set (~21k materials), comparable with the public Matbench leaderboard.",
    models=["mace:medium-mpa-0", "orb:orb_v3_conservative_inf_mpa", "sevenn:7net-mf-ompa/mpa"],
    model_notes="Transfer learning: the frozen message-passing backbones of three uMLIP families supply chemistry-aware "
    "per-atom features; a small MLP head per family predicts the gap. Different backbones = independent errors.",
    actuation=["HSE06 band-gap work order (VASP inputs)", "relaxation inputs", "thin-film synthesis + optical/Hall protocol"],
    lab_protocol="Phase purity by XRD; optical gap from UV-vis (Tauc); Hall mobility at 300 K; stability under ambient air "
    "and 1-sun illumination.",
    limitations=[
        "Heads predict PBE gaps, which underestimate experiment; the lab gate uses the measured optical gap.",
        "Mobility and defect tolerance are not predicted; they are lab gates.",
        "Cubic prototypes ignore octahedral tilts; dynamical instabilities in the cubic cell are reported, not hidden.",
    ],
    primary_metric="gap_vs_mp_pbe.mae_eV",
    run_bench=run_bench,
    run_screen=run_screen,
)
