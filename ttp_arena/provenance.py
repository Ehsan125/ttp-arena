"""Provenance of a run: which exact checkpoints, inputs and software produced the numbers.

* ``checkpoint_record``  the SHA-256 of every weight file a model loads, found by watching which
                         files the loader opens (no per-family path tables to go stale)
* ``write_inputs``       ALL input structures of a screen in one deterministic ``inputs.json.gz``.
                         Mandatory since v0.4.0: nobody should need a changing external API to
                         reconstruct an experiment
* ``read_inputs``        the same file back as ``{candidate_id: {role: Structure}}``
* ``software_record``    interpreter, package versions, GPU and driver, code commit
"""

from __future__ import annotations

import gzip
import hashlib
import json
import sys
from pathlib import Path

WEIGHT_SUFFIXES = (".model", ".pt", ".pth", ".ckpt", ".tar", ".pkl", ".safetensors")
PACKAGES = ["ttp-arena", "torch", "numpy", "scipy", "ase", "pymatgen", "e3nn", "mace-torch", "orb-models", "sevenn", "chgnet", "mattersim"]
INPUTS = "inputs.json.gz"


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


_WATCH: set[str] | None = None
_HOOKED = False


def _audit(event: str, args: tuple) -> None:
    if _WATCH is None or event != "open" or not args:
        return
    f = args[0]
    if isinstance(f, (str, bytes)):
        name = f.decode(errors="ignore") if isinstance(f, bytes) else f
        # mace caches weights under extension-less names in ~/.cache/mace
        if name.endswith(WEIGHT_SUFFIXES) or "/.cache/mace/" in name or "/.cache/orb" in name or "cached_path" in name:
            _WATCH.add(name)


def load_with_checkpoints(loader):
    """(result of loader(), {file name: {sha256, bytes}} of every weight file it opened)."""
    global _WATCH, _HOOKED
    if not _HOOKED:
        sys.addaudithook(_audit)
        _HOOKED = True
    _WATCH = set()
    try:
        result = loader()
        seen = sorted(_WATCH)
    finally:
        _WATCH = None
    files = {}
    for name in seen:
        p = Path(name)
        if p.is_file() and p.stat().st_size > 100_000:
            files[p.name] = {"sha256": sha256_file(p), "bytes": p.stat().st_size}
    return result, files


def checkpoint_record(spec: str, device: str | None = None) -> dict:
    from .calculators import load_calculator

    _, files = load_with_checkpoints(lambda: load_calculator(spec, device))
    return {"model": spec, "files": files}


def software_record() -> dict:
    import platform
    from importlib import metadata

    from . import __version__
    from .pack import _run

    versions = {}
    for p in PACKAGES:
        try:
            versions[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            continue
    versions["ttp-arena"] = __version__  # an editable install can carry stale metadata
    return {
        "python": platform.python_version(), "platform": platform.platform(), "packages": versions,
        "gpu": _run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"]),
        "git_commit": _run(["git", "rev-parse", "HEAD"]),
    }  # fmt: skip


# ----------------------------------------------------------------------------- inputs
def write_inputs(path: str | Path, inputs: dict[str, dict]) -> str:
    """``{candidate_id: {role: structure dict}}`` → deterministic gzip; returns its SHA-256."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as fh:
        fh.write(json.dumps(inputs, sort_keys=True, separators=(",", ":"), default=float).encode())
    return sha256_file(path)


def read_inputs(path: str | Path) -> dict[str, dict]:
    from pymatgen.core import Structure

    with gzip.open(path, "rt") as fh:
        data = json.load(fh)
    return {cid: {role: Structure.from_dict(s) for role, s in roles.items()} for cid, roles in data.items()}


def _same_inputs(a, b, tol: float = 1e-9) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same_inputs(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same_inputs(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, float) or isinstance(b, float):
        return isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= tol * max(1.0, abs(a))
    return a == b


def share_inputs(path: str | Path, inputs: dict[str, dict]) -> tuple[str, dict[str, dict]]:
    """Save the inputs, or keep the file another model family already saved, and return (SHA-256, structures AS SAVED).

    Each family lives in its own environment, and different numpy versions round the generated coordinates
    differently in the last digit (up to 2e-15 relative). The first family therefore writes the file and every
    family screens the structures read back from it, so "the same inputs" is true to the byte.
    """
    path = Path(path)
    fresh = json.loads(json.dumps(inputs, default=float))
    if path.exists():
        try:
            with gzip.open(path, "rt") as fh:
                saved = json.load(fh)
        except (OSError, EOFError, ValueError):
            saved = None
        if saved is not None and _same_inputs(saved, fresh):
            return sha256_file(path), read_inputs(path)
    return write_inputs(path, inputs), read_inputs(path)
