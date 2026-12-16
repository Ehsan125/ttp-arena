"""The benchmark registry: open, hash-locked reference sets that anyone can contribute and every
model is scored against in exactly the same way, with kernel-checked scores.

A benchmark is a folder (built-in ones live in ``ttp_arena/benchmark_data/<name>/``):

    benchmark.json   what is measured, against what, from where (DOI, license), how a model is
                     evaluated (``evaluator``), which domain quantities it covers
    reference.csv    the ground truth: ``id, value`` plus evaluator inputs (or a pinned input file)

Rules (the same as for targets):

1. **Immutable once released.** ``ttp_arena/benchmark_data/LOCK.json`` pins the SHA-256 of every
   benchmark (definition + reference values). A changed reference is a new version, never an edit.
2. **Sourced.** Every benchmark names its origin (DOI or URL) and license; experimental and DFT
   references are labelled as such.
3. **Same evaluation for everybody.** A model is evaluated by a registered evaluator, on the
   locked rows, and the predictions are written next to the score (``results/benchmarks/``).
4. **Kernel-checked scores.** ``certify`` writes the reference and predictions as integers into
   Lean (``TtpArena/Bench.lean``); the kernel re-computes the error sum, so the leaderboard MAE is
   a theorem. ``check`` re-computes the same integers in Python, without Lean.

Contribute a benchmark: ``ttp-arena benchmark new NAME --domain D --reference my.csv ...`` writes
the folder; open a pull request; CI checks it; maintainers lock it; the leaderboard picks it up.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import math
from importlib import resources
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

SCALE = 10**6
SHARD = 2000  # rows per Lean module (about 15 s of kernel time each)

REQUIRED = ["name", "version", "domain", "quantity", "unit", "kind", "source", "license", "evaluator", "description"]
KINDS = {"experimental", "dft", "literature"}


# ----------------------------------------------------------------------------- loading and locking
def builtin_dir() -> Path:
    return Path(str(resources.files("ttp_arena").joinpath("benchmark_data")))


def benchmark_dirs(extra: list[Path] | None = None) -> dict[str, Path]:
    out = {}
    for root in [builtin_dir(), *(extra or [])]:
        for p in sorted(Path(root).glob("*/benchmark.json")):
            out[p.parent.name] = p.parent
    return out


def load(name_or_path: str | Path) -> dict:
    p = Path(name_or_path)
    d = p if (p / "benchmark.json").exists() else benchmark_dirs().get(str(name_or_path).replace("-", "_"))
    if d is None:
        raise SystemExit(f"Unknown benchmark {name_or_path!r}. Available: {', '.join(benchmark_dirs())}")
    b = json.loads((d / "benchmark.json").read_text())
    b["_dir"] = str(d)
    return b


def reference(b: dict) -> pd.DataFrame:
    df = pd.read_csv(Path(b["_dir"]) / b.get("reference", "reference.csv"), dtype={"id": str})
    if not {"id", "value"} <= set(df.columns):
        raise ValueError(f"{b['name']}: reference.csv needs 'id' and 'value' columns")
    return df


def benchmark_hash(d: Path) -> str:
    """SHA-256 over the canonical definition and the exact bytes of every reference file."""
    d = Path(d)
    meta = json.loads((d / "benchmark.json").read_text())
    h = hashlib.sha256(json.dumps(meta, sort_keys=True, separators=(",", ":")).encode())
    for f in sorted(p for p in d.iterdir() if p.is_file() and p.name != "benchmark.json" and not p.name.startswith(".")):
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()


def lock_path() -> Path:
    return builtin_dir() / "LOCK.json"


def validate(b: dict) -> list[str]:
    problems = [f"{b.get('name', '?')}: missing '{k}'" for k in REQUIRED if not b.get(k)]
    if b.get("kind") and b["kind"] not in KINDS:
        problems.append(f"{b['name']}: kind must be one of {sorted(KINDS)}")
    ev = str(b.get("evaluator", "")).split(":")[0]
    if ev and ev not in EVALUATORS:
        problems.append(f"{b['name']}: unknown evaluator '{ev}' (known: {', '.join(sorted(EVALUATORS))})")
    try:
        ref = reference(b)
        if ref["id"].duplicated().any():
            problems.append(f"{b['name']}: duplicate ids in reference.csv")
        if not np.isfinite(ref["value"].astype(float)).all():
            problems.append(f"{b['name']}: non-finite reference values")
    except Exception as exc:
        problems.append(f"{b.get('name', '?')}: {exc}")
    return problems


def check_benchmarks() -> list[str]:
    lock = json.loads(lock_path().read_text()) if lock_path().exists() else {}
    problems = []
    for name, d in benchmark_dirs().items():
        b = load(d)
        problems += validate(b)
        h = benchmark_hash(d)
        if name not in lock:
            problems.append(f"benchmark {name} is not in benchmark_data/LOCK.json yet (run `ttp-arena benchmark lock`)")
        elif lock[name] != h:
            problems.append(f"benchmark {name} CHANGED after it was locked: publish a new version instead")
    return problems


def lock_new() -> dict:
    lock = json.loads(lock_path().read_text()) if lock_path().exists() else {}
    for name, d in benchmark_dirs().items():
        if name not in lock and not validate(load(d)):
            lock[name] = benchmark_hash(d)
    lock_path().write_text(json.dumps(dict(sorted(lock.items())), indent=2) + "\n")
    return lock


# ----------------------------------------------------------------------------- evaluators
EVALUATORS: dict[str, Callable] = {}


def _infrastructure_error(exc: BaseException) -> bool:
    """Out-of-memory and CUDA errors say nothing about the model: never record them as a failed row."""
    text = f"{type(exc).__name__}: {exc}".lower()
    return "out of memory" in text or "cuda error" in text or "outofmemoryerror" in text or "acceleratorerror" in text


def evaluator(name: str):
    def deco(f):
        EVALUATORS[name] = f
        return f

    return deco


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pinned_input(b: dict, cache_dir: Path) -> Path:
    """Download the benchmark's pinned input file once and verify its SHA-256 (never trust a mirror)."""
    spec = b["inputs"]
    path = Path(cache_dir) / "external" / b["name"] / spec["file"]
    if not path.exists():
        import requests

        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        with requests.get(spec["url"], stream=True, timeout=600) as r:
            r.raise_for_status()
            with tmp.open("wb") as fh:
                for chunk in r.iter_content(1 << 20):
                    fh.write(chunk)
        tmp.rename(path)
    got = _sha256_file(path)
    if got != spec["sha256"]:
        raise ValueError(f"{b['name']}: input file hash {got} != pinned {spec['sha256']}")
    return path


