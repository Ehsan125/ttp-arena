"""Surfaces and adsorption for the catalyst domain, computed with ONE uMLIP at a time.

For a host fcc metal (and optionally one substituted dopant atom in the top layer, a
"single-atom alloy") this module computes everything the HER target needs:

* ``e_slab_eV``, ``e_slab_H_eV``, ``e_H2_eV``  → ΔG_H* = E(slab+H) − E(slab) − ½E(H2) + 0.24 eV
  (most stable of the sites on top of the dopant and in the fcc hollow next to it),
* ``e_slab_CO_eV``, ``e_CO_eV``                 → ΔE_CO* on top of the dopant (selectivity / poisoning),
* ``substitution_energy_eV``                     → dopant in the host bulk vs both elemental bulks,
* ``segregation_energy_eV``                      → dopant in the top layer vs the first subsurface layer.

Slabs: fcc(111), 3×3 surface cell, 4 layers, 10 Å vacuum each side, bottom two layers fixed,
lattice constant relaxed with the same model. All relaxations are cached on disk.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import numpy as np

FCC_HOSTS = ["Cu", "Ag", "Au", "Ni", "Pd", "Pt", "Ir", "Rh", "Al"]


class AtomsRelaxer:
    """FIRE relaxation of ASE Atoms (constraints respected), cached by content hash."""

    def __init__(self, calc, model_spec: str, cache_path: Path, fmax: float = 0.05, steps: int = 300):
        self.calc, self.model_spec, self.fmax, self.steps = calc, model_spec, fmax, steps
        self.cache_path = Path(cache_path)
        self._cache: dict[str, dict] = {}
        if self.cache_path.exists():
            for line in self.cache_path.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    self._cache[r["key"]] = r

    def _key(self, atoms, cell: bool) -> str:
        fixed = sorted(int(i) for c in atoms.constraints for i in getattr(c, "index", []))
        payload = json.dumps(
            {
                "m": self.model_spec, "cell": cell, "f": self.fmax, "s": self.steps,
                "Z": atoms.numbers.tolist(), "C": np.round(atoms.cell.array, 4).tolist(),
                "P": np.round(atoms.positions, 4).tolist(), "fix": fixed,
            },
            sort_keys=True,
        )  # fmt: skip
        return hashlib.sha256(payload.encode()).hexdigest()[:32]

    def run(self, atoms, relax_cell: bool = False) -> dict:
        key = self._key(atoms, relax_cell)
        if key in self._cache:
            return self._cache[key]
        from ase.optimize import FIRE

        a = atoms.copy()
        a.info = {}  # ASE builders store numpy arrays here, which some calculators cannot compare
        a.calc = self.calc
        t0 = time.perf_counter()
        target = a
        if relax_cell:
            from ase.filters import FrechetCellFilter

            target = FrechetCellFilter(a)
        opt = FIRE(target, logfile=None)
        converged = bool(opt.run(fmax=self.fmax, steps=self.steps))
        e = float(a.get_potential_energy())
        rec = {
            "key": key, "energy": e, "converged": converged, "n_steps": int(opt.nsteps),
            "seconds": round(time.perf_counter() - t0, 2), "cell": a.cell.array.tolist(),
            "positions": a.positions.tolist(), "numbers": a.numbers.tolist(),
        }  # fmt: skip
        self._cache[key] = rec
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        with self.cache_path.open("a") as fh:
            fh.write(json.dumps(rec) + "\n")
        return rec


def elemental_bulk(symbol: str, cache_dir: Path | None = None):
    """Ground-state elemental solid: Materials Project's lowest-energy polymorph when a key is
    configured (handles Ga, In, Sn, ...), otherwise ASE's experimental reference state."""
    from ase.build import bulk

    if cache_dir is not None:
        try:
            from pymatgen.core import Structure
            from pymatgen.io.ase import AseAtomsAdaptor

            cache = Path(cache_dir) / "mp_elements.json"
            store = json.loads(cache.read_text()) if cache.exists() else {}
            if symbol not in store:
                from .mp_data import get_mpr

                with get_mpr() as mpr:
                    docs = mpr.materials.summary.search(chemsys=symbol, fields=["material_id", "structure", "energy_above_hull"])
                best = min(docs, key=lambda d: d.energy_above_hull)
                store[symbol] = {"material_id": str(best.material_id), "structure": best.structure.as_dict()}
                cache.write_text(json.dumps(store))
            return AseAtomsAdaptor.get_atoms(Structure.from_dict(store[symbol]["structure"]))
        except BaseException as exc:
            if isinstance(exc, KeyboardInterrupt):
                raise
    return bulk(symbol)  # ASE reference state (experimental structure and lattice constant)


def relaxed_lattice_constant(r: AtomsRelaxer, host: str) -> tuple[float, float]:
    """(a in Å of the conventional fcc cell, energy per atom in eV) with this model."""
    from ase.build import bulk

    rec = r.run(bulk(host, "fcc", cubic=True), relax_cell=True)
    a = float(np.cbrt(abs(np.linalg.det(np.asarray(rec["cell"])))))
    return a, rec["energy"] / 4.0


