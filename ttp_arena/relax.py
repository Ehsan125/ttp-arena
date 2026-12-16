"""Relax structures with a uMLIP and cache the results on disk.

The cache key covers the input structure, the model and the relaxation settings, so
re-running a weekend job after a crash or power cut only computes what is missing.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from pathlib import Path

from pymatgen.core import Structure
from pymatgen.io.ase import AseAtomsAdaptor


def _jsonable(o):
    """numpy scalars and arrays (CHGNet returns float32 energies and magnetic moments)."""
    import numpy as np

    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(f"Object of type {type(o).__name__} is not JSON serializable")


def structure_fingerprint(structure: Structure, decimals: int = 4) -> str:
    lat = [round(x, decimals) for row in structure.lattice.matrix for x in row]
    sites = [
        (site.species_string, [round(x % 1.0, decimals) for x in site.frac_coords]) for site in structure
    ]
    payload = json.dumps({"lattice": lat, "sites": sites}, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()[:24]


class Relaxer:
    def __init__(
        self,
        calc,
        model_spec: str,
        fmax: float = 0.05,
        steps: int = 300,
        relax_cell: bool = True,
        cache_path: str | Path | None = None,
        pressure_GPa: float = 0.0,
    ):
        self.calc = calc
        self.model_spec = model_spec
        self.fmax = fmax
        self.steps = steps
        self.relax_cell = relax_cell
        self.pressure_GPa = float(pressure_GPa)
        self.cache_path = Path(cache_path) if cache_path else None
        self._cache: dict[str, dict] = {}
        if self.cache_path and self.cache_path.exists():
            for line in self.cache_path.read_text().splitlines():
                if line.strip():
                    rec = json.loads(line)
                    self._cache[rec["key"]] = rec

    def _key(self, structure: Structure, relax: bool) -> str:
        settings = f"{self.model_spec}|{relax}|{self.relax_cell}|{self.fmax}|{self.steps}"
        if self.pressure_GPa:  # appended only when used, so existing caches stay valid
            settings += f"|P={self.pressure_GPa:g}GPa"
        return hashlib.sha256((settings + structure_fingerprint(structure)).encode()).hexdigest()[:32]

    def run(self, structure: Structure, relax: bool = True) -> dict:
        """Return {'energy', 'energy_per_atom', 'enthalpy', 'volume', 'converged', 'n_steps', 'seconds', 'structure', 'ok'}.

        With ``pressure_GPa`` set, the cell relaxes under that hydrostatic pressure and
        ``enthalpy`` = E + PV (eV) is what phase stability must be judged on."""
        key = self._key(structure, relax)
        if key in self._cache:
            rec = dict(self._cache[key])
            rec["structure"] = Structure.from_dict(rec["structure"])
            return rec

        atoms = AseAtomsAdaptor.get_atoms(structure)
        atoms.calc = self.calc
        t0 = time.perf_counter()
        converged, n_steps = True, 0
        if relax:
            from ase.optimize import FIRE

            target = atoms
            if self.relax_cell:
                try:
                    from ase.filters import FrechetCellFilter as CellFilter
                except ImportError:  # ASE < 3.23
                    from ase.constraints import ExpCellFilter as CellFilter
                if self.pressure_GPa:
                    from ase.units import GPa

                    target = CellFilter(atoms, scalar_pressure=self.pressure_GPa * GPa)
                else:
                    target = CellFilter(atoms)
            opt = FIRE(target, logfile=None)
            converged = bool(opt.run(fmax=self.fmax, steps=self.steps))
            n_steps = int(opt.nsteps)
        energy = float(atoms.get_potential_energy())
        seconds = time.perf_counter() - t0

        relaxed = AseAtomsAdaptor.get_structure(atoms)
        from ase.units import GPa as _GPa

        enthalpy = energy + self.pressure_GPa * _GPa * float(atoms.get_volume())
        vol_ratio = relaxed.volume / structure.volume
        ok = math.isfinite(energy) and 0.5 < vol_ratio < 2.0
        rec = {
            "key": key,
            "model": self.model_spec,
            "energy": energy,
            "energy_per_atom": energy / len(atoms),
            "enthalpy": enthalpy,
            "pressure_GPa": self.pressure_GPa,
            "volume": float(relaxed.volume),
            "converged": converged,
            "n_steps": n_steps,
            "seconds": round(seconds, 3),
            "ok": bool(ok),
            "structure": relaxed.as_dict(),
        }
        self._cache[key] = rec
        if self.cache_path:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            with self.cache_path.open("a") as fh:
                fh.write(json.dumps(rec, default=_jsonable) + "\n")
        out = dict(rec)
        out["structure"] = relaxed
        return out
