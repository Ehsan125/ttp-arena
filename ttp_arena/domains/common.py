"""Shared plumbing for the generic domains: result paths, model loading, writing, prior art, hulls."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd


def results_dir(out_dir: Path, domain: str, kind: str) -> Path:
    return Path(out_dir) / domain / kind


def write_result(df: pd.DataFrame, path: Path, meta: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if "_relaxed" in df and "candidate_id" in df:  # relaxed structures, for `reproduce`, `actuate` and the registry
        from ..pipelines import candidate_file_stem

        sdir = path.parent / "structures"
        sdir.mkdir(exist_ok=True)
        for cid, s in zip(df["candidate_id"], df["_relaxed"]):
            f = sdir / f"{candidate_file_stem(cid)}.json"
            if s is not None and not isinstance(s, float) and not f.exists():
                f.write_text(json.dumps({"candidate_id": cid, "structure": s.as_dict()}))
    df[[c for c in df.columns if not c.startswith("_")]].to_csv(path, index=False)
    path.with_suffix(".json").write_text(json.dumps(meta, indent=2, default=str))


def elements_of(structure) -> str:
    return "-".join(sorted({el.symbol for el in structure.composition.elements}))


def nan() -> float:
    return float("nan")


def isnan(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def add_hull(df: pd.DataFrame, relaxer, cache_dir: Path, rank_col: str | None = None, top: int = 30, ascending=False) -> pd.DataFrame:
    """Model-consistent E_above_hull (enthalpy under pressure) for the `top` most promising rows.

    Needs Materials Project access for the competing phases; without it the column stays NaN
    and the stability gate fails, which is the honest outcome.
    """
    from ..hull import e_above_hull, model_phase_diagram

    if "e_above_hull_eV_per_atom" not in df:
        df["e_above_hull_eV_per_atom"] = float("nan")
    df["decomposition"] = df.get("decomposition", "")
    pick = df[df["ok"] == True]  # noqa: E712
    if rank_col and rank_col in pick:
        pick = pick.sort_values(rank_col, ascending=ascending)
    pick = pick.head(top)
    diagrams: dict = {}
    for idx, row in pick.iterrows():
        s = row["_relaxed"]
        key = row["elements"]
        try:
            if key not in diagrams:
                diagrams[key] = model_phase_diagram(key.split("-"), relaxer, cache_dir)
            eh, decomp = e_above_hull(diagrams[key], s.composition, row["_enthalpy"])
            df.loc[idx, "e_above_hull_eV_per_atom"] = eh
            df.loc[idx, "decomposition"] = decomp
        except BaseException as exc:  # SystemExit when no MP key: keep the row, leave NaN
            df.loc[idx, "decomposition"] = f"hull unavailable: {exc}"[:160]
            if isinstance(exc, KeyboardInterrupt):
                raise
    return df


def add_novelty(df: pd.DataFrame, cache_dir: Path, prior_art: bool = True, context: str = "material") -> pd.DataFrame:
    """Is the formula already in Materials Project, and how many papers mention it?"""
    try:
        from ..mp_data import fetch_known_formulas

        known = fetch_known_formulas(sorted(set(df["reduced_formula"])), cache_dir)
        df["known_in_mp"] = df["reduced_formula"].map(lambda f: ";".join(known.get(f, [])))
    except BaseException as exc:
        if isinstance(exc, KeyboardInterrupt):
            raise
        df["known_in_mp"] = "unknown"
    if prior_art:
        try:
            from ..prior_art import prior_art_counts

            counts = prior_art_counts(sorted(set(df["reduced_formula"])), cache_dir, context)
            df["openalex_hits"] = df["reduced_formula"].map(counts)
        except Exception:
            df["openalex_hits"] = float("nan")
    return df


def mp_ground_states(formulas: list[str], cache_dir: Path) -> dict[str, dict]:
    """Lowest-energy Materials Project entry per formula: {formula: {material_id, structure, band_gap, e_hull}}."""
    from pymatgen.core import Composition

    cache = Path(cache_dir) / "mp_ground_states.json"
    store = json.loads(cache.read_text()) if cache.exists() else {}
    pretty = {f: Composition(f).reduced_formula for f in formulas}  # the database writes PbTe as TePb
    missing = sorted({p for p in pretty.values() if p not in store})
    if missing:
        from ..mp_data import get_mpr

        with get_mpr() as mpr:
            docs = mpr.materials.summary.search(
                formula=missing, fields=["material_id", "formula_pretty", "structure", "band_gap", "energy_above_hull"]
            )
        for d in docs:
            d = d if isinstance(d, dict) else d.model_dump()
            f = d["formula_pretty"]
            if f not in store or d["energy_above_hull"] < store[f]["e_hull"]:
                st = d["structure"]
                store[f] = {"material_id": str(d["material_id"]), "structure": st if isinstance(st, dict) else st.as_dict(),
                            "band_gap": d["band_gap"], "e_hull": d["energy_above_hull"]}  # fmt: skip
        cache.write_text(json.dumps(store))
    return {f: store[p] for f, p in pretty.items() if p in store}


def mp_pool(name: str, cache_dir: Path, query: dict, keep, n: int, seed: int = 0, exclude_ids: set | None = None) -> list[dict]:
    """A reproducible sample of Materials Project entries: `query` goes to the summary endpoint,
    `keep(doc)` filters locally, then `n` entries are drawn with a fixed seed. Cached as JSON so a
    screen never changes when the database grows (the pool file is part of the evidence)."""
    import random

    cache = Path(cache_dir) / f"pool_{name}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    from ..mp_data import get_mpr

    fields = ["material_id", "formula_pretty", "band_gap", "energy_above_hull", "nsites", "elements"]
    with get_mpr() as mpr:
        docs = [d if isinstance(d, dict) else d.model_dump() for d in mpr.materials.summary.search(**query, fields=fields)]
        docs = [d for d in docs if keep(d) and str(d["material_id"]) not in (exclude_ids or set())]
        best: dict[str, dict] = {}  # one polymorph per formula: the most stable
        for d in docs:
            if d["formula_pretty"] not in best or d["energy_above_hull"] < best[d["formula_pretty"]]["energy_above_hull"]:
                best[d["formula_pretty"]] = d
        picked = sorted(best.values(), key=lambda d: str(d["material_id"]))
        picked = random.Random(seed).sample(picked, min(n, len(picked)))
        ids = [str(d["material_id"]) for d in picked]
        structs = {}
        for k in range(0, len(ids), 500):
            for d in mpr.materials.summary.search(material_ids=ids[k : k + 500], fields=["material_id", "structure"]):
                d = d if isinstance(d, dict) else d.model_dump()
                st = d["structure"]
                structs[str(d["material_id"])] = st if isinstance(st, dict) else st.as_dict()
    out = [{"material_id": str(d["material_id"]), "formula": d["formula_pretty"], "mp_band_gap_eV": d["band_gap"],
            "mp_e_hull": d["energy_above_hull"], "structure": structs[str(d["material_id"])]}
           for d in picked if str(d["material_id"]) in structs]  # fmt: skip
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out))
    return out


def mp_candidates(name: str, cache_dir: Path, query: dict, controls: list[str], n: int, keep=None) -> list:
    """Controls (Materials Project ground states of well-known compounds) + a seeded pool, as driver candidates."""
    from pymatgen.core import Composition, Structure

    from .driver import Candidate

    def key(f: str) -> str:
        return Composition(f).reduced_formula

    out = [Candidate(f"{d['material_id']}:{f}", {"structure": Structure.from_dict(d["structure"])}, True,
                     {"formula_key": key(f), "mp_gap_eV": d["band_gap"]})
           for f, d in (mp_ground_states(controls, cache_dir) if controls else {}).items()]  # fmt: skip
    have = {c.extra["formula_key"] for c in out}
    for d in mp_pool(name, cache_dir, query, keep or (lambda d: True), n):
        if key(d["formula"]) not in have:
            out.append(Candidate(f"{d['material_id']}:{d['formula']}", {"structure": Structure.from_dict(d["structure"])}, False,
                                 {"formula_key": key(d["formula"]), "mp_gap_eV": d["mp_band_gap_eV"]}))  # fmt: skip
    return out
