"""Property heads on frozen foundation-model features (the neural layer of the semiconductor,
capacitor and insulator domains).

Universal interatomic potentials (MACE, Orb, SevenNet) predict energies and forces, not band
gaps. Their internal per-atom features, however, encode the local chemistry and geometry very
well. A property head is a small neural network trained ON TOP of those frozen features:

    structure --(frozen uMLIP backbone)--> per-atom features --(mean ‖ std pool)--> MLP --> band gap

Each backbone family gets its own head, so a band-gap claim can still be backed by several
architecturally distinct model families, exactly like the battery voltages.

Properties (``PROPERTIES``), each with its own public training set:

* ``band_gap``          Matbench ``matbench_mp_gap`` (106,113 Materials Project PBE band gaps, eV)
* ``refractive_index``  Matbench ``matbench_dielectric`` (4,764 DFPT refractive indices n; ε∞ = n²)
* ``permittivity``      Materials Project dielectric data (DFPT ε_total = ε∞ + ε_ionic), learned as
                        log10 ε_total; downloaded once with a free MP key

Every dataset is split with the official Matbench protocol (5-fold, shuffle, seed 18012019), so
test errors are directly comparable with the Matbench leaderboard. Fold 0's test set is never
used for training or model selection.

Heads are small (well under 1 MB) and ship with the package in ``ttp_arena/heads/``.
"""

from __future__ import annotations

import gzip
import json
import time
from importlib import resources
from pathlib import Path

import numpy as np

MATBENCH_URL = "https://ml.materialsproject.org/projects/{task}.json.gz"
MATBENCH_SEED = 18012019

PROPERTIES: dict[str, dict] = {
    "band_gap": {
        "dataset": "matbench_mp_gap", "column": "band_gap_eV", "unit": "eV", "within": (0.3, 0.5), "n_train": 30000,
        "label": "band_gap_eV (PBE, Materials Project)",
    },
    "refractive_index": {
        "dataset": "matbench_dielectric", "column": "refractive_index", "unit": "n", "within": (0.1, 0.25), "n_train": None,
        "label": "refractive index n (DFPT, Petousis et al. via Matbench); eps_inf = n^2",
    },
    "permittivity": {
        "dataset": "mp_dielectric", "column": "log10_eps_r", "unit": "log10", "within": (0.1, 0.2), "n_train": None,
        "label": "log10 of the static relative permittivity eps_total = eps_inf + eps_ionic (DFPT, Materials Project)",
    },
    # v0.4.0 domains. `signed`: the target can be negative, so the head has a linear output.
    "seebeck": {
        "dataset": "jarvis_seebeck", "column": "seebeck_uV_K", "unit": "uV/K", "within": (25, 50), "n_train": None,
        "label": "max |S| over n/p doping at 600 K, 1e20 cm^-3 (BoltzTraP, JARVIS-DFT)",
    },
    "power_factor": {
        "dataset": "jarvis_powerfactor", "column": "log10_power_factor", "unit": "log10", "within": (0.1, 0.3), "n_train": None,
        "label": "log10 of the max n/p power factor in uW/(m K^2) at 600 K, 1e20 cm^-3, constant relaxation time (JARVIS-DFT)",
    },
    "slme": {
        "dataset": "jarvis_slme", "column": "slme_pct", "unit": "pct", "within": (2, 5), "n_train": None,
        "label": "spectroscopic limited maximum efficiency in % (TBmBJ, JARVIS-DFT)",
    },
    "magnetization": {
        "dataset": "jarvis_magnetization", "column": "mu0_Ms_T", "unit": "T", "within": (0.05, 0.1), "n_train": None,
        "label": "mu0*M of the ferromagnetic DFT cell in tesla (OptB88vdW, JARVIS-DFT)",
    },
    "piezo": {
        "dataset": "jarvis_piezo", "column": "log10_eij_max", "unit": "log10", "within": (0.15, 0.3), "n_train": None, "signed": True,
        "label": "log10 of the largest piezoelectric stress coefficient in C/m^2 (DFPT, JARVIS-DFT, piezoelectric classes)",
    },
    "co2_capacity": {
        "dataset": "hmof_co2", "column": "co2_working_capacity_mol_kg", "unit": "mol/kg", "within": (0.5, 1.0), "n_train": None,
        "label": "CO2 working capacity 0.1 -> 2.5 bar at 298 K in mol/kg (GCMC, hMOF)",
    },
    "band_gap_2d": {
        "dataset": "jarvis_2d_gap", "column": "band_gap_2d_eV", "unit": "eV", "within": (0.3, 0.5), "n_train": None,
        "label": "band gap of exfoliated monolayers in eV (OptB88vdW, JARVIS-DFT 2D)",
    },
    "exfoliation": {
        "dataset": "exfoliation", "column": "log10_exfoliation_meV_atom", "unit": "log10", "within": (0.1, 0.3), "n_train": None,
        "label": "log10 exfoliation energy in meV/atom (OptB88vdW, Matbench matbench_jdft2d)",
    },
}  # fmt: skip


