"""`ttp-arena doctor`: is this machine ready to run every layer of the stack?"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path


def _line(ok: bool | None, what: str, detail: str = "") -> bool:
    mark = {True: "OK  ", False: "FAIL", None: "--  "}[ok]
    print(f"[{mark}] {what}" + (f": {detail}" if detail else ""))
    return ok is not False


def doctor(root: Path = Path(".")) -> bool:
    from . import __version__
    from .domains import all_domains
    from .governance import audit

    ok = _line(sys.version_info >= (3, 11), "Python", sys.version.split()[0])
    _line(True, "ttp-arena", __version__)
    try:
        import torch

        cuda = torch.cuda.is_available()
        _line(cuda or None, "torch / GPU", f"{torch.__version__}, {torch.cuda.get_device_name(0) if cuda else 'CPU only'}")
    except ImportError:
        _line(None, "torch", "not installed in this environment (each model family has its own venv)")
    for fam, mod in [("mace", "mace"), ("orb", "orb_models"), ("sevenn", "sevenn"), ("mattersim", "mattersim"), ("uma", "fairchem")]:
        here = importlib.util.find_spec(mod) is not None
        venv = Path(root) / f".venv-{fam}"
        _line(True if here or venv.exists() else None, f"model family {fam}", "this env" if here else (str(venv) if venv.exists() else "not installed"))
    key = os.environ.get("MP_API_KEY")
    if not key:
        try:
            from pymatgen.core import SETTINGS

            key = SETTINGS.get("PMG_MAPI_KEY")
        except Exception:
            key = None
    _line(True if key else None, "Materials Project key", "configured" if key else "missing: needed for hulls and MP benchmarks")
    lake = shutil.which("lake")
    ver = subprocess.run([lake, "--version"], capture_output=True, text=True).stdout.strip() if lake else ""
    _line(True if lake else None, "Lean / lake", ver or "not found (Python checker still works; CI runs Lean)")
    from .heads import head_path

    for spec in ["mace:medium-mpa-0", "orb:orb_v3_conservative_inf_mpa", "sevenn:7net-mf-ompa/mpa"]:
        _line(True if head_path(spec).exists() else None, f"band-gap head {spec}", head_path(spec).name)
    g = audit()
    ok &= _line(g["targets_ok"], "targets immutable", "; ".join(g["target_problems"]) or "all locked")
    ok &= _line(g["ledger_ok"], "evidence ledger", g["ledger"])
    for n, d in all_domains().items():
        _line(True, f"domain {n}", f"bench={d.run_bench is not None} screen={d.run_screen is not None} targets={','.join(d.targets)}")
    return ok
