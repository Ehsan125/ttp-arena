"""Evidence studies: what the committee, the gates and the audit trail are actually worth.

Every study is recomputed from files in the repository (benchmark predictions, screens, commitments):

    correlation   are the model families' errors independent? (ρ_ij, effective number of models)
    committee     RQ1: one model vs 2-, 3-, 4-, 5-family unanimity: precision, recall, false-positive rate
    tamper        RQ2: alter a registered run in every way we could think of; which layer notices?
    sensitivity   how many candidates survive when each gate moves?
    overlap       are benchmark formulas in the heads' training sets, and are the unseen ones harder?

"False positive" in `correlation` and `committee` means: wrong against the benchmark's reference, which is
computed for most benchmarks (class A). Only the experimental benchmarks speak about real materials.
"""

from __future__ import annotations

import copy
import json
import math
import shutil
import tempfile
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

from .committee import family_of

BATTERY = "na-voltage-mp (battery bench)"


# ----------------------------------------------------------------------------- data
def prediction_table(root: Path, name: str) -> tuple[pd.Series, pd.DataFrame]:
    """(reference by id, predictions: one column per model family) on the rows every family predicted."""
    root = Path(root)
    ref, cols = None, {}
    if name == BATTERY:
        for f in sorted((root / "results/bench").glob("*.csv")):
            if f.stem.endswith("-static"):
                continue
            df = pd.read_csv(f)
            df = df[df["ok"] == True].drop_duplicates("battery_id").set_index("battery_id")  # noqa: E712
            cols[family_of(df["model"].iloc[0])] = df["voltage_V"].astype(float)
            ref = df["mp_voltage_V"].astype(float) if ref is None else ref.combine_first(df["mp_voltage_V"].astype(float))
    else:
        for f in sorted((root / "results/benchmarks" / name).glob("*.csv")):
            df = pd.read_csv(f).drop_duplicates("id").set_index("id")
            model = json.loads(f.with_suffix(".json").read_text())["model"]
            cols[family_of(model)] = df["prediction"].astype(float)
            ref = df["value"].astype(float)
    if ref is None:
        raise FileNotFoundError(f"no predictions for {name} under {root}")
    p = pd.DataFrame(cols).replace([np.inf, -np.inf], np.nan).dropna()
    return ref.loc[p.index], p


def benchmark_names(root: Path) -> list[str]:
    from .benchmarks import benchmark_dirs, load

    names = [BATTERY] if list((Path(root) / "results/bench").glob("*.csv")) else []
    return names + [n for n in (load(d)["name"] for d in benchmark_dirs().values()) if list((Path(root) / "results/benchmarks" / n).glob("*.csv"))]


def kind_of(name: str) -> str:
    from .benchmarks import load

    return "dft" if name == BATTERY else load(name)["kind"]


# ----------------------------------------------------------------------------- error correlation
def effective_models(m: int, rho: float) -> float:
    """Size of a set of INDEPENDENT equal-variance models whose mean is as noisy as the mean of `m` models with mean
    pairwise error correlation rho: m / (1 + (m − 1) rho). It ranges from m (independent) to 1 (identical errors)."""
    return m / (1 + (m - 1) * max(rho, -1 / m))


