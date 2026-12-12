"""Reproducibility bundle: everything a stranger needs to re-run and check a result.

Contains the result files, the exact package versions, the GPU/driver, the code commit and a
SHA-256 manifest of every file.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import zipfile
from pathlib import Path


def _run(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception:
        return ""


def environment_report() -> dict:
    return {
        "python": sys.version,
        "platform": platform.platform(),
        "pip_freeze": _run([sys.executable, "-m", "pip", "freeze"]).splitlines(),
        "nvidia_smi": _run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"]),
        "git_commit": _run(["git", "rev-parse", "HEAD"]),
        "git_dirty": bool(_run(["git", "status", "--porcelain"])),
    }


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def make_pack(results_dir: str | Path, out_zip: str | Path) -> Path:
    results_dir, out_zip = Path(results_dir), Path(out_zip)
    files = sorted(p for p in results_dir.rglob("*") if p.is_file() and "private" not in p.parts)
    env = json.dumps(environment_report(), indent=1)
    manifest = []
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in files:
            arc = p.relative_to(results_dir.parent).as_posix()
            zf.write(p, arc)
            manifest.append(f"{sha256_file(p)}  {arc}")
        zf.writestr("environment.json", env)
        manifest.append(f"{hashlib.sha256(env.encode()).hexdigest()}  environment.json")
        zf.writestr("MANIFEST.sha256", "\n".join(manifest) + "\n")
    return out_zip