def elemental_energy_per_atom(r: AtomsRelaxer, symbol: str) -> float:
    a = elemental_bulk(symbol, r.cache_path.parent)
    rec = r.run(a, relax_cell=True)
    return rec["energy"] / len(a)


def molecule_energy(r: AtomsRelaxer, name: str) -> float:
    from ase import Atoms

    geo = {"H2": ("H2", [[0, 0, 0], [0, 0, 0.74]]), "CO": ("CO", [[0, 0, 0], [0, 0, 1.13]])}[name]
    m = Atoms(geo[0], positions=geo[1], cell=[12, 12.5, 13], pbc=True)
    m.center()
    return r.run(m)["energy"]


def make_slab(host: str, a: float, dopant: str | None = None, layer: int = 1):
    """fcc(111) 3×3×4 slab; `dopant` replaces one atom in `layer` (1 = top). Returns (slab, dopant index)."""
    from ase.build import fcc111
    from ase.constraints import FixAtoms

    slab = fcc111(host, size=(3, 3, 4), a=a, vacuum=10.0)
    slab.info = {}
    slab.set_constraint(FixAtoms(indices=[at.index for at in slab if at.tag >= 3]))
    idx = None
    if dopant:
        layer_atoms = [at.index for at in slab if at.tag == layer]
        center = slab.cell.array[:2, :2].sum(0) / 2
        idx = min(layer_atoms, key=lambda i: np.linalg.norm(slab.positions[i, :2] - center))
        slab[idx].symbol = dopant
    return slab, idx


def _site_xy(slab, center_idx: int | None, kind: str) -> np.ndarray:
    top = [at.index for at in slab if at.tag == 1]
    ref = center_idx if center_idx is not None else top[0]
    xy = slab.positions[ref, :2]
    if kind == "ontop":
        return xy
    # fcc hollow: directly above the nearest third-layer atom (minimum image in the surface plane)
    third = [at.index for at in slab if at.tag == 3]
    cell2 = slab.cell.array[:2, :2]
    best, best_d = None, 1e9
    for i in third:
        for n1 in (-1, 0, 1):
            for n2 in (-1, 0, 1):
                p = slab.positions[i, :2] + n1 * cell2[0] + n2 * cell2[1]
                d = np.linalg.norm(p - xy)
                if d < best_d:
                    best, best_d = p, d
    return best


def add_adsorbate(slab, species: str, xy: np.ndarray, height: float):
    from ase import Atoms

    s = slab.copy()
    z = max(at.position[2] for at in s if at.tag == 1)
    if species == "H":
        s += Atoms("H", positions=[[xy[0], xy[1], z + height]])
    elif species == "CO":
        s += Atoms("CO", positions=[[xy[0], xy[1], z + height], [xy[0], xy[1], z + height + 1.15]])
    return s


def her_descriptors(r: AtomsRelaxer, host: str, dopant: str | None = None) -> dict:
    """Every raw energy the `her-saa-v1` target needs, plus a few diagnostics."""
    a, eps_host = relaxed_lattice_constant(r, host)
    slab, d = make_slab(host, a, dopant, layer=1)
    e_slab_rec = r.run(slab)
    e_slab = e_slab_rec["energy"]
    e_h2 = molecule_energy(r, "H2")
    e_co = molecule_energy(r, "CO")
    sites = {}
    for kind, h in (("ontop", 1.6), ("fcc", 1.0)):
        sites[kind] = r.run(add_adsorbate(slab, "H", _site_xy(slab, d, kind), h))["energy"]
    best_site = min(sites, key=sites.get)
    e_slab_co = r.run(add_adsorbate(slab, "CO", _site_xy(slab, d, "ontop"), 1.85))["energy"]
    out = {
        "a_model_A": a,
        "e_slab_eV": e_slab,
        "e_slab_H_eV": sites[best_site],
        "h_site": best_site,
        "e_H2_eV": e_h2,
        "e_slab_CO_eV": e_slab_co,
        "e_CO_eV": e_co,
        "converged": bool(e_slab_rec["converged"]),
    }
    if dopant:
        from ase.build import bulk

        sc = bulk(host, "fcc", a=a, cubic=True).repeat((2, 2, 2))  # 32 atoms
        sc[0].symbol = dopant
        e_doped = r.run(sc, relax_cell=True)["energy"]
        out["substitution_energy_eV"] = e_doped - (len(sc) - 1) * eps_host - elemental_energy_per_atom(r, dopant)
        sub, _ = make_slab(host, a, dopant, layer=2)
        out["segregation_energy_eV"] = e_slab - r.run(sub)["energy"]
    else:
        out["substitution_energy_eV"] = 0.0
        out["segregation_energy_eV"] = 0.0
    out["dG_H_eV"] = out["e_slab_H_eV"] - e_slab - 0.5 * e_h2 + 0.24
    out["dE_CO_eV"] = e_slab_co - e_slab - e_co
    return out
