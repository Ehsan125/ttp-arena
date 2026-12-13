"""Materials Project access (DFT reference data). Everything is cached to disk.

Needs a free API key: https://next-gen.materialsproject.org/api  ->  export MP_API_KEY=...
"""

from __future__ import annotations

import json
import os
from itertools import combinations
from pathlib import Path

from pymatgen.core import Structure

ELECTRODE_FIELDS = [
    "framework_formula",
    "formula_charge",
    "formula_discharge",
    "id_charge",
    "id_discharge",
    "average_voltage",
    "capacity_grav",
    "energy_grav",
    "max_delta_volume",
    "fracA_charge",
    "fracA_discharge",
    "stability_charge",
    "stability_discharge",
    "num_steps",
    "elements",
]


def get_mpr():
    try:
        from mp_api.client import MPRester
    except ImportError as exc:  # pragma: no cover
        raise SystemExit("pip install mp-api") from exc
    key = os.environ.get("MP_API_KEY")
    if not key:  # pymatgen's own config: `pmg config --add PMG_MAPI_KEY <key>`
        try:
            from pymatgen.core import SETTINGS

            key = SETTINGS.get("PMG_MAPI_KEY")
        except Exception:
            key = None
    if not key:
        raise SystemExit(
            "MP_API_KEY is not set. Get a free key at https://next-gen.materialsproject.org/api "
            "and run:  export MP_API_KEY=your_key   (or once: pmg config --add PMG_MAPI_KEY your_key)"
        )
    return MPRester(key)


def _plain(value):
    if value is None or isinstance(value, (int, float, str, bool)):
        return value
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if hasattr(value, "value"):  # enums
        return str(value.value)
    return str(value)


def fetch_electrodes(cache_dir: str | Path, ion: str = "Na", refresh: bool = False) -> list[dict]:
    cache = Path(cache_dir) / f"mp_{ion.lower()}_electrodes.json"
    if cache.exists() and not refresh:
        return json.loads(cache.read_text())
    with get_mpr() as mpr:
        docs = mpr.materials.insertion_electrodes.search(working_ion=ion, fields=ELECTRODE_FIELDS)
    rows = [{f: _plain(getattr(d, f, None)) for f in ELECTRODE_FIELDS} for d in docs]
    # Current mp_api no longer serves battery_id; it is the charged material id plus the ion
    # (the same key mp_api builds internally, e.g. mp-557397_Na).
    for r in rows:
        r["battery_id"] = f"{r['id_charge']}_{ion}"
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(rows, indent=1))
    return rows


def fetch_structures(material_ids: list[str], cache_dir: str | Path) -> dict[str, Structure]:
    cache = Path(cache_dir) / "mp_structures.json"
    store: dict[str, dict] = json.loads(cache.read_text()) if cache.exists() else {}
    missing = sorted({m for m in material_ids if m and m not in store})
    if missing:
        with get_mpr() as mpr:
            for start in range(0, len(missing), 500):
                chunk = missing[start : start + 500]
                docs = mpr.materials.summary.search(material_ids=chunk, fields=["material_id", "structure"])
                for d in docs:
                    store[str(d.material_id)] = d.structure.as_dict()
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(store))
    return {m: Structure.from_dict(store[m]) for m in material_ids if m in store}


def fetch_known_formulas(formulas: list[str], cache_dir: str | Path) -> dict[str, list[str]]:
    """reduced formula -> list of MP material ids with that formula (empty list = not in MP)."""
    cache = Path(cache_dir) / "mp_formula_lookup.json"
    store: dict[str, list[str]] = json.loads(cache.read_text()) if cache.exists() else {}
    missing = sorted({f for f in formulas if f not in store})
    if missing:
        with get_mpr() as mpr:
            for start in range(0, len(missing), 200):
                chunk = missing[start : start + 200]
                docs = mpr.materials.summary.search(formula=chunk, fields=["material_id", "formula_pretty"])
                for f in chunk:
                    store.setdefault(f, [])
                for d in docs:
                    store.setdefault(d.formula_pretty, []).append(str(d.material_id))
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(store, indent=1))
    return {f: store.get(f, []) for f in formulas}


def fetch_competing_phases(
    elements: list[str], cache_dir: str | Path, ehull_max: float = 0.05
) -> dict[str, Structure]:
    """All MP phases (near the DFT hull) in every sub-chemical-system of `elements`."""
    elements = sorted(set(elements))
    tag = "-".join(elements)
    cache = Path(cache_dir) / "chemsys" / f"{tag}_{ehull_max}.json"
    if cache.exists():
        raw = json.loads(cache.read_text())
        return {k: Structure.from_dict(v) for k, v in raw.items()}
    systems = ["-".join(c) for n in range(1, len(elements) + 1) for c in combinations(elements, n)]
    out: dict[str, dict] = {}
    with get_mpr() as mpr:
        docs = mpr.materials.summary.search(
            chemsys=systems,
            energy_above_hull=(0, ehull_max),
            fields=["material_id", "structure"],
        )
        for d in docs:
            out[str(d.material_id)] = d.structure.as_dict()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(out))
    return {k: Structure.from_dict(v) for k, v in out.items()}
