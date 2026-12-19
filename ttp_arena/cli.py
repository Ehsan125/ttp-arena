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
        description="TTP Arena: the harness for verifiable scientific discovery. Domains: battery (first application), "
        "14 more material classes, and any plugin.",
        epilog="Docs: README.md, docs/VERIFY.md, CONTRIBUTING.md",
    )
    ap.add_argument("--version", action="version", version=f"ttp-arena {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("demo", help="offline smoke test: O3 NaMO2 voltages, no API key needed")
    _common(p)
    p.add_argument("--metals", default="Ti,V,Cr,Mn,Fe,Co,Ni,Cu")

    p = sub.add_parser("bench", help="calibrate a model against the domain's reference data")
    _common(p)
    _domain(p)
    p.add_argument("--limit", type=int, default=None, help="seeded random subset size (same subset for everyone)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--max-atoms", type=int, default=80)
    p.add_argument("--no-relax", action="store_true", help="single points at the DFT geometry (fast, less fair)")
    p.add_argument("--exp", type=Path, default=Path("data/experimental_reference.csv"))

    p = sub.add_parser("screen", help="generate and screen candidates of a domain")
    _common(p)
    _domain(p)
    p.add_argument("--max-candidates", type=int, default=None, help="generic domains: seeded subset size (controls always kept)")
    p.add_argument("--pressure-gpa", type=float, default=0.0, help="superconductor: screening pressure")
    p.add_argument("--evidence", type=Path, default=None, help="superconductor: CSV of candidate_id, lambda_ep, mu_star, source")
    p.add_argument("--no-phonons", action="store_true", help="semiconductor: skip phonons")
    p.add_argument("--substituents", default="Ti,V,Cr,Mn,Fe,Ni,Cu")
    p.add_argument("--forbid", default="Co")
    p.add_argument("--max-templates", type=int, default=60)
    p.add_argument("--max-atoms", type=int, default=60)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--hull-top", type=int, default=30, help="compute the model hull for the N best candidates")
    p.add_argument("--no-prior-art", action="store_true")
    p.add_argument("--target", default=None, help="built-in target name or path to a JSON file")

    p = sub.add_parser("committee", help="merge screens from >=2 architecturally distinct models and apply the target")
    p.add_argument("csvs", nargs="+", type=Path)
    p.add_argument("--target", default=None)
    _domain(p)
    p.add_argument("--out", type=Path, default=Path("results/screen/committee.csv"))

    p = sub.add_parser("commit", help="pre-register: hash-commit prediction files before anyone validates them")
    p.add_argument("csvs", nargs="+", type=Path, help="committee.csv AND every per-model screen CSV")
    p.add_argument("--dir", type=Path, default=Path("commitments"))
    p.add_argument("--publish", metavar="OWNER/REPO", default=None, help="open the public pre-registration issue now (needs `gh`)")

    p = sub.add_parser("verify-registration", help="read a pre-registration's time from GitHub's server and check it holds the hash, unedited")
    p.add_argument("url")
    p.add_argument("--sha256", required=True)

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
    _domain(p)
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
    p.add_argument("--verify-timestamps", action="store_true", help="fetch the commitment_url from GitHub and require a server-timestamped, unedited record of the hash")

    p = sub.add_parser("reproduce", help="re-evaluate a claimed candidate from its saved inputs and compare with the committed numbers")
    _common(p)
    _domain(p)
    p.add_argument("--json", type=Path, default=None, help="also write the result here")
    p.add_argument("--candidate", required=True)
    p.add_argument("--against", nargs="+", type=Path, required=True, help="committed per-model screen CSVs")
    p.add_argument("--structures", type=Path, default=None, help="inputs.json.gz, or its folder (default: next to the first --against file)")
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

    # ---- the industrial intelligence stack ------------------------------------------------
    sub.add_parser("domains", help="list domain plugins (built-in and installed)")

    p = sub.add_parser("stack", help="audit the 9-layer Industrial Intelligence Stack per domain")
    p.add_argument("--domain", default=None, help="one domain (default: all)")
    p.add_argument("--root", type=Path, default=Path("."))
    p.add_argument("--json", action="store_true")
    p.add_argument("--write", type=Path, default=None, help="write the markdown report here")

    p = sub.add_parser("alphafold", help="show a domain as the AlphaFold template: purpose, tasks, PDB, CASP, models")
    _domain(p)

    p = sub.add_parser("maturity", help="assess L0-L5 maturity of a domain from evidence")
    p.add_argument("--domain", default=None, help="one domain (default: all)")
    p.add_argument("--root", type=Path, default=Path("."))
    p.add_argument("--json", action="store_true")
    p.add_argument("--write", type=Path, default=None)

    p = sub.add_parser("run", help="end-to-end pipeline of a domain: bench, screen, committee, commit, certify, actuate")
    _domain(p)
    p.add_argument("--models", default=None, help="comma-separated model specs (default: the domain's committee)")
    p.add_argument("--target", default=None)
    p.add_argument("--venv", default=".venv-{family}", help="per-family virtualenv path template")
    p.add_argument("--out", type=Path, default=Path("results"))
    p.add_argument("--cache", type=Path, default=Path(".cache"))
    p.add_argument("--quick", action="store_true", help="small seeded subsets (minutes, not hours)")
    p.add_argument("--skip-bench", action="store_true")
    p.add_argument("--contributor", default="", help="your GitHub handle, recorded in the ledger")
    p.add_argument("--reproduce", type=int, default=3, help="self re-run this many candidates from the saved inputs (0 = none)")

    p = sub.add_parser("study", help="evidence studies: error correlation, committee value, tamper campaign, gate sensitivity, training overlap")
    p.add_argument("name", choices=["correlation", "committee", "tamper", "sensitivity", "overlap", "calibration", "novelty"])
    p.add_argument("--root", type=Path, default=Path("."))
    p.add_argument("--cache", type=Path, default=Path(".cache"))
    p.add_argument("--run", type=Path, default=Path("results/screen"), help="tamper: folder of the registered run")
    p.add_argument("--commitment", type=Path, default=None, help="tamper: the public commitment file")
    p.add_argument("--reveal", type=Path, default=None, help="tamper: the reveal file")
    p.add_argument("--write", action="store_true", help="write docs/<STUDY>.md and results/studies/<study>.json")

    p = sub.add_parser("ttp", help="time to property: measured hours from registration to each class of evidence")
    p.add_argument("--root", type=Path, default=Path("."))
    p.add_argument("--write", type=Path, default=None)

    p = sub.add_parser("redteam", help="adversarial probes of a model and of the harness itself")
    p.add_argument("--out", default="results", help="the report goes to <out>/redteam/<model>.json")
    p.add_argument("--model", default=None)
    p.add_argument("--device", default=None)
    p.add_argument("--domain", default="*", help="ledger domain for the record (default: all domains)")
    p.add_argument("--ledger", action="store_true", help="record the report in the evidence ledger")
    p.add_argument("--contributor", default="")

    p = sub.add_parser("actuate", help="write DFT + lab work orders for every candidate that clears the target")
    p.add_argument("committee", type=Path)
    _domain(p)
    p.add_argument("--target", default=None)
    p.add_argument("--structures", type=Path, default=None)
    p.add_argument("--commitment", default="")
    p.add_argument("--out", type=Path, default=Path("work_orders"))

    p = sub.add_parser("ledger", help="the evidence ledger: add, verify, list")
    lsub = p.add_subparsers(dest="ledger_cmd", required=True)
    q = lsub.add_parser("add")
    q.add_argument("--kind", required=True)
    _domain(q)
    q.add_argument("--summary", required=True)
    q.add_argument("--candidate", default="")
    q.add_argument("--source", default="", help="DOI / URL (required for DFT, experimental and lab evidence)")
    q.add_argument("--contributor", default="")
    q.add_argument("--payload", default="{}", help="JSON object, e.g. '{\"confirms\": true}'")
    q.add_argument("--file", type=Path, action="append", default=[], help="attach file hashes")
    q = lsub.add_parser("verify")
    q.add_argument("--against", default=None, metavar="GIT_REF", help="also require the ledger to extend its published version at this git ref")
    q = lsub.add_parser("list")
    q.add_argument("--domain", default=None)
    q.add_argument("--kind", default=None)
    q.add_argument("--candidate", default=None)

    p = sub.add_parser("registry", help="the candidate registry: content-addressed identities across domains")
    rsub = p.add_subparsers(dest="registry_cmd", required=True)
    q = rsub.add_parser("add")
    _domain(q)
    q.add_argument("structures", nargs="+", type=Path, help="CIF/POSCAR/JSON files")
    q.add_argument("--submitter", default="")
    q.add_argument("--generator", default="")
    q = rsub.add_parser("list")
    q.add_argument("--domain", default=None)

    p = sub.add_parser("leaderboard", help="rank every benchmarked model in every domain")
    p.add_argument("--results", type=Path, default=Path("results"))
    p.add_argument("--domain", default=None)
    p.add_argument("--write", type=Path, default=None)

    p = sub.add_parser("governance", help="check target immutability and the ledger chain")
    p.add_argument("--lock-new", action="store_true", help="lock targets that are not locked yet (never rewrites a lock)")

    p = sub.add_parser("new-domain", help="scaffold a domain plugin package (the harness that builds harnesses)")
    p.add_argument("name")
    p.add_argument("--title", default=None)
    p.add_argument("--out", type=Path, default=Path("."))

    from .heads import PROPERTIES

    p = sub.add_parser("train-head", help="train a property head (band gap, Seebeck, SLME, magnetization, ...) on frozen uMLIP features")
    _common(p)
    p.add_argument("--property", default="band_gap", choices=sorted(PROPERTIES))
    p.add_argument("--n-train", type=int, default=-1, help="-1 = the property's default; 0 = every training row")
    p.add_argument("--epochs", type=int, default=300)
    p.add_argument("--head-out", type=Path, default=None)

    sub.add_parser("doctor", help="check the environment: GPU, model families, Lean, Materials Project key")

    p = sub.add_parser("benchmark", help="the benchmark registry: list, run, certify (Lean), check, lock, contribute")
    bsub = p.add_subparsers(dest="bcmd", required=True)
    bsub.add_parser("list")
    q = bsub.add_parser("run", help="evaluate a model on a registered benchmark")
    q.add_argument("name")
    _common(q)
    q = bsub.add_parser("certify", help="write the Lean certificate of a benchmark score and build it")
    q.add_argument("name")
    q.add_argument("--model", required=True)
    q.add_argument("--out", type=Path, default=Path("results"))
    q.add_argument("--lean-dir", type=Path, default=Path("lean-claims"))
    q.add_argument("--no-build", action="store_true")
    q = bsub.add_parser("check", help="re-check every score of a benchmark in Python (no Lean needed)")
    q.add_argument("name", nargs="?", default=None)
    q.add_argument("--out", type=Path, default=Path("results"))
    bsub.add_parser("lock", help="lock new, valid benchmarks (never rewrites a lock)")
    q = bsub.add_parser("verify", help="rebuild every committed benchmark certificate with the Lean kernel")
    q.add_argument("name", nargs="?", default=None)
    q.add_argument("--out", type=Path, default=Path("results"))
    q.add_argument("--lean-dir", type=Path, default=Path("lean-claims"))
    q = bsub.add_parser("new", help="contribute a benchmark from a CSV with id,value columns")
    q.add_argument("name")
    _domain(q)
    q.add_argument("--reference", type=Path, required=True)
    q.add_argument("--quantity", required=True)
    q.add_argument("--unit", required=True)
    q.add_argument("--kind", required=True, choices=["experimental", "dft", "literature"])
    q.add_argument("--source", required=True, help="DOI or URL of the data")
    q.add_argument("--license", required=True)
    q.add_argument("--evaluator", required=True, help="registered evaluator, e.g. head:band_gap, slack_kappa, adsorption_energy")
    q.add_argument("--description", required=True)
    q.add_argument("--covers", default="", help="comma-separated coverage tags, e.g. activity")
    q.add_argument("--root", type=Path, default=None)
    return ap


def _domain(p: argparse.ArgumentParser) -> None:
    from .domains import BUILTIN

    p.add_argument("--domain", default="battery", help=f"domain plugin ({', '.join(BUILTIN)}, or an installed plugin)")


def _target_for(a) -> dict:
    from .domains import get_domain
    from .target import load_target

    name = getattr(a, "target", None) or (get_domain(a.domain).targets[0] if getattr(a, "domain", "battery") != "battery" else None)
    return load_target(name)


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)

    if a.cmd == "demo":
        from .pipelines import run_demo

        df = run_demo(a.model, a.out, a.cache, a.device, a.metals.split(","))
        _print_table(df, ["formula", "voltage_V", "capacity_mAh_g", "specific_energy_Wh_kg", "delta_volume", "converged", "seconds"])
        return 0

    if a.cmd == "bench" and a.domain != "battery":
        from .domains import get_domain

        meta = get_domain(a.domain).run_bench(a.model, a.out, a.cache, a.device, limit=a.limit, seed=a.seed)
        print(json.dumps({"metrics": meta["metrics"], "energy": meta["energy"]}, indent=2))
        return 0

    if a.cmd == "screen" and a.domain != "battery":
        from .domains import get_domain

        df = get_domain(a.domain).run_screen(
            a.model, a.out, a.cache, a.device, max_candidates=a.max_candidates, seed=a.seed, hull_top=a.hull_top,
            prior_art=not a.no_prior_art, pressure_GPa=a.pressure_gpa, evidence=a.evidence, phonons=not a.no_phonons,
            **({"target": _target_for(a)} if a.target else {}),
        )
        cols = ["candidate_id", "ok", "band_gap_eV", "dG_H_eV", "dE_CO_eV", "ddG_OH_vs_Pt_eV", "limiting_potential_V", "eps_r",
                "seebeck_uV_K", "log10_power_factor", "slme_pct", "mu0_Ms_T", "log10_eij_max", "double_well_meV", "polarization_uC_cm2",
                "co2_working_capacity_mol_kg", "pld_A", "g_mix_1273K_eV_per_atom", "density_g_cm3", "pugh_G_over_K", "log10_exfoliation_meV_atom",
                "band_gap_2d_eV", "log10_kappa_W_mK", "breakdown_field_MV_per_m", "energy_density_J_per_cm3", "omega_log_K", "min_phonon_freq_meV",
                "e_above_hull_eV_per_atom", "tc_allen_dynes_K"]  # fmt: skip
        _print_table(df[df["ok"] == True], cols, n=40)  # noqa: E712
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
        from .committee import merge_generic, merge_screens
        from .generic import is_generic

        target = _target_for(a)
        if is_generic(target):
            if a.out == Path("results/screen/committee.csv"):
                a.out = Path("results") / target["domain"] / "screen" / "committee.csv"
            g, calib = merge_generic(a.csvs, target)
            a.out.parent.mkdir(parents=True, exist_ok=True)
            g.to_csv(a.out, index=False)
            a.out.with_suffix(".json").write_text(json.dumps(calib, indent=2, default=str))
            print(json.dumps(calib, indent=2, default=str))
            top = g[(g["is_control"] == False) & g["passes_target"]]  # noqa: E712
            print(f"\n{len(top)} candidates clear every gate of {target['name']}:")
            _print_table(top, ["candidate_id", "formula", "n_models"] + [c for c in g.columns if c.endswith(("_min", "_max"))][:6])
            return 0
        g, calib = merge_screens(a.csvs, target)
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
        if a.publish:
            from .commit import publish

            info["commitment_url"] = publish(info["sha256"], a.publish)
            pub = Path(info["public_file"])
            pub.write_text(json.dumps({**json.loads(pub.read_text()), "commitment_url": info["commitment_url"]}, indent=2))
        print(json.dumps(info, indent=2))
        print(
            "\nNext: post ONLY the sha256 above in a public place with a timestamp "
            "(a GitHub issue using the 'Pre-registration' template is ideal).\n"
            f"Keep {a.dir / 'private'} secret until you reveal."
        )
        return 0

    if a.cmd == "verify-registration":
        from .commit import public_timestamp

        r = public_timestamp(a.url, a.sha256)
        print(json.dumps(r, indent=2))
        return 0 if r.get("verified") else 1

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
        from .certify import certify, certify_generic
        from .generic import is_generic

        target, rc = _target_for(a), 0
        fn = certify_generic if is_generic(target) else certify
        for i, cid in enumerate(a.candidate):
            res = fn(a.csvs, cid, target, a.commitment, a.lean_dir, a.lab, build=(not a.no_build and i == len(a.candidate) - 1))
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

        results = [check_submission(f, a.lean_dir, a.verify_timestamps) for f in a.folders if f.is_dir()]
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
        if a.domain == "battery":
            from .pipelines import reproduce

            res = reproduce(a.model, a.candidate, a.against, a.structures, a.cache, a.device, a.tol_v)
        else:
            from .domains import get_domain
            from .provenance import INPUTS

            fn = get_domain(a.domain).reproduce
            if fn is None:
                print(f"domain {a.domain} has no reproduce step yet; re-run `ttp-arena screen --domain {a.domain}` in an empty --cache")
                return 2
            src = a.structures or a.against[0].parent
            res = fn(a.model, a.candidate, a.against, src / INPUTS if src.is_dir() else src, a.device)
        print(json.dumps(res, indent=2, default=float))
        if a.json:
            a.json.write_text(json.dumps(res, default=float))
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
            t = load_target(n)
            print(f"{n} [{t.get('domain', 'battery')}]: {t['description']}")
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

    return _stack_commands(a)