def correlation_of(ref: pd.Series, p: pd.DataFrame, n_boot: int = 1000) -> dict:
    """Error correlations. Systematic bias is part of a shared error, but Pearson ignores it, so it is reported beside it."""
    err = p.sub(ref, axis=0)
    fams = list(p.columns)
    iu = np.triu_indices(len(fams), 1)
    e = err.to_numpy()
    r = np.corrcoef(e.T)
    rank = err.rank().to_numpy()
    rs = np.corrcoef(rank.T)
    rng = np.random.default_rng(0)
    boot = []
    for _ in range(n_boot):
        k = rng.integers(0, len(e), len(e))
        with np.errstate(invalid="ignore", divide="ignore"):
            boot.append(np.nanmean(np.corrcoef(e[k].T)[iu]))
    # tail dependence: both errors in their own worst fifth, relative to independence (1 = independent, 5 = always together)
    worst = err.abs().gt(err.abs().quantile(0.8)).to_numpy()
    lift = [float((worst[:, i] & worst[:, j]).mean() / max(worst[:, i].mean() * worst[:, j].mean(), 1e-12)) for i, j in zip(*iu)]
    # does the committee spread know when the committee is wrong?
    spread, mean_err = p.max(axis=1) - p.min(axis=1), err.mean(axis=1).abs()
    order = np.argsort(spread.to_numpy(), kind="stable")
    third = max(1, len(order) // 3)
    rho = float(np.mean(r[iu]))
    return {
        "n": len(p), "families": fams, "mae": {f: float(err[f].abs().mean()) for f in fams}, "bias": {f: float(err[f].mean()) for f in fams},
        "pearson": {f"{fams[i]}|{fams[j]}": float(r[i, j]) for i, j in zip(*iu)}, "spearman": {f"{fams[i]}|{fams[j]}": float(rs[i, j]) for i, j in zip(*iu)},
        "mean_rho": rho, "mean_rho_ci95": [float(np.nanpercentile(boot, 2.5)), float(np.nanpercentile(boot, 97.5))], "mean_spearman": float(np.mean(rs[iu])),
        "n_effective": effective_models(len(fams), rho), "tail_lift": float(np.mean(lift)), "committee_mae": float(mean_err.mean()),
        "best_single_mae": float(err.abs().mean().min()),
        "spread_vs_error_spearman": float(pd.Series(spread).corr(mean_err, method="spearman")),
        "committee_mae_low_spread_third": float(mean_err.to_numpy()[order[:third]].mean()), "committee_mae_high_spread_third": float(mean_err.to_numpy()[order[-third:]].mean()),
    }  # fmt: skip


def anion_class(formula: str) -> str:
    from pymatgen.core import Composition

    els = {e.symbol for e in Composition(formula).elements}
    if "O" in els and els & {"P", "S", "Si", "B", "As", "C", "N"}:
        return "polyanion"
    for e, label in (("F", "fluoride"), ("O", "oxide")):
        if e in els:
            return label
    if els & {"S", "Se", "Te"}:
        return "chalcogenide"
    return "halide" if els & {"Cl", "Br", "I"} else "intermetallic / other"


def correlation(root: Path = Path("."), names: list[str] | None = None) -> dict:
    root = Path(root)
    out: dict = {"benchmarks": {}}
    for n in names or benchmark_names(root):
        ref, p = prediction_table(root, n)
        if p.shape[1] >= 2 and len(p) >= 5:
            out["benchmarks"][n] = {"kind": kind_of(n), **correlation_of(ref, p)}
    if BATTERY in out["benchmarks"]:
        ref, p = prediction_table(root, BATTERY)
        f = next(iter(sorted((root / "results/bench").glob("*.csv"))))
        frame = pd.read_csv(f).drop_duplicates("battery_id").set_index("battery_id")["framework_formula"].reindex(p.index)
        cls = frame.map(anion_class)
        out["battery_by_chemistry"] = {str(c): correlation_of(ref[cls == c], p[cls == c]) for c in sorted(cls.unique()) if (cls == c).sum() >= 15}
    return out


# ----------------------------------------------------------------------------- RQ1: committee vs individual
def decision_gates(name: str) -> list[dict]:
    """The registered gates that act on the quantity a benchmark measures."""
    from .benchmarks import load
    from .domains import get_domain
    from .generic import is_generic
    from .target import load_target

    if name == BATTERY or load(name)["quantity"] == "voltage_V":
        t = load_target(None)
        return [{"gate": "voltage_window", "min": t["voltage_min_V"], "max": t["voltage_max_V"], "target": t["name"]}]
    b = load(name)
    out = []
    for tn in get_domain(b["domain"]).targets:
        t = load_target(tn)
        if is_generic(t):
            out += [{**g, "target": t["name"]} for g in t["gates"] if g["quantity"] == b["quantity"]]
    return out


def _passes(x, g: dict):
    return (x >= g.get("min", -math.inf)) & (x <= g.get("max", math.inf))


def decision_metrics(truth: np.ndarray, call: np.ndarray) -> dict:
    tp, fp = int((call & truth).sum()), int((call & ~truth).sum())
    fn, tn = int((~call & truth).sum()), int((~call & ~truth).sum())
    d = lambda a, b: a / b if b else None  # noqa: E731
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": d(tp, tp + fp), "recall": d(tp, tp + fn), "fpr": d(fp, fp + tn)}


def committee_value(root: Path = Path("."), names: list[str] | None = None, n_boot: int = 1000) -> dict:
    """Unanimous committees of every size on every benchmark that a registered gate acts on."""
    out = {}
    for n in names or benchmark_names(root):
        for g in decision_gates(n):
            ref, p = prediction_table(root, n)
            truth = _passes(ref, g).to_numpy()
            if not truth.any() or truth.all():
                continue
            calls = {f: _passes(p[f], g).to_numpy() for f in p.columns}
            sizes = {}
            for k in range(1, p.shape[1] + 1):
                ms = {"+".join(c): decision_metrics(truth, np.all([calls[f] for f in c], axis=0)) for c in combinations(p.columns, k)}
                avg = {m: (float(np.mean(v)) if (v := [x[m] for x in ms.values() if x[m] is not None]) else None) for m in ("precision", "recall", "fpr")}
                sizes[k] = {"n_committees": len(ms), **avg, "members": ms}
            # false positives an ideal committee of INDEPENDENT models would keep (product of the single-model FPRs)
            neg = ~truth
            indep = float(np.prod([calls[f][neg].mean() for f in p.columns]))
            full = np.all(list(calls.values()), axis=0)
            rng = np.random.default_rng(0)
            single = np.mean([calls[f] for f in p.columns], axis=0)
            diff = []
            for _ in range(n_boot):
                i = rng.integers(0, len(truth), len(truth))
                if neg[i].any():
                    diff.append(single[i][neg[i]].mean() - full[i][neg[i]].mean())
            out[f"{n} :: {g['gate']}"] = {
                "kind": kind_of(n), "target": g["target"], "window": [g.get("min"), g.get("max")], "n": len(truth), "n_true": int(truth.sum()), "by_size": sizes,
                "fpr_if_independent": indep, "fpr_reduction": float(np.mean(diff)), "fpr_reduction_ci95": [float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))],
            }  # fmt: skip
    return out


