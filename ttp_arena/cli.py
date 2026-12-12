"""Command-line interface:  ttp-arena <command> --help"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__


def _common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--model", default="mace:medium-mpa-0", help="family[:variant], e.g. orb:orb_v3_conservative_inf_mpa")
    p.add_argument("--device", default=None, help="cuda | cpu (default: cuda if available)")
    p.add_argument("--out", default="results", type=Path)
    p.add_argument("--cache", default=".cache", type=Path)


def _print_table(df, cols, n=25) -> None:
    cols = [c for c in cols if c in df.columns]
    print(df[cols].head(n).round(3).to_string(index=False) if len(df) else "(none)")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="ttp-arena",
        description="Open, verifiable arena for AI-discovered sodium-ion battery cathodes.",
        epilog="Docs: README.md, docs/VERIFY.md, CONTRIBUTING.md",
    )
    ap.add_argument("--version", action="version", version=f"ttp-arena {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("demo", help="offline smoke test: O3 NaMO2 voltages, no API key needed")
    _common(p)
    p.add_argument("--metals", default="Ti,V,Cr,Mn,Fe,Co,Ni,Cu")

    p = sub.add_parser("bench", help="calibrate a model against all Materials Project Na electrodes")
    _common(p)
    p.add_argument("--limit", type=int, default=None, help="seeded random subset size (same subset for everyone)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--max-atoms", type=int, default=80)
    p.add_argument("--no-relax", action="store_true", help="single points at the DFT geometry (fast, less fair)")
    p.add_argument("--exp", type=Path, default=Path("data/experimental_reference.csv"))

    p = sub.add_parser("screen", help="generate and screen substituted Na cathodes")
    _common(p)
    p.add_argument("--substituents", default="Ti,V,Cr,Mn,Fe,Ni,Cu")
    p.add_argument("--forbid", default="Co")
    p.add_argument("--max-templates", type=int, default=60)
    p.add_argument("--max-atoms", type=int, default=60)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--hull-top", type=int, default=30, help="compute the model hull for the N best candidates")
    p.add_argument("--no-prior-art", action="store_true")
    p.add_argument("--target", default=None, help="built-in target name or path to a JSON file")

    p = sub.add_parser("committee", help="merge screens from >=2 independent models and apply the target")
    p.add_argument("csvs", nargs="+", type=Path)
    p.add_argument("--target", default=None)
    p.add_argument("--out", type=Path, default=Path("results/screen/committee.csv"))

    p = sub.add_parser("commit", help="pre-register: hash-commit prediction files before anyone validates them")
    p.add_argument("csvs", nargs="+", type=Path, help="committee.csv AND every per-model screen CSV")
    p.add_argument("--dir", type=Path, default=Path("commitments"))

    p = sub.add_parser("verify", help="check revealed files against a published commitment hash")
    p.add_argument("csvs", nargs="+", type=Path)
    p.add_argument("--reveal", type=Path, help="the private reveal.json (contains sha256 and salt)")
    p.add_argument("--salt")
    p.add_argument("--sha256")

    p = sub.add_parser("certify", help="write a Lean certificate for a candidate and check it with `lake build`")
    p.add_argument("csvs", nargs="+", type=Path, help="per-model screen CSVs")
    p.add_argument("--candidate", action="append", required=True, help="candidate_id (repeatable)")
    p.add_argument("--commitment", default="", help="sha256 of the public commitment")
    p.add_argument("--target", default=None)
    p.add_argument("--lab", type=Path, default=None, help="lab report JSON for this candidate")
    p.add_argument("--lean-dir", type=Path, default=Path("lean-claims"))
    p.add_argument("--no-build", action="store_true")

    p = sub.add_parser("check", help="re-check Lean certificate files with the independent Python rules (no Lean needed)")
    p.add_argument("files", nargs="+", type=Path)

    p = sub.add_parser("check-submission", help="verify submission folders (hash, numbers, gates) and write Lean certificates")
    p.add_argument("folders", nargs="+", type=Path)
    p.add_argument("--lean-dir", type=Path, default=Path("build/lean"))
    p.add_argument("--build", action="store_true", help="also run `lake build` (needs Lean)")
    p.add_argument("--strict", action="store_true", help="fail if any claimed candidate does not clear its target")

    p = sub.add_parser("reproduce", help="independently re-relax a claimed candidate and compare with the committed numbers")
    _common(p)
    p.add_argument("--candidate", required=True)
    p.add_argument("--against", nargs="+", type=Path, required=True, help="committed per-model screen CSVs")
    p.add_argument("--structures", type=Path, default=None, help="folder with saved input structures")
    p.add_argument("--tol-v", type=float, default=0.05)

    p = sub.add_parser("lean-init", help="copy the Lean checker project to a folder")
    p.add_argument("dir", type=Path, nargs="?", default=Path("lean-claims"))

    sub.add_parser("targets", help="list built-in targets")

    p = sub.add_parser("score", help="re-score a bench CSV (used by the leaderboard CI)")
    p.add_argument("csv", type=Path)
    p.add_argument("--exp", type=Path, default=Path("data/experimental_reference.csv"))

    p = sub.add_parser("pack", help="build a reproducibility bundle (zip with a SHA-256 manifest)")
    p.add_argument("--results", type=Path, default=Path("results"))
    p.add_argument("--zip", type=Path, default=Path("ttp_arena_bundle.zip"))
    return ap


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)

    if a.cmd == "demo":
        from .pipelines import run_demo

        df = run_demo(a.model, a.out, a.cache, a.device, a.metals.split(","))
        _print_table(df, ["formula", "voltage_V", "capacity_mAh_g", "specific_energy_Wh_kg", "delta_volume", "converged", "seconds"])
        return 0

    if a.cmd == "bench":
        from .pipelines import run_bench

        meta = run_bench(a.model, a.out, a.cache, a.device, a.limit, not a.no_relax, a.max_atoms, a.seed, a.exp)
        print(json.dumps({"metrics": meta["metrics"], "energy": meta["energy"]}, indent=2))
        return 0

    if a.cmd == "screen":
        from .pipelines import run_screen
        from .target import load_target

        df = run_screen(
            a.model,
            a.out,
            a.cache,
            a.device,
            substituents=a.substituents.split(","),
            forbidden=set(filter(None, a.forbid.split(","))),
            max_templates=a.max_templates,
            max_atoms=a.max_atoms,
            seed=a.seed,
            hull_top=a.hull_top,
            prior_art=not a.no_prior_art,
            target=load_target(a.target),
        )
        cand = df[(df["is_control"] == False) & (df["ok"] == True)]  # noqa: E712
        cand = cand.sort_values("specific_energy_Wh_kg", ascending=False)
        _print_table(cand, ["candidate_id", "formula", "voltage_V", "specific_energy_Wh_kg", "delta_volume", "e_above_hull"])
        return 0

    if a.cmd == "committee":
        from .committee import merge_screens
        from .target import load_target

        g, calib = merge_screens(a.csvs, load_target(a.target))
        a.out.parent.mkdir(parents=True, exist_ok=True)
        g.to_csv(a.out, index=False)
        a.out.with_suffix(".json").write_text(json.dumps(calib, indent=2))
        print(json.dumps(calib, indent=2))
        top = g[(g["is_control"] == False) & g["passes_target"]]  # noqa: E712
        print(f"\n{len(top)} candidates clear every gate of the target:")
        _print_table(top, ["candidate_id", "formula", "voltage_min_V", "voltage_max_V", "specific_energy_min_Wh_kg", "e_above_hull", "openalex_hits"])
        return 0

    if a.cmd == "commit":
        from .commit import commit

        info = commit(a.csvs, a.dir)
        print(json.dumps(info, indent=2))
        print(
            "\nNext: post ONLY the sha256 above in a public place with a timestamp "
            "(a GitHub issue using the 'Pre-registration' template is ideal).\n"
            f"Keep {a.dir / 'private'} secret until you reveal."
        )
        return 0

    if a.cmd == "verify":
        from .commit import verify

        if a.reveal:
            r = json.loads(a.reveal.read_text())
            salt, sha = r["salt"], a.sha256 or r["sha256"]
        elif a.salt and a.sha256:
            salt, sha = a.salt, a.sha256
        else:
            print("Give --reveal reveal.json, or both --salt and --sha256.")
            return 2
        ok = verify(a.csvs, salt, sha)
        print("MATCH: these files are exactly what was committed" if ok else "MISMATCH: files differ from the commitment")
        return 0 if ok else 1

    if a.cmd == "certify":
        from .certify import certify
        from .target import load_target

        target, rc = load_target(a.target), 0
        for i, cid in enumerate(a.candidate):
            res = certify(a.csvs, cid, target, a.commitment, a.lean_dir, a.lab, build=(not a.no_build and i == len(a.candidate) - 1))
            print(json.dumps(res, indent=2))
            if res.get("lean_build_ok") is False:
                rc = 1
        return rc

    if a.cmd == "check":
        from .certify import check_lean_file

        rc = 0
        for f in a.files:
            res = check_lean_file(f)
            print(json.dumps(res, indent=2))
            rc |= 0 if res["agrees"] else 1
        return rc

    if a.cmd == "check-submission":
        from .certify import run_lake
        from .submission import check_submission, markdown_summary, write_github_summary

        results = [check_submission(f, a.lean_dir) for f in a.folders if f.is_dir()]
        print(markdown_summary(results))
        write_github_summary(results)
        bad = any(r["state"] == "INVALID" for r in results)
        if a.strict:
            bad |= any(c.get("clears_target") is not True for r in results for c in r["candidates"])
        if a.build:
            ok, log = run_lake(a.lean_dir)
            print(log)
            bad |= ok is not True
        return 1 if bad else 0

    if a.cmd == "reproduce":
        from .pipelines import reproduce

        res = reproduce(a.model, a.candidate, a.against, a.structures, a.cache, a.device, a.tol_v)
        print(json.dumps(res, indent=2, default=float))
        return 0 if res["verdict"] == "REPRODUCED" else 1

    if a.cmd == "lean-init":
        import shutil

        from .certify import lean_template_dir

        shutil.copytree(lean_template_dir(), a.dir, dirs_exist_ok=True)
        print(f"Lean checker copied to {a.dir}. Next: cd {a.dir} && lake build")
        return 0

    if a.cmd == "targets":
        from .target import builtin_targets, load_target

        for n in builtin_targets():
            print(f"{n}: {load_target(n)['description']}")
        return 0

    if a.cmd == "score":
        import pandas as pd

        from .metrics import score_bench

        exp = pd.read_csv(a.exp) if a.exp.exists() else None
        print(json.dumps(score_bench(pd.read_csv(a.csv), exp), indent=2))
        return 0

    if a.cmd == "pack":
        from .pack import make_pack

        print(f"Wrote {make_pack(a.results, a.zip)}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
