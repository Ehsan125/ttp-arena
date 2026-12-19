"""`ttp-arena run`: the whole funnel of one domain, end to end, without a human in the loop.

    for each model family (each in its own virtualenv, as on the reference RTX 4090 box):
        bench   → calibrate against the domain's reference data
        screen  → generate and evaluate candidates
    committee   → worst-case gates across architecturally distinct families
    commit      → hash pre-registration of the predictions AND of the inputs, target and checkpoint
                  hashes (post the sha256 publicly before any validation)
    certify     → Lean certificate for every candidate that clears the target
    actuate     → DFT + lab work orders for the hits
    leaderboard → refresh the public ranking
    reproduce   → fresh re-evaluation from the saved inputs in an empty cache, every family. This is a
                  SELF re-run: it is recorded as ``independent: false`` and never counts as TtP
    ledger      → one `pipeline_run` record with the GPU energy spent (operations evidence)

Families run in separate interpreters because their torch/e3nn pins conflict; only CSV/JSON
files pass between them. ``--venv '.venv-{family}'`` is the layout `scripts/setup_ubuntu.sh` makes.
"""

from __future__ import annotations

import datetime as dt
import json
import os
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


def _run(cmd: list[str], log: list[dict], stage: str) -> bool:
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True)
    shown = [Path(cmd[0]).name if Path(cmd[0]).is_absolute() else cmd[0], *cmd[1:]]
    log.append({"stage": stage, "cmd": " ".join(shown), "rc": p.returncode, "seconds": round(time.time() - t0, 1),
                "tail": (p.stdout + p.stderr)[-800:] if p.returncode else ""})  # fmt: skip
    print(f"[{'ok' if p.returncode == 0 else 'FAIL'}] {' '.join(cmd[-6:])}  ({time.time() - t0:.0f}s)", flush=True)
    return p.returncode == 0


class _Stage:
    """Wall time of an in-process stage, logged like the subprocess stages."""

    def __init__(self, log: list[dict], stage: str):
        self.log, self.stage = log, stage

    def __enter__(self):
        self.t0 = time.time()

    def __exit__(self, exc_type, exc, tb):
        self.log.append({"stage": self.stage, "cmd": "(in process)", "rc": int(exc_type is not None), "seconds": round(time.time() - self.t0, 2), "tail": ""})


def screen_dir(out: Path, domain: str) -> Path:
    return Path(out) / "screen" if domain == "battery" else Path(out) / domain / "screen"