# ----------------------------------------------------------------------------- gate sensitivity
def _merge(screens: list[Path], target: dict) -> pd.DataFrame:
    from .committee import merge_generic, merge_screens
    from .generic import is_generic

    return (merge_generic if is_generic(target) else merge_screens)(screens, target)[0]


def survivors(screens: list[Path], target: dict) -> list[str]:
    g = _merge(screens, target)
    return sorted(g[(g["is_control"] == False) & (g["passes_target"] == True)]["candidate_id"])  # noqa: E712


def gate_variants(target: dict, shifts=(0.1, 0.25, 0.5)) -> list[tuple[str, str, dict]]:
    """(gate, change, modified target): each threshold tightened and relaxed by a fraction of its size, or removed.
    The scale of a window is its width; of a one-sided gate its magnitude (or the committee spread limit if it is 0)."""
    from .generic import is_generic

    out = []
    if is_generic(target):
        spread = {s["quantity"]: s["max"] for s in target.get("spreads", [])}
        for i, g in enumerate(target["gates"]):
            lo, hi = g.get("min"), g.get("max")
            scale = (hi - lo) if lo is not None and hi is not None else abs(lo if lo is not None else hi) or spread.get(g["quantity"], 0.1)
            for s in shifts:
                for sign, word in ((-1, "tighter"), (1, "looser")):
                    t = copy.deepcopy(target)
                    if lo is not None:
                        t["gates"][i]["min"] = lo - sign * s * scale
                    if hi is not None:
                        t["gates"][i]["max"] = hi + sign * s * scale
                    if lo is None or hi is None or t["gates"][i]["min"] <= t["gates"][i]["max"]:
                        out.append((g["gate"], f"{100 * s:.0f} % {word}", t))
            t = copy.deepcopy(target)
            t["gates"].pop(i)
            out.append((g["gate"], "removed", t))
        for i, g in enumerate(target.get("spreads", [])):
            for s in shifts:
                for sign, word in ((-1, "tighter"), (1, "looser")):
                    t = copy.deepcopy(target)
                    t["spreads"][i]["max"] = g["max"] * (1 + sign * s)
                    out.append((f"{g['quantity']}_models_agree", f"{100 * s:.0f} % {word}", t))
            t = copy.deepcopy(target)
            t["spreads"].pop(i)
            out.append((f"{g['quantity']}_models_agree", "removed", t))
        return out
    loose = {"voltage_min_V": -1, "specific_energy_min_Wh_per_kg": -1, "voltage_max_V": 1, "delta_volume_max": 1, "ehull_max_eV_per_atom": 1, "committee_voltage_spread_max_V": 1}
    width = target["voltage_max_V"] - target["voltage_min_V"]
    for k, direction in loose.items():
        scale = width if k.startswith("voltage_m") else abs(target[k])
        for s in shifts:
            for sign, word in ((-1, "tighter"), (1, "looser")):
                out.append((k, f"{100 * s:.0f} % {word}", {**target, k: target[k] + sign * direction * s * scale}))
        out.append((k, "removed", {**target, k: -1e9 if direction < 0 else 1e9}))
    return out


def sensitivity(root: Path = Path(".")) -> dict:
    """Post-hoc by construction: the registered target never changes; this only shows how much each threshold decides."""
    out = {}
    for f in sorted((Path(root) / "results").glob("**/screen/run.json")):
        run = json.loads(f.read_text())
        target = json.loads((f.parent / "target.json").read_text())
        screens = [f.parent / Path(s).name for s in run["screens"]]
        base = set(survivors(screens, target))
        rows = []
        for gate, change, t in gate_variants(target):
            now = set(survivors(screens, t))
            rows.append({"gate": gate, "change": change, "n": len(now), "gained": len(now - base), "lost": len(base - now)})
        out[run["domain"]] = {"target": target["name"], "n_candidates": run["n_candidates"], "n_registered": len(base), "variants": rows}
    return out


