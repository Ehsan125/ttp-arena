"""Build the built-in benchmark folders (ttp_arena/benchmark_data/) from their primary sources.

Deterministic: the same sources give byte-identical reference files, so anyone can re-derive a
locked benchmark and compare its SHA-256 with benchmark_data/LOCK.json.

    python scripts/build_benchmarks.py            # every benchmark whose sources are available
    python scripts/build_benchmarks.py --only kappa_300k_exp_v1

Sources: Matbench v0.1 (Dunn et al., npj Comput. Mater. 6, 138 (2020); data from the Materials Project,
CC BY 4.0), Materials Project DFPT dielectric data (Petousis et al., Sci. Data 4, 160134 (2017)), Materials
Project Pt-M / Pd-M compounds, room-temperature thermal conductivities (per-row sources), and the CatBench
collection of Mamun et al. (2019) adsorption energies (Zenodo 10.5281/zenodo.20814633, CC BY 4.0).
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "ttp_arena" / "benchmark_data"
CACHE = ROOT / ".cache"


def write(name: str, meta: dict, ref: pd.DataFrame, extra: dict | None = None) -> None:
    d = OUT / name
    d.mkdir(parents=True, exist_ok=True)
    ref.to_csv(d / "reference.csv", index=False, float_format="%.6f", lineterminator="\n")
    (d / "benchmark.json").write_text(json.dumps({"name": name.replace("_", "-"), "version": 1, **meta}, indent=2) + "\n")
    for fname, payload in (extra or {}).items():
        with gzip.GzipFile(d / fname, "wb", mtime=0) as fh:  # mtime=0: byte-identical rebuilds
            fh.write(json.dumps(payload, sort_keys=True).encode())
    print(f"{name}: {len(ref)} rows")


def matbench_fold0(task: str):
    from ttp_arena.heads import load_dataset, matbench_folds

    ids, structures, y = load_dataset(task, CACHE)
    test = np.sort(matbench_folds(len(ids))[0])
    return ids, structures, y, test


def build_matbench_gap():
    ids, _, y, test = matbench_fold0("matbench_mp_gap")
    ref = pd.DataFrame({"id": [ids[i] for i in test], "value": y[test]})
    write("matbench_mp_gap_v1", {
        "domain": "semiconductor", "quantity": "band_gap_eV", "unit": "eV", "kind": "dft",
        "source": "Matbench matbench_mp_gap fold-0 test set (Dunn et al., npj Comput. Mater. 6, 138 (2020), doi:10.1038/s41524-020-00406-3)",
        "license": "CC BY 4.0 (Materials Project data)", "evaluator": "head:band_gap", "covers": ["band_gap"],
        "description": "PBE band gaps of 21,223 Materials Project crystals held out from every head's training (official Matbench "
        "5-fold split, seed 18012019, fold 0). Used by the semiconductor, capacitor and insulator domains.",
    }, ref)  # fmt: skip


def build_matbench_dielectric():
    ids, _, y, test = matbench_fold0("matbench_dielectric")
    write("matbench_dielectric_v1", {
        "domain": "capacitor", "quantity": "refractive_index", "unit": "n", "kind": "dft",
        "source": "Matbench matbench_dielectric fold-0 test set (DFPT, Petousis et al., Sci. Data 4, 160134 (2017), doi:10.1038/sdata.2016.134)",
        "license": "CC BY 4.0 (Materials Project data)", "evaluator": "head:refractive_index", "covers": ["permittivity"],
        "description": "DFPT refractive indices of 953 crystals held out from training (Matbench fold 0).",
    }, pd.DataFrame({"id": [ids[i] for i in test], "value": y[test]}))  # fmt: skip


def build_mp_permittivity():
    ids, _, y, test = matbench_fold0("mp_dielectric")
    write("mp_dfpt_permittivity_v1", {
        "domain": "capacitor", "quantity": "log10_eps_r", "unit": "log10", "kind": "dft",
        "source": "Materials Project DFPT dielectric tensors, eps_total = eps_inf + eps_ionic (Petousis et al., Sci. Data 4, 160134 (2017))",
        "license": "CC BY 4.0 (Materials Project data)", "evaluator": "head:permittivity", "covers": ["permittivity"],
        "description": "log10 of the static permittivity of 1,457 Materials Project crystals held out from training (Matbench-style "
        "fold 0 of the 7,281 entries with 1 <= eps_total <= 300). Inputs need a free MP API key once.",
    }, pd.DataFrame({"id": [ids[i] for i in test], "value": y[test]}))  # fmt: skip


def build_matbench_phonons(max_atoms: int = 8):
    ids, structures, y, test = matbench_fold0("matbench_phonons")
    keep = [i for i in test if len(structures[i]["sites"]) <= max_atoms]
    write("matbench_phonons_v1", {
        "domain": "insulator", "quantity": "last_dos_peak_cm1", "unit": "cm^-1", "kind": "dft",
        "source": "Matbench matbench_phonons fold-0 test set, cells <= 8 atoms (DFPT, Petretto et al., Sci. Data 5, 180065 (2018), "
        "doi:10.1038/sdata.2018.65)", "license": "CC BY 4.0", "evaluator": "phonon_last_peak", "covers": ["phonons"],
        "description": f"Highest phonon-DOS peak of {len(keep)} crystals from DFPT; the model relaxes the structure and computes "
        "finite-displacement phonons. Benchmarks the phonon cutoff used by the breakdown-field and thermal models.",
    }, pd.DataFrame({"id": [ids[i] for i in keep], "value": y[keep]}))  # fmt: skip


def build_kappa():
    from ttp_arena.domains.insulator import reference_table

    t = reference_table()
    ref = pd.DataFrame({"id": t["formula"], "value": np.log10(t["kappa_W_mK"]), "formula": t["formula"], "prototype": t["prototype"],
                        "a_A": t["a_A"], "c_A": t["c_A"], "kappa_W_mK": t["kappa_W_mK"], "source": t["source"]})  # fmt: skip
    write("kappa_300k_exp_v1", {
        "domain": "insulator", "quantity": "log10_kappa_W_mK", "unit": "log10 W/(m K)", "kind": "experimental",
        "source": "Measured room-temperature lattice thermal conductivities; per-row sources (Slack 1964-1987; Morelli & Slack 2006; "
        "Chen et al., Science 367, 555 (2020); Kang et al., Nano Lett. 17, 7507 (2017))", "license": "facts (no copyright); compilation CC0",
        "evaluator": "slack_kappa", "covers": ["thermal_conductivity"],
        "description": "log10 of measured kappa(300 K) of 19 crystals from diamond (2200) to PbTe (2 W/(m K)); the model relaxes the "
        "prototype, computes phonons at three volumes and the Slack conductivity.",
    }, ref)  # fmt: skip


def build_pt_pd_formation():
    docs = json.loads((CACHE / "mp_pt_pd_alloys.json").read_text())
    docs = sorted(docs, key=lambda d: d["material_id"])
    ref = pd.DataFrame({"id": [d["material_id"] for d in docs], "value": [d["mp_formation_eV_per_atom"] for d in docs],
                        "formula": [d["formula"] for d in docs]})  # fmt: skip
    write("mp_pt_pd_formation_v1", {
        "domain": "fuel_cell", "quantity": "formation_energy_eV_per_atom", "unit": "eV/atom", "kind": "dft",
        "source": "Materials Project GGA formation energies of every Pt-M and Pd-M compound on the convex hull (<= 16 sites), "
        "M in the fuel-cell solute list (Jain et al., APL Mater. 1, 011002 (2013), doi:10.1063/1.4812323)", "license": "CC BY 4.0 (Materials Project data)", "evaluator": "formation_energy",
        "covers": ["alloy_stability"],
        "description": f"Formation energies of {len(docs)} Pt and Pd intermetallics; the model relaxes the MP structure.",
    }, ref, {"structures.json.gz": {d["material_id"]: d["structure"] for d in docs}})  # fmt: skip


def build_mamun(path: Path, sha256: str):
    from ttp_arena.catbench import select_reactions

    for ads, dom, cov, why in (
        ("OH", "fuel_cell", ["activity"], "OH* binding, the ORR activity descriptor"),
        ("O", "fuel_cell", ["selectivity"], "O* binding (4e- selectivity, ORR volcano)"),
        ("H", "catalyst", ["activity"], "H* binding, the HER activity descriptor"),
    ):
        ref = select_reactions(path, ads)
        write(f"mamun2019_{ads.lower()}_v1", {
            "domain": dom, "quantity": f"dE_{ads}_eV", "unit": "eV", "kind": "dft",
            "source": "Mamun et al., High-throughput calculations of catalytic properties of bimetallic alloy surfaces, Sci. Data 6, 76 "
            "(2019), doi:10.1038/s41597-019-0080-z; CatBench collection v2.0, Zenodo doi:10.5281/zenodo.20814633",
            "license": "CC BY 4.0", "evaluator": "adsorption_energy", "covers": cov,
            "inputs": {"url": "https://zenodo.org/records/20814633/files/MamunHighT2019_adsorption.json?download=1",
                       "file": "MamunHighT2019_adsorption.json", "sha256": sha256},
            "description": f"DFT (BEEF-vdW) adsorption energies of {ads}* on fcc(111) surfaces of pure metals and A3B / AB alloys: "
            f"{why}. Single-point model energies on the DFT geometries (IS2RE-style); {len(ref)} reactions. Rows with a "
            "dissociated or desorbed adsorbate, an adsorbate below the top layer or a reconstructed slab are excluded by a "
            "model-independent geometry check (ttp_arena.catbench.geometry_problem).",
        }, ref)  # fmt: skip


JARVIS = ("JARVIS-DFT 3D, release 12-12-2022, Figshare doi:10.6084/m9.figshare.6815699 (Choudhary et al., npj Comput. Mater. 6, 173 (2020), "
          "doi:10.1038/s41524-020-00440-1)")  # fmt: skip
JLIC = "public NIST JARVIS data (no licence string on Figshare); only identifiers and values are redistributed here"


def build_v040_heads():
    """Fold-0 test sets of every property head added in v0.4.0."""
    H = [
        ("jarvis_seebeck", "jarvis_seebeck_v1", "thermoelectric", "seebeck_uV_K", "uV/K", "seebeck", "max |S| over n and p doping at 600 K and 1e20 cm^-3 (BoltzTraP)", ["seebeck"], JARVIS, JLIC),
        ("jarvis_powerfactor", "jarvis_powerfactor_v1", "thermoelectric", "log10_power_factor", "log10 uW/(m K^2)", "power_factor", "log10 of the larger n/p power factor at 600 K and 1e20 cm^-3, constant relaxation time", ["power_factor"], JARVIS, JLIC),
        ("jarvis_slme", "jarvis_slme_v1", "photovoltaic", "slme_pct", "%", "slme", "spectroscopic limited maximum efficiency (TBmBJ)", ["efficiency"], JARVIS, JLIC),
        ("jarvis_magnetization", "jarvis_magnetization_v1", "magnetic", "mu0_Ms_T", "T", "magnetization", "mu0*M of the ferromagnetic cell (OptB88vdW)", ["magnetization"], JARVIS, JLIC),
        ("jarvis_piezo", "jarvis_piezo_v1", "piezoelectric", "log10_eij_max", "log10 C/m^2", "piezo", "log10 of the largest piezoelectric stress coefficient (DFPT), piezoelectric point groups only", ["piezo"], JARVIS, JLIC),
        ("hmof_co2", "hmof_co2_v1", "mof", "co2_working_capacity_mol_kg", "mol/kg", "co2_capacity", "CO2 working capacity 0.1 to 2.5 bar of hypothetical MOFs, grand-canonical Monte Carlo with a classical force field", ["co2_capacity"],
         "hMOF (Bobbitt et al., J. Phys. Chem. C 120, 27328 (2016), doi:10.1021/acs.jpcc.6b08729), JARVIS mirror on Figshare, file 30972655", JLIC),
        ("jarvis_2d_gap", "jarvis_2d_gap_v1", "two_d", "band_gap_2d_eV", "eV", "band_gap_2d", "band gaps of exfoliated monolayers (OptB88vdW)", ["band_gap_2d"],
         "JARVIS-DFT 2D, release 12-12-2022, Figshare doi:10.6084/m9.figshare.6815705", JLIC),
        ("exfoliation", "matbench_jdft2d_v1", "two_d", "log10_exfoliation_meV_atom", "log10 meV/atom", "exfoliation", "log10 exfoliation energy (OptB88vdW)", ["exfoliation"],
         "Matbench matbench_jdft2d fold-0 test set (Dunn et al., npj Comput. Mater. 6, 138 (2020), doi:10.1038/s41524-020-00406-3)", "as distributed by Matbench"),
    ]  # fmt: skip
    for ds, name, dom, q, unit, head, what, cov, src, lic in H:
        ids, _, y, test = matbench_fold0(ds)
        kind = "literature" if ds == "hmof_co2" else "dft"
        write(name, {"domain": dom, "quantity": q, "unit": unit, "kind": kind, "source": src, "license": lic, "evaluator": f"head:{head}", "covers": cov,
                     "description": f"{what}. {len(test):,} of {len(ids):,} rows, held out from every head's training (Matbench fold protocol, fold 0)."},
              pd.DataFrame({"id": [ids[i] for i in test], "value": y[test]}))  # fmt: skip


def build_smidt(max_atoms: int = 20):
    """Curated ferroelectric pairs: needs the repository's json/ folder in .cache/external/smidt."""
    from ttp_arena.ferroelectrics import point_charge_polarization, structure_from_plot

    best: dict[str, dict] = {}
    for f in sorted((CACHE / "external" / "smidt").glob("wfid*.json")):
        d = next(iter(json.loads(f.read_text()).values()))
        if d.get("category") != "smooth" or len(d.get("distortion") or []) < 2 or not d.get("polarization_change_norm"):
            continue
        e = d["energy_per_atom"]["scalars"]
        well = 1000 * (e[0] - e[-1])  # first image = non-polar parent, last = polar
        try:
            n, p = structure_from_plot(d["distortion"][0]), structure_from_plot(d["distortion"][-1])
        except ValueError:
            continue
        # keep true double wells that a screen could meet; duplicates of a compound keep the deepest
        if len(p) > max_atoms or [s.specie for s in p] != [s.specie for s in n] or not 0.1 <= well <= 500 or min(p.distance_matrix[np.triu_indices(len(p), 1)]) < 0.7:
            continue
        key = f"{d['polar_id']}_{d['pretty_formula']}"
        if not math.isfinite(point_charge_polarization(p, n)):
            continue
        if key not in best or well > best[key]["double_well_meV_per_atom"]:
            best[key] = {"formula": p.composition.reduced_formula, "polar_id": d["polar_id"], "nonpolar_id": d["nonpolar_id"],
                         "polar_spacegroup": d["polar_spacegroup"], "double_well_meV_per_atom": round(well, 6),
                         "polarization_uC_cm2": round(float(d["polarization_change_norm"]), 6), "polar": p.as_dict(), "nonpolar": n.as_dict()}  # fmt: skip
    keys = sorted(best)
    meta = {"domain": "ferroelectric", "kind": "dft", "license": "MIT (repository blondegeek/ferroelectric_search_site)",
            "source": "Smidt et al., An automatically curated first-principles database of ferroelectrics, Sci. Data 7, 72 (2020), doi:10.1038/s41597-020-0407-9"}  # fmt: skip
    common = f"{len(keys)} polar/non-polar pairs with a smooth polarization branch and at most {max_atoms} atoms. "
    write("smidt_double_well_v1", {**meta, "quantity": "double_well_meV", "unit": "meV/atom", "evaluator": "ferroelectric_pair:double_well", "covers": ["double_well"],
          "description": common + "DFT energy of the non-polar parent above the polar phase; the model relaxes both (the parent with fixed symmetry)."},
          pd.DataFrame({"id": keys, "value": [best[k]["double_well_meV_per_atom"] for k in keys], "formula": [best[k]["formula"] for k in keys]}),
          {"pairs.json.gz": best})  # fmt: skip
    write("smidt_polarization_v1", {**meta, "quantity": "polarization_uC_cm2", "unit": "uC/cm^2", "evaluator": "ferroelectric_pair:polarization", "covers": ["polarization"],
          "description": common + "Berry-phase polarization, compared with the point-charge estimate (nominal oxidation states) on the model-relaxed pair."},
          pd.DataFrame({"id": keys, "value": [best[k]["polarization_uC_cm2"] for k in keys], "formula": [best[k]["formula"] for k in keys]}))  # fmt: skip


