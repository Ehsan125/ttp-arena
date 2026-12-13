"""Targets as code: a candidate either clears every gate or it does not.

Gates are evaluated WORST-CASE across models: every model must place the voltage inside the
window, the lowest predicted specific energy must clear the bar, and so on. The Lean checker
(`ttp_arena/lean/TtpArena/Basic.lean`) implements exactly the same rules in exact arithmetic.
"""

from __future__ import annotations

import json
import math
from importlib import resources
from pathlib import Path

import pandas as pd


def _targets_dir():
    return resources.files("ttp_arena").joinpath("targets")


def builtin_targets() -> list[str]:
    return sorted(
        p.name.removesuffix(".json") for p in _targets_dir().iterdir() if p.name.endswith(".json") and p.name != "LOCK.json"
    )


def load_target(path_or_name: str | Path | None = None) -> dict:
    """Load a target by built-in name (e.g. 'na_cathode_v1') or by path to a JSON file."""
    if path_or_name is None:
        path_or_name = "na_cathode_v1"
    p = Path(path_or_name)
    if p.suffix == ".json" and p.exists():
        return json.loads(p.read_text())
    name = str(path_or_name).removesuffix(".json")
    f = _targets_dir().joinpath(f"{name}.json")
    if not f.is_file():
        raise SystemExit(f"Unknown target {path_or_name!r}. Built-in targets: {builtin_targets()}")
    return json.loads(f.read_text())


def _nan(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def _pick(row, key: str, fallback: str):
    v = row.get(key) if key in row else None
    return row.get(fallback) if _nan(v) else v


def gate_report(row: pd.Series | dict, t: dict) -> dict[str, bool]:
    row = pd.Series(row) if isinstance(row, dict) else row
    vmin = _pick(row, "voltage_min_V", "voltage_V")
    vmax = _pick(row, "voltage_max_V", "voltage_V")
    se = _pick(row, "specific_energy_min_Wh_kg", "specific_energy_Wh_kg")
    elements = str(row.get("elements", "")).split("-")
    gates = {
        "voltage_window": (not _nan(vmin)) and t["voltage_min_V"] <= vmin and vmax <= t["voltage_max_V"],
        "specific_energy": (not _nan(se)) and se >= t["specific_energy_min_Wh_per_kg"],
        "volume_change": (not _nan(row.get("delta_volume"))) and row["delta_volume"] <= t["delta_volume_max"],
        "charge_balance": bool(row.get("oxidation_ok", True)) or not t.get("require_charge_balance", True),
        "no_forbidden_elements": not any(el in elements for el in t["forbidden_elements"]),
    }
    if "n_models" in row:
        gates["independent_models"] = row["n_models"] >= t["min_models"]
        gates["models_agree"] = (not _nan(vmin)) and (vmax - vmin) <= t["committee_voltage_spread_max_V"] + 1e-12
    ehull = row.get("e_above_hull")
    gates["stability"] = (not _nan(ehull)) and ehull <= t["ehull_max_eV_per_atom"]
    return gates


def apply_target(df: pd.DataFrame, t: dict) -> pd.DataFrame:
    df = df.copy()
    reports = [gate_report(r, t) for _, r in df.iterrows()]
    df["passes_target"] = [all(r.values()) for r in reports]
    df["failed_gates"] = [",".join(k for k, v in r.items() if not v) for r in reports]
    return df
