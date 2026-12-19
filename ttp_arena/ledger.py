"""Evidence ledger: the shared scientific evidence infrastructure, append-only and hash-chained.

Every piece of evidence about a candidate, from any domain, is one JSON line in
``evidence/ledger.jsonl``:

    computational   a model prediction or a re-computation (tier 0/1)
    dft             an independent DFT calculation (tier 2)
    experimental    a lab measurement with raw data (tier 3)
    publication     a DOI-backed paper (tier 3/4)
    lab_record      an independent lab's notebook / replication (tier 4)
    reproduction    `ttp-arena reproduce` outcome by someone else (tier 1)
    pipeline_run    an automated end-to-end run (operations evidence, not science)
    redteam         a red-team report on a model (verification evidence)
    independent_verifier  an independent re-implementation of the checker (L5 evidence)

Computational and experimental evidence are kept apart by tier: a prediction is never
presented as a discovery. Each record carries the SHA-256 of the previous one, so editing or
deleting history breaks the chain and `ttp-arena ledger verify` (and CI) fails.

A truncated chain is still a valid chain, so since v0.5.0 the head is anchored automatically, in two places:

* every ``append`` rewrites ``ledger.head.json`` (seq and hash of the newest record); ``verify_chain`` fails
  when the ledger ends before, or differs from, the head it records;
* CI checks that the ledger of every push and pull request EXTENDS the ledger of the public base commit
  (``ttp-arena ledger verify --against <git ref>``), so dropping or rewriting a published record cannot be
  merged even if the head file is rewritten too. GitHub's server-side history is the anchor.

A ``publication`` must say whether it reports a measurement: ``payload.evidence`` is
``"experimental"`` or ``"computational"``; only the first is experimental evidence (class C).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import subprocess
from pathlib import Path

DEFAULT_LEDGER = Path("evidence/ledger.jsonl")

KINDS = {
    "computational": 0,
    "reproduction": 1,
    "dft": 2,
    "experimental": 3,
    "publication": 3,
    "lab_record": 4,
    "pipeline_run": -1,
    "redteam": -1,
    "independent_verifier": -1,
}
TIER_NAMES = {
    -1: "operations",
    0: "prediction",
    1: "reproduced computation",
    2: "independent DFT",
    3: "experiment / publication",
    4: "independent lab replication",
}
GENESIS = "0" * 64


def _hash(record: dict) -> str:
    body = {k: v for k, v in record.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read(ledger: Path = DEFAULT_LEDGER) -> list[dict]:
    ledger = Path(ledger)
    if not ledger.exists():
        return []
    return [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines() if line.strip()]


def append(
    kind: str,
    domain: str,
    summary: str,
    candidate: str = "",
    source: str = "",
    contributor: str = "",
    payload: dict | None = None,
    files: list[Path] | None = None,
    ledger: Path = DEFAULT_LEDGER,
) -> dict:
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {sorted(KINDS)}")
    if KINDS[kind] >= 2 and not source:
        raise ValueError(f"{kind} evidence needs a source (DOI, URL or lab-notebook link)")
    if kind == "publication" and (payload or {}).get("evidence") not in ("experimental", "computational"):
        raise ValueError('a publication needs payload.evidence = "experimental" or "computational"')
    records = read(ledger)
    rec = {
        "seq": len(records),
        "time_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "kind": kind,
        "tier": KINDS[kind],
        "domain": domain,
        "candidate": candidate,
        "summary": summary,
        "source": source,
        "contributor": contributor,
        "payload": payload or {},
        "files": {Path(f).name: sha256_file(Path(f)) for f in (files or [])},
        "prev_hash": records[-1]["hash"] if records else GENESIS,
    }
    rec["hash"] = _hash(rec)
    ledger = Path(ledger)
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, sort_keys=True) + "\n")
    write_head(ledger)
    return rec


def head_path(ledger: Path = DEFAULT_LEDGER) -> Path:
    return Path(ledger).with_name(Path(ledger).stem + ".head.json")


def write_head(ledger: Path = DEFAULT_LEDGER) -> dict:
    recs = read(ledger)
    head = {"n_records": len(recs), "head_hash": recs[-1]["hash"] if recs else GENESIS}
    head_path(ledger).write_text(json.dumps(head, indent=1) + "\n")
    return head


def verify_extends(old: list[dict], new: list[dict]) -> tuple[bool, str]:
    """``new`` must keep every record of ``old`` unchanged, in order, and may only add records after them."""
    if len(new) < len(old):
        return False, f"{len(old) - len(new)} published record(s) were removed"
    for i, r in enumerate(old):
        if new[i].get("hash") != r.get("hash"):
            return False, f"published record {i} was changed"
    return True, f"extends the published ledger ({len(old)} -> {len(new)} records)"


def verify_against_git(ref: str, ledger: Path = DEFAULT_LEDGER) -> tuple[bool, str]:
    """Compare the ledger with its version at a git ref (the public base branch or the previous push)."""
    try:
        text = subprocess.run(["git", "show", f"{ref}:{Path(ledger).as_posix()}"], capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return True, f"no ledger at {ref}: nothing published to compare with"
    old = [json.loads(x) for x in text.splitlines() if x.strip()]
    return verify_extends(old, read(ledger))


def verify_chain(ledger: Path = DEFAULT_LEDGER) -> tuple[bool, str]:
    prev = GENESIS
    for i, r in enumerate(read(ledger)):
        if r.get("seq") != i:
            return False, f"record {i}: sequence number {r.get('seq')} out of order"
        if r.get("prev_hash") != prev:
            return False, f"record {i}: prev_hash does not match record {i - 1} (history was edited)"
        if _hash(r) != r.get("hash"):
            return False, f"record {i}: content does not match its hash (record was edited)"
        if r.get("kind") not in KINDS or r.get("tier") != KINDS[r["kind"]]:
            return False, f"record {i}: unknown kind or wrong tier"
        prev = r["hash"]
    n = len(read(ledger))
    hp = head_path(ledger)
    if hp.exists():
        head = json.loads(hp.read_text())
        if head.get("n_records") != n or head.get("head_hash") != prev:
            return False, f"ledger ends at record {n - 1}, but its anchored head is record {head.get('n_records', 0) - 1} (truncated or rewritten)"
        return True, f"{n} records, chain intact, head anchored"
    return True, f"{n} records, chain intact (no head anchor file)"


def query(ledger: Path = DEFAULT_LEDGER, domain: str | None = None, kind: str | None = None, candidate: str | None = None) -> list[dict]:
    return [
        r
        for r in read(ledger)
        if (domain is None or r["domain"] == domain) and (kind is None or r["kind"] == kind) and (candidate is None or r["candidate"] == candidate)
    ]


def evidence_profile(candidate: str, ledger: Path = DEFAULT_LEDGER) -> dict:
    """Highest evidence tier reached by a candidate, and the records behind it."""
    recs = [r for r in read(ledger) if r["candidate"] == candidate and r["tier"] >= 0]
    top = max((r["tier"] for r in recs), default=None)
    return {"candidate": candidate, "highest_tier": top, "highest_tier_name": TIER_NAMES.get(top, "none"), "n_records": len(recs)}