def write_attachments(folder: Path, screens: list[Path], target: dict) -> list[Path]:
    """The non-CSV files a commitment binds: inputs, the exact target and the checkpoint hashes.
    Refuses to continue when two models did not screen the same inputs."""
    from .provenance import INPUTS, sha256_file

    metas = {s.stem: json.loads(s.with_suffix(".json").read_text()) for s in screens}
    out = []
    inputs = folder / INPUTS
    if inputs.exists():
        digests = {m.get("inputs_sha256") for m in metas.values()} - {None}
        if digests and digests != {sha256_file(inputs)}:
            raise SystemExit(f"the screens in {folder} did not use the same input structures: {sorted(digests)}")
        out.append(inputs)
    t = folder / "target.json"
    t.write_text(json.dumps(target, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    c = folder / "checkpoints.json"
    c.write_text(json.dumps({k: {"model": m.get("model"), "checkpoints": m.get("checkpoints", {}), "heads": m.get("heads", {})} for k, m in metas.items()},
                            indent=2, sort_keys=True, default=str) + "\n")  # fmt: skip
    return [*out, t, c]


def reproduction_targets(g, n: int) -> list[str]:
    """What to re-run: the survivors first, then the candidates closest to surviving (fewest failed gates)."""
    c = g[g["is_control"] == False].copy()  # noqa: E712
    c["_f"] = [0 if p else len([x for x in str(f).split(",") if x]) for p, f in zip(c["passes_target"], c["failed_gates"])]
    return c.sort_values(["_f", "candidate_id"])["candidate_id"].head(n).tolist()


def archive_run(result: dict, out: Path, domain: str) -> Path:
    """Keep a complete record of EVERY run, including failed and abandoned ones: configuration, per-stage
    return codes and log tails, and SHA-256 of every output that existed. Stored under
    ``results/<domain>/runs/<finished_utc>[-FAILED]/run.json`` and never overwritten."""
    from .ledger import sha256_file

    folder = Path(out) / domain / "runs" / (result["finished_utc"].replace(":", "") + ("" if result.get("ok") else "-FAILED"))
    folder.mkdir(parents=True, exist_ok=True)
    outputs = [Path(x) for x in result.get("screens", [])] + ([Path(result["committee"])] if result.get("committee") else [])
    rec = {**result, "output_sha256": {str(f): sha256_file(f) for f in outputs if f.exists()}}
    (folder / "run.json").write_text(json.dumps(rec, indent=2, default=str) + "\n")
    return folder


def _run_pipeline(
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
    n_reproduce: int = 3,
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
            _run(exe + ["bench", "--model", m, *common] + (["--limit", "40"] if quick else []), log, "bench")
        args = exe + ["screen", "--model", m, *common, "--target", target_name or d.targets[0]]
        if quick:
            args += ["--max-candidates", "24"] if domain != "battery" else ["--max-templates", "6"]
        if _run(args + (extra_screen_args or []), log, "screen"):
            screens.append(screen_dir(out, domain) / f"{model_tag(m)}.csv")

    result: dict = {"domain": domain, "target": target["name"], "models": models, "screens": [str(s) for s in screens]}
    if len(screens) >= 1:
        from .committee import merge_generic, merge_screens

        with _Stage(log, "committee"):
            g, calib = (merge_generic if is_generic(target) else merge_screens)(screens, target)
        cpath = screen_dir(out, domain) / "committee.csv"
        g.to_csv(cpath, index=False)
        cpath.with_suffix(".json").write_text(json.dumps(calib, indent=2, default=str))
        with _Stage(log, "commit"):
            attachments = write_attachments(cpath.parent, screens, target)
            info = commit([cpath, *screens, *attachments], Path("commitments") / domain)
            if os.environ.get("TTP_PUBLISH_REPO"):  # public, server-timestamped registration as part of the run
                from .commit import publish

                info["commitment_url"] = publish(info["sha256"], os.environ["TTP_PUBLISH_REPO"], f"{domain} {target['name']}")
                pub = Path(info["public_file"])
                pub.write_text(json.dumps({**json.loads(pub.read_text()), "commitment_url": info["commitment_url"]}, indent=2))
                result["commitment_url"] = info["commitment_url"]
        result.update(committee=str(cpath), commitment=info["sha256"], registered_utc=info["created_utc"], committed_files=info["files"],
                      n_passing=calib["n_passing"], n_candidates=calib["n_candidates"])
        hits = g[(g["passes_target"] == True) & (g["is_control"] == False)]["candidate_id"].tolist()  # noqa: E712
        certs = []
        if hits:
            from .certify import certify, certify_generic

            fn = certify_generic if is_generic(target) else certify
            with _Stage(log, "certify"):
                for i, h in enumerate(hits):
                    try:
                        r = fn(screens, h, target, info["sha256"], lean_dir, None, build=(i == len(hits) - 1 and shutil.which("lake") is not None))
                        certs.append({"candidate": h, "clears": r["python_clears"], "lean_build_ok": r.get("lean_build_ok")})
                    except Exception as exc:
                        certs.append({"candidate": h, "error": str(exc)[:200]})
        result["certificates"] = certs
        with _Stage(log, "actuate"):
            result["work_orders"] = [str(p) for p in write_work_orders(cpath, target, Path("work_orders"), cpath.parent / "structures", info["sha256"])]

        if n_reproduce and (d.reproduce is not None or domain == "battery"):
            result["self_rerun"] = reproduce_all(domain, models, reproduction_targets(g, n_reproduce), screens, cpath.parent, venv, cache, log, contributor)

    by_model = {s.stem: (json.loads(s.with_suffix(".json").read_text()).get("energy") or {}).get("gpu_kwh") for s in screens}
    measured = [e for e in by_model.values() if e is not None]
    result["energy_by_model_kwh"] = by_model
    result["energy_kwh"] = sum(measured) if len(measured) == len(by_model) and measured else None  # never a partial sum
    result["ok"] = len(screens) == len(models) and all(x["rc"] == 0 for x in log if x["stage"] != "reproduce")
    result["steps"] = log
    result["finished_utc"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if screens:
        (screen_dir(out, domain) / "run.json").write_text(json.dumps(result, indent=2, default=str) + "\n")
    archive_run(result, out, domain)  # every run, failed or not, is kept; the next run never overwrites it
    ledger.append("pipeline_run", domain, f"ttp-arena run: {len(models)} models, target {target['name']}",
                  contributor=contributor, payload={k: v for k, v in result.items() if k != "steps"})  # fmt: skip
    return result


def run_pipeline(domain: str, models: list[str], target_name: str | None = None, venv: str = ".venv-{family}", out: Path = Path("results"), *args, **kw) -> dict:
    """`_run_pipeline`, and a preserved record if the run is abandoned by an exception (OOM, kill, bug)."""
    try:
        return _run_pipeline(domain, models, target_name, venv, out, *args, **kw)
    except BaseException as exc:
        archive_run({"domain": domain, "models": models, "config": {k: str(v) for k, v in kw.items()}, "ok": False,
                     "error": f"{type(exc).__name__}: {exc}"[:500],
                     "finished_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}, out, domain)  # fmt: skip
        raise


def reproduce_all(domain: str, models: list[str], ids: list[str], screens: list[Path], folder: Path, venv: str, cache: Path, log: list[dict], contributor: str) -> list[dict]:
    """Re-run `ids` with every family from inputs.json.gz; one ledger record per candidate."""
    from . import ledger
    from .calculators import parse_spec
    from .provenance import INPUTS

    if not (folder / INPUTS).exists():
        return []
    out = []
    for cid in ids:
        verdicts = {}
        for m in models:
            f = folder / "self_rerun" / f"{parse_spec(m)[0]}.json"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.unlink(missing_ok=True)
            _run(_exe(venv, parse_spec(m)[0]) + ["reproduce", "--domain", domain, "--model", m, "--candidate", cid, "--cache", str(cache), "--structures", str(folder / INPUTS),
                  "--json", str(f), "--against", *map(str, screens)], log, "reproduce")  # fmt: skip
            verdicts[m] = json.loads(f.read_text()) if f.exists() else {"verdict": "ERROR"}
            f.unlink(missing_ok=True)
        ok = all(v["verdict"] == "REPRODUCED" for v in verdicts.values())
        rec = {"candidate": cid, "independent": False, "verdict": "REPRODUCED" if ok else "NOT_REPRODUCED", "by_model": {k: v["verdict"] for k, v in verdicts.items()}}
        ledger.append("reproduction", domain, f"self re-run (NOT independent) of {cid}: {rec['verdict']}", cid, contributor=contributor,
                      payload={k: rec[k] for k in ("independent", "verdict", "by_model")})  # fmt: skip
        out.append({**rec, "details": verdicts})
    if (folder / "self_rerun").exists():
        (folder / "self_rerun").rmdir()
        (folder / "self_rerun.json").write_text(json.dumps(out, indent=2, default=float) + "\n")
    return [{k: v for k, v in r.items() if k != "details"} for r in out]