def build_alloys():
    """Measured density and Young's modulus of single-phase bcc / fcc alloys near room temperature."""
    from ttp_arena.datasets import mpea_rows

    rows = [r for r in mpea_rows(CACHE) if r["BCC/FCC/other"] in ("BCC", "FCC") and float(r["Test temperature ($^\\circ$C)"] or 25) <= 30]
    for name, col, q, unit, ev, cov in (
        ("hea_density_exp_v1", "Exp. Density (g/cm$^3$)", "density_g_cm3", "g/cm^3", "density", "density"),
        ("hea_youngs_exp_v1", "Exp. Young modulus (GPa)", "youngs_modulus_GPa", "GPa", "youngs", "elasticity"),
    ):
        g: dict[tuple, list] = {}
        for r in rows:
            if r[col]:
                g.setdefault((r["FORMULA"], r["BCC/FCC/other"].lower()), []).append((float(r[col]), r["ref_doi"]))
        recs = [{"id": f"{f.replace(' ', '')}:{lat}", "value": float(np.median([v for v, _ in vs])), "formula": f, "lattice": lat, "n_measurements": len(vs),
                 "doi": ";".join(sorted({d for _, d in vs if d}))} for (f, lat), vs in sorted(g.items())]  # fmt: skip
        write(name, {"domain": "hea", "quantity": q, "unit": unit, "kind": "experimental",
              "source": "Borg et al., Expanded dataset of mechanical properties and observed phases of multi-principal element alloys, Sci. Data 7, 430 (2020), "
              "doi:10.1038/s41597-020-00768-9; per-row DOIs of the original measurements", "license": "facts; compilation as published by Citrine Informatics",
              "evaluator": f"alloy:{ev}", "covers": [cov],
              "description": f"MEASURED {q} of {len(recs)} single-phase bcc/fcc alloys at room temperature (median per composition). The model relaxes one seeded quasi-random supercell."},
              pd.DataFrame(recs))  # fmt: skip


