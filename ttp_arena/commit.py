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

``created_utc`` comes from the committer's own clock and proves nothing by itself. Since v0.5.0 the
public registration time is read from GitHub's server, not taken on trust: ``publish`` opens the
pre-registration issue itself, and ``public_timestamp`` fetches an issue (or issue comment), checks that it
contains the hash and was never edited afterwards, and returns GitHub's own ``createdAt``.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import os
import re
import secrets
import subprocess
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


ISSUE_URL = re.compile(r"https://github\.com/([^/]+)/([^/]+)/issues/(\d+)(?:#issuecomment-(\d+))?$")


def publish(sha256: str, repo: str, title_hint: str = "") -> str:
    """Open the public pre-registration issue (needs an authenticated `gh`). Returns its URL."""
    body = f"Pre-registration by hash commitment (ttp-arena).\n\nsha256: `{sha256}`\n\nDo not edit this issue: an edit moves its proven time."
    r = subprocess.run(["gh", "issue", "create", "-R", repo, "-t", f"Pre-registration {sha256[:12]} {title_hint}".strip(), "-b", body],
                       capture_output=True, text=True, check=True)  # fmt: skip
    return r.stdout.strip().splitlines()[-1]


def _token() -> str | None:
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        return tok
    try:
        return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip() or None
    except (subprocess.CalledProcessError, FileNotFoundError):
        return None


def public_timestamp(url: str, sha256: str, timeout: float = 20.0) -> dict:
    """GitHub's server time for a pre-registration. ``verified`` only if the issue/comment holds the hash and
    was never edited (an edit could have inserted the hash later; then the edit time is all that is proven)."""
    import requests

    m = ISSUE_URL.match(url.strip())
    if not m:
        return {"verified": False, "why": "only GitHub issue and issue-comment URLs carry a server-side timestamp"}
    owner, repo, num, comment = m.groups()
    tok = _token()
    if not tok:
        return {"verified": False, "why": "no GitHub token (GITHUB_TOKEN, GH_TOKEN or `gh auth login`)"}
    q = ("query($o:String!,$r:String!,$n:Int!) { repository(owner:$o,name:$r) { issue(number:$n) { title body createdAt lastEditedAt "
         "comments(first:100) { nodes { url body createdAt lastEditedAt } } } } }")  # fmt: skip
    try:
        r = requests.post("https://api.github.com/graphql", json={"query": q, "variables": {"o": owner, "r": repo, "n": int(num)}},
                          headers={"Authorization": f"bearer {tok}"}, timeout=timeout)  # fmt: skip
        r.raise_for_status()
        issue = r.json()["data"]["repository"]["issue"]
    except Exception as exc:
        return {"verified": False, "why": f"GitHub query failed: {type(exc).__name__}"}
    if comment:
        item = next((c for c in issue["comments"]["nodes"] if c["url"].endswith(f"issuecomment-{comment}")), None)
        if item is None:
            return {"verified": False, "why": "comment not found"}
        text = item["body"]
    else:
        item, text = issue, issue["title"] + "\n" + issue["body"]
    sha = sha256.strip().lower()
    if sha not in text.lower():
        return {"verified": False, "why": "the public record does not contain this hash"}
    if item.get("lastEditedAt"):
        return {"verified": False, "registered_utc": item["lastEditedAt"], "why": "edited after posting: only the edit time is proven"}
    return {"verified": True, "registered_utc": item["createdAt"], "url": url}
