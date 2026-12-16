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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--mamun", type=Path, default=CACHE / "external" / "catbench" / "MamunHighT2019_adsorption.json")
    a = ap.parse_args()
    jobs = {"matbench_mp_gap_v1": build_matbench_gap, "matbench_dielectric_v1": build_matbench_dielectric,
            "mp_dfpt_permittivity_v1": build_mp_permittivity, "matbench_phonons_v1": build_matbench_phonons,
            "kappa_300k_exp_v1": build_kappa, "mp_pt_pd_formation_v1": build_pt_pd_formation}  # fmt: skip
    for name, fn in jobs.items():
        if a.only in (None, name):
            fn()
    if a.only in (None, "mamun") and a.mamun.exists():
        from ttp_arena.benchmarks import _sha256_file

        build_mamun(a.mamun, _sha256_file(a.mamun))