NA_EXP = [  # (MP id, label, Na per formula unit removed / total, experimental V, grade, DOI): Vepa, arXiv:2606.23725v2, Table 5 (CC BY 4.0)
    ("mp-1203835", "Na4Fe3(PO4)2P2O7", 3 / 4, 3.20, "A", "10.1021/ja3038646"),
    ("mp-562796", "NaCoPO4-ABW", 1.0, 4.50, "A", "10.1016/j.jssc.2020.121766"),
    ("mp-683773", "NaCoPO4-beta", 1.0, 4.30, "A", "10.1016/j.jssc.2020.121766"),
    ("mp-1194940", "Na2FePO4F", 1 / 2, 2.985, "B", "10.1016/j.elecom.2011.08.038"),
    ("mp-694937", "Na3V2(PO4)2F3", 2 / 3, 3.95, "B", "10.1038/s41467-019-08359-y"),
    ("mp-578604", "NaCrO2-O3", 3 / 5, 3.20, "B", "10.1021/acs.chemmater.5b04626"),
]  # fmt: skip


def desodiate(s, fraction: float, seed: int = 0):
    """Remove a fraction of Na, keeping the remaining Na as far apart as possible: the decoration with the lowest
    Na-Na screened repulsion among every one (small cells) or 3,000 seeded ones. Model-independent, so every model sees the same cell."""
    from itertools import combinations
    from math import comb

    na = [i for i, x in enumerate(s) if x.specie.symbol == "Na"]
    k = round(len(na) * (1 - fraction))
    c = s.copy()
    if k:
        d = s.distance_matrix[np.ix_(na, na)] + np.eye(len(na)) * 1e9
        rep = np.exp(-d / 3.0) / d
        rng = np.random.default_rng(seed)
        options = combinations(range(len(na)), k) if comb(len(na), k) <= 3000 else (tuple(sorted(rng.choice(len(na), k, replace=False))) for _ in range(3000))
        keep = min(options, key=lambda o: (round(float(rep[np.ix_(o, o)].sum()), 9), o))
        c.remove_sites([na[i] for i in range(len(na)) if i not in keep])
    else:
        c.remove_sites(na)
    return c


