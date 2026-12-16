"""Capacitor plugin: permittivity, breakdown field, energy density, stability.

First target: linear dielectrics for high-energy-density, high-temperature capacitors (film and
multilayer ceramic capacitors in electric-vehicle inverters, grid power electronics and pulsed power).

Neural layer, per model family (all on ONE frozen backbone, ``ttp_arena.heads.HeadSet``):

* band gap          head trained on Matbench ``matbench_mp_gap``      (leakage, high-temperature use)
* refractive index  head trained on Matbench ``matbench_dielectric``  (ε∞ = n², the electronic part)
* permittivity      head trained on Materials Project DFPT ε_total    (electronic + ionic, log10)

and the same backbone as a force field: relaxation, model-consistent hull and finite-displacement
phonons (dynamical stability and the phonon cutoff ω_max). The intrinsic breakdown field follows
from E_g and ω_max (Kim–Pilania–Ramprasad law) and the stored energy from U = ½ ε0 ε_r E_b².
Each family is an independent predictor of every quantity, so a claim needs families that agree.

Discovery space: stable oxides, nitrides and fluorides from Materials Project that have NO DFPT
permittivity in the database (their ε is genuinely unknown, and they were never seen by the
permittivity head), sampled reproducibly; well-known dielectrics are controls in every screen.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

import numpy as np
import pandas as pd
from tqdm import tqdm

from .base import Domain, Observable, ReferenceData, Task
from .common import add_hull, add_novelty, elements_of, mp_ground_states, mp_pool, results_dir, write_result

CONTROLS = ["Al2O3", "HfO2", "ZrO2", "MgO", "SiO2", "AlN", "BN", "TiO2", "SrTiO3", "BaTiO3", "CaF2", "LiF", "ZnO", "Y2O3"]
ANIONS = {"O", "N", "F"}
EXCLUDE = {"Tc", "Pm", "Po", "At", "Rn", "Fr", "Ra", "Ac", "Th", "Pa", "U", "Np", "Pu", "Cd", "Hg", "Tl", "Pb", "As", "Be"}


def pool(cache_dir: Path, n: int = 60, seed: int = 0) -> list[dict]:
    from ..heads import load_mp_dielectric

    seen = set(load_mp_dielectric(cache_dir)[0])  # materials with a DFPT permittivity (the head's training data)

    def keep(d):
        els = {str(e) for e in d["elements"]}
        return bool(els & ANIONS) and not (els & EXCLUDE)

    q = {"band_gap": (2.5, None), "energy_above_hull": (0, 0.02), "nsites": (2, 10), "num_elements": (2, 3), "is_metal": False}
    return mp_pool("capacitor_v1", cache_dir, q, keep, n, seed, exclude_ids=seen)


def candidates(cache_dir: Path) -> list[tuple[str, dict, bool]]:
    """(candidate_id, structure dict, is_control)."""
    ctrl = mp_ground_states(CONTROLS, cache_dir)
    jobs = [(f"{d['material_id']}:{f}", d["structure"], True) for f, d in ctrl.items()]
    jobs += [(f"{d['material_id']}:{d['formula']}", d["structure"], False) for d in pool(cache_dir)]
    return jobs


def dielectric_row(heads, atoms, model: str, cache_dir: Path, gruneisen: bool = False) -> dict:
    """Every model output the capacitor and insulator targets need, from ONE family."""
    from ..dielectrics import breakdown_field_MV_per_m, energy_density_J_per_cm3, lattice_dynamics

    row = heads.predict_atoms(atoms)
    row.update(lattice_dynamics(atoms, heads.calc, model, cache_dir, gruneisen=gruneisen))
    row["breakdown_field_MV_per_m"] = breakdown_field_MV_per_m(row["band_gap_eV"], row["omega_max_THz"], atoms.get_chemical_symbols())
    if "log10_eps_r" in row:
        row["eps_r"] = 10 ** row["log10_eps_r"]
        row["energy_density_J_per_cm3"] = energy_density_J_per_cm3(row["eps_r"], row["breakdown_field_MV_per_m"])
    if "refractive_index" in row:
        row["eps_inf"] = row["refractive_index"] ** 2
    return row


# ----------------------------------------------------------------------------- bench
def bench_phonon_peak(model: str, calc, cache_dir: Path, limit: int | None = 120, seed: int = 0, max_atoms: int = 8) -> tuple[pd.DataFrame, dict]:
    """Highest phonon-DOS peak vs DFPT (Matbench ``matbench_phonons``, fold-0 test set, small cells)."""
    from pymatgen.core import Structure
    from pymatgen.io.ase import AseAtomsAdaptor

    from ..calculators import model_tag
    from ..dielectrics import lattice_dynamics
    from ..heads import load_matbench, matbench_folds
    from ..metrics import regression_metrics
    from ..relax import Relaxer

    ids, structures, y = load_matbench("matbench_phonons", cache_dir)
    test = [i for i in np.sort(matbench_folds(len(ids))[0]) if len(structures[i]["sites"]) <= max_atoms]
    if limit and limit < len(test):
        test = sorted(random.Random(seed).sample(test, limit))
    relaxer = Relaxer(calc, model, fmax=0.01, steps=400, cache_path=Path(cache_dir) / f"relax_{model_tag(model)}.jsonl")
    rows = []
    for i in tqdm(test, desc=f"phonon peaks {model}"):
        try:
            rec = relaxer.run(Structure.from_dict(structures[i]), relax=True)
            ld = lattice_dynamics(AseAtomsAdaptor.get_atoms(rec["structure"]), calc, model, cache_dir)
            rows.append({"mbid": ids[i], "dfpt_last_peak_cm1": y[i], "last_dos_peak_cm1": ld["last_dos_peak_cm1"],
                         "min_phonon_freq_meV": ld["min_phonon_freq_meV"], "ok": True, "model": model})  # fmt: skip
        except Exception as exc:
            rows.append({"mbid": ids[i], "dfpt_last_peak_cm1": y[i], "ok": False, "error": str(exc)[:160], "model": model})
    df = pd.DataFrame(rows)
    ok = df[df["ok"] == True]  # noqa: E712
    return df, regression_metrics(ok["dfpt_last_peak_cm1"], ok["last_dos_peak_cm1"], unit="cm1", within=(25.0, 50.0))


def head_test_metrics(model: str, prop: str, cache_dir: Path, device: str | None) -> dict:
    """Score a shipped head on its held-out fold-0 test set (never used for training)."""
    from ..calculators import model_tag
    from ..heads import PROPERTIES, featurize, head_path, load_dataset, matbench_folds, predict_matrix
    from ..metrics import regression_metrics

    cfg = PROPERTIES[prop]
    ids, structures, y = load_dataset(cfg["dataset"], cache_dir)
    test = np.sort(matbench_folds(len(ids))[0])
    X = featurize(model, [structures[i] for i in test], [ids[i] for i in test],
                  Path(cache_dir) / "features" / f"{model_tag(model)}__{cfg['dataset']}.npz", device)  # fmt: skip
    pred = predict_matrix(head_path(model, prop), X)
    return regression_metrics(y[test], pred, unit=cfg["unit"], within=cfg["within"])


def run_bench(model: str, out_dir: Path, cache_dir: Path, device: str | None = None, limit: int | None = None, seed: int = 0, **_) -> dict:
    from ..calculators import load_calculator, model_tag
    from ..power import GpuEnergyMeter

    with GpuEnergyMeter() as meter:
        metrics = {
            "refractive_index_vs_dfpt": head_test_metrics(model, "refractive_index", cache_dir, device),
            "log10_permittivity_vs_dfpt": head_test_metrics(model, "permittivity", cache_dir, device),
        }
        df, metrics["phonon_last_peak_vs_dfpt"] = bench_phonon_peak(model, load_calculator(model, device), cache_dir, limit or 120, seed)
    meta = {
        "domain": "capacitor", "model": model,
        "reference": "Matbench matbench_dielectric and Materials Project DFPT permittivities (fold-0 test sets, never trained on); "
        "Matbench matbench_phonons (DFPT last phonon-DOS peak, fold-0 test set, cells <= 8 atoms)",
        "metrics": metrics, "energy": meter.summary(len(df)),
    }  # fmt: skip
    write_result(df, results_dir(out_dir, "capacitor", "bench") / f"{model_tag(model)}.csv", meta)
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
    rows = []
    with GpuEnergyMeter() as meter:
        heads = HeadSet(model, ["band_gap", "refractive_index", "permittivity"], device)
        relaxer = Relaxer(heads.calc, model, fmax=0.01, steps=400, cache_path=Path(cache_dir) / f"relax_{model_tag(model)}.jsonl")
        for cid, sd, is_control in tqdm(jobs, desc=f"screen capacitor {model}"):
            s = Structure.from_dict(sd)
            rf = s.composition.reduced_formula
            base = {"candidate_id": cid, "domain": "capacitor", "is_control": is_control, "formula": rf, "reduced_formula": rf,
                    "elements": elements_of(s), "mp_id": cid.split(":")[0]}  # fmt: skip
            try:
                rec = relaxer.run(s, relax=True)
                atoms = AseAtomsAdaptor.get_atoms(rec["structure"])
                row = dielectric_row(heads, atoms, model, Path(cache_dir))
                rows.append({**base, **row, "ok": bool(rec["ok"]), "converged": rec["converged"], "energy_per_atom_eV": rec["energy_per_atom"],
                             "error": "", "_relaxed": rec["structure"], "_enthalpy": rec["energy"]})  # fmt: skip
            except Exception as exc:
                rows.append({**base, "ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]})
        df = pd.DataFrame(rows)
        u = df.get("energy_density_J_per_cm3", pd.Series(math.nan, index=df.index))
        df["_rank"] = u.where(df.get("band_gap_eV", pd.Series(0, index=df.index)) >= 3.0, -1.0)
        df = add_hull(df, relaxer, Path(cache_dir), rank_col="_rank", top=hull_top)
        energy = meter.summary(len(df))
    try:
        from ..heads import load_mp_dielectric

        ids, _, y = load_mp_dielectric(Path(cache_dir))
        ref = dict(zip(ids, y))
        df["mp_log10_eps_r"] = df["mp_id"].map(ref)
    except BaseException as exc:
        if isinstance(exc, KeyboardInterrupt):
            raise
        df["mp_log10_eps_r"] = math.nan
    df = add_novelty(df, Path(cache_dir), prior_art, context="dielectric capacitor")
    df["model"] = model
    ctrl = df[df["is_control"] & df["mp_log10_eps_r"].notna() & (df["ok"] == True)]  # noqa: E712
    meta = {
        "domain": "capacitor", "model": model, "n_candidates": int(len(df)),
        "control_log10_eps_mae": round(float((ctrl["log10_eps_r"] - ctrl["mp_log10_eps_r"]).abs().mean()), 4) if len(ctrl) else None,
        "heads": heads.meta, "energy": energy,
    }  # fmt: skip
    write_result(df.drop(columns=["_rank"]), results_dir(out_dir, "capacitor", "screen") / f"{model_tag(model)}.csv", meta)
    return df


def recheck(row: dict) -> list[str]:
    from ..dielectrics import recheck_breakdown_and_energy

    return recheck_breakdown_and_energy(row)


DOMAIN = Domain(
    name="capacitor",
    title="Dielectric capacitors",
    purpose="Find stable, wide-gap, high-permittivity linear dielectrics that store more energy per volume at high "
    "field and temperature; first target: high-energy-density capacitor dielectrics.",
    payoff="Smaller, cooler, longer-lived capacitors for electric-vehicle inverters, renewable-energy converters and "
    "pulsed power, without lead-based ceramics.",
    tasks=[
        Task("generate", "Materials Project pool", "candidate structures", "stable oxides/nitrides/fluorides with no known DFPT ε", "ttp-arena screen --domain capacitor"),
        Task("relax", "structure", "relaxed structure", "converged", "ttp-arena screen --domain capacitor"),
        Task("band_gap", "relaxed structure", "PBE-scale gap from each family's head", "≥ 3.0 eV for every model", "ttp-arena screen --domain capacitor"),
        Task("permittivity", "relaxed structure", "ε_total (log10) and n from each family's heads", "ε_r ≥ 15, heads agree", "ttp-arena screen --domain capacitor"),
        Task("phonons", "relaxed structure", "min frequency, ω_max", "no imaginary modes", "ttp-arena screen --domain capacitor"),
        Task("breakdown", "E_g, ω_max", "intrinsic E_b (Kim law), U = ½ε0εrE_b²", "E_b ≥ 400 MV/m, U ≥ 15 J/cm³", "ttp-arena screen --domain capacitor"),
        Task("stability", "energy, competing phases", "E above hull", "≤ 50 meV/atom", "ttp-arena screen --domain capacitor --hull-top N"),
        Task("dfpt", "candidate", "DFPT ε_total, Born charges, HSE gap", "independent DFT evidence", "ttp-arena actuate --domain capacitor", automated=False),
        Task("verify", "committed CSVs", "Lean certificate + Python re-derivation of E_b and U", "kernel accepts", "ttp-arena certify --domain capacitor"),
        Task("lab", "dense ceramic or thin film", "ε_r, loss, breakdown strength, energy density, efficiency", "lab policy of dielectric-capacitor-v1", "ttp-arena certify --lab report.json", automated=False),
    ],
    observables=[
        Observable("band_gap_eV", "eV", "model", "PBE-scale band gap from a head on frozen uMLIP features"),
        Observable("log10_eps_r", "log10", "model", "static relative permittivity (electronic + ionic) from a head"),
        Observable("refractive_index", "-", "model", "refractive index n; ε∞ = n² (electronic lower bound of ε_r)"),
        Observable("omega_max_THz", "THz", "model", "phonon cutoff frequency from finite-displacement phonons"),
        Observable("breakdown_field_MV_per_m", "MV/m", "model", "intrinsic breakdown field, Kim–Pilania–Ramprasad law"),
        Observable("energy_density_J_per_cm3", "J/cm³", "model", "U = ½ ε0 ε_r E_b² (intrinsic upper bound)"),
        Observable("e_above_hull_eV_per_atom", "eV/atom", "model", "energy above the model's own hull"),
        Observable("relative_permittivity_1kHz", "-", "lab", "ε_r of a dense sample at 1 kHz, 25 °C"),
        Observable("breakdown_strength_MV_per_m", "MV/m", "lab", "Weibull characteristic breakdown strength"),
        Observable("discharged_energy_density_J_per_cm3", "J/cm³", "lab", "from unipolar D–E loops"),
    ],
    reference_data=[
        ReferenceData("Matbench matbench_dielectric", "dft", "https://matbench.materialsproject.org (Petousis et al., Sci. Data 4, 160134 (2017))", "train + blind test of the refractive-index heads"),
        ReferenceData("Materials Project DFPT permittivities", "dft", "https://materialsproject.org (Petousis et al. 2017), CC BY 4.0", "train + blind test of the permittivity heads; control rows", needs_key=True),
        ReferenceData("Matbench matbench_phonons", "dft", "https://matbench.materialsproject.org (Petretto et al., Sci. Data 5, 180065 (2018))", "blind test of the phonon cutoff (last DOS peak)"),
        ReferenceData("Intrinsic breakdown law", "literature", "Kim, Pilania, Ramprasad, Chem. Mater. 28, 1304 (2016)", "E_b from E_g and ω_max"),
    ],
    targets=["dielectric_capacitor_v1"],
    benchmark="Refractive-index MAE on the held-out Matbench dielectric fold 0; log10 ε MAE on held-out MP DFPT data; "
    "phonon cutoff vs DFPT (Matbench phonons).",
    models=["mace:medium-mpa-0", "orb:orb_v3_conservative_inf_mpa", "sevenn:7net-mf-ompa/mpa", "chgnet:0.3.0", "mattersim:MatterSim-v1.0.0-5M.pth"],
    model_notes="Dielectric response is a property the force fields do not output, so each family carries its own "
    "permittivity, refractive-index and band-gap heads trained on its frozen features (transfer learning). CHGNet's "
    "charge-informed (magnetic-moment) training and MatterSim's finite-temperature/pressure training add two "
    "families with different data and architectures to MACE, Orb and SevenNet. Phonons come from each backbone.",
    actuation=["DFPT permittivity + Born charges work order (VASP LEPSILON / Quantum ESPRESSO ph.x)", "HSE06 gap",
               "ceramic or thin-film synthesis + dielectric test protocol"],  # fmt: skip
    lab_protocol="Phase purity by XRD; dense pellet (> 95 % density) or sputtered film with sputtered electrodes; ε_r and "
    "tan δ at 1 kHz and 25 °C (LCR meter); breakdown strength from ≥ 15 samples (two-parameter Weibull); discharged "
    "energy density and efficiency from unipolar D–E loops at 10 Hz.",
    limitations=[
        "Breakdown fields are intrinsic (Kim law): defects, electrodes and thickness lower real breakdown strengths by 2–10x.",
        "The permittivity head learns DFPT ε_total; ferroelectric and strongly anharmonic materials are outside its reach.",
        "Dielectric loss and its temperature dependence are not predicted; they are lab gates.",
        "Candidates are known compounds whose permittivity was never computed; the novelty is the property, not the crystal.",
    ],
    primary_metric="refractive_index_vs_dfpt.mae_n",
    run_bench=run_bench,
    run_screen=run_screen,
    recheck=recheck,
)