# ----------------------------------------------------------------------------- training overlap
def overlap(root: Path = Path("."), cache_dir: Path = Path(".cache")) -> dict:
    """Formula overlap between each property head's training rows and its held-out test rows (needs the datasets in the cache)."""
    from pymatgen.core import Composition, Structure

    from .benchmarks import benchmark_dirs, load
    from .heads import PROPERTIES, load_dataset, matbench_folds

    def formula(s) -> str:
        if isinstance(s, dict) and "sites" in s:
            c: dict[str, float] = {}
            for site in s["sites"]:
                for sp in site["species"]:
                    c[sp["element"]] = c.get(sp["element"], 0) + sp["occu"]
            return Composition(c).reduced_formula
        return Structure.from_dict(s).composition.reduced_formula

    out = {}
    for d in benchmark_dirs().values():
        b = load(d)
        if not b["evaluator"].startswith("head:"):
            continue
        ids, structs, _ = load_dataset(PROPERTIES[b["evaluator"].split(":", 1)[1]]["dataset"], cache_dir)
        test_ids = set(map(str, pd.read_csv(Path(b["_dir"]) / "reference.csv")["id"]))
        f = {str(i): formula(s) for i, s in zip(ids, structs)}
        fold0 = {str(ids[i]) for i in matbench_folds(len(ids))[0]}
        train = {f[i] for i in f if i not in fold0}
        hit = [i for i in test_ids if i in f]
        seen = {i for i in hit if f[i] in train}
        rec = {"n_test": len(hit), "row_overlap": len(test_ids - fold0), "formula_overlap": len(seen) / max(1, len(hit)), "mae": {}}
        try:
            ref, p = prediction_table(root, b["name"])
        except FileNotFoundError:
            ref, p = None, None
        if p is not None:
            m = np.array([str(i) in seen for i in p.index])
            for fam in p.columns:
                e = (p[fam] - ref).abs().to_numpy()
                rec["mae"][fam] = {"formula_seen": float(e[m].mean()) if m.any() else None, "formula_unseen": float(e[~m].mean()) if (~m).any() else None}
        out[b["name"]] = rec
    return out