# ----------------------------------------------------------------------------- data
def matbench_folds(n: int, n_splits: int = 5, seed: int = MATBENCH_SEED) -> list[np.ndarray]:
    """Test indices of each fold, identical to sklearn KFold(n_splits, shuffle=True, random_state=seed)."""
    idx = np.arange(n)
    np.random.RandomState(seed).shuffle(idx)
    sizes = np.full(n_splits, n // n_splits, dtype=int)
    sizes[: n % n_splits] += 1
    out, start = [], 0
    for s in sizes:
        out.append(idx[start : start + s])
        start += s
    return out


def load_matbench(task: str, cache_dir: str | Path) -> tuple[list[str], list[dict], np.ndarray]:
    """(ids, structure dicts, targets) for a Matbench task, downloaded once and cached."""
    cache = Path(cache_dir) / f"{task}.json.gz"
    if not cache.exists():
        import requests

        cache.parent.mkdir(parents=True, exist_ok=True)
        with requests.get(MATBENCH_URL.format(task=task), stream=True, timeout=120) as r:
            r.raise_for_status()
            tmp = cache.with_suffix(".part")
            with tmp.open("wb") as fh:
                for chunk in r.iter_content(1 << 20):
                    fh.write(chunk)
            tmp.rename(cache)
    with gzip.open(cache, "rt") as fh:
        d = json.load(fh)
    return list(d["index"]), [row[0] for row in d["data"]], np.asarray([row[1] for row in d["data"]], dtype=float)


MP_DIELECTRIC_RANGE = (1.0, 300.0)  # DFPT outliers (soft modes, metals) outside this range are dropped


def load_mp_dielectric(cache_dir: str | Path) -> tuple[list[str], list[dict], np.ndarray]:
    """Materials Project DFPT permittivities as (ids, structure dicts, log10 eps_total), cached in the
    Matbench file format so that the same fold protocol applies. Needs a free MP API key once."""
    cache = Path(cache_dir) / "mp_dielectric.json.gz"
    if not cache.exists():
        from .mp_data import get_mpr

        with get_mpr() as mpr:
            docs = mpr.materials.dielectric.search(fields=["material_id", "e_total", "e_ionic", "e_electronic", "n"])
            def get(d, k):
                return d.get(k) if isinstance(d, dict) else getattr(d, k, None)

            keep = {str(get(d, "material_id")): float(get(d, "e_total")) for d in docs
                    if get(d, "e_total") is not None and MP_DIELECTRIC_RANGE[0] <= float(get(d, "e_total")) <= MP_DIELECTRIC_RANGE[1]}  # fmt: skip
            ids = sorted(keep, key=lambda m: (len(m), m))
            structures = {}
            for k in range(0, len(ids), 1000):
                for d in mpr.materials.summary.search(material_ids=ids[k : k + 1000], fields=["material_id", "structure"]):
                    st = get(d, "structure")
                    structures[str(get(d, "material_id"))] = st if isinstance(st, dict) else st.as_dict()
        ids = [m for m in ids if m in structures]
        payload = {"index": ids, "columns": ["structure", "log10_eps_total"],
                   "data": [[structures[m], float(np.log10(keep[m]))] for m in ids],
                   "source": "Materials Project dielectric collection (DFPT), CC BY 4.0", "range": MP_DIELECTRIC_RANGE}  # fmt: skip
        cache.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(cache, "wt") as fh:
            json.dump(payload, fh)
    with gzip.open(cache, "rt") as fh:
        d = json.load(fh)
    return list(d["index"]), [row[0] for row in d["data"]], np.asarray([row[1] for row in d["data"]], dtype=float)


def load_dataset(name: str, cache_dir: str | Path) -> tuple[list[str], list[dict], np.ndarray]:
    if name == "mp_dielectric":
        return load_mp_dielectric(cache_dir)
    from . import datasets

    if name in datasets.KNOWN:
        return datasets.load(name, cache_dir)
    return load_matbench(name, cache_dir)


def feature_file(spec: str, dataset: str, cache_dir: str | Path) -> Path:
    """Feature cache of a dataset; targets computed on the same structures share one file."""
    from .calculators import model_tag
    from .datasets import base_of

    return Path(cache_dir) / "features" / f"{model_tag(spec)}__{base_of(dataset)}.npz"


# ----------------------------------------------------------------------------- features
def feature_extractor(spec: str, device: str | None = None, calc=None):
    """Return f(ase.Atoms) -> (n_atoms, d) per-atom features from a frozen uMLIP backbone.

    Pass an already loaded ASE calculator as ``calc`` to share one model between relaxations
    and features."""
    import torch

    from .calculators import load_calculator, parse_spec

    family, _ = parse_spec(spec)
    calc = calc or load_calculator(spec, device)

    if family == "mace":
        return lambda atoms: np.asarray(calc.get_descriptors(atoms, invariants_only=True), dtype=np.float32)

    if family == "orb":
        from orb_models.forcefield import atomic_system

        orbff = calc.model
        dev = next(orbff.parameters()).device

        def orb_features(atoms):
            g = atomic_system.ase_atoms_to_atom_graphs(atoms, orbff.system_config, device=dev)
            with torch.no_grad():
                out = orbff.model(g)
            return out["node_features"].detach().float().cpu().numpy()

        return orb_features

    if family == "sevenn":
        captured: dict = {}
        block = calc.model._modules["reduce_input_to_hidden"]
        block.register_forward_pre_hook(lambda m, args: captured.__setitem__("x", args[0]["x"].detach()))

        def sevenn_features(atoms):
            from ase.calculators.calculator import all_changes

            calc.calculate(atoms.copy(), ["energy"], all_changes)  # never served from the calculator's cache
            return captured["x"].float().cpu().numpy()

        return sevenn_features

    if family == "chgnet":
        from pymatgen.io.ase import AseAtomsAdaptor

        chg = calc.model

        def chgnet_features(atoms):
            with torch.no_grad():
                out = chg.predict_structure(AseAtomsAdaptor.get_structure(atoms), task="e", return_atom_feas=True)
            return np.asarray(out["atom_fea"], dtype=np.float32)

        return chgnet_features

    if family == "mattersim":
        from ase.calculators.calculator import all_changes

        captured: dict = {}
        net = calc.potential.model
        net.final.register_forward_pre_hook(lambda m, args: captured.__setitem__("x", args[0].detach()))

        def mattersim_features(atoms):
            a = atoms.copy()
            calc.calculate(a, ["energy"], all_changes)  # never served from the calculator's cache
            return captured["x"].float().cpu().numpy()

        return mattersim_features

    raise ValueError(f"No feature extractor for model family '{family}' yet (contributions welcome).")


def pool(per_atom: np.ndarray) -> np.ndarray:
    """Size-invariant structure descriptor: mean and standard deviation over atoms."""
    per_atom = np.asarray(per_atom, dtype=np.float32)
    return np.concatenate([per_atom.mean(0), per_atom.std(0)])


def featurize(spec: str, structures: list[dict], ids: list[str], cache_file: Path, device: str | None = None) -> np.ndarray:
    """Pooled features for every structure, cached on disk and resumable."""
    from pymatgen.core import Structure
    from pymatgen.io.ase import AseAtomsAdaptor
    from tqdm import tqdm

    cache_file = Path(cache_file)
    done: dict[str, np.ndarray] = {}
    if cache_file.exists():
        z = np.load(cache_file, allow_pickle=False)
        done = dict(zip(z["ids"].tolist(), z["X"]))
    todo = [i for i, k in enumerate(ids) if k not in done]
    if todo:
        f = feature_extractor(spec, device)
        new_ids, new_x = [], []
        last = time.time()
        for n, i in enumerate(tqdm(todo, desc=f"features {spec}")):
            atoms = AseAtomsAdaptor.get_atoms(Structure.from_dict(structures[i]))
            new_ids.append(ids[i])
            new_x.append(pool(f(atoms)))
            if time.time() - last > 300 or n == len(todo) - 1:  # checkpoint every 5 minutes
                done.update(zip(new_ids, new_x))
                new_ids, new_x = [], []
                keys = list(done)
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                np.savez(cache_file, ids=np.asarray(keys), X=np.stack([done[k] for k in keys]))
                last = time.time()
    return np.stack([done[k] for k in ids])


# ----------------------------------------------------------------------------- head
def _mlp(in_dim: int, hidden: int = 256, dropout: float = 0.1, signed: bool = False):
    """Non-negative output (Softplus) unless ``signed``: band gaps, moduli and efficiencies are >= 0."""
    import torch.nn as nn

    return nn.Sequential(
        nn.Linear(in_dim, hidden), nn.SiLU(), nn.Dropout(dropout),
        nn.Linear(hidden, hidden), nn.SiLU(), nn.Dropout(dropout),
        nn.Linear(hidden, 1), nn.Identity() if signed else nn.Softplus(),
    )  # fmt: skip


def train_head(
    X: np.ndarray, y: np.ndarray, epochs: int = 300, lr: float = 2e-3, seed: int = 0, device: str | None = None, signed: bool = False
) -> dict:
    """Train an MLP head (L1 loss, AdamW, cosine schedule) with a 10 % validation split for early stopping."""
    import torch

    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    rng = np.random.default_rng(seed)
    perm = rng.permutation(len(X))
    n_val = max(1, len(X) // 10)
    val, tr = perm[:n_val], perm[n_val:]
    mu, sigma = X[tr].mean(0), X[tr].std(0) + 1e-6
    Xt = torch.tensor((X - mu) / sigma, dtype=torch.float32, device=device)
    yt = torch.tensor(y, dtype=torch.float32, device=device)
    torch.manual_seed(seed)
    net = _mlp(X.shape[1], signed=signed).to(device)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    best, best_state, bs = float("inf"), None, 512
    tr_t = torch.tensor(tr, device=device)
    for _ in range(epochs):
        net.train()
        for b in tr_t[torch.randperm(len(tr_t), device=device)].split(bs):
            opt.zero_grad()
            loss = (net(Xt[b]).squeeze(-1) - yt[b]).abs().mean()
            loss.backward()
            opt.step()
        sched.step()
        net.eval()
        with torch.no_grad():
            v = (net(Xt[val]).squeeze(-1) - yt[val]).abs().mean().item()
        if v < best:
            best, best_state = v, {k: t.detach().cpu().clone() for k, t in net.state_dict().items()}
    return {"state_dict": best_state, "mu": mu, "sigma": sigma, "in_dim": int(X.shape[1]), "val_mae": round(best, 4), "signed": signed}


def save_head(path: Path, head: dict, meta: dict) -> Path:
    import torch

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            # half precision keeps the wheel small; every published score is computed from the saved file
            "state_dict": {k: v.half() for k, v in head["state_dict"].items()},
            "mu": torch.tensor(head["mu"]),
            "sigma": torch.tensor(head["sigma"]),
            "in_dim": head["in_dim"],
            "signed": bool(head.get("signed", False)),
            "meta": meta,
        },
        path,
    )
    return path


