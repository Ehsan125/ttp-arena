"""`ttp-arena run`: the whole funnel of one domain, end to end, without a human in the loop.

    for each model family (each in its own virtualenv, as on the reference RTX 4090 box):
        bench   → calibrate against the domain's reference data
        screen  → generate and evaluate candidates
    committee   → worst-case gates across independent families
    commit      → hash pre-registration (post the sha256 publicly before any validation)
    certify     → Lean certificate for every candidate that clears the target
    actuate     → DFT + lab work orders for the hits
    leaderboard → refresh the public ranking
    ledger      → one `pipeline_run` record with the GPU energy spent (operations evidence)

Families run in separate interpreters because their torch/e3nn pins conflict; only CSV/JSON
files pass between them. ``--venv '.venv-{family}'`` is the layout `scripts/setup_ubuntu.sh` makes.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path


def _exe(venv_template: str, family: str) -> list[str]:
    venv = Path(venv_template.format(family=family))
    exe = venv / "bin" / "ttp-arena"
    if exe.exists():
        return [str(exe)]
    py = venv / "bin" / "python"
    if py.exists():
        return [str(py), "-m", "ttp_arena.cli"]
    return [sys.executable, "-m", "ttp_arena.cli"]  # single-environment installs


def _run(cmd: list[str], log: list[dict]) -> bool:
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True)
    log.append({"cmd": " ".join(cmd), "rc": p.returncode, "seconds": round(time.time() - t0, 1),
                "tail": (p.stdout + p.stderr)[-800:] if p.returncode else ""})  # fmt: skip
    print(f"[{'ok' if p.returncode == 0 else 'FAIL'}] {' '.join(cmd[-6:])}  ({time.time() - t0:.0f}s)", flush=True)
    return p.returncode == 0


def run_pipeline(
    domain: str,
    models: list[str],
    target_name: str | None = None,
    venv: str = ".venv-{family}",
    out: Path = Path("results"),
    cache: Path = Path(".cache"),
    quick: bool = False,
    skip_bench: bool = False,
    extra_screen_args: list[str] | None = None,
    lean_dir: Path = Path("lean-claims"),
    contributor: str = "",
) -> dict:
    from . import ledger
    from .actuate import write_work_orders
    from .calculators import model_tag, parse_spec
    from .commit import commit
    from .domains import get_domain
    from .generic import is_generic
    from .target import load_target

    d = get_domain(domain)
    target = load_target(target_name or d.targets[0])
    log: list[dict] = []
    common = ["--domain", domain, "--out", str(out), "--cache", str(cache)]
    screens = []
    for m in models:
        fam = parse_spec(m)[0]
        exe = _exe(venv, fam)
        if not skip_bench:
            _run(exe + ["bench", "--model", m, *common] + (["--limit", "40"] if quick else []), log)
        args = exe + ["screen", "--model", m, *common, "--target", target_name or d.targets[0]]
        if quick:
            args += ["--max-candidates", "24"] if domain != "battery" else ["--max-templates", "6"]
        if _run(args + (extra_screen_args or []), log):
            screens.append((out / "screen" if domain == "battery" else out / domain / "screen") / f"{model_tag(m)}.csv")

    result: dict = {"domain": domain, "target": target["name"], "models": models, "screens": [str(s) for s in screens]}
    if len(screens) >= 1:
        from .committee import merge_generic, merge_screens

        g, calib = (merge_generic if is_generic(target) else merge_screens)(screens, target)
        cpath = (out / "screen" if domain == "battery" else out / domain / "screen") / "committee.csv"
        g.to_csv(cpath, index=False)
        cpath.with_suffix(".json").write_text(json.dumps(calib, indent=2, default=str))
        info = commit([cpath, *screens], Path("commitments") / domain)
        result.update(committee=str(cpath), commitment=info["sha256"], n_passing=calib["n_passing"], n_candidates=calib["n_candidates"])
        hits = g[(g["passes_target"] == True) & (g["is_control"] == False)]["candidate_id"].tolist()  # noqa: E712
        certs = []
        if hits:
            from .certify import certify, certify_generic

            fn = certify_generic if is_generic(target) else certify
            for i, h in enumerate(hits):
                try:
                    r = fn(screens, h, target, info["sha256"], lean_dir, None, build=(i == len(hits) - 1 and shutil.which("lake") is not None))
                    certs.append({"candidate": h, "clears": r["python_clears"], "lean_build_ok": r.get("lean_build_ok")})
                except Exception as exc:
                    certs.append({"candidate": h, "error": str(exc)[:200]})
        result["certificates"] = certs
        sdir = cpath.parent / "structures"
        result["work_orders"] = [str(p) for p in write_work_orders(cpath, target, Path("work_orders"), sdir, info["sha256"])]

    energy = 0.0
    have_energy = False
    for s in screens:
        meta = json.loads(s.with_suffix(".json").read_text())
        e = (meta.get("energy") or {}).get("gpu_kwh")
        if e is not None:
            energy += e
            have_energy = True
    result["energy_kwh"] = energy if have_energy else None
    result["ok"] = len(screens) == len(models) and all(x["rc"] == 0 for x in log)
    result["steps"] = log
    ledger.append("pipeline_run", domain, f"ttp-arena run: {len(models)} models, target {target['name']}",
                  contributor=contributor, payload={k: v for k, v in result.items() if k != "steps"})  # fmt: skip
    return result
