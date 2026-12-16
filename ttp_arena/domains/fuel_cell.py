"""Fuel-cell plugin: cathode activity, selectivity, stability.

First target: the oxygen-reduction reaction (ORR) at the cathode of proton-exchange-membrane fuel
cells, the step that needs most of a fuel cell's platinum. Candidates are "skin" surfaces: one pure
Pt (or Pd) layer on an L1_2-ordered Pt3M (Pd3M) alloy, the structure behind the most active ORR
catalysts measured on extended surfaces, plus pure metals as controls.

* Activity     – ΔΔG_OH* relative to Pt(111), computed by the SAME model in the same cell, so each
                 model's adsorption bias cancels. Re-derived in Lean from four raw slab energies.
                 The ORR volcano peaks for surfaces that bind OH* somewhat more weakly than Pt.
* Selectivity  – 4e⁻ (water) vs 2e⁻ (H2O2): O–O scission must beat H2O2 release, ΔG_O* ≤ 3.02 eV
                 (H2O2 forms at 3.52 eV vs H2O/H2; 0.5 eV margin). Re-derived in Lean.
* Stability    – the skin must stay on top (segregation energy ≤ 0) and the alloy must be stable
                 against its elements (formation energy ≤ 0).
* Diagnostics  – ΔG_O*, ΔG_OH*, ΔG_OOH* and the 4e⁻ limiting potential U_L (Nørskov 2004 scheme).

Pure metals are control rows in every screen. A DFT or experimental ORR activity reference is NOT
shipped: as for the catalyst domain, the activity benchmark is an open contribution and the
maturity report says so.
"""

from __future__ import annotations

import random
from pathlib import Path

import numpy as np
import pandas as pd
from tqdm import tqdm

from .base import Domain, Observable, ReferenceData, Task
from .common import results_dir, write_result

HOSTS = ["Pt", "Pd"]
SOLUTES = ["Ni", "Co", "Fe", "Cu", "Mn", "Cr", "V", "Ti", "Sc", "Y", "Zr", "Hf", "Zn", "Ga", "Al", "La"]
CONTROLS = ["Pt", "Pd", "Au", "Ag", "Ir", "Rh", "Cu", "Ni"]


def candidates() -> list[tuple[str, str, str | None]]:
    jobs = [(f"{m}(111)", m, None) for m in CONTROLS]
    jobs += [(f"{h}-skin/{h}3{s}(111)", h, s) for h in HOSTS for s in SOLUTES]
    return jobs