@evaluator("head")
def eval_head(model: str, b: dict, ref: pd.DataFrame, cache_dir: Path, device: str | None) -> pd.Series:
    """`head:<property>`: a family's property head on the dataset named by the property, row ids = dataset ids."""
    from .heads import PROPERTIES, feature_file, featurize, head_path, load_dataset, predict_matrix

    prop = b["evaluator"].split(":", 1)[1]
    cfg = PROPERTIES[prop]
    ids, structures, _ = load_dataset(cfg["dataset"], cache_dir)
    pos = {str(k): i for i, k in enumerate(ids)}
    rows = [pos[i] for i in ref["id"]]
    X = featurize(model, [structures[i] for i in rows], [ids[i] for i in rows],
                  feature_file(model, cfg["dataset"], cache_dir), device)  # fmt: skip
    return pd.Series(predict_matrix(head_path(model, prop), X), index=ref["id"].values)


@evaluator("phonon_last_peak")
def eval_phonon_peak(model: str, b: dict, ref: pd.DataFrame, cache_dir: Path, device: str | None) -> pd.Series:
    """Relax the Matbench structure with the model, then the highest phonon-DOS peak (cm^-1)."""
    from pymatgen.core import Structure
    from pymatgen.io.ase import AseAtomsAdaptor
    from tqdm import tqdm

    from .calculators import load_calculator, model_tag
    from .dielectrics import lattice_dynamics
    from .heads import load_matbench
    from .relax import Relaxer

    ids, structures, _ = load_matbench("matbench_phonons", cache_dir)
    pos = {str(k): i for i, k in enumerate(ids)}
    calc = load_calculator(model, device)
    relaxer = Relaxer(calc, model, fmax=0.01, steps=400, cache_path=Path(cache_dir) / f"relax_{model_tag(model)}.jsonl")
    out = {}
    for i in tqdm(ref["id"], desc=f"{b['name']} {model}"):
        try:
            rec = relaxer.run(Structure.from_dict(structures[pos[i]]), relax=True)
            out[i] = lattice_dynamics(AseAtomsAdaptor.get_atoms(rec["structure"]), calc, model, cache_dir)["last_dos_peak_cm1"]
        except Exception as exc:
            if _infrastructure_error(exc):
                raise
            out[i] = math.nan
    return pd.Series(out)


