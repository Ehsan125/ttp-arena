"""Governance as code (Industrial Intelligence Stack, layer 8).

Rules that people can read in GOVERNANCE.md and that CI enforces:

1. Targets are immutable once released. ``ttp_arena/targets/LOCK.json`` pins the SHA-256 of
   every released target; changing a threshold means adding ``…-v2``, never editing ``…-v1``.
2. The evidence ledger is append-only (hash chain, see ``ledger.py``).
3. Every target declares at least two independent model families, so no single model
   developer can grade their own homework.
4. A target that promises a lab outcome declares a lab policy before any result exists.
5. Outcome bounties pay for verified outcomes, not effort: a bounty is a target name plus a
   Lean predicate (``claim.clears`` or ``lab.confirms``) that CI checks; see GOVERNANCE.md.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


def _targets_dir() -> Path:
    from importlib import resources

    return Path(str(resources.files("ttp_arena").joinpath("targets")))


def target_hash(path: Path) -> str:
    """Hash of the parsed JSON (key order and whitespace do not matter, values do)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def lock_path() -> Path:
    return _targets_dir() / "LOCK.json"


def compute_lock() -> dict[str, str]:
    return {p.stem: target_hash(p) for p in sorted(_targets_dir().glob("*.json")) if p.name != "LOCK.json"}


def check_targets() -> list[str]:
    """Problems with released targets (empty list = all good)."""
    lock = json.loads(lock_path().read_text()) if lock_path().exists() else {}
    now = compute_lock()
    problems = []
    for name, h in lock.items():
        if name not in now:
            problems.append(f"released target {name} was deleted")
        elif now[name] != h:
            problems.append(f"released target {name} was EDITED; publish a new version instead")
    for name in now:
        if name not in lock:
            problems.append(f"target {name} is not in LOCK.json yet (run `ttp-arena governance --lock-new`)")
    from .target import load_target

    for name in now:
        t = load_target(name)
        if int(t.get("min_models", 0)) < 2:
            problems.append(f"{name}: min_models < 2 (a single model cannot grade its own homework)")
    return problems


def lock_new_targets() -> list[str]:
    """Add NEW targets to the lock. Never rewrites the hash of an already locked target."""
    lock = json.loads(lock_path().read_text()) if lock_path().exists() else {}
    added = []
    for name, h in compute_lock().items():
        if name not in lock:
            lock[name] = h
            added.append(name)
    lock_path().write_text(json.dumps(dict(sorted(lock.items())), indent=2) + "\n")
    return added


def audit(ledger: Path | None = None) -> dict:
    from .ledger import DEFAULT_LEDGER, verify_chain

    from .benchmarks import check_benchmarks

    ok, msg = verify_chain(ledger or DEFAULT_LEDGER)
    problems = check_targets()
    bproblems = check_benchmarks()
    return {"targets_ok": not problems, "target_problems": problems, "benchmarks_ok": not bproblems,
            "benchmark_problems": bproblems, "ledger_ok": ok, "ledger": msg}  # fmt: skip