def heads_dir() -> Path:
    return Path(str(resources.files("ttp_arena").joinpath("heads")))


def head_path(spec: str, prop: str = "band_gap") -> Path:
    from .calculators import model_tag

    return heads_dir() / f"{model_tag(spec)}__{prop}.pt"


class PropertyHead:
    """Load a trained head and predict a property for pymatgen structures."""

    def __init__(self, spec: str, prop: str = "band_gap", device: str | None = None, path: Path | None = None, calc=None, features=None):
        import torch

        self.spec, self.prop = spec, prop
        p = Path(path) if path else head_path(spec, prop)
        if not p.exists():
            raise FileNotFoundError(
                f"No {prop} head for {spec} at {p}. Train one: ttp-arena train-head --model {spec} --property {prop}"
            )
        ck = torch.load(p, map_location="cpu", weights_only=False)
        self.meta = ck["meta"]
        self.mu, self.sigma = ck["mu"].numpy(), ck["sigma"].numpy()
        self.net = _mlp(ck["in_dim"], signed=ck.get("signed", False))
        self.net.load_state_dict(ck["state_dict"])
        self.net.eval()
        if calc is None:
            from .calculators import load_calculator

            calc = load_calculator(spec, device)
        self.calc = calc
        self._features = features or feature_extractor(spec, device, calc)

    def predict_pooled(self, pooled: np.ndarray) -> float:
        import torch

        x = (pooled - self.mu) / self.sigma
        with torch.no_grad():
            return float(self.net(torch.tensor(x[None], dtype=torch.float32)).squeeze())

    def predict_atoms(self, atoms) -> float:
        return self.predict_pooled(pool(self._features(atoms)))