@evaluator("slack_kappa")
def eval_slack(model: str, b: dict, ref: pd.DataFrame, cache_dir: Path, device: str | None) -> pd.Series:
    """Relax a prototype crystal, phonons at three volumes, Slack log10 κ(300 K)."""
    from pymatgen.io.ase import AseAtomsAdaptor

    from .calculators import load_calculator, model_tag
    from .dielectrics import lattice_dynamics
    from .domains.insulator import prototype
    from .relax import Relaxer

    calc = load_calculator(model, device)
    relaxer = Relaxer(calc, model, fmax=0.01, steps=400, cache_path=Path(cache_dir) / f"relax_{model_tag(model)}.jsonl")
    out = {}
    for _, r in ref.iterrows():
        try:
            rec = relaxer.run(AseAtomsAdaptor.get_structure(prototype(r)), relax=True)
            out[r["id"]] = lattice_dynamics(AseAtomsAdaptor.get_atoms(rec["structure"]), calc, model, cache_dir, gruneisen=True)["log10_kappa_W_mK"]
        except Exception as exc:
            if _infrastructure_error(exc):
                raise
            out[r["id"]] = math.nan
    return pd.Series(out)


@evaluator("formation_energy")
def eval_formation(model: str, b: dict, ref: pd.DataFrame, cache_dir: Path, device: str | None) -> pd.Series:
    """Relax every structure of `structures.json.gz`; formation energy per atom vs the model's own elements."""
    from pymatgen.core import Structure
    from pymatgen.io.ase import AseAtomsAdaptor
    from tqdm import tqdm

    from .calculators import load_calculator, model_tag
    from .surfaces import AtomsRelaxer, elemental_energy_per_atom

    with gzip.open(Path(b["_dir"]) / "structures.json.gz", "rt") as fh:
        structs = json.load(fh)
    r = AtomsRelaxer(load_calculator(model, device), model, Path(cache_dir) / f"atoms_{model_tag(model)}.jsonl")
    mu: dict[str, float] = {}
    out = {}
    for i in tqdm(ref["id"], desc=f"{b['name']} {model}"):
        try:
            atoms = AseAtomsAdaptor.get_atoms(Structure.from_dict(structs[i]))
            e = r.run(atoms, relax_cell=True)["energy"]
            syms = atoms.get_chemical_symbols()
            for el in set(syms):
                mu.setdefault(el, elemental_energy_per_atom(r, el))
            out[i] = (e - sum(mu[el] for el in syms)) / len(syms)
        except Exception as exc:
            if _infrastructure_error(exc):
                raise
            out[i] = math.nan
    return pd.Series(out)


@evaluator("adsorption_energy")
def eval_adsorption(model: str, b: dict, ref: pd.DataFrame, cache_dir: Path, device: str | None) -> pd.Series:
    """CatBench-format adsorption reactions: single-point model energies on the DFT-relaxed slab,
    slab+adsorbate and gas-phase structures of the pinned input file (IS2RE-style, no relaxation):

        ΔE = E(slab+ads) − E(slab) − Σ_gas ν · E(gas)
    """
    from tqdm import tqdm

    from .calculators import load_calculator
    from .catbench import load as load_catbench
    from .catbench import reaction_terms

    data = load_catbench(pinned_input(b, cache_dir))
    calc = load_calculator(model, device)
    memo: dict[str, float] = {}

    def energy(atoms, key: str) -> float:
        if key not in memo:
            a = atoms.copy()
            if len(set(a.pbc)) > 1:  # mixed periodicity (slab with pbc=[T,T,F]): the vacuum makes z irrelevant
                a.pbc = True
            a.calc = calc
            memo[key] = float(a.get_potential_energy())
        return memo[key]

    out = {}
    for rid in tqdm(ref["id"], desc=f"{b['name']} {model}"):
        try:
            out[rid] = sum(coef * energy(atoms, key) for key, coef, atoms in reaction_terms(data, rid))
        except Exception as exc:
            if _infrastructure_error(exc):
                raise
            out[rid] = math.nan
    return pd.Series(out)


