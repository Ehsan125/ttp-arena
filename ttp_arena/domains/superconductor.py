"""Superconductor plugin: Tc, pressure, critical field, critical current.

What one GPU and a uMLIP committee CAN decide (and this plugin commits):
  * enthalpy stability at the screening pressure (model-consistent convex hull),
  * dynamical stability (no imaginary phonons on a q-mesh),
  * the phonon energy scale: Debye temperature and the Allen–Dynes ω_log (α²F ∝ F estimate).

What it CANNOT decide, and therefore requires as committed evidence:
  * the electron–phonon coupling λ (DFPT/EPW) → Tc via McMillan–Allen–Dynes,
  * critical field and critical current, which are measured in the lab.

So the funnel is: `sc-phonon-prescreen-v1` (worth an e-ph calculation?) → λ evidence →
`sc-conventional-v1` (Tc ≥ 20 K, Lean-checked gates, Python re-derives Tc) → lab report.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

import pandas as pd
from pymatgen.core import Lattice, Structure
from tqdm import tqdm

from ..phonons import allen_dynes_tc, phonon_properties
from .base import Domain, Observable, ReferenceData, Task
from .common import add_hull, add_novelty, elements_of, results_dir, write_result

# Low-temperature Debye temperatures (K): Kittel, Introduction to Solid State Physics, 8th ed., Table 5.1.
KITTEL_THETA_D = {
    "Li": 344, "Na": 158, "K": 91, "Be": 1440, "Mg": 400, "Ca": 230, "Al": 428, "Si": 645, "Ge": 374,
    "C": 2230, "Ti": 420, "V": 380, "Cr": 630, "Fe": 470, "Ni": 450, "Cu": 343, "Zn": 327, "Nb": 275,
    "Mo": 450, "Pd": 274, "Ag": 225, "Ta": 240, "W": 400, "Pt": 240, "Au": 165, "Pb": 105,
}  # fmt: skip

# Experimental Tc (K) of known superconductors used as CONTROL rows (display and rank checks only;
# never a gate). Approximate literature values; corrections by DOI-backed PR are welcome.
KNOWN_TC = {"MgB2": 39.0, "Nb3Sn": 18.3, "Nb3Ge": 23.2, "Nb3Al": 18.8, "V3Si": 17.1, "NbN": 16.0, "NbC": 11.1, "ZrN": 10.0}


# ----------------------------------------------------------------------------- prototypes
def alb2(m: str, x: str = "B") -> Structure:
    """AlB2 type (P6/mmm), the MgB2 structure."""
    return Structure.from_spacegroup("P6/mmm", Lattice.hexagonal(3.1, 3.5), [m, x], [[0, 0, 0], [1 / 3, 2 / 3, 0.5]])


def rocksalt(m: str, x: str) -> Structure:
    return Structure.from_spacegroup("Fm-3m", Lattice.cubic(4.4), [m, x], [[0, 0, 0], [0.5, 0.5, 0.5]]).get_primitive_structure()


def a15(a_el: str, b_el: str) -> Structure:
    """A15 type A3B (Pm-3n), the Nb3Sn structure: B on 2a, A chains on 6c."""
    return Structure.from_spacegroup("Pm-3n", Lattice.cubic(5.2), [b_el, a_el], [[0, 0, 0], [0.25, 0, 0.5]])


def h3x(x: str) -> Structure:
    """Im-3m XH3, the H3S structure (high pressure only)."""
    return Structure.from_spacegroup("Im-3m", Lattice.cubic(3.1), [x, "H"], [[0, 0, 0], [0, 0.5, 0.5]]).get_primitive_structure()


def candidates(pressure_GPa: float = 0.0) -> list[tuple[str, Structure]]:
    jobs = []
    for m in ["Mg", "Al", "Be", "Li", "Ca", "Sc", "Y", "Ti", "Zr", "Hf", "V", "Nb", "Ta", "Cr", "Mo"]:
        jobs.append((f"AlB2:{m}B2", alb2(m)))
    for m in ["Sc", "Y", "Ti", "Zr", "Hf", "V", "Nb", "Ta", "Mo", "W"]:
        for x in ["C", "N"]:
            jobs.append((f"rocksalt:{m}{x}", rocksalt(m, x)))
    for a in ["Nb", "V", "Ta", "Mo", "Cr"]:
        for b in ["Sn", "Ge", "Si", "Al", "Ga", "In", "Sb", "Ir", "Pt", "Au"]:
            jobs.append((f"A15:{a}3{b}", a15(a, b)))
    if pressure_GPa >= 50:
        for x in ["S", "Se", "P", "Cl", "Br", "Si", "Ge"]:
            jobs.append((f"H3S-type:{x}H3", h3x(x)))
    return jobs


# ----------------------------------------------------------------------------- bench
def run_bench(model: str, out_dir: Path, cache_dir: Path, device: str | None = None, limit: int | None = None, seed: int = 0, **_) -> dict:
    """Phonon calibration: Debye temperature of elemental solids vs experiment (Kittel)."""
    from ase.build import bulk

    from ..calculators import load_calculator, model_tag
    from ..metrics import regression_metrics
    from ..power import GpuEnergyMeter
    from ..surfaces import AtomsRelaxer

    els = sorted(KITTEL_THETA_D)
    if limit and limit < len(els):
        els = sorted(random.Random(seed).sample(els, limit))
    rows = []
    with GpuEnergyMeter() as meter:
        calc = load_calculator(model, device)
        r = AtomsRelaxer(calc, model, Path(cache_dir) / f"atoms_{model_tag(model)}.jsonl", fmax=0.01, steps=500)
        for el in tqdm(els, desc=f"bench superconductor {model}"):
            try:
                a = bulk(el)
                rec = r.run(a, relax_cell=True)
                a.set_cell(rec["cell"], scale_atoms=True)
                ph = phonon_properties(a, calc, model, cache_dir)
                rows.append({"element": el, "exp_theta_D_K": KITTEL_THETA_D[el], **ph, "ok": True, "error": ""})
            except Exception as exc:
                rows.append({"element": el, "exp_theta_D_K": KITTEL_THETA_D[el], "ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]})
    df = pd.DataFrame(rows)
    df["model"] = model
    ok = df[df["ok"] == True]  # noqa: E712
    metrics = {
        "theta_D_vs_experiment": regression_metrics(ok["exp_theta_D_K"], ok["theta_D_K"], unit="K", within=(50, 100)),
        "frac_dynamically_stable": round(float((ok["min_phonon_freq_meV"] >= -0.5).mean()), 4) if len(ok) else None,
    }
    meta = {"domain": "superconductor", "model": model, "reference": "Kittel Table 5.1", "metrics": metrics, "energy": meter.summary(len(df))}
    write_result(df, results_dir(out_dir, "superconductor", "bench") / f"{model_tag(model)}.csv", meta)
    return meta


# ----------------------------------------------------------------------------- screen
def _load_evidence(path: Path | None) -> dict[str, dict]:
    if not path:
        return {}
    ev = pd.read_csv(path)
    need = {"candidate_id", "lambda_ep", "mu_star", "source"}
    if not need <= set(ev.columns):
        raise SystemExit(f"{path} needs columns {sorted(need)}")
    return {r["candidate_id"]: r for r in ev.to_dict(orient="records")}


def run_screen(
    model: str,
    out_dir: Path,
    cache_dir: Path,
    device: str | None = None,
    pressure_GPa: float = 0.0,
    max_candidates: int | None = None,
    seed: int = 0,
    hull_top: int = 30,
    prior_art: bool = True,
    evidence: Path | None = None,
    **_,
) -> pd.DataFrame:
    """Relax every prototype at the screening pressure, compute phonons, then the hull for the best."""
    from ..calculators import load_calculator, model_tag
    from ..power import GpuEnergyMeter
    from ..relax import Relaxer

    jobs = candidates(pressure_GPa)
    if max_candidates and max_candidates < len(jobs):
        controls = [j for j in jobs if j[1].composition.reduced_formula in KNOWN_TC]
        rest = [j for j in jobs if j not in controls]
        jobs = controls + random.Random(seed).sample(rest, max(0, max_candidates - len(controls)))
    lam = _load_evidence(evidence)
    rows = []
    with GpuEnergyMeter() as meter:
        calc = load_calculator(model, device)
        relaxer = Relaxer(calc, model, fmax=0.02, steps=400, pressure_GPa=pressure_GPa,
                          cache_path=Path(cache_dir) / f"relax_{model_tag(model)}.jsonl")  # fmt: skip
        for cid, s in tqdm(jobs, desc=f"screen superconductor {model}"):
            rf = s.composition.reduced_formula
            base = {
                "candidate_id": cid, "domain": "superconductor", "is_control": rf in KNOWN_TC,
                "exp_tc_K": KNOWN_TC.get(rf, math.nan), "formula": rf, "reduced_formula": rf,
                "elements": elements_of(s), "pressure_GPa": pressure_GPa,
            }  # fmt: skip
            try:
                rec = relaxer.run(s, relax=True)
                from pymatgen.io.ase import AseAtomsAdaptor

                ph = phonon_properties(AseAtomsAdaptor.get_atoms(rec["structure"]), calc, model, cache_dir)
                row = {**base, **ph, "ok": bool(rec["ok"]), "converged": rec["converged"], "error": "",
                       "enthalpy_per_atom_eV": rec["enthalpy"] / len(rec["structure"]),
                       "_relaxed": rec["structure"], "_enthalpy": rec["enthalpy"]}  # fmt: skip
                e = lam.get(cid)
                if e is not None:
                    row.update(lambda_ep=float(e["lambda_ep"]), mu_star=float(e["mu_star"]), lambda_source=e["source"])
                    row["tc_allen_dynes_K"] = allen_dynes_tc(row["omega_log_K"], row["lambda_ep"], row["mu_star"])
                rows.append(row)
            except Exception as exc:
                rows.append({**base, "ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]})
        df = pd.DataFrame(rows)
        for c in ("lambda_ep", "mu_star", "tc_allen_dynes_K", "lambda_source"):
            if c not in df:
                df[c] = math.nan
        stable = df["min_phonon_freq_meV"] >= -0.5 if "min_phonon_freq_meV" in df else False
        df["_rank"] = df.get("omega_log_K", 0).where(stable, -1.0) if "omega_log_K" in df else -1.0
        df = add_hull(df, relaxer, Path(cache_dir), rank_col="_rank", top=hull_top)
        energy = meter.summary(len(df))
    df = add_novelty(df, Path(cache_dir), prior_art, context="superconductor")
    df["model"] = model
    ctrl = df[(df["is_control"] == True) & (df["ok"] == True)]  # noqa: E712
    meta = {
        "domain": "superconductor", "model": model, "pressure_GPa": pressure_GPa, "n_candidates": int(len(df)),
        "controls_spearman_omega_log_vs_exp_tc": round(float(ctrl[["omega_log_K", "exp_tc_K"]].corr("spearman").iloc[0, 1]), 3) if len(ctrl) > 2 else None,
        "lambda_evidence_rows": int(df["lambda_ep"].notna().sum()), "energy": energy,
    }  # fmt: skip
    write_result(df.drop(columns=["_rank"]), results_dir(out_dir, "superconductor", "screen") / f"{model_tag(model)}.csv", meta)
    return df


def recheck(row: dict) -> list[str]:
    """Python re-derivation the Lean layer cannot do (exp): Tc must follow from ω_log, λ and μ*."""
    errs = []
    if all(k in row and row[k] == row[k] for k in ("omega_log_K", "lambda_ep", "mu_star", "tc_allen_dynes_K")):
        tc = allen_dynes_tc(float(row["omega_log_K"]), float(row["lambda_ep"]), float(row["mu_star"]))
        if abs(tc - float(row["tc_allen_dynes_K"])) > 1e-3:
            errs.append(f"{row.get('model')}: committed Tc {row['tc_allen_dynes_K']:.4f} K != Allen-Dynes {tc:.4f} K")
    return errs


DOMAIN = Domain(
    name="superconductor",
    title="Superconducting materials",
    purpose="Find conventional superconductors with a high critical temperature at (near-)ambient pressure, "
    "with useful critical field and critical current.",
    payoff="Lossless power lines, cheaper MRI and fusion magnets, and quantum hardware without liquid helium.",
    tasks=[
        Task("generate", "prototype + elements", "candidate structures", "valid, charge-plausible crystals", "ttp-arena screen --domain superconductor"),
        Task("relax", "structure, pressure", "relaxed structure, enthalpy", "relaxation converged", "ttp-arena screen --domain superconductor --pressure-gpa P"),
        Task("phonons", "relaxed structure", "min frequency, θ_D, ω_log", "no imaginary modes", "ttp-arena screen --domain superconductor"),
        Task("stability", "enthalpy, competing phases", "E above hull", "≤ 50 meV/atom", "ttp-arena screen --domain superconductor --hull-top N"),
        Task("coupling", "phonons + electrons (DFPT/EPW)", "λ, μ*", "committed evidence with source", "ttp-arena actuate --domain superconductor (writes the DFT work order)", automated=False),
        Task("tc", "ω_log, λ, μ*", "Allen–Dynes Tc", "≥ 20 K, models agree within 10 K", "ttp-arena screen --domain superconductor --evidence lambda.csv"),
        Task("verify", "committed CSVs", "Lean certificate", "kernel accepts", "ttp-arena certify --domain superconductor"),
        Task("lab", "synthesized sample", "Tc (R=0), shielding, Hc2, Jc", "lab policy of sc-conventional-v1", "ttp-arena certify --lab report.json", automated=False),
    ],
    observables=[
        Observable("e_above_hull_eV_per_atom", "eV/atom", "model", "enthalpy above the model's own hull at the screening pressure"),
        Observable("min_phonon_freq_meV", "meV", "model", "lowest phonon frequency on a 12³ q-mesh; negative = imaginary"),
        Observable("theta_D_K", "K", "model", "Debye temperature from the 2nd moment of the phonon DOS"),
        Observable("omega_log_K", "K", "model", "Allen–Dynes ω_log with α²F ∝ F"),
        Observable("lambda_ep", "-", "evidence", "electron–phonon coupling from DFPT/EPW"),
        Observable("tc_allen_dynes_K", "K", "model+evidence", "McMillan–Allen–Dynes Tc"),
        Observable("tc_zero_resistance_K", "K", "lab", "zero-resistance Tc"),
        Observable("upper_critical_field_T", "T", "lab", "Hc2(0)"),
        Observable("critical_current_A_per_cm2", "A/cm²", "lab", "Jc at the reported field and temperature"),
    ],
    reference_data=[
        ReferenceData("Kittel Debye temperatures", "experimental", "Kittel, Introduction to Solid State Physics, 8th ed., Table 5.1", "phonon calibration (bench)"),
        ReferenceData("Known conventional superconductors", "experimental", "literature Tc of MgB2, A15 and rocksalt compounds", "control rows in every screen"),
        ReferenceData("Materials Project", "dft", "https://materialsproject.org", "competing phases for the hull", needs_key=True),
    ],
    targets=["sc_phonon_prescreen_v1", "sc_conventional_v1"],
    benchmark="Debye temperature of 26 elemental solids vs experiment, plus ω_log-vs-Tc rank agreement on known superconductors in every screen.",
    models=["mace:medium-mpa-0", "orb:orb_v3_conservative_inf_mpa", "sevenn:7net-mf-ompa/mpa"],
    model_notes="Phonons need smooth, conservative force fields: equivariant message-passing uMLIPs (MACE, SevenNet) "
    "and Orb v3 conservative give force constants by finite differences. MatterSim (trained to 1000 GPa) is the "
    "recommended addition for high-pressure hydrides. λ is out of reach of any force field and must come from DFPT/EPW.",
    actuation=["DFPT/EPW electron–phonon work order", "VASP/QE relaxation inputs", "lab synthesis + transport/magnetization protocol"],
    lab_protocol="Phase purity by XRD; four-probe resistivity to zero resistance; ZFC/FC magnetization for Meissner shielding "
    "fraction; Hc2 from R(T,H); Jc from transport or Bean model; all at ≤ 1 GPa.",
    limitations=[
        "uMLIPs give phonons, not electrons: λ (and therefore Tc) needs DFPT/EPW evidence.",
        "ω_log uses α²F ∝ F; real coupling is mode-dependent.",
        "Unconventional (cuprate, nickelate, iron-based) superconductivity is outside the Allen–Dynes model.",
        "Finite-displacement phonons miss anharmonic stabilization (important for hydrides).",
        "Shared blind spot (bench, Dec 2026): MACE, Orb and SevenNet all predict bcc Nb (-4.5 to -4.9 meV) "
        "and V (-1 to -11 meV) dynamically unstable, although both are stable superconductors with soft "
        "phonons. Agreement between these models does not cover this failure: Nb/V-rich candidates "
        "rejected for dynamical stability deserve a DFPT check.",
    ],
    primary_metric="theta_D_vs_experiment.mae_K",
    run_bench=run_bench,
    run_screen=run_screen,
    recheck=recheck,
)
