"""One screen / reproduce / bench implementation shared by every v0.4.0 domain.

A domain supplies a ``Screen``: which heads it needs, which candidates it looks at, and one function
``evaluate(ctx, inputs, base) -> row`` with the science. The driver then guarantees, identically for
every domain, what a reproducible claim needs:

* ALL input structures are written to ``inputs.json.gz`` before anything is computed;
* every screen carries its software versions, checkpoint hashes and GPU energy;
* ``reproduce`` re-evaluates one candidate from the saved inputs, without any cache;
* ``bench`` scores the model on every registered benchmark of the domain.
"""

from __future__ import annotations

import json
import math
import random
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import pandas as pd


HULL = "e_above_hull_eV_per_atom"
HULL_CONTEXT = 10


@dataclass
class Candidate:
    id: str
    inputs: dict  # role -> pymatgen Structure ("structure" for single-structure domains)
    control: bool = False
    extra: dict = field(default_factory=dict)  # reference values, provenance columns


@dataclass
class Screen:
    domain: str
    candidates: Callable  # (cache_dir) -> list[Candidate]
    evaluate: Callable  # (ctx, inputs, base) -> row
    heads: list[str] = field(default_factory=list)
    rank: Callable | None = None  # row -> number; the hull is computed for the highest
    hull: bool = True
    context: str = "material"  # prior-art search context
    tolerances: dict = field(default_factory=dict)  # column -> reproduction tolerance
    fmax: float = 0.01
    steps: int = 400


class Context:
    """One loaded model: calculator, property heads, relaxers."""

    def __init__(self, screen: Screen, model: str, cache_dir: Path, device: str | None):
        from ..calculators import load_calculator, model_tag
        from ..heads import HeadSet
        from ..provenance import load_with_checkpoints
        from ..relax import Relaxer
        from ..surfaces import AtomsRelaxer

        self.model, self.cache_dir = model, Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        if screen.heads:
            self.heads, self.checkpoints = load_with_checkpoints(lambda: HeadSet(model, screen.heads, device))
            self.calc = self.heads.calc
        else:
            self.heads = None
            self.calc, self.checkpoints = load_with_checkpoints(lambda: load_calculator(model, device))
        tag = model_tag(model)
        self.relaxer = Relaxer(self.calc, model, fmax=screen.fmax, steps=screen.steps, cache_path=self.cache_dir / f"relax_{tag}.jsonl")
        self.atoms_relaxer = AtomsRelaxer(self.calc, model, self.cache_dir / f"atoms_{tag}.jsonl", fmax=0.02, steps=300)

    def relax(self, structure) -> tuple[dict, dict]:
        """(relaxation record, the row columns every domain reports)."""
        rec = self.relaxer.run(structure, relax=True)
        return rec, {"ok": bool(rec["ok"]), "converged": rec["converged"], "energy_per_atom_eV": rec["energy_per_atom"],
                     "volume_change_relax": rec["volume"] / structure.volume - 1.0, "_relaxed": rec["structure"], "_enthalpy": rec["energy"]}  # fmt: skip

    def predict(self, structure) -> dict:
        from pymatgen.io.ase import AseAtomsAdaptor

        return self.heads.predict_atoms(AseAtomsAdaptor.get_atoms(structure))

    def phonons(self, structure, gruneisen: bool = False) -> dict:
        from pymatgen.io.ase import AseAtomsAdaptor

        from ..dielectrics import lattice_dynamics

        return lattice_dynamics(AseAtomsAdaptor.get_atoms(structure), self.calc, self.model, self.cache_dir, gruneisen=gruneisen)


def infrastructure_error(exc: BaseException) -> bool:
    from ..benchmarks import _infrastructure_error

    return _infrastructure_error(exc)


def base_row(c: Candidate, domain: str) -> dict:
    from .common import elements_of

    s = c.inputs.get("structure") or next(iter(c.inputs.values()))
    rf = s.composition.reduced_formula
    return {"candidate_id": c.id, "domain": domain, "is_control": c.control, "formula": rf, "reduced_formula": rf,
            "elements": elements_of(s), **c.extra}  # fmt: skip


def failed_before_hull(row: dict, target: dict) -> int:
    """How many gates other than the hull this row fails."""
    from ..generic import gate_report

    return sum(not ok for gate, ok in gate_report({**row, HULL: 0.0}, target).items())