def _structures(b: dict, fname: str) -> dict:
    with gzip.open(Path(b["_dir"]) / fname, "rt") as fh:
        return json.load(fh)


def _guarded(ids, fn, label: str) -> pd.Series:
    """Evaluate row by row; a model failure is a NaN (counted), a machine failure stops the run."""
    from tqdm import tqdm

    out = {}
    for i in tqdm(ids, desc=label):
        try:
            out[i] = float(fn(i))
        except Exception as exc:
            if _infrastructure_error(exc):
                raise
            out[i] = math.nan
    return pd.Series(out, dtype=float)


@evaluator("ferroelectric_pair")
def eval_ferroelectric(model: str, b: dict, ref: pd.DataFrame, cache_dir: Path, device: str | None) -> pd.Series:
    """`ferroelectric_pair:double_well|polarization`: relax the polar crystal freely and its non-polar parent
    with fixed symmetry; E(non-polar) − E(polar) in meV/atom, or the point-charge polarization in µC/cm²."""
    from pymatgen.core import Structure

    from .calculators import load_calculator, model_tag
    from .ferroelectrics import load_pairs, point_charge_polarization, relax_parent
    from .relax import Relaxer

    what = b["evaluator"].split(":", 1)[1]
    pairs = load_pairs()
    calc = load_calculator(model, device)
    relaxer = Relaxer(calc, model, fmax=0.01, steps=400, cache_path=Path(cache_dir) / f"relax_{model_tag(model)}.jsonl")
    memo_file = Path(cache_dir) / f"ferro_pairs_{model_tag(model)}.json"
    memo = json.loads(memo_file.read_text()) if memo_file.exists() else {}

    def one(i: str) -> float:
        if i not in memo:  # both quantities come from the same two relaxations
            polar = relaxer.run(Structure.from_dict(pairs[i]["polar"]), relax=True)
            parent, e_parent, _ = relax_parent(Structure.from_dict(pairs[i]["nonpolar"]), calc)
            memo[i] = {"double_well": 1000 * (e_parent - polar["energy"]) / len(parent),
                       "polarization": point_charge_polarization(polar["structure"], parent)}  # fmt: skip
            memo_file.write_text(json.dumps(memo))
        return memo[i][what]

    return _guarded(ref["id"], one, f"{b['name']} {model}")


@evaluator("alloy")
def eval_alloy(model: str, b: dict, ref: pd.DataFrame, cache_dir: Path, device: str | None) -> pd.Series:
    """`alloy:density|youngs`: seeded quasi-random supercell of the measured composition and lattice, relaxed."""
    from pymatgen.io.ase import AseAtomsAdaptor

    from .alloys import density_g_cm3, elastic_moduli, random_alloy
    from .calculators import load_calculator, model_tag
    from .relax import Relaxer
    from .surfaces import AtomsRelaxer

    what = b["evaluator"].split(":", 1)[1]
    calc, tag = load_calculator(model, device), model_tag(model)
    relaxer = Relaxer(calc, model, fmax=0.03, steps=300, cache_path=Path(cache_dir) / f"relax_{tag}.jsonl")
    inner = AtomsRelaxer(calc, model, Path(cache_dir) / f"atoms_{tag}.jsonl", fmax=0.02, steps=300)
    rows = ref.set_index("id")

    def one(i: str) -> float:
        s = AseAtomsAdaptor.get_structure(random_alloy(rows.loc[i, "formula"], rows.loc[i, "lattice"]))
        atoms = AseAtomsAdaptor.get_atoms(relaxer.run(s, relax=True)["structure"])
        return density_g_cm3(atoms) if what == "density" else elastic_moduli(atoms, calc, inner)["youngs_modulus_GPa"]

    return _guarded(ref["id"], one, f"{b['name']} {model}")


