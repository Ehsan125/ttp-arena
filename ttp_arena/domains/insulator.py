"""Insulator plugin: band gap, breakdown field, thermal conductivity, stability.

First target: electrically insulating, thermally conducting materials for power electronics
(substrates and heat spreaders under SiC and GaN power devices, high-voltage packaging), without
beryllium. A good power insulator must do two opposite things at once: block charge (wide gap,
high breakdown field) and pass heat (high lattice thermal conductivity).

Per model family, with ONE backbone:

* band gap                head on frozen features (Matbench ``matbench_mp_gap``)
* phonons                 finite-displacement force constants → ω_max, θ_D, dynamical stability
* Grüneisen parameter     phonons at ±2 % volume (quasi-harmonic), γ = −dlnθ_D/dlnV
* thermal conductivity    Slack model κ(θ_a, γ, m̄, V) at 300 K, benchmarked against experiment
* breakdown field         Kim–Pilania–Ramprasad law from E_g and ω_max

Benchmark: room-temperature thermal conductivities of 19 crystals (diamond to PbTe, four decades)
from the literature, and the phonon cutoff against DFPT (Matbench ``matbench_phonons``).
"""

from __future__ import annotations

import math
import random
from importlib import resources
from pathlib import Path

import numpy as np
import pandas as pd
from tqdm import tqdm

from .base import Domain, Observable, ReferenceData, Task
from .capacitor import bench_phonon_peak, dielectric_row
from .common import add_hull, add_novelty, elements_of, mp_ground_states, mp_pool, results_dir, write_result

LIGHT = {"Li", "B", "C", "N", "O", "F", "Na", "Mg", "Al", "Si", "P", "S", "Cl", "K", "Ca", "Sc", "Ti", "Ga", "Ge", "Zn", "Sr", "Y", "Zr"}
CONTROL_FORMULAS = ["C", "BN", "AlN", "GaN", "BP", "Si", "MgO", "BeO"]  # prototypes from the reference table
EXTRA_CONTROLS = ["Al2O3", "SiC", "Si3N4"]  # Materials Project ground states


def reference_table() -> pd.DataFrame:
    return pd.read_csv(Path(str(resources.files("ttp_arena").joinpath("reference/thermal_conductivity_300K.csv"))))


def prototype(row) -> "object":
    """ASE Atoms of a reference crystal from its prototype and experimental lattice constants."""
    from ase.build import bulk

    f, p = row["formula"], row["prototype"]
    if p == "wurtzite":
        return bulk(f, "wurtzite", a=float(row["a_A"]), c=float(row["c_A"]))
    return bulk(f, p, a=float(row["a_A"]))


def pool(cache_dir: Path, n: int = 60, seed: int = 0) -> list[dict]:
    def keep(d):
        return {str(e) for e in d["elements"]} <= LIGHT

    q = {"band_gap": (2.5, None), "energy_above_hull": (0, 0.02), "nsites": (1, 8), "num_elements": (1, 3), "is_metal": False}
    return mp_pool("insulator_v1", cache_dir, q, keep, n, seed)


def candidates(cache_dir: Path) -> list[tuple[str, dict, bool]]:
    from pymatgen.io.ase import AseAtomsAdaptor

    ref = reference_table().set_index("formula")
    jobs = [(f"proto:{f}", AseAtomsAdaptor.get_structure(prototype(ref.loc[f].to_dict() | {"formula": f})).as_dict(), True) for f in CONTROL_FORMULAS]
    jobs += [(f"{d['material_id']}:{f}", d["structure"], True) for f, d in mp_ground_states(EXTRA_CONTROLS, cache_dir).items()]
    have = {j[0].split(":", 1)[1] for j in jobs}
    jobs += [(f"{d['material_id']}:{d['formula']}", d["structure"], False) for d in pool(cache_dir) if d["formula"] not in have]
    return jobs


