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
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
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
    return rec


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
    return True, f"{i + 1 if 'i' in locals() else 0} records, chain intact"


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