@evaluator("electrode_voltage")
def eval_voltage(model: str, b: dict, ref: pd.DataFrame, cache_dir: Path, device: str | None) -> pd.Series:
    """Average voltage of sodium electrodes from both relaxed end members and the model's own Na metal."""
    from pymatgen.core import Structure

    from .pipelines import _pair, _setup

    pairs = _structures(b, "structures.json.gz")
    relaxer, mu = _setup(model, Path(cache_dir), device, fmax=0.05, steps=300)
    return _guarded(ref["id"], lambda i: _pair(relaxer, Structure.from_dict(pairs[i]["discharged"]), Structure.from_dict(pairs[i]["charged"]), mu, True)["voltage_V"],
                    f"{b['name']} {model}")  # fmt: skip


# ----------------------------------------------------------------------------- run and score
def results_path(out_dir: Path, b: dict, model: str) -> Path:
    from .calculators import model_tag

    return Path(out_dir) / "benchmarks" / b["name"] / f"{model_tag(model)}.csv"


def score(df: pd.DataFrame, unit: str) -> dict:
    from scipy import stats

    ok = df[np.isfinite(df["prediction"].astype(float))]
    y, p = ok["value"].to_numpy(float), ok["prediction"].to_numpy(float)
    n = len(ok)
    out = {"n": n, "n_failed": int(len(df) - n), "unit": unit}
    if n < 3:
        return out
    err = p - y
    rng = np.random.default_rng(0)
    boot = [np.mean(np.abs(rng.choice(err, size=n, replace=True))) for _ in range(2000)]
    out.update(
        mae=round(float(np.mean(np.abs(err))), 6),
        mae_ci95=[round(float(np.percentile(boot, 2.5)), 6), round(float(np.percentile(boot, 97.5)), 6)],
        rmse=round(float(np.sqrt(np.mean(err**2))), 6),
        bias=round(float(np.mean(err)), 6),
        spearman=round(float(stats.spearmanr(y, p).statistic), 4),
        pearson_r=round(float(stats.pearsonr(y, p).statistic), 4),
    )
    return out


def run(name: str, model: str, out_dir: Path = Path("results"), cache_dir: Path = Path(".cache"), device: str | None = None) -> dict:
    from .calculators import parse_spec
    from .chemistry import MODEL_FAMILY_ID
    from .power import GpuEnergyMeter

    b = load(name)
    problems = validate(b)
    if problems:
        raise SystemExit("; ".join(problems))
    ref = reference(b)
    fn = EVALUATORS[b["evaluator"].split(":")[0]]
    with GpuEnergyMeter() as meter:
        pred = fn(model, b, ref, Path(cache_dir), device)
    df = pd.DataFrame({"id": ref["id"], "value": ref["value"].astype(float), "prediction": ref["id"].map(pred).astype(float)})
    path = results_path(out_dir, b, model)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    lock = json.loads(lock_path().read_text()) if lock_path().exists() else {}
    meta = {
        "benchmark": b["name"], "version": b["version"], "domain": b["domain"], "quantity": b["quantity"], "kind": b["kind"],
        "reference_sha256": lock.get(Path(b["_dir"]).name, benchmark_hash(Path(b["_dir"]))), "locked": Path(b["_dir"]).name in lock,
        "model": model, "family": MODEL_FAMILY_ID.get(parse_spec(model)[0]), "metrics": score(df, b["unit"]), "energy": meter.summary(len(df)),
    }  # fmt: skip
    path.with_suffix(".json").write_text(json.dumps(meta, indent=2, default=str))
    return meta


# ----------------------------------------------------------------------------- Lean certificates
def _micro(x: float) -> int:
    return int(round(float(x) * SCALE))


def integers(df: pd.DataFrame) -> tuple[list[int], list[int]]:
    """Rows a model failed on are scored with the worst possible honest choice: they are dropped AND
    counted in `n_failed` on the leaderboard, so a model cannot hide failures behind a good MAE."""
    ok = df[np.isfinite(df["prediction"].astype(float))]
    return [_micro(v) for v in ok["value"]], [_micro(v) for v in ok["prediction"]]


