"""Multi-model agreement: merge screens from architecturally distinct models and keep only what they agree on.

Each model family runs in its own virtualenv and writes its own CSV; this step needs only pandas.
Aggregation is worst-case: lowest and highest voltage, lowest specific energy, largest volume
change, largest hull energy. Distinctness is counted by model FAMILY (mace, orb, sevenn, ...).
Distinct is not independent: their errors correlate (docs/INDEPENDENCE.md, `ttp-arena study correlation`).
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


# ----------------------------------------------------------------------------- generic domains
def merge_generic(paths: list[str | Path], target: dict) -> tuple[pd.DataFrame, dict]:
    """Committee for generic-domain screens: per-model gates must ALL pass (worst case),
    the target's spreads must hold across models, and model families must be distinct."""
    from .generic import gate_report, quantities_of

    df = pd.concat([pd.read_csv(p) for p in paths], ignore_index=True)
    df = df[df["ok"] == True]  # noqa: E712
    if df.empty:
        raise SystemExit("No successful rows in the given screen files.")
    qs = quantities_of(target)
    rows = []
    for cid, g in df.groupby("candidate_id"):
        recs = g.to_dict(orient="records")
        first = recs[0]
        out = {
            "candidate_id": cid,
            "is_control": bool(first.get("is_control", False)),
            "formula": first.get("formula", ""),
            "elements": first.get("elements", ""),
            "n_models": len({family_of(r["model"]) for r in recs}),
            "models": ";".join(sorted({r["model"] for r in recs})),
        }
        for k in ("known_in_mp", "openalex_hits", "exp_tc_K", "mp_gap_eV"):
            if k in first:
                out[k] = first[k]
        from .generic import quantity_value

        for q in qs:
            vals = [quantity_value(q, r) for r in recs]
            out[f"{q['name']}_min"] = min(vals)
            out[f"{q['name']}_max"] = max(vals)
            out[f"{q['name']}_mean"] = sum(vals) / len(vals)
        failed = set()
        for r in recs:
            failed |= {k for k, v in gate_report(r, target).items() if not v}
        if out["n_models"] < target["min_models"] or out["n_models"] != len(recs):
            failed.add("independent_models")
        for s in target.get("spreads", []):
            if out[f"{s['quantity']}_max"] - out[f"{s['quantity']}_min"] > s["max"] + 1e-12:
                failed.add(f"{s['quantity']}_models_agree")
        out["passes_target"] = not failed
        out["failed_gates"] = ",".join(sorted(failed))
        rows.append(out)
    g = pd.DataFrame(rows).sort_values(["is_control", "passes_target", "candidate_id"], ascending=[True, False, True])
    calib = {
        "target": target["name"],
        "domain": target["domain"],
        "models": sorted(set(df["model"])),
        "n_candidates": int((~g["is_control"]).sum()),
        "n_passing": int(((~g["is_control"]) & g["passes_target"]).sum()),
        "gate_failure_counts": pd.Series([x for f in g["failed_gates"] for x in f.split(",") if x]).value_counts().to_dict(),
    }
    return g, calib