# ----------------------------------------------------------------------------- RQ2: tamper campaign
def tamper(run_dir: Path, commitment_file: Path, reveal_file: Path, lean_dir: Path | None = None, ledger_file: Path | None = None) -> dict:
    """Attack copies of a registered run. For every attack: did the hash, the Python re-check, Lean, the ledger chain or the target lock notice?

    `missed` entries are kept in the report: they are the attacks only a public timestamp or a re-run can catch."""
    import gzip
    import re

    from .certify import check_lean_file, run_lake
    from .commit import commit, verify
    from .governance import target_hash
    from .ledger import verify_chain

    run_dir = Path(run_dir)
    public, reveal = json.loads(Path(commitment_file).read_text()), json.loads(Path(reveal_file).read_text())
    run = json.loads((run_dir / "run.json").read_text())
    names = public["files"]
    attacks: list[dict] = []
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "run"

        def fresh() -> list[Path]:
            shutil.rmtree(work, ignore_errors=True)
            work.mkdir()
            for n in names:
                shutil.copy(run_dir / n, work / n)
            return [work / n for n in names]

        files = fresh()
        if not verify(files, reveal["salt"], public["sha256"]):
            raise SystemExit("the untouched files do not match the commitment: nothing to attack")
        control = {"attack": "none (control)", "layer": "hash", "caught": False, "expected": False}

        screen = next(n for n in names if n.endswith(".csv") and n != "committee.csv")

        def edit_csv(name: str, column: str, change):
            def go():
                df = pd.read_csv(work / name)
                k = df.index[df[column].notna() & (df.get("is_control", False) == False)][0]  # noqa: E712
                df.loc[k, column] = change(df.loc[k, column])
                df.to_csv(work / name, index=False)
            return go  # fmt: skip

        def edit_target():
            t = json.loads((work / "target.json").read_text())
            if "gates" in t:
                g = t["gates"][0]
                key = "min" if "min" in g else "max"
                g[key] = g[key] - 0.1 if key == "min" else g[key] + 0.1
            else:
                t["voltage_min_V"] -= 0.1
            (work / "target.json").write_text(json.dumps(t, indent=2, sort_keys=True))

        def edit_inputs():
            with gzip.open(work / "inputs.json.gz", "rt") as fh:
                d = json.load(fh)
            s = next(iter(next(iter(d.values())).values()))
            s["lattice"]["matrix"][0][0] += 0.001
            with gzip.open(work / "inputs.json.gz", "wt") as fh:
                json.dump(d, fh)

        def edit_checkpoint():
            t = (work / "checkpoints.json").read_text()
            m = re.search(r'"sha256": "([0-9a-f]{64})"', t)
            (work / "checkpoints.json").write_text(t.replace(m.group(1), m.group(1)[::-1], 1))

        def drop_row():
            df = pd.read_csv(work / screen)
            df.iloc[1:].to_csv(work / screen, index=False)

        cols = pd.read_csv(run_dir / screen, nrows=1).columns
        battery = "voltage_V" in cols
        first = "voltage_V" if battery else next(q for q in json.loads((run_dir / "target.json").read_text())["raw"])
        edits = [
            (f"raise one model's {first} by 1e-5", edit_csv(screen, first, lambda v: v + 1e-5)),
            ("raise a model's total energy output by 1 meV", edit_csv(screen, "e_dis_fu" if battery else "energy_per_atom_eV" if "energy_per_atom_eV" in cols else first, lambda v: v + 1e-3)),
            ("change the committee verdict of one candidate", edit_csv("committee.csv", "passes_target", lambda v: not v)),
            ("delete an unfavourable row", drop_row),
            ("move a target threshold", edit_target),
            ("stretch one input lattice vector by 0.001 Å", edit_inputs),
            ("claim a different model checkpoint", edit_checkpoint),
        ]  # fmt: skip
        if battery:
            edits.insert(1, ("raise one model's capacity by 1 mAh/g", edit_csv(screen, "capacity_mAh_g", lambda v: v + 1)))
        for label, go in edits:
            if label.startswith("stretch") and "inputs.json.gz" not in names:
                continue
            files = fresh()
            go()
            attacks.append({"attack": label, "layer": "commitment hash", "caught": not verify(files, reveal["salt"], public["sha256"]), "expected": True})

        files = fresh()
        edits[0][1]()
        again = commit(files, Path(tmp) / "again")
        salt = json.loads(next((Path(tmp) / "again" / "private").glob("*.json")).read_text())["salt"]
        attacks.append({"attack": "edit the predictions, then make a NEW commitment", "layer": "commitment hash", "caught": not verify(files, salt, again["sha256"]), "expected": False,
                        "note": "self-consistent by design; only the public timestamp of the first hash exposes it"})  # fmt: skip
        published = Path(commitment_file).read_text()  # what was pushed / posted at registration time
        attacks.append({"attack": "edit the predictions, then make a NEW commitment", "layer": "public registration", "caught": again["sha256"] not in published, "expected": True,
                        "note": "the new hash is not the registered one; citing a new registration instead moves the server-side time (`ttp-arena verify-registration`) past the original"})  # fmt: skip
        attacks.append({"attack": "fabricate a model output BEFORE committing", "layer": "commitment hash", "caught": False, "expected": False,
                        "note": "a hash proves when, not whether a number is true; `ttp-arena reproduce` from inputs.json.gz exposes it"})  # fmt: skip

        # the locked target in the package
        t = json.loads((run_dir / "target.json").read_text())
        f = Path(tmp) / "t.json"
        f.write_text(json.dumps(t))
        h0 = target_hash(f)
        fresh()
        edit_target()
        attacks.append({"attack": "edit a released target file", "layer": "target lock", "caught": target_hash(work / "target.json") != h0, "expected": True})

        # certificates: worsen / improve a number, fake the verdict
        from .pipelines import candidate_file_stem

        certs = [c["candidate"] for c in run.get("certificates", []) if c.get("clears")]
        src = Path(lean_dir or "lean-claims") / "Claims" / f"{candidate_file_stem(certs[0])}.lean" if certs else None
        if src is not None and src.exists():
            text = src.read_text(encoding="utf-8")
            numbers = list(re.finditer(r"(?<=raw := \[)[^\]]*(?=\])", text)) or list(re.finditer(r"(?<=eDis := )\(?-?\d+\)?", text))
            variants = []
            if numbers:
                m = numbers[0]
                broken = re.sub(r"-?\d+", lambda x: str(int(x.group(0)) - 5_000_000), m.group(0), count=1)
                variants.append(("change a raw model number inside a Lean certificate so that a gate fails", text[: m.start()] + broken + text[m.end() :]))
            for label, body in variants:
                c = Path(tmp) / "Tampered.lean"
                c.write_text(body, encoding="utf-8")
                try:
                    caught = not check_lean_file(c)["agrees"]
                except Exception:
                    caught = True
                attacks.append({"attack": label, "layer": "Python re-check", "caught": caught, "expected": True})
                if shutil.which("lake"):
                    from .certify import lean_template_dir

                    proj = Path(tmp) / "lean"
                    shutil.copytree(lean_template_dir(), proj, dirs_exist_ok=True)
                    stem = src.stem
                    (proj / "Claims" / f"{stem}.lean").write_text(body, encoding="utf-8")
                    cl = proj / "Claims.lean"
                    cl.write_text((cl.read_text() if cl.exists() else "") + f"\nimport Claims.{stem}\n")
                    ok, _ = run_lake(proj)
                    attacks.append({"attack": label, "layer": "Lean kernel", "caught": ok is False, "expected": True})

        if ledger_file and Path(ledger_file).exists():
            lines = Path(ledger_file).read_text().splitlines()
            if lines:
                r = json.loads(lines[0])
                r["summary"] += " (edited)"
                lf = Path(tmp) / "ledger.jsonl"
                lf.write_text("\n".join([json.dumps(r), *lines[1:]]) + "\n")
                attacks.append({"attack": "rewrite an old ledger record", "layer": "ledger hash chain", "caught": not verify_chain(lf)[0], "expected": True})
                from .ledger import head_path, verify_extends, write_head

                lf.write_text("\n".join(lines) + "\n")
                write_head(lf)  # the head anchor written by every append
                lf.write_text("\n".join(lines[:-1]) + "\n")
                attacks.append({"attack": "drop the newest ledger record", "layer": "ledger head anchor", "caught": not verify_chain(lf)[0], "expected": True})
                write_head(lf)
                attacks.append({"attack": "drop the newest ledger record AND rewrite the head anchor", "layer": "ledger head anchor", "caught": not verify_chain(lf)[0], "expected": False,
                                "note": "self-consistent once both files are rewritten"})  # fmt: skip
                original = [json.loads(x) for x in lines if x.strip()]
                attacks.append({"attack": "drop the newest ledger record AND rewrite the head anchor", "layer": "public-history prefix check (CI)",
                                "caught": not verify_extends(original, [json.loads(x) for x in lines[:-1] if x.strip()])[0], "expected": True,
                                "note": "CI runs `ttp-arena ledger verify --against <base>` on every push and pull request"})  # fmt: skip
                head_path(lf).unlink(missing_ok=True)
    return {"run": str(run_dir), "domain": run["domain"], "commitment": public["sha256"], "control": control, "attacks": attacks,
            "n_attacks": len(attacks), "n_caught": sum(a["caught"] for a in attacks), "as_expected": all(a["caught"] == a["expected"] for a in attacks)}  # fmt: skip


