"""Community submissions: one folder per claim, checked automatically on every pull request.

    submissions/<YYYY-MM-DD>_<github-user>_<short-name>/
        submission.json     who, which target, which candidates, where the hash was first posted
        commitment.json     the public file written by `ttp-arena commit`
        reveal.json         {"sha256", "salt"}  (add it when you reveal; absent = still sealed)
        *.csv               the committed prediction files (per-model screens + committee)
        structures/         optional: input structures, so others can `ttp-arena reproduce`
        lab/<anything>.json optional: lab reports, see docs/VERIFY.md

`check_submission` verifies the hash, re-derives every number from the raw model outputs,
judges each claimed candidate with the Python rules, and writes a Lean certificate for it.
`lake build` then checks the same claims again with the Lean kernel.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd

from .certify import (
    build_claim,
    evaluate_claim,
    evaluate_lab,
    lab_to_ints,
    render_lean,
    target_to_ints,
    write_certificate,
)
from .commit import verify
from .target import load_target

REQUIRED_KEYS = ["author_github", "target", "commitment_sha256", "commitment_url", "candidates"]


def _find(folder: Path, name: str) -> Path | None:
    hits = [p for p in folder.rglob(name) if p.is_file()]
    return hits[0] if len(hits) == 1 else None


def check_submission(folder: Path, lean_dir: Path, verify_timestamps: bool = False) -> dict:
    folder = Path(folder)
    out: dict = {"submission": folder.name, "errors": [], "candidates": []}
    try:
        sub = json.loads((folder / "submission.json").read_text())
        public = json.loads((folder / "commitment.json").read_text())
    except FileNotFoundError as exc:
        out["errors"].append(f"missing {Path(exc.filename).name}")
        out["state"] = "INVALID"
        return out
    missing = [k for k in REQUIRED_KEYS if k not in sub]
    if missing:
        out["errors"].append(f"submission.json lacks {missing}")
    sha = public.get("sha256", "")
    if sub.get("commitment_sha256", "").lower() != sha.lower():
        out["errors"].append("submission.json and commitment.json name different hashes")
    if verify_timestamps:  # the registration time comes from GitHub's server, never from the submitter's clock
        from .commit import public_timestamp

        ts = public_timestamp(sub.get("commitment_url", ""), sha)
        out["registration"] = ts
        if not ts.get("verified"):
            out["errors"].append(f"public registration not verified: {ts.get('why')}")
            out["state"] = "INVALID"
            return out

    reveal_file = folder / "reveal.json"
    if not reveal_file.exists():
        out["state"] = "SEALED"  # a pre-registration: only the hash is public so far
        return out

    files = [_find(folder, n) for n in public.get("files", [])]
    if any(f is None for f in files):
        names = [n for n, f in zip(public.get("files", []), files) if f is None]
        out["errors"].append(f"committed files missing or duplicated: {names}")
        out["state"] = "INVALID"
        return out
    reveal = json.loads(reveal_file.read_text())
    if not verify(files, reveal["salt"], sha):
        out["errors"].append("HASH MISMATCH: the revealed files are not what was committed")
        out["state"] = "INVALID"
        return out
    out["hash_verified"] = True

    target = load_target(sub.get("target"))
    from .generic import is_generic

    if is_generic(target):
        return _check_generic(folder, sub, target, files, sha, lean_dir, out)
    t_int = target_to_ints(target)
    screens = [f for f in files if "e_dis_fu" in pd.read_csv(f, nrows=0).columns]
    labs = sub.get("lab_reports", {})
    for cid in sub.get("candidates", []):
        rec: dict = {"candidate": cid}
        try:
            rows = []
            for f in screens:
                df = pd.read_csv(f)
                rows += df[(df["candidate_id"] == cid) & (df["ok"] == True)].to_dict(orient="records")  # noqa: E712
            claim = build_claim(rows, cid, sha)
            gates = evaluate_claim(claim, t_int)
            lab = lab_ok = None
            if cid in labs:
                lab = lab_to_ints(json.loads((folder / labs[cid]).read_text()), cid)
                lab_ok = evaluate_lab(lab, claim)
            from .pipelines import candidate_file_stem

            stem = candidate_file_stem(cid)
            src = render_lean(stem, claim, target["name"], lab, all(gates.values()), bool(lab_ok))
            write_certificate(lean_dir, stem, src)
            rec.update(
                clears_target=all(gates.values()),
                failed_gates=[k for k, v in gates.items() if not v],
                lab_confirms=lab_ok,
                n_models=len(claim["models"]),
                lean=f"Claims/{stem}.lean",
            )
        except Exception as exc:  # a broken claim is reported, not fatal for the others
            rec["error"] = f"{type(exc).__name__}: {exc}"
            out["errors"].append(f"{cid}: {rec['error']}")
        out["candidates"].append(rec)
    out["state"] = "REVEALED" if not out["errors"] else "INVALID"
    return out


def markdown_summary(results: list[dict]) -> str:
    lines = ["| submission | state | candidate | clears target | lab confirms | failed gates |", "|---|---|---|---|---|---|"]
    for r in results:
        if not r["candidates"]:
            lines.append(f"| {r['submission']} | {r['state']} | | | | {'; '.join(r['errors'])} |")
        for c in r["candidates"]:
            lab = {True: "yes", False: "no", None: "-"}[c.get("lab_confirms")]
            fails = ", ".join(c.get("failed_gates", [])) or c.get("error", "")
            ok = {True: "**yes**", False: "no"}.get(c.get("clears_target"), "error")
            lines.append(f"| {r['submission']} | {r['state']} | `{c['candidate']}` | {ok} | {lab} | {fails} |")
    return "\n".join(lines) + "\n"


def write_github_summary(results: list[dict]) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("## TTP Arena: submission check\n\n" + markdown_summary(results))


def _check_generic(folder: Path, sub: dict, target: dict, files: list[Path], sha: str, lean_dir: Path, out: dict) -> dict:
    """Same checks for a superconductor / semiconductor / catalyst / plugin-domain submission."""
    from . import generic
    from .domains import get_domain
    from .pipelines import candidate_file_stem

    ti = generic.target_to_ints(target)
    screens = [f for f in files if set(target["raw"]) <= set(pd.read_csv(f, nrows=0).columns)]
    dom = get_domain(target["domain"])
    labs = sub.get("lab_reports", {})
    for cid in sub.get("candidates", []):
        rec: dict = {"candidate": cid, "domain": target["domain"]}
        try:
            rows = []
            for f in screens:
                df = pd.read_csv(f)
                rows += df[(df["candidate_id"] == cid) & (df["ok"] == True)].to_dict(orient="records")  # noqa: E712
            claim = generic.build_claim(rows, cid, sha, target)
            gates = generic.evaluate_generic(claim, ti, target)
            rechecks = [e for r in rows for e in (dom.recheck(r) if dom.recheck else [])]
            if rechecks:
                raise ValueError("; ".join(rechecks))
            lab = lab_ok = None
            if cid in labs:
                lab = generic.lab_to_ints(json.loads((folder / labs[cid]).read_text()), cid, target)
                lab_ok = generic.evaluate_generic_lab(lab, claim, ti)
            stem = candidate_file_stem(cid)
            write_certificate(lean_dir, stem, generic.render_lean(stem, claim, target, lab, all(gates.values()), bool(lab_ok)))
            rec.update(
                clears_target=all(gates.values()),
                failed_gates=[k for k, v in gates.items() if not v],
                lab_confirms=lab_ok,
                n_models=len(claim["models"]),
                lean=f"Claims/{stem}.lean",
            )
        except Exception as exc:
            rec["error"] = f"{type(exc).__name__}: {exc}"
            out["errors"].append(f"{cid}: {rec['error']}")
        out["candidates"].append(rec)
    out["state"] = "REVEALED" if not out["errors"] else "INVALID"
    return out