def run_screen(
    screen: Screen,
    model: str,
    out_dir: Path,
    cache_dir: Path,
    device: str | None = None,
    max_candidates: int | None = None,
    seed: int = 0,
    hull_top: int = 30,
    prior_art: bool = True,
    target: dict | None = None,
    **_,
) -> pd.DataFrame:
    from tqdm import tqdm

    from ..calculators import model_tag
    from ..power import GpuEnergyMeter
    from ..provenance import INPUTS, share_inputs, software_record
    from .common import add_hull, add_novelty, results_dir, write_result

    if target is None:
        from ..target import load_target
        from . import get_domain

        target = load_target(get_domain(screen.domain).targets[0])
    cands = screen.candidates(Path(cache_dir))
    if max_candidates and max_candidates < len(cands):
        ctrl = [c for c in cands if c.control]
        rest = [c for c in cands if not c.control]
        cands = ctrl + random.Random(seed).sample(rest, min(len(rest), max(0, max_candidates - len(ctrl))))
    rdir = results_dir(out_dir, screen.domain, "screen")
    digest, shared = share_inputs(rdir / INPUTS, {c.id: {k: s.as_dict() for k, s in c.inputs.items()} for c in cands})

    rows = []
    with GpuEnergyMeter() as meter:
        ctx = Context(screen, model, Path(cache_dir), device)
        for c in tqdm(cands, desc=f"screen {screen.domain} {model}"):
            base = base_row(c, screen.domain)
            try:
                rows.append({**base, "error": "", **screen.evaluate(ctx, shared[c.id], base)})
            except Exception as exc:  # failures are data too, unless the machine failed rather than the model
                if infrastructure_error(exc):
                    raise
                rows.append({**base, "ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]})
        df = pd.DataFrame(rows)
        if screen.hull and "_relaxed" in df:
            df["_rank"] = [screen.rank(r) if screen.rank else 0.0 for r in df.to_dict(orient="records")]
            df["_rank"] = df["_rank"].fillna(-math.inf)
            # rows that already pass every other gate come first, so that a missing hull never decides a candidate
            failed = pd.Series([failed_before_hull(r, target) for r in df.to_dict(orient="records")], index=df.index)
            df["_rank"] = df["_rank"].rank(method="first") - 1e6 * failed
            # a hull energy cannot rescue a row that fails another gate: compute it for every row that could still pass,
            # and for the next best ones up to HULL_CONTEXT as context. No verdict depends on this saving.
            hull_top = max(int((failed == 0).sum()), min(hull_top, HULL_CONTEXT))
            df = add_hull(df, ctx.relaxer, Path(cache_dir), rank_col="_rank", top=hull_top)
        energy = meter.summary(len(df))
    df = add_novelty(df, Path(cache_dir), prior_art, context=screen.context)
    df["model"] = model
    meta = {"domain": screen.domain, "model": model, "n_candidates": int((~df["is_control"]).sum()), "n_controls": int(df["is_control"].sum()),
            "seed": seed, "inputs_sha256": digest, "checkpoints": ctx.checkpoints, "heads": ctx.heads.meta if ctx.heads else {},
            "software": software_record(), "energy": energy}  # fmt: skip
    # the relaxed geometry differs per model, so it is not an input; only inputs.json.gz is needed to re-run
    write_result(df.drop(columns=["_relaxed"], errors="ignore"), rdir / f"{model_tag(model)}.csv", meta)
    return df


def reproduce(screen: Screen, model: str, candidate_id: str, against: list[Path], inputs_file: Path, device: str | None = None) -> dict:
    """Re-evaluate one candidate from the saved inputs in an EMPTY cache and compare with the committed row."""
    from ..provenance import read_inputs, sha256_file

    inputs = read_inputs(inputs_file)
    if candidate_id not in inputs:
        raise SystemExit(f"{candidate_id!r} is not in {inputs_file}")
    claimed = None
    for p in against:
        df = pd.read_csv(p)
        hit = df[(df["candidate_id"] == candidate_id) & (df["model"] == model)]
        if len(hit):
            claimed = hit.iloc[0].to_dict()
    out = {"candidate_id": candidate_id, "model": model, "inputs": str(inputs_file), "inputs_sha256": sha256_file(inputs_file)}
    if claimed is None:
        return {**out, "verdict": "NO_CLAIM_FOUND"}
    with tempfile.TemporaryDirectory() as tmp:
        ctx = Context(screen, model, Path(tmp), device)
        base = base_row(Candidate(candidate_id, inputs[candidate_id], extra={k: claimed[k] for k in claimed if k.startswith("ref_")}), screen.domain)
        row = screen.evaluate(ctx, inputs[candidate_id], base)
    diff, ok = {}, True
    for col, tol in screen.tolerances.items():
        a, b = float(row.get(col, math.nan)), float(claimed.get(col, math.nan))
        same = (math.isnan(a) and math.isnan(b)) or abs(a - b) <= tol
        ok &= same
        diff[col] = {"reproduced": a, "claimed": b, "tolerance": tol, "ok": bool(same)}
    return {**out, "comparison": diff, "verdict": "REPRODUCED" if ok else "NOT_REPRODUCED"}


def run_bench(domain: str, benchmarks: list[str], model: str, out_dir: Path, cache_dir: Path, device: str | None = None, **_) -> dict:
    """Every registered benchmark of the domain, scored by its registered evaluator."""
    from .. import benchmarks as B
    from ..calculators import model_tag
    from .common import results_dir

    metrics, kwh, secs, n = {}, 0.0, 0.0, 0
    for name in benchmarks:
        m = B.run(name, model, out_dir, cache_dir, device)
        metrics[name.replace("-", "_")] = m["metrics"]
        kwh += m["energy"].get("gpu_kwh") or 0.0
        secs += m["energy"]["wall_seconds"]
        n += m["energy"]["items"]
    meta = {"domain": domain, "model": model, "benchmarks": benchmarks, "metrics": metrics,
            "energy": {"wall_seconds": round(secs, 1), "gpu_kwh": kwh or None, "items": n}}  # fmt: skip
    path = results_dir(out_dir, domain, "bench") / f"{model_tag(model)}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(meta, indent=2, default=str))
    return meta


def wire(domain, screen: Screen, benchmarks: list[str]):
    """Attach the shared implementations to a Domain object."""
    domain.benchmarks = list(benchmarks)
    domain.run_screen = lambda model, out, cache, device=None, **kw: run_screen(screen, model, out, cache, device, **kw)
    domain.run_bench = lambda model, out, cache, device=None, **kw: run_bench(domain.name, benchmarks, model, out, cache, device, **kw)
    domain.reproduce = lambda model, cid, against, inputs, device=None: reproduce(screen, model, cid, against, inputs, device)
    return domain