class HeadSet:
    """Several property heads on ONE backbone: features are computed once per structure and the
    backbone also serves as the force field for relaxations and phonons (``.calc``)."""

    def __init__(self, spec: str, props: list[str], device: str | None = None):
        from .calculators import load_calculator

        self.spec = spec
        self.calc = load_calculator(spec, device)
        self._features = feature_extractor(spec, device, self.calc)
        self.heads = {p: PropertyHead(spec, p, device, calc=self.calc, features=self._features) for p in props}
        self.meta = {p: h.meta for p, h in self.heads.items()}

    def predict_atoms(self, atoms) -> dict[str, float]:
        x = pool(self._features(atoms))
        return {PROPERTIES[p]["column"]: h.predict_pooled(x) for p, h in self.heads.items()}


def predict_matrix(head_file: Path, X: np.ndarray) -> np.ndarray:
    import torch

    ck = torch.load(head_file, map_location="cpu", weights_only=False)
    net = _mlp(ck["in_dim"], signed=ck.get("signed", False))
    net.load_state_dict(ck["state_dict"])
    net.eval()
    with torch.no_grad():
        Xn = torch.tensor((X - ck["mu"].numpy()) / ck["sigma"].numpy(), dtype=torch.float32)
        return net(Xn).squeeze(-1).numpy()


