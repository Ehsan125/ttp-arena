"""Candidate registry: one content-addressed identity per material, across every domain.

A candidate's key is the SHA-256 of its domain and its canonical structure fingerprint, so the
same crystal proposed twice (by two people, two generators, or two screens) gets the same key
and its evidence accumulates in one place. Records live in ``registry/candidates.jsonl``.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path

from pymatgen.core import Structure

from .relax import structure_fingerprint

DEFAULT_REGISTRY = Path("registry/candidates.jsonl")


def candidate_key(domain: str, structure: Structure) -> str:
    try:
        from pymatgen.symmetry.analyzer import SpacegroupAnalyzer

        structure = SpacegroupAnalyzer(structure, symprec=0.1).get_primitive_standard_structure()
    except Exception:
        structure = structure.get_primitive_structure()
    return "ttp-" + hashlib.sha256(f"{domain}|{structure_fingerprint(structure, decimals=2)}".encode()).hexdigest()[:16]


def load(path: Path = DEFAULT_REGISTRY) -> dict[str, dict]:
    path = Path(path)
    out: dict[str, dict] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                out[r["key"]] = r
    return out


def register(
    domain: str,
    structure: Structure,
    candidate_id: str = "",
    submitter: str = "",
    generator: str = "",
    path: Path = DEFAULT_REGISTRY,
) -> tuple[dict, bool]:
    """Add a candidate if new. Returns (record, created)."""
    key = candidate_key(domain, structure)
    known = load(path)
    if key in known:
        return known[key], False
    rec = {
        "key": key,
        "domain": domain,
        "candidate_id": candidate_id,
        "formula": structure.composition.reduced_formula,
        "n_sites": len(structure),
        "submitter": submitter,
        "generator": generator,
        "registered_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "structure": structure.as_dict(),
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    return rec, True


def read_structure(file: Path) -> Structure:
    file = Path(file)
    if file.suffix == ".json":
        d = json.loads(file.read_text())
        return Structure.from_dict(d.get("structure", d))
    return Structure.from_file(file)