# ----------------------------------------------------------------------------- P2: candidate-level uncertainty
def conformal_q(abs_err, alpha: float = 0.1) -> float:
    """Split-conformal quantile. Infinite when n is too small for the requested coverage (n < 1/alpha - 1)."""
    e = np.sort(np.asarray(abs_err, dtype=float))
    k = int(np.ceil((len(e) + 1) * (1 - alpha)))
    return float("inf") if k > len(e) else float(e[k - 1])


def calibration(root: Path = Path("."), alpha: float = 0.1) -> dict:
    """90 % split-conformal interval on the committee-mean voltage of every candidate that passed the battery target,
    calibrated once on Materials Project voltages and once on measured voltages, and whether the MP-calibrated interval
    covers the measurements (calibration transfer)."""
    root = Path(root)
    out: dict = {"alpha": alpha, "calibration_sets": {}, "candidates": []}
    for name in (BATTERY, "na-voltage-exp-v1"):
        ref, p = prediction_table(root, name)
        mean = p.mean(axis=1)
        err = (mean - ref.reindex(mean.index)).abs().dropna()
        out["calibration_sets"][name] = {"n": int(len(err)), "q": conformal_q(err, alpha), "kind": kind_of(name)}
    q_mp = out["calibration_sets"][BATTERY]["q"]
    ref_x, p_x = prediction_table(root, "na-voltage-exp-v1")
    m_x = p_x.mean(axis=1)
    covered = ((m_x - ref_x.reindex(m_x.index)).abs() <= q_mp).dropna()
    out["mp_interval_covers_measured"] = {"n": int(len(covered)), "covered": int(covered.sum())}
    run = json.loads((root / "results/screen/run.json").read_text())
    preds = pd.concat([pd.read_csv(root / s, usecols=["candidate_id", "voltage_V"]).set_index("candidate_id")["voltage_V"].rename(Path(s).stem) for s in run["screens"]], axis=1)
    for c in (x["candidate"] for x in run.get("certificates", [])):
        v = preds.loc[c].astype(float)
        out["candidates"].append({"candidate": c, "committee_mean_V": float(v.mean()), "spread_V": float(v.max() - v.min()),
                                  **{f"half_width_{n}": out["calibration_sets"][n]["q"] for n in out["calibration_sets"]}})  # fmt: skip
    return out


def calibration_markdown(c: dict) -> str:
    sets = c["calibration_sets"]
    hw = lambda q: "unbounded" if q == float("inf") else f"± {q:.2f} V"  # noqa: E731
    L = ["# Candidate-level uncertainty", "", "Generated by `ttp-arena study calibration`.", "",
         f"Split-conformal {100 * (1 - c['alpha']):.0f} % intervals on the committee-mean voltage. The residuals of the committee mean on a benchmark calibrate the interval; "
         "the guarantee holds only if candidates are exchangeable with that benchmark, which substituted candidates are not guaranteed to be.", "",
         "| calibration set | reference | n | half-width |", "|---|---|---|---|"]  # fmt: skip
    L += [f"| {n} | {v['kind']} | {v['n']} | {hw(v['q'])} |" for n, v in sets.items()]
    cv = c["mp_interval_covers_measured"]
    L += ["", f"The interval calibrated on Materials Project voltages covers **{cv['covered']} of {cv['n']}** measured voltages. "
          "With so few measurements, an interval calibrated on measurements alone is unbounded at this coverage: more measured references are needed, not a narrower formula.", "",
          "| candidate | committee mean (V) | model spread (V) | " + " | ".join(f"interval, {n}" for n in sets) + " |", "|---|---|---|" + "---|" * len(sets)]  # fmt: skip
    for r in c["candidates"]:
        m = r["committee_mean_V"]
        cells = ["unbounded" if r[f"half_width_{n}"] == float("inf") else f"{m - r[f'half_width_{n}']:.2f} – {m + r[f'half_width_{n}']:.2f}" for n in sets]
        L.append(f"| `{r['candidate']}` | {m:.2f} | {r['spread_V']:.2f} | " + " | ".join(cells) + " |")
    return "\n".join(L) + "\n"