def certified_mae(refs: list[int], preds: list[int]) -> tuple[int, int, int]:
    """(n, exact sum of |error| in micro-units, smallest integer MAE bound) — mirrors `Score.maeIs`."""
    total = sum(abs(p - r) for r, p in zip(refs, preds))
    n = len(refs)
    return n, total, -(-total // n) if n else 0


def _lint(xs: list[int]) -> str:
    return "[" + ", ".join(f"({x})" if x < 0 else str(x) for x in xs) + "]"


def stem_of(b: dict, model: str) -> str:
    from .calculators import model_tag

    return "Bench_" + hashlib.sha256(f"{b['name']}|{model_tag(model)}".encode()).hexdigest()[:12]


def render_lean(b: dict, model: str, refs: list[int], preds: list[int], ref_hash: str, family: int) -> dict[str, str]:
    """{module name: Lean source}: one module per shard plus a summary module."""
    stem = stem_of(b, model)
    files = {}
    shards = [(refs[i : i + SHARD], preds[i : i + SHARD]) for i in range(0, len(refs), SHARD)]
    sums = []
    for k, (r, p) in enumerate(shards):
        s = sum(abs(y - x) for x, y in zip(r, p))
        sums.append(s)
        mod = f"{stem}_s{k}"
        files[mod] = (
            "import TtpArena.Bench\nopen TtpArena.Bench\n\nset_option maxRecDepth 100000\nset_option maxHeartbeats 0\n\n"
            f"/-! Auto-generated by `ttp-arena benchmark certify`: {b['name']} × {model}, shard {k}. -/\n\nnamespace Claims.{mod}\n\n"
            + "".join(f"def r{j} : List Int := {_lint(r[j:j + 250])}\n" for j in range(0, len(r), 250))
            + "".join(f"def p{j} : List Int := {_lint(p[j:j + 250])}\n" for j in range(0, len(p), 250))
            + "def shard : Shard := { refs := " + " ++ ".join(f"r{j}" for j in range(0, len(r), 250))
            + ", preds := " + " ++ ".join(f"p{j}" for j in range(0, len(p), 250)) + " }\n\n"
            f"theorem shard_valid : shard.valid = true := by decide +kernel\n"
            f"theorem shard_sum : shard.sum = {s} := by decide +kernel\n\nend Claims.{mod}\n"
        )  # fmt: skip
    n, total, bound = certified_mae(refs, preds)
    imports = "".join(f"import Claims.{stem}_s{k}\n" for k in range(len(shards)))
    files[stem] = f"""import TtpArena.Bench
{imports}open TtpArena.Bench

/-! Auto-generated by `ttp-arena benchmark certify`. Benchmark `{b['name']}` (v{b['version']}, {b['kind']}),
    model `{model}`. Reference SHA-256 {ref_hash}. MAE = {bound} × 10⁻⁶ {b['unit']} over {n} rows. -/

namespace Claims.{stem}

def score : Score :=
  {{ benchmark := "{b['name']}"
    refHash := "{ref_hash}"
    model := "{model}"
    family := {family}
    n := {n}
    total := {total} }}

/-- The total is exactly the sum of the kernel-checked shard sums (each recomputed from the raw lists). -/
theorem total_from_shards : score.total = {" + ".join(f"Claims.{stem}_s{k}.shard.sum" for k in range(len(sums)))} := by
  rw [{", ".join(f"Claims.{stem}_s{k}.shard_sum" for k in range(len(sums)))}] <;> rfl

/-- The certified mean absolute error, in micro-units, is exactly {bound}. -/
theorem mae_is : score.maeIs {bound} = true := by decide

end Claims.{stem}
"""
    return files


def certify(name: str, model: str, out_dir: Path = Path("results"), lean_dir: Path = Path("lean-claims"), build: bool = True) -> dict:
    from .calculators import parse_spec
    from .certify import run_lake, write_certificate
    from .chemistry import MODEL_FAMILY_ID

    b = load(name)
    path = results_path(out_dir, b, model)
    meta = json.loads(path.with_suffix(".json").read_text())
    refs, preds = integers(pd.read_csv(path, dtype={"id": str}))
    if not refs:
        raise SystemExit(f"{b['name']} x {model}: the model failed on every row; nothing to certify (the failure is on the leaderboard)")
    files = render_lean(b, model, refs, preds, meta["reference_sha256"], MODEL_FAMILY_ID.get(parse_spec(model)[0], 0))
    stem = stem_of(b, model)
    keep = path.parent / "lean"  # committed next to the result, so anyone can rebuild it: `ttp-arena benchmark verify`
    keep.mkdir(exist_ok=True)
    for old in keep.glob(f"{stem}*.lean"):
        old.unlink()
    for mod, src in files.items():
        (keep / f"{mod}.lean").write_text(src, encoding="utf-8")
        if mod != stem:
            write_certificate(lean_dir, mod, src)
    written = write_certificate(lean_dir, stem, files[stem])
    n, total, bound = certified_mae(refs, preds)
    res = {"benchmark": b["name"], "model": model, "lean_file": str(written), "n": n, "sum_abs_micro": total,
           "certified_mae": bound / SCALE, "python_mae": meta["metrics"].get("mae")}  # fmt: skip
    if build:
        ok, log = run_lake(Path(lean_dir))
        res["lean_build_ok"] = ok
        res["lean_log_tail"] = log[-1200:]
    meta["certificate"] = {k: v for k, v in res.items() if k not in ("lean_log_tail",)}
    path.with_suffix(".json").write_text(json.dumps(meta, indent=2, default=str))
    return res


def check(name: str, out_dir: Path = Path("results")) -> list[dict]:
    """Independent Python re-check: recompute every result's integers and compare with its certificate,
    and the reference column with the locked reference."""
    b = load(name)
    ref = reference(b).set_index("id")["value"].astype(float)
    out = []
    for p in sorted((Path(out_dir) / "benchmarks" / b["name"]).glob("*.csv")):
        df = pd.read_csv(p, dtype={"id": str})
        meta = json.loads(p.with_suffix(".json").read_text())
        same_ref = len(df) == len(ref) and np.allclose(df.set_index("id")["value"].astype(float).reindex(ref.index), ref.values)
        n, total, bound = certified_mae(*integers(df))
        cert = meta.get("certificate") or {}
        out.append({"model": meta["model"], "reference_matches_lock": bool(same_ref), "n": n, "mae": bound / SCALE,
                    "certificate_agrees": cert.get("sum_abs_micro") == total if cert else None})  # fmt: skip
    return out


def verify(out_dir: Path = Path("results"), lean_dir: Path = Path("lean-claims"), name: str | None = None) -> dict:
    """Rebuild every committed benchmark certificate with the Lean kernel (shards first, then summaries)."""
    from .certify import run_lake, write_certificate

    files = sorted((Path(out_dir) / "benchmarks").glob(f"{load(name)['name'] if name else '*'}/lean/Bench_*.lean"))
    for f in sorted(files, key=lambda p: ("_s" not in p.stem, p.stem)):
        write_certificate(lean_dir, f.stem, f.read_text(encoding="utf-8"))
    ok, log = run_lake(Path(lean_dir))
    if ok:  # record the kernel's verdict next to every result whose certificate was just rebuilt
        built = {f.stem for f in files if "_s" not in f.stem}
        for j in (Path(out_dir) / "benchmarks").glob("*/*.json"):
            meta = json.loads(j.read_text())
            cert = meta.get("certificate") or {}
            if cert and Path(cert.get("lean_file", "")).stem in built and not cert.get("lean_build_ok"):
                cert["lean_build_ok"] = True
                j.write_text(json.dumps(meta, indent=2, default=str))
    return {"certificates": len([f for f in files if "_s" not in f.stem]), "modules": len(files), "lean_build_ok": ok, "log_tail": log[-1500:]}


# ----------------------------------------------------------------------------- leaderboard
def _mae_without_plus_u(b: dict, csv: Path) -> float | None:
    """For surface benchmarks: the MAE on surfaces without a GGA+U metal (a known failure regime of MP-trained models)."""
    import re

    from .chemistry import MP_PLUS_U_ELEMENTS

    ref = reference(b)
    if "surface" not in ref.columns or not csv.exists():
        return None
    df = pd.read_csv(csv, dtype={"id": str}).merge(ref[["id", "surface"]], on="id")
    keep = df[~df["surface"].map(lambda f: bool(MP_PLUS_U_ELEMENTS & set(re.findall(r"[A-Z][a-z]?", str(f)))))]
    keep = keep[np.isfinite(keep["prediction"].astype(float))]
    return round(float((keep["prediction"] - keep["value"]).abs().mean()), 4) if len(keep) else None


def leaderboard_rows(out_dir: Path = Path("results")) -> list[dict]:
    rows = []
    for name, d in benchmark_dirs().items():
        b = load(d)
        for p in sorted((Path(out_dir) / "benchmarks" / b["name"]).glob("*.json")):
            m = json.loads(p.read_text())
            met = m["metrics"]
            cert = m.get("certificate") or {}
            rows.append({"benchmark": b["name"], "domain": b["domain"], "kind": b["kind"], "quantity": b["quantity"], "unit": b["unit"],
                         "model": m["model"], "n": met.get("n"), "n_failed": met.get("n_failed", 0), "mae": met.get("mae"),
                         "mae_ci95": met.get("mae_ci95"), "spearman": met.get("spearman"),
                         "mae_no_plus_u": _mae_without_plus_u(b, p.with_suffix(".csv")),
                         "lean": bool(cert.get("lean_build_ok")), "source": b["source"]})  # fmt: skip
    return rows


def markdown(out_dir: Path = Path("results")) -> str:
    rows = leaderboard_rows(out_dir)
    if not rows:
        return ""
    df = pd.DataFrame(rows)
    lines = ["## Registered benchmarks", "",
             "Hash-locked reference sets (`ttp_arena/benchmark_data/`), scored identically for every model. ✔ = the MAE is a Lean "
             "theorem (`TtpArena/Bench.lean`, `lean-claims/Claims/Bench_*.lean`). Add your own: `ttp-arena benchmark new`.", ""]  # fmt: skip
    for name, g in df.groupby("benchmark", sort=True):
        r0 = g.iloc[0]
        strat = g["mae_no_plus_u"].notna().any()
        extra = " | MAE, no GGA+U metal" if strat else ""
        lines += [f"### `{name}` ({r0['domain']}, {r0['kind']}): {r0['quantity']} [{r0['unit']}]", "", f"Source: {r0['source']}", "",
                  f"| rank | model | n | failed | MAE | 95 % CI | Spearman{extra} | Lean |", "|---|---|---|---|---|---|---|" + ("---|" if strat else "") + "---|"]  # fmt: skip
        for i, (_, r) in enumerate(g.sort_values("mae").iterrows(), 1):
            ci = r["mae_ci95"]
            ci = f"{ci[0]:.4g}–{ci[1]:.4g}" if isinstance(ci, list) else ""
            sx = f" | {r['mae_no_plus_u']}" if strat else ""
            lines.append(f"| {i} | {r['model']} | {r['n']} | {r['n_failed']} | {r['mae']:.4g} | {ci} | {r['spearman']}{sx} | {'✔' if r['lean'] else ''} |")
        lines.append("")
    return "\n".join(lines)


# ----------------------------------------------------------------------------- contributions
def new(name: str, domain: str, quantity: str, unit: str, kind: str, source: str, license: str, evaluator_name: str,
        reference_csv: Path, description: str, covers: list[str] | None = None, root: Path | None = None) -> Path:  # fmt: skip
    """Scaffold a benchmark folder from a CSV with at least `id` and `value` columns."""
    d = Path(root or builtin_dir()) / name.replace("-", "_")
    d.mkdir(parents=True, exist_ok=False)
    df = pd.read_csv(reference_csv, dtype={"id": str})
    df.to_csv(d / "reference.csv", index=False)
    meta = {"name": name, "version": 1, "domain": domain, "quantity": quantity, "unit": unit, "kind": kind, "source": source,
            "license": license, "evaluator": evaluator_name, "description": description, "covers": covers or []}  # fmt: skip
    (d / "benchmark.json").write_text(json.dumps(meta, indent=2) + "\n")
    problems = validate(load(d))
    if problems:
        raise SystemExit("; ".join(problems))
    return d
