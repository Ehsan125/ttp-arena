"""Scoring helpers shared by `bench`, `score` and the committee step."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


def regression_metrics(y_true, y_pred, unit: str = "V", within: tuple[float, float] = (0.2, 0.5)) -> dict:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mask = np.isfinite(y_true) & np.isfinite(y_pred)
    y_true, y_pred = y_true[mask], y_pred[mask]
    n = int(mask.sum())
    if n < 3:
        return {"n": n}
    err = y_pred - y_true
    # Bootstrap 95% CI on MAE: report the pessimistic bound, not just the point estimate.
    rng = np.random.default_rng(0)
    boot = [np.mean(np.abs(rng.choice(err, size=n, replace=True))) for _ in range(2000)]
    return {
        "n": n,
        f"mae_{unit}": round(float(np.mean(np.abs(err))), 4),
        f"mae_{unit}_ci95": [round(float(np.percentile(boot, 2.5)), 4), round(float(np.percentile(boot, 97.5)), 4)],
        f"rmse_{unit}": round(float(np.sqrt(np.mean(err**2))), 4),
        f"bias_{unit}": round(float(np.mean(err)), 4),
        "spearman": round(float(stats.spearmanr(y_true, y_pred).statistic), 4),
        "pearson_r": round(float(stats.pearsonr(y_true, y_pred).statistic), 4),
        f"frac_within_{within[0]:g}{unit}": round(float(np.mean(np.abs(err) <= within[0])), 4),
        f"frac_within_{within[1]:g}{unit}": round(float(np.mean(np.abs(err) <= within[1])), 4),
    }


def score_bench(df: pd.DataFrame, exp_ref: pd.DataFrame | None = None) -> dict:
    ok = df[df["ok"].astype(bool)] if "ok" in df else df
    out = {"vs_mp_dft": regression_metrics(ok["mp_voltage_V"], ok["voltage_V"])}
    if "converged" in ok:
        out["frac_relax_converged"] = round(float(ok["converged"].astype(bool).mean()), 4)
    if exp_ref is not None and len(exp_ref):
        merged = ok.merge(exp_ref, left_on="id_discharge", right_on="mp_id_discharge", how="inner")
        out["vs_experiment"] = regression_metrics(merged["exp_avg_voltage_V"], merged["voltage_V"])
        out["mp_dft_vs_experiment"] = regression_metrics(merged["exp_avg_voltage_V"], merged["mp_voltage_V"])
    return out
