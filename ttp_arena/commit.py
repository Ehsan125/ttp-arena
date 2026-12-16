"""Pre-registration by hash commitment.

1. `ttp-arena commit committee.csv mace-*.csv orb-*.csv` writes a canonical form of every
   prediction file, a random salt and a SHA-256 digest. Post ONLY the digest publicly
   (GitHub issue, release note, social post) and keep the salt private.
2. Anyone may then validate the candidates (re-computation, DFT, synthesis, cycling).
3. `ttp-arena verify` later proves the revealed files are exactly what was committed before
   validation. No one, including you, can quietly edit predictions after the fact.

The salt makes the commitment hiding (nobody can brute-force your numbers from the hash);
the hash makes it binding (you cannot change them).

Since v0.4.0 a commitment also binds ATTACHMENTS (input structures, the target, model checkpoint
hashes): a file given next to the CSVs that is not a CSV enters the commitment as its SHA-256.
Changing an input structure or a threshold after registration therefore breaks the hash too.
Commitments made from CSVs only are byte-identical to those of earlier versions.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import secrets
from pathlib import Path

import pandas as pd

VOLATILE_COLUMNS = {"seconds"}  # timing differs between runs and is not a prediction


def _clean(value):
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float):
        return None if math.isnan(value) else round(value, 6)
    return value


def canonical_bytes(paths: list[str | Path]) -> bytes:
    payload = {}
    paths = [Path(x) for x in paths]
    names = [p.name for p in paths]
    if len(set(names)) != len(names):
        raise ValueError(f"files in one commitment need distinct names: {sorted(n for n in names if names.count(n) > 1)}")
    for p in sorted(paths, key=lambda x: x.name):
        if p.suffix != ".csv":  # attachment: bound by the hash of its exact bytes
            payload[p.name] = {"sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
            continue
        df = pd.read_csv(p)
        cols = sorted(c for c in df.columns if c not in VOLATILE_COLUMNS)
        key = "candidate_id" if "candidate_id" in df.columns else cols[0]
        rows = df.sort_values([key] + (["model"] if "model" in df.columns else []))[cols].to_dict(orient="records")
        payload[p.name] = [{k: _clean(v) for k, v in r.items()} for r in rows]
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def digest(canonical: bytes, salt: str) -> str:
    return hashlib.sha256(salt.encode() + b"\n" + canonical).hexdigest()


def commit(paths: list[str | Path], out_dir: str | Path = "commitments") -> dict:
    paths = [Path(p) for p in paths]
    canon = canonical_bytes(paths)
    salt = secrets.token_hex(16)
    h = digest(canon, salt)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = Path(out_dir)
    (out_dir / "private").mkdir(parents=True, exist_ok=True)
    public = {
        "sha256": h,
        "created_utc": now,
        "files": sorted(p.name for p in paths),
        "n_rows": {p.name: int(len(pd.read_csv(p))) for p in paths if p.suffix == ".csv"},
        "scheme": "sha256(salt + '\\n' + canonical_json(files))",
        "tool": "ttp-arena",
    }
    public_file = out_dir / f"{now}_{h[:12]}.json"
    public_file.write_text(json.dumps(public, indent=2))
    (out_dir / "private" / f"{now}_{h[:12]}.reveal.json").write_text(json.dumps({"sha256": h, "salt": salt}, indent=1))
    return {**public, "public_file": str(public_file)}


def verify(paths: list[str | Path], salt: str, expected_sha256: str) -> bool:
    return digest(canonical_bytes(paths), salt) == expected_sha256.strip().lower()