def _stack_commands(a) -> int:
    if a.cmd == "domains":
        from .domains import all_domains

        for n, d in all_domains().items():
            print(f"{n:15s} [{d.status}] {d.title}: {d.purpose}")
            print(f"{'':15s} targets: {', '.join(d.targets)} | models: {', '.join(d.models)}")
        return 0

    if a.cmd in ("stack", "maturity"):
        from . import maturity, stack
        from .domains import all_domains

        doms = [a.domain] if a.domain else list(all_domains())
        mod = stack if a.cmd == "stack" else maturity
        if a.json:
            data = {d: (stack.audit(d, a.root) if a.cmd == "stack" else maturity.assess(d, a.root)) for d in doms}
            print(json.dumps(data, indent=2, default=str))
        else:
            text = mod.markdown(doms, a.root)
            print(text)
            if a.write:
                a.write.parent.mkdir(parents=True, exist_ok=True)
                a.write.write_text(text + "\n", encoding="utf-8")
        return 0

    if a.cmd == "alphafold":
        from .stack import alphafold_template

        for k, v in alphafold_template(a.domain).items():
            print(f"\n{k}")
            for line in v if isinstance(v, list) else [v]:
                print(f"  - {line}")
        return 0

    if a.cmd == "run":
        from .domains import get_domain
        from .pipeline import run_pipeline

        models = a.models.split(",") if a.models else get_domain(a.domain).models
        res = run_pipeline(a.domain, models, a.target, a.venv, a.out, a.cache, a.quick, a.skip_bench, contributor=a.contributor, n_reproduce=a.reproduce)
        print(json.dumps({k: v for k, v in res.items() if k != "steps"}, indent=2, default=str))
        return 0 if res["ok"] else 1

    if a.cmd == "study":
        from . import studies
        from .ledger import DEFAULT_LEDGER

        if a.name == "tamper":
            if not a.commitment or not a.reveal:
                print("tamper needs --commitment and --reveal")
                return 2
            res = studies.tamper(a.run, a.commitment, a.reveal, ledger_file=a.root / DEFAULT_LEDGER)
        elif a.name == "overlap":
            res = studies.overlap(a.root, a.cache)
        else:
            res = {"correlation": studies.correlation, "committee": studies.committee_value, "sensitivity": studies.sensitivity,
                   "calibration": studies.calibration, "novelty": studies.novelty}[a.name](a.root)  # fmt: skip
        text = getattr(studies, f"{a.name}_markdown")(res)
        print(text)
        if a.write:
            (a.root / "results/studies").mkdir(parents=True, exist_ok=True)
            (a.root / "results/studies" / f"{a.name}.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
            (a.root / "docs" / studies.DOCS[a.name]).write_text(text, encoding="utf-8")
        return 0

    if a.cmd == "ttp":
        from .ttp import markdown

        text = markdown(a.root)
        print(text)
        if a.write:
            a.write.write_text(text, encoding="utf-8")
        return 0

    if a.cmd == "redteam":
        from .redteam import run_redteam

        rep = run_redteam(a.model, a.device)
        print(json.dumps(rep, indent=2))
        if a.model:
            out = Path(a.out) / "redteam" / (a.model.replace(":", "-").replace("/", "-") + ".json")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(rep, indent=2))
        if a.ledger:
            from . import ledger

            ledger.append("redteam", a.domain, f"red team {a.model or 'harness'}: {rep['n_failed']}/{rep['n_probes']} probes failed",
                          contributor=a.contributor, payload={"model": a.model, "passed": rep["passed"], "n_failed": rep["n_failed"],
                          "failed": [p["probe"] + ":" + p.get("structure", "") for p in rep["harness"] + rep["model_probes"] if not p["passed"]]})  # fmt: skip
        return 0 if rep["passed"] else 1

    if a.cmd == "actuate":
        from .actuate import write_work_orders

        for p in write_work_orders(a.committee, _target_for(a), a.out, a.structures, a.commitment):
            print(p)
        return 0

    if a.cmd == "ledger":
        from . import ledger

        if a.ledger_cmd == "add":
            r = ledger.append(a.kind, a.domain, a.summary, a.candidate, a.source, a.contributor, json.loads(a.payload), a.file)
            print(json.dumps(r, indent=2))
            return 0
        if a.ledger_cmd == "verify":
            ok, msg = ledger.verify_chain()
            if ok and a.against:
                ok, m2 = ledger.verify_against_git(a.against)
                msg += "; " + m2
            print(("OK: " if ok else "BROKEN: ") + msg)
            return 0 if ok else 1
        for r in ledger.query(domain=a.domain, kind=a.kind, candidate=a.candidate):
            print(f"#{r['seq']} {r['time_utc']} [{r['domain']}/{r['kind']} tier {r['tier']}] {r['candidate']} {r['summary']} {r['source']}")
        return 0

    if a.cmd == "registry":
        from . import registry

        if a.registry_cmd == "add":
            for f in a.structures:
                rec, new = registry.register(a.domain, registry.read_structure(f), f.stem, a.submitter, a.generator)
                print(f"{'NEW ' if new else 'SEEN'} {rec['key']} {rec['formula']} ({rec['domain']})")
            return 0
        for r in registry.load().values():
            if a.domain in (None, r["domain"]):
                print(f"{r['key']} {r['domain']:15s} {r['formula']:15s} {r['candidate_id']} {r['submitter']}")
        return 0

    if a.cmd == "leaderboard":
        from .leaderboard import markdown

        text = markdown(a.results, [a.domain] if a.domain else None)
        print(text)
        if a.write:
            a.write.write_text(text + "\n", encoding="utf-8")
        return 0

    if a.cmd == "governance":
        from .governance import audit, lock_new_targets

        if a.lock_new:
            print("locked:", lock_new_targets())
        res = audit()
        print(json.dumps(res, indent=2))
        return 0 if res["targets_ok"] and res["ledger_ok"] else 1

    if a.cmd == "new-domain":
        from .scaffold import new_domain

        root = new_domain(a.name, a.out, a.title)
        print(f"Wrote {root}. Next: cd {root} && pip install -e . && ttp-arena domains")
        return 0

    if a.cmd == "train-head":
        from .heads import run_train_head

        meta = run_train_head(a.model, a.cache, a.head_out, prop=a.property, n_train=a.n_train or None, device=a.device, epochs=a.epochs)
        print(json.dumps(meta, indent=2))
        return 0

    if a.cmd == "benchmark":
        from . import benchmarks as B

        if a.bcmd == "list":
            lock = json.loads(B.lock_path().read_text()) if B.lock_path().exists() else {}
            for name, d in B.benchmark_dirs().items():
                b = B.load(d)
                print(f"{b['name']:32s} {b['domain']:15s} {b['kind']:13s} {len(B.reference(b)):6d} rows  {b['quantity']} "
                      f"[{b['unit']}]  {'locked' if name in lock else 'UNLOCKED'}  {b['source']}")  # fmt: skip
            return 0
        if a.bcmd == "run":
            print(json.dumps(B.run(a.name, a.model, a.out, a.cache, a.device), indent=2, default=str))
            return 0
        if a.bcmd == "certify":
            res = B.certify(a.name, a.model, a.out, a.lean_dir, build=not a.no_build)
            print(json.dumps({k: v for k, v in res.items() if k != "lean_log_tail"}, indent=2))
            return 0 if res.get("lean_build_ok") in (True, None) else 1
        if a.bcmd == "check":
            names = [a.name] if a.name else [B.load(d)["name"] for d in B.benchmark_dirs().values()]
            bad = 0
            for n in names:
                for r in B.check(n, a.out):
                    bad += (not r["reference_matches_lock"]) or r["certificate_agrees"] is False
                    print(json.dumps({"benchmark": n, **r}))
            problems = B.check_benchmarks()
            for p_ in problems:
                print("PROBLEM:", p_)
            return 1 if bad or problems else 0
        if a.bcmd == "verify":
            res = B.verify(a.out, a.lean_dir, a.name)
            print(json.dumps({k: v for k, v in res.items() if k != "log_tail"}, indent=2))
            if not res["lean_build_ok"]:
                print(res["log_tail"])
            return 0 if res["lean_build_ok"] else 1
        if a.bcmd == "lock":
            print(json.dumps(B.lock_new(), indent=2))
            return 0
        if a.bcmd == "new":
            d = B.new(a.name, a.domain, a.quantity, a.unit, a.kind, a.source, a.license, a.evaluator, a.reference,
                      a.description, [c for c in a.covers.split(",") if c], a.root)  # fmt: skip
            print(f"Wrote {d}. Next: ttp-arena benchmark run {a.name} --model ...; open a pull request.")
            return 0

    if a.cmd == "doctor":
        from .doctor import doctor

        ok = doctor()
        return 0 if ok else 1

    return 1


if __name__ == "__main__":
    sys.exit(main())