# ----------------------------------------------------------------------------- bench
def run_bench(model: str, out_dir: Path, cache_dir: Path, device: str | None = None, limit: int | None = None, seed: int = 0, **_) -> dict:
    """Slack κ(300 K) vs experiment for every reference crystal, and the phonon cutoff vs DFPT."""
    from pymatgen.io.ase import AseAtomsAdaptor

    from ..calculators import load_calculator, model_tag
    from ..dielectrics import lattice_dynamics
    from ..metrics import regression_metrics
    from ..power import GpuEnergyMeter
    from ..relax import Relaxer

    rows = []
    with GpuEnergyMeter() as meter:
        calc = load_calculator(model, device)
        relaxer = Relaxer(calc, model, fmax=0.01, steps=400, cache_path=Path(cache_dir) / f"relax_{model_tag(model)}.jsonl")
        for _, r in tqdm(list(reference_table().iterrows()), desc=f"bench insulator {model}"):
            try:
                rec = relaxer.run(AseAtomsAdaptor.get_structure(prototype(r)), relax=True)
                ld = lattice_dynamics(AseAtomsAdaptor.get_atoms(rec["structure"]), calc, model, cache_dir, gruneisen=True)
                rows.append({"formula": r["formula"], "exp_kappa_W_mK": r["kappa_W_mK"], "kappa_W_mK": ld["kappa_W_mK"],
                             "exp_log10_kappa": math.log10(r["kappa_W_mK"]), "log10_kappa_W_mK": ld["log10_kappa_W_mK"],
                             "theta_D_K": ld["theta_D_K"], "gruneisen": ld["gruneisen"], "min_phonon_freq_meV": ld["min_phonon_freq_meV"],
                             "ok": True, "model": model})  # fmt: skip
            except Exception as exc:
                rows.append({"formula": r["formula"], "exp_kappa_W_mK": r["kappa_W_mK"], "ok": False, "error": str(exc)[:160], "model": model})
        df = pd.DataFrame(rows)
        ok = df[(df["ok"] == True) & df["log10_kappa_W_mK"].notna()]  # noqa: E712
        metrics = {"kappa_vs_experiment": regression_metrics(ok["exp_log10_kappa"], ok["log10_kappa_W_mK"], unit="log10", within=(0.15, 0.3))}
        metrics["kappa_vs_experiment"]["median_ratio"] = round(float(np.median(ok["kappa_W_mK"] / ok["exp_kappa_W_mK"])), 3) if len(ok) else None
        pdf, metrics["phonon_last_peak_vs_dfpt"] = bench_phonon_peak(model, calc, cache_dir, limit or 120, seed)
    meta = {
        "domain": "insulator", "model": model,
        "reference": "room-temperature lattice thermal conductivities (ttp_arena/reference/thermal_conductivity_300K.csv, "
        "rounded literature values); Matbench matbench_phonons (DFPT) for the phonon cutoff",
        "metrics": metrics, "energy": meter.summary(len(df) + len(pdf)),
    }  # fmt: skip
    write_result(df, results_dir(out_dir, "insulator", "bench") / f"{model_tag(model)}.csv", meta)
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
    **_,
) -> pd.DataFrame:
    from pymatgen.core import Structure
    from pymatgen.io.ase import AseAtomsAdaptor

    from ..calculators import model_tag
    from ..heads import HeadSet
    from ..power import GpuEnergyMeter
    from ..relax import Relaxer

    jobs = candidates(Path(cache_dir))
    if max_candidates and max_candidates < len(jobs):
        ctrl = [j for j in jobs if j[2]]
        rest = [j for j in jobs if not j[2]]
        jobs = ctrl + random.Random(seed).sample(rest, max(0, max_candidates - len(ctrl)))
    ref = reference_table().set_index("formula")["kappa_W_mK"].to_dict()
    rows = []
    with GpuEnergyMeter() as meter:
        heads = HeadSet(model, ["band_gap"], device)
        relaxer = Relaxer(heads.calc, model, fmax=0.01, steps=400, cache_path=Path(cache_dir) / f"relax_{model_tag(model)}.jsonl")
        for cid, sd, is_control in tqdm(jobs, desc=f"screen insulator {model}"):
            s = Structure.from_dict(sd)
            rf = s.composition.reduced_formula
            base = {"candidate_id": cid, "domain": "insulator", "is_control": is_control, "formula": rf, "reduced_formula": rf,
                    "elements": elements_of(s), "exp_kappa_W_mK": ref.get(rf, math.nan) if is_control else math.nan}  # fmt: skip
            try:
                rec = relaxer.run(s, relax=True)
                atoms = AseAtomsAdaptor.get_atoms(rec["structure"])
                row = dielectric_row(heads, atoms, model, Path(cache_dir), gruneisen=True)
                rows.append({**base, **row, "ok": bool(rec["ok"]), "converged": rec["converged"], "energy_per_atom_eV": rec["energy_per_atom"],
                             "error": "", "_relaxed": rec["structure"], "_enthalpy": rec["energy"]})  # fmt: skip
            except Exception as exc:
                rows.append({**base, "ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]})
        df = pd.DataFrame(rows)
        k = df.get("log10_kappa_W_mK", pd.Series(math.nan, index=df.index))
        df["_rank"] = k.where(df.get("band_gap_eV", pd.Series(0, index=df.index)) >= 3.5, -9.0)
        df = add_hull(df, relaxer, Path(cache_dir), rank_col="_rank", top=hull_top)
        energy = meter.summary(len(df))
    df = add_novelty(df, Path(cache_dir), prior_art, context="thermal conductivity insulator")
    df["model"] = model
    ctrl = df[df["is_control"] & df["exp_kappa_W_mK"].notna() & (df["ok"] == True)]  # noqa: E712
    meta = {
        "domain": "insulator", "model": model, "n_candidates": int(len(df)),
        "control_log10_kappa_mae": round(float((ctrl["log10_kappa_W_mK"] - np.log10(ctrl["exp_kappa_W_mK"])).abs().mean()), 4) if len(ctrl) else None,
        "heads": heads.meta, "energy": energy,
    }  # fmt: skip
    write_result(df.drop(columns=["_rank"]), results_dir(out_dir, "insulator", "screen") / f"{model_tag(model)}.csv", meta)
    return df


def recheck(row: dict) -> list[str]:
    from ..dielectrics import recheck_kappa

    return recheck_kappa(row)


DOMAIN = Domain(
    name="insulator",
    title="Electrical insulators",
    purpose="Find stable, beryllium-free electrical insulators that also conduct heat well; first target: substrates and "
    "heat spreaders for SiC and GaN power electronics.",
    payoff="Cooler, smaller and more reliable power converters for electric vehicles, data centres and the grid.",
    tasks=[
        Task("generate", "Materials Project pool", "candidate structures", "stable light-element compounds, gap ≥ 2.5 eV", "ttp-arena screen --domain insulator"),
        Task("relax", "structure", "relaxed structure", "converged", "ttp-arena screen --domain insulator"),
        Task("band_gap", "relaxed structure", "PBE-scale gap from each family's head", "≥ 3.5 eV for every model", "ttp-arena screen --domain insulator"),
        Task("phonons", "relaxed structure, ±2 % volume", "ω_max, θ_D, γ, min frequency", "no imaginary modes", "ttp-arena screen --domain insulator"),
        Task("thermal", "θ_D, γ, m̄, V", "Slack κ at 300 K", "κ ≥ 100 W/(m·K), models agree within 0.35 decades", "ttp-arena screen --domain insulator"),
        Task("breakdown", "E_g, ω_max", "intrinsic E_b (Kim law)", "≥ 300 MV/m", "ttp-arena screen --domain insulator"),
        Task("stability", "energy, competing phases", "E above hull", "≤ 50 meV/atom", "ttp-arena screen --domain insulator --hull-top N"),
        Task("bte", "candidate", "κ from DFT + Boltzmann transport (phono3py / ShengBTE)", "independent DFT evidence", "ttp-arena actuate --domain insulator", automated=False),
        Task("verify", "committed CSVs", "Lean certificate + Python re-derivation of κ and E_b", "kernel accepts", "ttp-arena certify --domain insulator"),
        Task("lab", "dense ceramic or single crystal", "κ (laser flash), dielectric strength, resistivity, loss", "lab policy of power-insulator-v1", "ttp-arena certify --lab report.json", automated=False),
    ],
    observables=[
        Observable("band_gap_eV", "eV", "model", "PBE-scale band gap from a head on frozen uMLIP features"),
        Observable("log10_kappa_W_mK", "log10 W/(m·K)", "model", "Slack lattice thermal conductivity at 300 K"),
        Observable("gruneisen", "-", "model", "quasi-harmonic Grüneisen parameter −dlnθ_D/dlnV"),
        Observable("theta_D_K", "K", "model", "Debye temperature from the phonon DOS"),
        Observable("breakdown_field_MV_per_m", "MV/m", "model", "intrinsic breakdown field, Kim–Pilania–Ramprasad law"),
        Observable("e_above_hull_eV_per_atom", "eV/atom", "model", "energy above the model's own hull"),
        Observable("thermal_conductivity_W_mK", "W/(m·K)", "lab", "laser-flash diffusivity × density × heat capacity, 25 °C"),
        Observable("dielectric_strength_kV_per_mm", "kV/mm", "lab", "AC dielectric strength (IEC 60243-1)"),
        Observable("log10_volume_resistivity_ohm_cm", "log10 Ω·cm", "lab", "DC volume resistivity at 25 °C"),
    ],
    reference_data=[
        ReferenceData("Room-temperature thermal conductivities", "experimental", "ttp_arena/reference/thermal_conductivity_300K.csv "
                      "(Slack 1964–1987, Morelli & Slack 2006, Chen et al. 2020, Kang et al. 2017; per-row sources)", "κ benchmark"),  # fmt: skip
        ReferenceData("Matbench matbench_phonons", "dft", "https://matbench.materialsproject.org (Petretto et al., Sci. Data 5, 180065 (2018))", "blind test of the phonon cutoff"),
        ReferenceData("Matbench matbench_mp_gap", "dft", "https://matbench.materialsproject.org", "train + blind test of the gap heads"),
        ReferenceData("Intrinsic breakdown law", "literature", "Kim, Pilania, Ramprasad, Chem. Mater. 28, 1304 (2016)", "E_b from E_g and ω_max"),
    ],
    targets=["power_insulator_v1"],
    benchmark="log10 κ(300 K) MAE against experiment for 19 crystals spanning four decades (2–2200 W/(m·K)); phonon cutoff vs DFPT.",
    models=["mace:medium-mpa-0", "orb:orb_v3_conservative_inf_mpa", "sevenn:7net-mf-ompa/mpa", "chgnet:0.3.0", "mattersim:MatterSim-v1.0.0-5M.pth"],
    model_notes="Thermal conductivity is a phonon property, so the force field matters most: MatterSim was trained across "
    "temperatures and pressures (off-equilibrium configurations), which is what anharmonicity (γ) needs, and CHGNet "
    "adds a charge-informed family. MACE, Orb and SevenNet complete five architecturally distinct families.",
    actuation=["phono3py / ShengBTE thermal-conductivity work order (DFT force constants)", "HSE06 gap",
               "dense-ceramic synthesis + laser-flash and dielectric-strength protocol"],  # fmt: skip
    lab_protocol="Phase purity by XRD; > 97 % dense ceramic (hot-pressed or SPS) or single crystal; thermal diffusivity by "
    "laser flash at 25 °C with measured density and heat capacity; AC dielectric strength (IEC 60243-1) on 0.5 mm discs; "
    "DC volume resistivity (ASTM D257).",
    limitations=[
        "The Slack model is an order-of-magnitude estimate (it ignores optical-phonon scattering details); see the benchmark.",
        "Breakdown fields are intrinsic (Kim law); grain boundaries, pores and impurities lower real dielectric strength.",
        "Polycrystalline ceramics conduct heat worse than single crystals; the lab gate uses dense ceramics.",
        "Candidates are known compounds; the novelty is the predicted thermal and dielectric behaviour.",
    ],
    primary_metric="kappa_vs_experiment.mae_log10",
    run_bench=run_bench,
    run_screen=run_screen,
    recheck=recheck,
)