# ----------------------------------------------------------------------------- staged novelty of the candidates that passed
NOVELTY_TERMS = {"battery": (["voltage", "cathode", "electrode", "sodium-ion", "na-ion", "capacity"], "sodium")}


def novelty(root: Path = Path(".")) -> dict:
    import gzip

    from pymatgen.core import Structure

    from .prior_art import novelty as one

    out = {}
    for f in sorted(Path(root).glob("results/**/screen/run.json")):
        run = json.loads(f.read_text())
        certs = [c["candidate"] for c in run.get("certificates", []) if c.get("clears")]
        if not certs:
            continue
        with gzip.open(f.parent / "inputs.json.gz", "rt") as fh:
            inputs = json.load(fh)
        terms, ctx = NOVELTY_TERMS.get(run["domain"], ([run["target"]], ""))
        out[run["domain"]] = [one(c, Structure.from_dict(inputs[c]["discharged"] if "discharged" in inputs[c] else next(iter(inputs[c].values()))), terms, ctx) for c in certs]
    return out


def novelty_markdown(n: dict) -> str:
    L = ["# Staged prior-art check of the candidates that passed", "", "Generated by `ttp-arena study novelty`. Stages: composition, Materials Project structure match, "
         "OpenAlex literature with DOIs, property-specific mentions, classification. **No class means novel**: every row waits for a human verdict.", "",
         "| domain | candidate | reduced formula | MP entries of the composition | same structure as | works found | works naming the property | class | human verdict |",
         "|---|---|---|---|---|---|---|---|---|"]  # fmt: skip
    for d, rows in n.items():
        for r in rows:
            st = r["structure"]
            L.append(f"| {d} | `{r['candidate']}` | {r['composition']['reduced']} | {', '.join(st['mp_ids'] or []) or ('error' if st['mp_ids'] is None else 'none')} | "
                     f"{', '.join(st['same_structure'] or []) or '–'} | {r['n_works']}{'' if r['literature_search_complete'] else ' (incomplete)'} | {len(r['property_works'])} | "
                     f"{r['class']} | pending |")  # fmt: skip
    L += ["", "Works that name the property (DOI):", ""]
    L += [f"* `{r['candidate']}`: " + "; ".join(f"{w['doi'] or w['title']} ({w['year']})" for w in r["property_works"][:8]) for rows in n.values() for r in rows if r["property_works"]]
    return "\n".join(L) + "\n"


# ----------------------------------------------------------------------------- reports
def _f(x, d: int = 2) -> str:
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}"


