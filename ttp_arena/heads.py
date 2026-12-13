"""Property heads on frozen foundation-model features (the semiconductor domain's neural layer).

Universal interatomic potentials (MACE, Orb, SevenNet) predict energies and forces, not band
gaps. Their internal per-atom features, however, encode the local chemistry and geometry very
well. A property head is a small neural network trained ON TOP of those frozen features:

    structure --(frozen uMLIP backbone)--> per-atom features --(mean ‖ std pool)--> MLP --> band gap

Each backbone family gets its own head, so a band-gap claim can still be backed by several
independent model families, exactly like the battery voltages.

Training data is the public Matbench ``matbench_mp_gap`` task (106,113 Materials Project PBE
band gaps), split with the official Matbench protocol (5-fold, shuffle, seed 18012019), so the
test error is directly comparable with the Matbench leaderboard. Fold 0's test set is never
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
            a = atoms.copy()
            a.calc = calc
            a.get_potential_energy()
            return captured["x"].float().cpu().numpy()

        return sevenn_features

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
def _mlp(in_dim: int, hidden: int = 256, dropout: float = 0.1):
    import torch.nn as nn

    return nn.Sequential(
        nn.Linear(in_dim, hidden), nn.SiLU(), nn.Dropout(dropout),
        nn.Linear(hidden, hidden), nn.SiLU(), nn.Dropout(dropout),
        nn.Linear(hidden, 1), nn.Softplus(),  # band gaps are >= 0
    )  # fmt: skip


def train_head(
    X: np.ndarray, y: np.ndarray, epochs: int = 300, lr: float = 2e-3, seed: int = 0, device: str | None = None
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
    net = _mlp(X.shape[1]).to(device)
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
    return {"state_dict": best_state, "mu": mu, "sigma": sigma, "in_dim": int(X.shape[1]), "val_mae": round(best, 4)}


def save_head(path: Path, head: dict, meta: dict) -> Path:
    import torch

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "state_dict": head["state_dict"],
            "mu": torch.tensor(head["mu"]),
            "sigma": torch.tensor(head["sigma"]),
            "in_dim": head["in_dim"],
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

    def __init__(self, spec: str, prop: str = "band_gap", device: str | None = None, path: Path | None = None, calc=None):
        import torch

        self.spec, self.prop = spec, prop
        p = Path(path) if path else head_path(spec, prop)
        if not p.exists():
            raise FileNotFoundError(
                f"No {prop} head for {spec} at {p}. Train one: ttp-arena train-head --model {spec}"
            )
        ck = torch.load(p, map_location="cpu", weights_only=False)
        self.meta = ck["meta"]
        self.mu, self.sigma = ck["mu"].numpy(), ck["sigma"].numpy()
        self.net = _mlp(ck["in_dim"])
        self.net.load_state_dict(ck["state_dict"])
        self.net.eval()
        if calc is None:
            from .calculators import load_calculator

            calc = load_calculator(spec, device)
        self.calc = calc
        self._features = feature_extractor(spec, device, calc)

    def predict_atoms(self, atoms) -> float:
        import torch

        x = (pool(self._features(atoms)) - self.mu) / self.sigma
        with torch.no_grad():
            return float(self.net(torch.tensor(x[None], dtype=torch.float32)).squeeze())


def predict_matrix(head_file: Path, X: np.ndarray) -> np.ndarray:
    import torch

    ck = torch.load(head_file, map_location="cpu", weights_only=False)
    net = _mlp(ck["in_dim"])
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
    task: str = "matbench_mp_gap",
    n_train: int | None = 40000,
    fold: int = 0,
    device: str | None = None,
    epochs: int = 300,
) -> dict:
    """Featurize, train on the Matbench training folds, score on the held-out test fold, save."""
    from .calculators import model_tag
    from .metrics import regression_metrics

    ids, structures, y = load_matbench(task, cache_dir)
    folds = matbench_folds(len(ids))
    test = np.sort(folds[fold])
    train_pool = np.sort(np.concatenate([f for k, f in enumerate(folds) if k != fold]))
    if n_train and n_train < len(train_pool):
        train = np.sort(np.random.default_rng(0).choice(train_pool, n_train, replace=False))
    else:
        train = train_pool
    feats = Path(cache_dir) / "features" / f"{model_tag(spec)}__{task}.npz"
    use = np.concatenate([train, test])
    X = featurize(spec, [structures[i] for i in use], [ids[i] for i in use], feats, device)
    Xtr, Xte = X[: len(train)], X[len(train) :]
    head = train_head(Xtr, y[train], epochs=epochs, device=device)
    out = Path(out) if out else head_path(spec)
    meta = {
        "model": spec,
        "property": "band_gap_eV (PBE, Materials Project)",
        "dataset": task,
        "protocol": f"Matbench 5-fold KFold(shuffle=True, random_state={MATBENCH_SEED}); trained on a seeded "
        f"subset of the other folds, tested on fold {fold}",
        "n_train": int(len(train)),
        "n_test": int(len(test)),
        "val_mae_eV": head["val_mae"],
    }
    save_head(out, head, meta)
    pred = predict_matrix(out, Xte)
    meta["test_metrics"] = regression_metrics(y[test], pred, unit="eV", within=(0.3, 0.5))
    save_head(out, head, meta)  # store the test score inside the head file too
    return meta