# ----------------------------------------------------------------------------- end to end
def run_train_head(
    spec: str,
    cache_dir: Path,
    out: Path | None = None,
    prop: str = "band_gap",
    n_train: int | None = -1,
    fold: int = 0,
    device: str | None = None,
    epochs: int = 300,
) -> dict:
    """Featurize, train on the training folds, score on the held-out test fold, save."""
    from .metrics import regression_metrics

    cfg = PROPERTIES[prop]
    task = cfg["dataset"]
    if n_train == -1:
        n_train = cfg["n_train"]
    ids, structures, y = load_dataset(task, cache_dir)
    folds = matbench_folds(len(ids))
    test = np.sort(folds[fold])
    train_pool = np.sort(np.concatenate([f for k, f in enumerate(folds) if k != fold]))
    if n_train and n_train < len(train_pool):
        train = np.sort(np.random.default_rng(0).choice(train_pool, n_train, replace=False))
    else:
        train = train_pool
    feats = feature_file(spec, task, cache_dir)
    use = np.concatenate([train, test])
    X = featurize(spec, [structures[i] for i in use], [ids[i] for i in use], feats, device)
    Xtr, Xte = X[: len(train)], X[len(train) :]
    head = train_head(Xtr, y[train], epochs=epochs, device=device, signed=bool(cfg.get("signed")))
    out = Path(out) if out else head_path(spec, prop)
    meta = {
        "model": spec,
        "property": cfg["label"],
        "column": cfg["column"],
        "unit": cfg["unit"],
        "dataset": task,
        "protocol": f"Matbench 5-fold KFold(shuffle=True, random_state={MATBENCH_SEED}); trained on "
        f"{'a seeded subset of ' if n_train else ''}the other folds, tested on fold {fold}",
        "n_train": int(len(train)),
        "n_test": int(len(test)),
        "val_mae": head["val_mae"],
    }
    save_head(out, head, meta)
    pred = predict_matrix(out, Xte)
    meta["test_metrics"] = regression_metrics(y[test], pred, unit=cfg["unit"], within=cfg["within"])
    save_head(out, head, meta)  # store the test score inside the head file too
    return meta
