"""Verification and red teaming (Industrial Intelligence Stack, layer 7): try to break a model
and the harness before their mistakes reach a claim.

Model probes (physics every correct potential must obey):
    rotation_invariance     energy unchanged by a rigid rotation
    translation_invariance  energy unchanged by a rigid translation
    permutation_invariance  energy unchanged by reordering atoms
    extensivity             E/atom of a 2×1×1 supercell equals E/atom of the cell
    smoothness              after a 0.01 Å rattle, ΔE = −½(F₀+F₁)·dx up to 3rd order (residual < 0.1 meV/atom)
    force_consistency       analytic force matches −dE/dx by finite differences (conservative model)
    determinism             the same structure gives the same energy twice (float32 run-to-run noise)
    out_of_distribution     energy stays finite for a strongly compressed cell (no NaN/explosion)

Harness probes (no GPU):
    commitment_tamper       editing one committed number breaks the hash
    single_model_rejected   a claim backed by one family never clears a generic target
    same_family_rejected    two models of one family never count as independent

The report is JSON; `ttp-arena redteam --ledger` also records it in the evidence ledger.
"""

from __future__ import annotations

import math

import numpy as np

PROBE_STRUCTURES = {
    "rocksalt NaCl": ("NaCl", "rocksalt", 5.64),
    "fcc Cu": ("Cu", "fcc", 3.61),
    "diamond Si": ("Si", "diamond", 5.43),
    "bcc Fe": ("Fe", "bcc", 2.87),
}


def _e(atoms, calc) -> float:
    a = atoms.copy()
    a.info = {}
    a.calc = calc
    return float(a.get_potential_energy())


def model_probes(calc, seed: int = 0) -> list[dict]:
    from ase.build import bulk

    rng = np.random.default_rng(seed)
    out = []

    def rec(name, struct, value, tol, unit):
        out.append({"probe": name, "structure": struct, "value": float(value), "tolerance": float(tol), "unit": unit,
                    "passed": bool(math.isfinite(value) and abs(value) <= tol)})  # fmt: skip

    for label, (sym, kind, a0) in PROBE_STRUCTURES.items():
        atoms = bulk(sym, kind, a=a0, cubic=True)
        atoms.rattle(0.02, seed=seed)
        n = len(atoms)
        e0 = _e(atoms, calc) / n

        rot = atoms.copy()
        rot.rotate(37, "x", rotate_cell=True)
        rot.rotate(71, "z", rotate_cell=True)
        rec("rotation_invariance", label, (_e(rot, calc) / n - e0) * 1e3, 1.0, "meV/atom")

        tr = atoms.copy()
        tr.translate([0.31, -0.17, 0.53])
        rec("translation_invariance", label, (_e(tr, calc) / n - e0) * 1e3, 1.0, "meV/atom")

        perm = atoms[rng.permutation(n)]
        rec("permutation_invariance", label, (_e(perm, calc) / n - e0) * 1e3, 1.0, "meV/atom")

        sc = atoms.repeat((2, 1, 1))
        rec("extensivity", label, (_e(sc, calc) / len(sc) - e0) * 1e3, 1.0, "meV/atom")

        # Smoothness: along a small displacement dx, the trapezoid rule dE = -1/2 (F0 + F1)·dx is exact up
        # to third order, so the residual measures roughness or non-conservative forces, not physics.
        # (A raw energy comparison, as in v0.2.0-dev, flags the legitimate 1st/2nd-order change.)
        a0 = atoms.copy()
        a0.info = {}
        a0.calc = calc
        f0 = a0.get_forces()
        ra = atoms.copy()
        ra.rattle(0.01, seed=seed + 1)
        dx = ra.positions - atoms.positions
        ra.info = {}
        ra.calc = calc
        f1 = ra.get_forces()
        resid = ra.get_potential_energy() - e0 * n + 0.5 * float(np.sum((f0 + f1) * dx))
        rec("smoothness", label, resid / n * 1e3, 0.1, "meV/atom")

        a = atoms.copy()
        a.info = {}
        a.calc = calc
        f = a.get_forces()[0, 0]
        # h = 0.01 Å: central-difference truncation error is ~1e-4 eV/Å, while float32 run-to-run noise
        # (see the determinism probe) divided by 2h stays below ~0.01 eV/Å. With h = 1e-3 Å the probe
        # measured that noise instead of force consistency (found on Orb v3, Dec 2026).
        h = 1e-2
        p = a.copy()
        p.info = {}
        p.positions[0, 0] += h
        m = a.copy()
        m.info = {}
        m.positions[0, 0] -= h
        fd = -(_e(p, calc) - _e(m, calc)) / (2 * h)
        rec("force_consistency", label, float(fd - f), 0.05, "eV/Å")

        again = atoms.copy()
        again.info = {}
        rec("determinism", label, (_e(again, calc) / n - e0) * 1e3, 0.01, "meV/atom")

        comp = atoms.copy()
        comp.set_cell(comp.cell * 0.7, scale_atoms=True)
        try:
            v = _e(comp, calc)
            rec("out_of_distribution", label, 0.0 if math.isfinite(v) else float("nan"), 0.0, "finite")
        except Exception:
            rec("out_of_distribution", label, float("nan"), 0.0, "finite")
    return out


def harness_probes() -> list[dict]:
    import tempfile
    from pathlib import Path

    import pandas as pd

    from . import generic
    from .commit import commit, verify
    from .target import load_target

    out = []
    with tempfile.TemporaryDirectory() as tmp:
        csv = Path(tmp) / "pred.csv"
        pd.DataFrame({"candidate_id": ["a", "b"], "value": [1.0, 2.0]}).to_csv(csv, index=False)
        info = commit([csv], Path(tmp) / "c")
        salt = __import__("json").loads(next((Path(tmp) / "c" / "private").glob("*.json")).read_text())["salt"]
        pd.DataFrame({"candidate_id": ["a", "b"], "value": [1.0, 2.000001]}).to_csv(csv, index=False)
        out.append({"probe": "commitment_tamper", "passed": not verify([csv], salt, info["sha256"])})

    t = load_target("her_saa_v1")
    ti = generic.target_to_ints(t)
    m = {"family": 1, "name": "mace", "raw": [0, 0, 0, 0, 0, 0, 0]}
    one = {"candidate": "x", "commitment": "", "domain": "catalyst", "elements": [29], "models": [m]}
    two_same = {**one, "models": [m, {**m, "name": "mace-other"}]}
    out.append({"probe": "single_model_rejected", "passed": not all(generic.evaluate_generic(one, ti).values())})
    out.append({"probe": "same_family_rejected", "passed": not all(generic.evaluate_generic(two_same, ti).values())})
    return out


def run_redteam(model: str | None = None, device: str | None = None) -> dict:
    report = {"model": model, "harness": harness_probes(), "model_probes": []}
    if model:
        from .calculators import load_calculator

        report["model_probes"] = model_probes(load_calculator(model, device))
    allp = report["harness"] + report["model_probes"]
    report["n_probes"] = len(allp)
    report["n_failed"] = sum(not p["passed"] for p in allp)
    report["passed"] = report["n_failed"] == 0
    return report
