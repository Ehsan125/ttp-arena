"""Multi-model agreement: merge screens from independent models and keep only what they agree on.

Each model family runs in its own virtualenv and writes its own CSV; this step needs only pandas.
Aggregation is worst-case: lowest and highest voltage, lowest specific energy, largest volume
change, largest hull energy. Independence is counted by model FAMILY (mace, orb, sevenn, ...).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .metrics import regression_metrics
from .target import apply_target

FIRST = [
    "template_battery_id",
    "is_control",
    "mp_voltage_V",
    "formula",
    "reduced_formula",
    "elements",
    "framework",
    "known_in_mp",
    "openalex_hits",
]


def family_of(model_spec: str) -> str:
    return str(model_spec).split(":", 1)[0].lower()


def merge_screens(paths: list[str | Path], target: dict) -> tuple[pd.DataFrame, dict]:
    df = pd.concat([pd.read_csv(p) for p in paths], ignore_index=True)
    df = df[df["ok"] == True]  # noqa: E712
    if df.empty:
        raise SystemExit("No successful rows in the given screen files.")

    named = {c: (c, "first") for c in FIRST if c in df.columns}
    named.update(
        voltage_V=("voltage_V", "mean"),
        voltage_min_V=("voltage_V", "min"),
        voltage_max_V=("voltage_V", "max"),
        capacity_mAh_g=("capacity_mAh_g", "mean"),
        specific_energy_Wh_kg=("specific_energy_Wh_kg", "mean"),
        specific_energy_min_Wh_kg=("specific_energy_Wh_kg", "min"),
        delta_volume=("delta_volume", "max"),
        e_above_hull=("e_above_hull", "max"),
        oxidation_ok=("oxidation_ok", "all"),
        n_models=("model", lambda s: len({family_of(m) for m in s})),
        models=("model", lambda s: ";".join(sorted(set(s)))),
    )
    g = df.groupby("candidate_id").agg(**named).reset_index()
    g["voltage_spread_V"] = g["voltage_max_V"] - g["voltage_min_V"]
    g = apply_target(g, target)

    controls = g[g["is_control"] == True]  # noqa: E712
    calib = {
        "target": target.get("name"),
        "committee_vs_mp_dft_on_controls": regression_metrics(controls["mp_voltage_V"], controls["voltage_V"]),
        "models": sorted(set(df["model"])),
        "n_candidates": int((g["is_control"] == False).sum()),  # noqa: E712
        "n_passing": int(((g["is_control"] == False) & g["passes_target"]).sum()),  # noqa: E712
    }
    g = g.sort_values(["is_control", "passes_target", "specific_energy_min_Wh_kg"], ascending=[True, False, False])
    return g, calib
