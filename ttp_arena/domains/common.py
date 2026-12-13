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