# ----------------------------------------------------------------------------- bench
def run_bench(model: str, out_dir: Path, cache_dir: Path, device: str | None = None, limit: int | None = None, seed: int = 0, **_) -> dict:
    """Formation energies of every Pt–M and Pd–M compound on the Materials Project hull vs MP DFT."""
    import json

    from pymatgen.core import Structure
    from pymatgen.io.ase import AseAtomsAdaptor

    from ..calculators import load_calculator, model_tag
    from ..metrics import regression_metrics
    from ..power import GpuEnergyMeter
    from ..surfaces import AtomsRelaxer, elemental_energy_per_atom

    cache = Path(cache_dir) / "mp_pt_pd_alloys.json"
    if not cache.exists():
        from ..mp_data import get_mpr

        docs = []
        with get_mpr() as mpr:
            for h in HOSTS:
                for s in SOLUTES:
                    for d in mpr.materials.summary.search(chemsys=f"{h}-{s}", energy_above_hull=(0, 0.001), nsites=(1, 16),
                                                          fields=["material_id", "formula_pretty", "formation_energy_per_atom", "structure"]):  # fmt: skip
                        d = d if isinstance(d, dict) else d.model_dump()
                        st = d["structure"]
                        docs.append({"material_id": str(d["material_id"]), "formula": d["formula_pretty"],
                                     "mp_formation_eV_per_atom": d["formation_energy_per_atom"],
                                     "structure": st if isinstance(st, dict) else st.as_dict()})  # fmt: skip
        cache.write_text(json.dumps(docs))
    docs = json.loads(cache.read_text())
    if limit and limit < len(docs):
        docs = random.Random(seed).sample(docs, limit)
    rows = []
    with GpuEnergyMeter() as meter:
        calc = load_calculator(model, device)
        r = AtomsRelaxer(calc, model, Path(cache_dir) / f"atoms_{model_tag(model)}.jsonl")
        mu: dict[str, float] = {}
        for d in tqdm(docs, desc=f"bench fuel_cell {model}"):
            try:
                atoms = AseAtomsAdaptor.get_atoms(Structure.from_dict(d["structure"]))
                rec = r.run(atoms, relax_cell=True)
                syms = atoms.get_chemical_symbols()
                for el in set(syms):
                    mu.setdefault(el, elemental_energy_per_atom(r, el))
                ef = (rec["energy"] - sum(mu[el] for el in syms)) / len(syms)
                rows.append({**{k: d[k] for k in ("material_id", "formula", "mp_formation_eV_per_atom")}, "formation_eV_per_atom": ef,
                             "ok": True, "model": model})  # fmt: skip
            except Exception as exc:
                rows.append({**{k: d[k] for k in ("material_id", "formula", "mp_formation_eV_per_atom")}, "ok": False, "error": str(exc)[:160], "model": model})
    df = pd.DataFrame(rows)
    ok = df[df["ok"] == True]  # noqa: E712
    metrics = {"formation_energy_vs_mp": regression_metrics(ok["mp_formation_eV_per_atom"], ok["formation_eV_per_atom"], unit="eV_per_atom", within=(0.05, 0.1))}
    meta = {"domain": "fuel_cell", "model": model,
            "reference": "Materials Project GGA formation energies of every Pt-M and Pd-M compound on the convex hull (<= 16 sites)",
            "note": "ORR activity (ddG_OH*) has no shipped reference yet; see docs/MATURITY.md.",
            "metrics": metrics, "energy": meter.summary(len(df))}  # fmt: skip
    write_result(df, results_dir(out_dir, "fuel_cell", "bench") / f"{model_tag(model)}.csv", meta)
    return meta