def build_na_experiment():
    from ttp_arena.mp_data import fetch_structures

    st = fetch_structures([r[0] for r in NA_EXP], CACHE)
    recs, pairs = [], {}
    for mid, label, frac, v, grade, doi in NA_EXP:
        s = st[mid]
        if label.startswith("NaCrO2"):
            s = s.get_primitive_structure()
            s.make_supercell([5, 1, 1])
        c = desodiate(s, frac)
        recs.append({"id": label, "value": v, "mp_id": mid, "fraction_na_removed": round(frac, 6), "grade": grade, "doi": doi})
        pairs[label] = {"discharged": s.as_dict(), "charged": c.as_dict()}
    write("na_voltage_exp_v1", {"domain": "battery", "quantity": "voltage_V", "unit": "V", "kind": "experimental",
          "source": "Measured average voltages vs Na/Na+, quote-anchored compilation of K. T. Vepa, arXiv:2606.23725v2, Table 5, canonical rows (grades A and B); per-row DOIs of the measurements",
          "license": "CC BY 4.0", "evaluator": "electrode_voltage", "covers": ["voltage_experiment"],
          "description": "MEASURED average voltages of 6 sodium cathodes over the sodium range that was cycled. Structures from the Materials Project; the charged state removes the same "
          "fraction of Na with a model-independent spreading rule. Six rows give a direction, not a precise error bar."}, pd.DataFrame(recs),
          {"structures.json.gz": pairs})  # fmt: skip


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--mamun", type=Path, default=CACHE / "external" / "catbench" / "MamunHighT2019_adsorption.json")
    a = ap.parse_args()
    jobs = {"matbench_mp_gap_v1": build_matbench_gap, "matbench_dielectric_v1": build_matbench_dielectric,
            "mp_dfpt_permittivity_v1": build_mp_permittivity, "matbench_phonons_v1": build_matbench_phonons,
            "kappa_300k_exp_v1": build_kappa, "mp_pt_pd_formation_v1": build_pt_pd_formation,
            "v040_heads": build_v040_heads, "smidt": build_smidt, "alloys": build_alloys, "na_experiment": build_na_experiment}  # fmt: skip
    for name, fn in jobs.items():
        if a.only in (None, name):
            fn()
    if a.only in (None, "mamun") and a.mamun.exists():
        from ttp_arena.benchmarks import _sha256_file

        build_mamun(a.mamun, _sha256_file(a.mamun))