def correlation_markdown(c: dict) -> str:
    L = ["# Are the models independent? Measured error correlation", "", "Generated by `ttp-arena study correlation`.", "",
         "The committee consists of **architecturally distinct model families**. That is not statistical independence: most are trained on "
         "Materials-Project-style PBE data, so they can share the same mistake. This page measures how much.", "",
         "* **ρ** mean pairwise Pearson correlation of the errors (prediction − reference), with a bootstrap 95 % interval.",
         "* **N_eff** = M / (1 + (M − 1)ρ): the number of truly independent models the committee is worth.",
         "* **tail lift**: how much more often two models are both in their worst fifth than independent models would be (1 = independent, 5 = always together).",
         "* **spread ↔ error**: Spearman correlation of committee spread with the error of the committee mean. Near 0 means that agreement says nothing about correctness.", "",
         "| benchmark | reference | n | M | ρ [95 %] | N_eff | tail lift | spread ↔ error | committee MAE | best single MAE | MAE, most agreeing third | MAE, least agreeing third |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]  # fmt: skip
    row = lambda n, kind, r: (f"| {n} | {kind} | {r['n']} | {len(r['families'])} | {_f(r['mean_rho'])} [{_f(r['mean_rho_ci95'][0])}, {_f(r['mean_rho_ci95'][1])}] | {_f(r['n_effective'], 1)} | "  # noqa: E731
                              f"{_f(r['tail_lift'], 1)} | {_f(r['spread_vs_error_spearman'])} | {_f(r['committee_mae'], 3)} | {_f(r['best_single_mae'], 3)} | "
                              f"{_f(r['committee_mae_low_spread_third'], 3)} | {_f(r['committee_mae_high_spread_third'], 3)} |")  # fmt: skip
    L += [row(n, r["kind"], r) for n, r in c["benchmarks"].items()]
    if c.get("battery_by_chemistry"):
        L += ["", "## Sodium electrodes by chemistry", "", L[L.index(next(x for x in L if x.startswith("| benchmark")))].replace("benchmark", "framework class", 1), "|---" * 12 + "|"]
        L += [row(n, "dft", r) for n, r in c["battery_by_chemistry"].items()]
    L += ["", "## Pairwise error correlation (Pearson)", ""]
    pairs = sorted({k for r in c["benchmarks"].values() for k in r["pearson"]})
    L += ["| benchmark | " + " | ".join(p.replace("|", " – ") for p in pairs) + " |", "|---" * (len(pairs) + 1) + "|"]
    L += [f"| {n} | " + " | ".join(_f(r["pearson"].get(p)) for p in pairs) + " |" for n, r in c["benchmarks"].items()]
    return "\n".join(L) + "\n"


def committee_markdown(c: dict) -> str:
    L = ["# RQ1: one model or a committee?", "", "Generated by `ttp-arena study committee`.", "",
         "For every benchmark on which a *registered* target gate acts, the gate is applied to each model's prediction and to the benchmark's reference value. A committee says yes only "
         "when **every** member does. Values are averages over all committees of that size. The gates were fixed before this study.", "",
         "*FPR if independent* is the false-positive rate a full committee would have if the models erred independently. The gap to the measured value is the price of correlated errors.", "",
         "| benchmark :: gate | reference | n (true) | models | precision | recall | FPR | FPR if independent (full committee) |", "|---|---|---|---|---|---|---|---|"]  # fmt: skip
    for n, r in c.items():
        last = max(r["by_size"])
        for k, s in r["by_size"].items():
            L.append(f"| {n if k == min(r['by_size']) else ''} | {r['kind'] if k == min(r['by_size']) else ''} | {r['n']} ({r['n_true']}) | {k} | {_f(s['precision'])} | {_f(s['recall'])} | "
                     f"{_f(s['fpr'], 3)} | {_f(r['fpr_if_independent'], 4) if k == last else ''} |")  # fmt: skip
    L += ["", "| benchmark :: gate | FPR reduction, single model → full committee [95 %] |", "|---|---|"]
    L += [f"| {n} | {_f(r['fpr_reduction'], 3)} [{_f(r['fpr_reduction_ci95'][0], 3)}, {_f(r['fpr_reduction_ci95'][1], 3)}] |" for n, r in c.items()]
    return "\n".join(L) + "\n"


def tamper_markdown(t: dict) -> str:
    L = ["# RQ2: tamper campaign", "", "Generated by `ttp-arena study tamper`.", "",
         f"Every attack was made on a copy of the registered `{t['domain']}` run (commitment `{t['commitment']}`). **{t['n_caught']} of {t['n_attacks']}** checks raised the alarm; "
         "the ones that did not are listed too, because they show what this design cannot do by itself.", "",
         "| attack | layer | caught | note |", "|---|---|---|---|"]  # fmt: skip
    L += [f"| {a['attack']} | {a['layer']} | {'**yes**' if a['caught'] else 'no'} | {a.get('note', '')} |" for a in t["attacks"]]
    return "\n".join(L) + "\n"


def sensitivity_markdown(s: dict) -> str:
    L = ["# Gate sensitivity", "", "Generated by `ttp-arena study sensitivity`.", "",
         "Post-hoc analysis: registered targets are locked and were not changed. Each threshold is moved by a fraction of its size (of the window width for two-sided gates), one at a time, "
         "and the committee is recomputed. *Hull energies exist only for candidates that pass every other registered gate and a few more, so loosening another gate can under-count survivors.*"]  # fmt: skip
    for d, r in s.items():
        gates = list(dict.fromkeys(v["gate"] for v in r["variants"]))
        changes = list(dict.fromkeys(v["change"] for v in r["variants"]))
        look = {(v["gate"], v["change"]): v["n"] for v in r["variants"]}
        L += ["", f"## {d}: `{r['target']}`, {r['n_registered']} of {r['n_candidates']} pass as registered", "", "| gate | " + " | ".join(changes) + " |", "|---" * (len(changes) + 1) + "|"]
        L += [f"| {g} | " + " | ".join(str(look.get((g, c), "–")) for c in changes) + " |" for g in gates]
    return "\n".join(L) + "\n"


def overlap_markdown(o: dict) -> str:
    L = ["# Training / test overlap", "", "Generated by `ttp-arena study overlap`.", "",
         "* **Property heads.** Test rows are never training rows. The same *formula* (another polymorph or a duplicate) can be on both sides; this table counts it and splits the error.",
         "* **Interatomic potentials.** All five families are pre-trained on Materials-Project-derived relaxations. Materials Project structures used in benchmarks and screens must be assumed "
         "to be in, or near, their training data. Agreement with Materials Project energies is therefore class A evidence and not a generalization test.", "",
         "| benchmark | test rows | shared rows | formula also in training | family | MAE, formula seen | MAE, formula unseen |", "|---|---|---|---|---|---|---|"]  # fmt: skip
    for n, r in o.items():
        for i, (f, m) in enumerate(r["mae"].items() or [("–", {"formula_seen": None, "formula_unseen": None})]):
            head = f"| {n} | {r['n_test']} | {r['row_overlap']} | {100 * r['formula_overlap']:.0f} % " if i == 0 else "| | | | "
            L.append(f"{head}| {f} | {_f(m['formula_seen'], 3)} | {_f(m['formula_unseen'], 3)} |")
    return "\n".join(L) + "\n"


DOCS = {"calibration": "CALIBRATION.md", "novelty": "PRIOR_ART.md", "correlation": "INDEPENDENCE.md", "committee": "COMMITTEE.md", "tamper": "TAMPER.md", "sensitivity": "SENSITIVITY.md", "overlap": "OVERLAP.md"}