# ----------------------------------------------------------------------------- screen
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
    from ..surfaces import AtomsRelaxer, orr_descriptors

    jobs = candidates()
    if max_candidates and max_candidates < len(jobs):
        ctrl = [j for j in jobs if j[2] is None]
        rest = [j for j in jobs if j[2] is not None]
        jobs = ctrl + random.Random(seed).sample(rest, max(0, max_candidates - len(ctrl)))
    rows = []
    with GpuEnergyMeter() as meter:
        calc = load_calculator(model, device)
        r = AtomsRelaxer(calc, model, Path(cache_dir) / f"atoms_{model_tag(model)}.jsonl")
        for cid, host, sol in tqdm(jobs, desc=f"screen fuel_cell {model}"):
            els = sorted({host} | ({sol} if sol else set()))
            formula = f"{host}3{sol}" if sol else host
            base = {"candidate_id": cid, "domain": "fuel_cell", "is_control": sol is None, "host": host, "solute": sol or "",
                    "formula": formula, "reduced_formula": formula, "elements": "-".join(els)}  # fmt: skip
            try:
                rows.append({**base, **orr_descriptors(r, host, sol), "ok": True, "error": ""})
            except Exception as exc:
                rows.append({**base, "ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]})
        energy = meter.summary(len(rows))
    df = pd.DataFrame(rows)
    if prior_art:
        from ..prior_art import prior_art_counts

        q = {cid: f"{h}3{s} oxygen reduction" if s else f"{h}(111) oxygen reduction" for cid, h, s in jobs}
        counts = prior_art_counts(sorted(set(q.values())), Path(cache_dir), "fuel cell cathode")
        df["openalex_hits"] = df["candidate_id"].map(lambda c: counts.get(q.get(c)))
    df["model"] = model
    ctrl = df[df["is_control"] & (df["ok"] == True)]  # noqa: E712
    meta = {"domain": "fuel_cell", "model": model, "n_candidates": int(len(df)),
            "controls_limiting_potential_V": {r["host"]: round(r["limiting_potential_V"], 3) for r in ctrl.to_dict(orient="records")},
            "controls_ddG_OH_vs_Pt_eV": {r["host"]: round(r["ddG_OH_vs_Pt_eV"], 3) for r in ctrl.to_dict(orient="records")},
            "energy": energy}  # fmt: skip
    write_result(df, results_dir(out_dir, "fuel_cell", "screen") / f"{model_tag(model)}.csv", meta)
    return df


def recheck(row: dict) -> list[str]:
    """U_L is a minimum over four steps (not linear): Python re-derives it from the raw energies.

    Also refuses candidates outside the models' validated domain: a GGA+U metal under O-containing
    adsorbates (see `MP_PLUS_U_ELEMENTS`; the Mamun O*/OH* benchmarks measure errors of several eV)."""
    from ..chemistry import MP_PLUS_U_ELEMENTS
    from ..surfaces import orr_free_energies

    if row.get("solute") in MP_PLUS_U_ELEMENTS:
        return [f"{row.get('model')}: solute {row['solute']} is a GGA+U element; MP-trained potentials are not valid for O/OH on it "
                "(benchmarks mamun2019-o-v1, mamun2019-oh-v1)"]
    keys = ("e_slab_eV", "e_H2O_eV", "e_H2_eV", "e_slab_O_eV", "e_slab_OH_eV", "e_slab_OOH_eV", "limiting_potential_V")
    if not all(k in row and row[k] == row[k] for k in keys):
        return []
    ul = orr_free_energies(row)["limiting_potential_V"]
    if abs(ul - float(row["limiting_potential_V"])) > 1e-6:
        return [f"{row.get('model')}: committed U_L {row['limiting_potential_V']:.5f} != re-derived {ul:.5f} V"]
    return []


DOMAIN = Domain(
    name="fuel_cell",
    title="Fuel-cell electrocatalysts",
    purpose="Find oxygen-reduction cathode catalysts that are more active than platinum per platinum atom, selective "
    "for water and stable in acid; first target: Pt- and Pd-skin alloys for proton-exchange-membrane fuel cells.",
    payoff="Less platinum per fuel-cell vehicle and stationary stack: cheaper clean power from hydrogen.",
    tasks=[
        Task("generate", "host, solute", "L1_2 alloy, 2x2x4 skin slab", "valid slab, no solute nearest neighbours", "ttp-arena screen --domain fuel_cell"),
        Task("alloy", "host, solute", "lattice constant, formation energy", "≤ 0 eV/atom", "ttp-arena screen --domain fuel_cell"),
        Task("activity", "skin slab, Pt(111), O/OH/OOH", "ΔΔG_OH* vs Pt, ΔG_O*, ΔG_OOH*, U_L", "0.05 ≤ ΔΔG_OH* ≤ 0.30 eV for every model", "ttp-arena screen --domain fuel_cell"),
        Task("selectivity", "ΔG_O*", "O–O scission vs H2O2 release", "ΔG_O* ≤ 3.02 eV", "ttp-arena screen --domain fuel_cell"),
        Task("stability", "skin vs segregated slab", "segregation energy", "≤ 0 eV", "ttp-arena screen --domain fuel_cell"),
        Task("bench", "Pt–M, Pd–M compounds", "formation energies", "vs Materials Project DFT", "ttp-arena bench --domain fuel_cell"),
        Task("dft", "candidate", "RPBE/BEEF-vdW adsorption energies, solvation", "independent DFT evidence", "ttp-arena actuate --domain fuel_cell", automated=False),
        Task("verify", "committed CSVs", "Lean certificate (ΔΔG_OH* and ΔG_O* re-derived by the kernel)", "kernel accepts", "ttp-arena certify --domain fuel_cell"),
        Task("lab", "catalyst on carbon, RDE/RRDE and MEA", "mass and specific activity, durability, H2O2 yield", "lab policy of orr-pt-alloy-v1", "ttp-arena certify --lab report.json", automated=False),
    ],
    observables=[
        Observable("ddG_OH_vs_Pt_eV", "eV", "model", "OH* binding relative to Pt(111) with the same model"),
        Observable("dG_O_eV", "eV", "model", "O* adsorption free energy vs H2O/H2"),
        Observable("dG_OOH_eV", "eV", "model", "OOH* adsorption free energy vs H2O/H2"),
        Observable("limiting_potential_V", "V", "model", "4e⁻ ORR limiting potential (computational hydrogen electrode)"),
        Observable("skin_segregation_eV", "eV", "model", "E(skin) − E(solute swapped into the top layer)"),
        Observable("formation_energy_eV_per_atom", "eV/atom", "model", "L1_2 alloy vs elemental ground states"),
        Observable("mass_activity_A_per_mg_PGM", "A/mg", "lab", "at 0.9 V_iR-free, RDE or MEA"),
        Observable("mass_activity_loss_30k_cycles", "-", "lab", "fractional loss after 30,000 cycles 0.6–0.95 V"),
    ],
    reference_data=[
        ReferenceData("Materials Project Pt–M and Pd–M compounds", "dft", "https://materialsproject.org, CC BY 4.0", "formation-energy bench", needs_key=True),
        ReferenceData("Pure-metal controls", "literature", "every screen includes Pt, Pd, Au, Ag, Ir, Rh, Cu, Ni (111)", "activity scale of each model (Pt is the reference)"),
        ReferenceData("ORR thermodynamics", "literature", "Nørskov et al., J. Phys. Chem. B 108, 17886 (2004)", "free-energy corrections and the 4e⁻ scheme"),
    ],
    targets=["orr_pt_alloy_v1"],
    benchmark="Formation energies of Pt–M and Pd–M compounds vs DFT; ORR activity calibration against DFT/experiment is an open contribution.",
    models=["mace:medium-mpa-0", "orb:orb_v3_conservative_inf_mpa", "sevenn:7net-mf-ompa/mpa", "chgnet:0.3.0", "mattersim:MatterSim-v1.0.0-5M.pth"],
    model_notes="Adsorbates on alloy surfaces need force fields trained beyond bulk equilibrium: Orb v3 and SevenNet-MF "
    "include OMat24, MatterSim samples off-equilibrium structures over wide temperatures and pressures, MACE-MPA-0 adds "
    "Alexandria, and CHGNet adds charge information. Activity is relative to Pt with the same model, so a model's "
    "systematic O/OH bias cancels. FAIR's UMA (task 'oc20', trained on Open Catalyst) is the recommended "
    "catalysis-specialised addition: --model uma:uma-s-1p1/oc20.",
    actuation=["slab + adsorbate DFT work order (VASP inputs, RPBE/BEEF-vdW)", "catalyst synthesis + RDE/MEA protocol"],
    lab_protocol="Carbon-supported nanoparticles with Pt-skin formed by acid leaching and annealing (XRD, STEM-EDS line scans); "
    "thin-film RDE in O2-saturated 0.1 M HClO4 at 1600 rpm, 20 mV/s, iR-corrected; mass and specific activity at 0.9 V; "
    "RRDE H2O2 yield at 0.6 V; accelerated stress test 30,000 square-wave cycles 0.6–0.95 V; MEA confirmation.",
    limitations=[
        "uMLIPs are trained mostly on bulk data; absolute O/OH/OOH energies are biased (see the controls), so the activity gate is relative to Pt.",
        "No solvent, field or coverage effects; free-energy corrections from Nørskov et al. (2004).",
        "Skins are modelled on ordered L1_2 alloys; real catalysts are nanoparticles with steps and strain.",
        "MP-trained potentials fail for O-containing adsorbates near GGA+U metals (Co, Cr, Fe, Mn, Mo, Ni, V, W): several eV of "
        "error on the Mamun O*/OH* benchmarks. Pt3Ni/Pt3Co-type candidates are therefore refused by the recheck until a model "
        "trained on surface data (e.g. OC20-type) is added.",
        "Activity and selectivity are calibrated against DFT (BEEF-vdW) OH* and O* adsorption energies of Mamun et al. (2019), "
        "benchmarks mamun2019-oh-v1 / mamun2019-o-v1: single points on DFT geometries, not measured ORR activities.",
    ],
    coverage_needs=["activity", "selectivity"],
    primary_metric="formation_energy_vs_mp.mae_eV_per_atom",
    run_bench=run_bench,
    run_screen=run_screen,
    recheck=recheck,
)
