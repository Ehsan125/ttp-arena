"""Public reference datasets behind the v0.4.0 domains, pinned by SHA-256.

Every source file is downloaded once into ``<cache>/external/`` and its hash is checked before use,
so a mirror or a re-upload can never silently change a training or test set. ``load(name, cache)``
returns ``(ids, pymatgen structure dicts, y)`` in the Matbench layout, and the Matbench fold
protocol (``heads.matbench_folds``) is then applied to it like to any Matbench task.

    jarvis_seebeck        max |S| over n and p doping, µV/K         JARVIS-DFT (BoltzTraP, 600 K, 1e20 cm^-3)
    jarvis_powerfactor    log10 max power factor, µW/(m K²)         the same calculations
    jarvis_slme           spectroscopic limited maximum efficiency, %   JARVIS-DFT (TBmBJ)
    jarvis_magnetization  µ0·M of the ferromagnetic cell, T         JARVIS-DFT (OptB88vdW)
    jarvis_piezo          log10 max |e_ij|, C/m², piezoelectric-class crystals only   JARVIS-DFT (DFPT)
    hmof_co2              CO2 working capacity 0.1 → 2.5 bar, mol/kg    hMOF (GCMC)
    jarvis_2d_gap         band gap of exfoliated monolayers, eV     JARVIS-DFT 2D (OptB88vdW)
    exfoliation           log10 exfoliation energy, meV/atom        Matbench matbench_jdft2d
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import zipfile
from pathlib import Path

import numpy as np

FIGSHARE = "https://api.figshare.com/v2/file/download/{id}"
FILES: dict[str, dict] = {
    "dft_3d": {"file": "jarvis/dft_3d.zip", "url": FIGSHARE.format(id=38521619),
               "sha256": "d4c64660e9e1fa45c82bd8868a96ec10162195eed69636445972c05550d8d0d6"},
    "dft_2d": {"file": "jarvis/dft_2d.zip", "url": FIGSHARE.format(id=38521268),
               "sha256": "eb38d5d16c15e8b9afeef964a47dd6434d2770fc601c21eab35b354ac2b06914"},
    "hmof": {"file": "jarvis/hmof.zip", "url": FIGSHARE.format(id=30972655),
             "sha256": "10326199ef51c557d3be0e8bf00a2bbed795814e199e29943feea91bc3677294"},
    "qmof": {"file": "jarvis/qmof.zip", "url": FIGSHARE.format(id=30972640),
             "sha256": "e47efff33b4f85239cc14f446070a6ad75d4341bfbc5dd6e9a5b4586d57e3e17"},
    "mpea": {"file": "jarvis/MPEA_dataset.csv", "url": "https://raw.githubusercontent.com/CitrineInformatics/MPEA_dataset/master/MPEA_dataset.csv",
             "sha256": "c5504d93fd324d1be26cf814d0694ee9ee95578d68a0b38aba6813b939fa2c5d"},
}  # fmt: skip

MU0_MUB_PER_A3_T = 11.6540  # µ0·µB/Å³ in tesla
MOF_MAX_ATOMS = 90
# Head training sets that would be needlessly large are seeded subsets (the same rows for every family).
MAX_ROWS = {"jarvis_te": 14000, "jarvis_magnetization": 14000, "hmof_co2": 8000}


def fetch(name: str, cache_dir: str | Path) -> Path:
    from .provenance import sha256_file

    spec = FILES[name]
    path = Path(cache_dir) / "external" / spec["file"]
    if not path.exists():
        import requests

        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        with requests.get(spec["url"], stream=True, timeout=600) as r:
            r.raise_for_status()
            with tmp.open("wb") as fh:
                for chunk in r.iter_content(1 << 20):
                    fh.write(chunk)
        tmp.rename(path)
    got = sha256_file(path)
    if got != spec["sha256"]:
        raise ValueError(f"{path}: hash {got} != pinned {spec['sha256']}")
    return path


def raw_json(name: str, cache_dir: str | Path) -> list[dict]:
    with zipfile.ZipFile(fetch(name, cache_dir)) as z:
        return json.loads(z.read(z.namelist()[0]))


def jarvis_structure(atoms: dict) -> dict:
    from pymatgen.core import Lattice, Structure

    return Structure(Lattice(atoms["lattice_mat"]), [e.strip() for e in atoms["elements"]], atoms["coords"],
                     coords_are_cartesian=bool(atoms["cartesian"])).as_dict()  # fmt: skip


def _num(x) -> float:
    try:
        v = float(x)
        return v if math.isfinite(v) else math.nan
    except (TypeError, ValueError):
        return math.nan


def mpea_rows(cache_dir: str | Path) -> list[dict]:
    with open(fetch("mpea", cache_dir), newline="", encoding="utf-8") as fh:
        return [{k.replace("PROPERTY: ", "").replace("REFERENCE: ", "ref_"): v for k, v in r.items()} for r in csv.DictReader(fh)]


# ----------------------------------------------------------------------------- targets per dataset
def _te(d: dict):
    s = [_num(d.get("n-Seebeck")), _num(d.get("p-Seebeck"))]
    pf = [_num(d.get("n-powerfact")), _num(d.get("p-powerfact"))]
    if any(math.isnan(v) for v in s + pf) or max(pf) < 1.0:
        return None
    return {"seebeck": max(abs(v) for v in s), "powerfactor": math.log10(max(pf))}


def _slme(d: dict):
    v = _num(d.get("slme"))
    return None if math.isnan(v) or not 0 <= v <= 35 else v


def _magnetization(d: dict):
    m = _num(d.get("magmom_oszicar"))
    if math.isnan(m):
        return None
    vol = abs(float(np.linalg.det(np.asarray(d["atoms"]["lattice_mat"], dtype=float))))
    return MU0_MUB_PER_A3_T * abs(m) / vol


def _piezo(d: dict):
    v = _num(d.get("dfpt_piezo_max_eij"))
    return None if math.isnan(v) or not 1e-2 <= v <= 20 or not piezo_class(int(d["spg_number"])) else math.log10(v)


# Space groups whose point group allows piezoelectricity: the 21 non-centrosymmetric classes except 432.
_CENTRO = [(2, 2), (10, 15), (47, 74), (83, 88), (123, 142), (147, 148), (162, 167), (175, 176), (191, 194), (200, 206), (221, 230)]
_432 = (207, 214)


def piezo_class(spacegroup: int) -> bool:
    return not any(a <= spacegroup <= b for a, b in [*_CENTRO, _432])


def _hmof(d: dict):
    try:
        up = dict(zip([round(float(p), 4) for p in d["co2_pressures"]], [float(v) for v in d["co2_absp"]]))
        v = up[2.5] - up[0.1]
    except (KeyError, TypeError, ValueError):
        return None
    return v if 0 <= v < 40 else None


def _gap2d(d: dict):
    v = _num(d.get("optb88vdw_bandgap"))
    return None if math.isnan(v) else v


BUILD = {
    "jarvis_te": ("dft_3d", "jid", _te, 40), "jarvis_slme": ("dft_3d", "jid", _slme, 40),
    "jarvis_magnetization": ("dft_3d", "jid", _magnetization, 40), "jarvis_piezo": ("dft_3d", "jid", _piezo, 60),
    "hmof_co2": ("hmof", "id", _hmof, MOF_MAX_ATOMS), "jarvis_2d_gap": ("dft_2d", "jid", _gap2d, 40),
}  # fmt: skip
VIEWS = {"jarvis_seebeck": ("jarvis_te", "seebeck"), "jarvis_powerfactor": ("jarvis_te", "powerfactor")}


def base_of(name: str) -> str:
    """Datasets that share their structures also share one feature cache."""
    return VIEWS[name][0] if name in VIEWS else ("matbench_jdft2d" if name == "exfoliation" else name)


def _build(base: str, cache_dir: str | Path) -> Path:
    out = Path(cache_dir) / f"{base}.json.gz"
    if out.exists():
        return out
    source, key, fn, max_atoms = BUILD[base]
    rows = []
    for d in raw_json(source, cache_dir):
        if len(d["atoms"]["elements"]) > max_atoms:
            continue
        y = fn(d)
        if y is not None:
            rows.append((str(d[key]), d["atoms"], y))
    rows.sort(key=lambda r: r[0])
    if base == "jarvis_magnetization":  # two thirds of the database is non-magnetic: balance the subset
        mag = [r for r in rows if r[2] >= 0.02]
        non = [r for r in rows if r[2] < 0.02]
        k = int(MAX_ROWS[base] * 0.7)
        rng = np.random.default_rng(0)
        take = lambda xs, n: [xs[i] for i in np.sort(rng.choice(len(xs), min(n, len(xs)), replace=False))]  # noqa: E731
        rows = sorted(take(mag, k) + take(non, MAX_ROWS[base] - k), key=lambda r: r[0])
    elif base in MAX_ROWS and len(rows) > MAX_ROWS[base]:
        rows = [rows[i] for i in np.sort(np.random.default_rng(0).choice(len(rows), MAX_ROWS[base], replace=False))]
    payload = {"index": [r[0] for r in rows], "data": [[jarvis_structure(r[1]), r[2]] for r in rows]}
    tmp = out.with_suffix(".part")
    with gzip.open(tmp, "wt", compresslevel=4) as fh:
        json.dump(payload, fh)
    tmp.rename(out)
    return out


def load(name: str, cache_dir: str | Path) -> tuple[list[str], list[dict], np.ndarray]:
    if name == "exfoliation":
        from .heads import load_matbench

        ids, structures, y = load_matbench("matbench_jdft2d", cache_dir)
        return [str(i) for i in ids], structures, np.log10(np.clip(y, 1.0, None))
    base, col = VIEWS.get(name, (name, None))
    with gzip.open(_build(base, cache_dir), "rt") as fh:
        d = json.load(fh)
    y = [row[1][col] if col else row[1] for row in d["data"]]
    return list(d["index"]), [row[0] for row in d["data"]], np.asarray(y, dtype=float)


KNOWN = {*BUILD, *VIEWS, "exfoliation"} - {"jarvis_te"}
