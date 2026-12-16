"""Reader for CatBench-format adsorption datasets (Zenodo 10.5281/zenodo.20814633, CC BY 4.0).

A file maps reaction ids to

    {"raw": {species: {"stoi": ν, "energy_ref": E_DFT, "ref": structure_hash}}, "ref_ads_eng": ΔE_DFT, ...}

plus one top-level section that maps every structure hash to an ASE-database JSON string. The
adsorption energy of a reaction is ``ΔE = Σ ν·E``; `ref_ads_eng` is the DFT value of that sum.
The file is external, untrusted data: it is parsed with ``json`` only, never executed.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd


@lru_cache(maxsize=2)
def _load(path: str) -> tuple[dict, dict]:
    with open(path) as fh:
        d = json.load(fh)
    reactions, structures = {}, {}
    for k, v in d.items():
        if isinstance(v, dict) and "raw" in v:
            reactions[k] = v
        elif isinstance(v, dict) and v and isinstance(next(iter(v.values())), str):
            structures.update(v)
    return reactions, structures


def load(path: str | Path) -> tuple[dict, dict]:
    return _load(str(Path(path).resolve()))


def atoms_from_db_json(s: str):
    """ASE Atoms from an ASE-database JSON string (one row)."""
    from ase import Atoms
    from ase.constraints import FixAtoms
    from ase.io.jsonio import decode

    db = decode(s)
    row = db[str(db["ids"][0])] if str(db["ids"][0]) in db else db[db["ids"][0]]
    cell = row["cell"]
    cell = getattr(cell, "array", cell)
    a = Atoms(numbers=row["numbers"], positions=row["positions"], cell=cell, pbc=row.get("pbc", True))
    for c in row.get("constraints", []) or []:
        if isinstance(c, dict) and c.get("name") == "FixAtoms":
            a.set_constraint(FixAtoms(indices=c["kwargs"]["indices"]))
    return a


def reaction_terms(data: tuple[dict, dict] | str | Path, rid: str):
    """[(structure_hash, ν, Atoms)] of one reaction (ΔE = Σ ν·E)."""
    reactions, structures = data if isinstance(data, tuple) else load(data)
    return [(sp["ref"], float(sp["stoi"]), atoms_from_db_json(structures[sp["ref"]])) for sp in reactions[rid]["raw"].values()]


_PRODUCT = re.compile(r"->\s*([A-Za-z0-9]+)\*(?:_\d+)?$")


def surface_of(rid: str) -> str:
    return rid.split("_", 1)[0]


MAX_SLAB_RMSD_A = 0.25  # RMS change of sorted interatomic distances: surface atoms may relax, not reconstruct
MAX_BOND_A = {("O", "H"): 1.25}  # intramolecular bonds that must stay intact
MAX_ANCHOR_A = 2.6  # the adsorbate must touch the surface (not desorbed)


def geometry_problem(reactions: dict, structures: dict, rid: str) -> str | None:
    """Model-independent sanity checks of one reaction's DFT geometries (None = valid).

    Rejects mislabelled rows: a dissociated adsorbate (e.g. OH* with O–H > 1.25 Å), a reconstructed
    slab (RMS change of the sorted interatomic distances of the surface atoms > 0.25 Å), a desorbed adsorbate (no surface atom
    within 2.6 Å), or an adsorbate below the top layer. No model output is used, so the filter cannot
    favour any model."""
    import numpy as np

    raw = reactions[rid]["raw"]
    slabs = [atoms_from_db_json(structures[sp["ref"]]) for sp in raw.values() if sp["stoi"] < 0 and "star" == _species(sp, raw)]
    adss = [atoms_from_db_json(structures[sp["ref"]]) for sp in raw.values() if sp["stoi"] > 0 and _species(sp, raw).endswith("star")]
    if len(slabs) != 1 or len(adss) != 1:
        return "not a single slab -> slab+adsorbate reaction"
    slab, ads = slabs[0], adss[0]
    a_idx = [int(i) for i in reactions[rid].get("adsorbate_indices") or []] or list(range(len(slab), len(ads)))
    s_idx = [i for i in range(len(ads)) if i not in set(a_idx)]
    sym = ads.get_chemical_symbols()
    if sorted(sym[i] for i in s_idx) != sorted(slab.get_chemical_symbols()):
        return "surface atoms differ between the clean and the covered slab"
    # frame-invariant: the sorted interatomic distances (minimum image) of the surface atoms, clean vs covered
    # (the two structures are often stored in different frames: rotated cells, shifted origins)
    d0 = slab.get_all_distances(mic=True)[np.triu_indices(len(slab), 1)]
    d1 = ads[s_idx].get_all_distances(mic=True)[np.triu_indices(len(s_idx), 1)]
    if np.sqrt(np.mean((np.sort(d0) - np.sort(d1)) ** 2)) > MAX_SLAB_RMSD_A:
        return "slab reconstructed"
    d = ads.get_all_distances(mic=True)
    for (x, y), dmax in MAX_BOND_A.items():
        for i in a_idx:
            if sym[i] != x:
                continue
            partners = [j for j in a_idx if sym[j] == y]
            if partners and min(d[i, j] for j in partners) > dmax:
                return f"adsorbate dissociated ({x}-{y} > {dmax} A)"
    if min(d[i, s_idx].min() for i in a_idx) > MAX_ANCHOR_A:
        return "adsorbate desorbed"
    if min(ads.positions[i, 2] for i in a_idx) < max(ads.positions[i, 2] for i in s_idx) - 0.5:
        return "adsorbate below the top layer"
    return None


def _species(sp: dict, raw: dict) -> str:
    return next(k for k, v in raw.items() if v is sp)


def select_reactions(path: str | Path, adsorbate: str) -> pd.DataFrame:
    """Every reaction whose single product is `<adsorbate>*`, with its DFT adsorption energy.

    Keeps every site variant (each is an independent DFT calculation on its own geometry); drops
    reactions with a non-finite reference, one outside ±10 eV (failed calculations), or one whose
    geometry fails `geometry_problem` (mislabelled rows)."""
    import math

    reactions, structures = load(path)
    rows = []
    for rid, r in reactions.items():
        m = _PRODUCT.search(rid)
        if not m or m.group(1) != adsorbate:
            continue
        e = r.get("ref_ads_eng")
        if e is None or not math.isfinite(e) or abs(e) > 10 or any(sp["ref"] not in structures for sp in r["raw"].values()):
            continue
        if geometry_problem(reactions, structures, rid):
            continue
        rows.append({"id": rid, "value": float(e), "surface": surface_of(rid), "reaction": rid.split("_", 1)[1].rsplit("_", 1)[0]
                     if re.search(r"_\d+$", rid) else rid.split("_", 1)[1]})  # fmt: skip
    return pd.DataFrame(rows).sort_values("id").reset_index(drop=True)
