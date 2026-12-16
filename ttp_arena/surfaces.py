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
            fh.write(json.dumps(rec, default=lambda o: o.item() if hasattr(o, "item") else o.tolist()) + "\n")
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

    geo = {
        "H2": ("H2", [[0, 0, 0], [0, 0, 0.74]]),
        "CO": ("CO", [[0, 0, 0], [0, 0, 1.13]]),
        "H2O": ("OH2", [[0, 0, 0], [0.757, 0.586, 0], [-0.757, 0.586, 0]]),
    }[name]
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


# ----------------------------------------------------------------------------- ORR (fuel-cell cathodes)
# Free-energy corrections (ZPE - TS, 298 K) of Norskov et al., J. Phys. Chem. B 108, 17886 (2004).
ORR_CORR = {"O": 0.05, "OH": 0.35, "OOH": 0.40}
E_ORR = 1.23  # V, equilibrium potential of O2 + 4(H+ + e-) -> 2 H2O


def l12_bulk(host: str, solute: str, a: float):
    """L1_2 host3-solute conventional cell (Cu3Au structure): solute on the corners."""
    from ase import Atoms

    return Atoms(
        [solute, host, host, host],
        scaled_positions=[[0, 0, 0], [0, 0.5, 0.5], [0.5, 0, 0.5], [0.5, 0.5, 0]],
        cell=[a, a, a],
        pbc=True,
    )


def _place_l12_layers(slab, solute: str, layers: list[int]) -> None:
    """Put one solute atom per 2x2 layer so that no two solute atoms are nearest neighbours,
    which is the L1_2 arrangement of the (111) planes."""
    from itertools import product

    by_layer = {t: [at.index for at in slab if at.tag == t] for t in layers}
    nn = 1.15 * float(np.linalg.norm(slab.positions[by_layer[layers[0]][0]] - slab.positions[by_layer[layers[0]][1]]))
    best, best_bad = None, None
    for choice in product(*[by_layer[t] for t in layers]):
        bad = 0
        for i in range(len(choice)):
            dd = slab.get_distances(choice[i], [c for c in choice if c != choice[i]], mic=True)
            bad += int((dd < nn).sum())
        if best_bad is None or bad < best_bad:
            best, best_bad = choice, bad
        if bad == 0:
            break
    for i in best:
        slab[i].symbol = solute


def make_skin_slab(host: str, a: float, solute: str | None = None, skin: bool = True):
    """fcc(111) 2x2x4 slab of a host3-solute L1_2 alloy whose top layer is pure host (a "Pt-skin").
    With ``skin=False`` the same slab has its first-subsurface solute swapped with the top-layer
    atom above it (same composition, solute segregated to the surface)."""
    from ase.build import fcc111
    from ase.constraints import FixAtoms

    slab = fcc111(host, size=(2, 2, 4), a=a, vacuum=10.0)
    slab.info = {}
    slab.pbc = True  # 20 Å of vacuum: z-periodicity is irrelevant, and some models (Orb) require full periodicity
    slab.set_constraint(FixAtoms(indices=[at.index for at in slab if at.tag >= 3]))
    if solute:
        _place_l12_layers(slab, solute, [2, 3, 4])
        if not skin:
            i = next(at.index for at in slab if at.tag == 2 and at.symbol == solute)
            top = [at.index for at in slab if at.tag == 1]
            j = top[int(np.argmin(slab.get_distances(i, top, mic=True)))]
            slab[i].symbol, slab[j].symbol = host, solute
    return slab


def _orr_adsorbate(slab, species: str, xy: np.ndarray):
    from ase import Atoms

    s = slab.copy()
    z = max(at.position[2] for at in s if at.tag == 1)
    x, y = xy
    if species == "O":
        s += Atoms("O", positions=[[x, y, z + 1.2]])
    elif species == "OH":
        s += Atoms("OH", positions=[[x, y, z + 2.0], [x, y, z + 2.97]])
    elif species == "OOH":
        s += Atoms("OOH", positions=[[x, y, z + 2.0], [x + 1.0, y, z + 2.9], [x + 1.9, y, z + 2.6]])
    return s


def _o_o_distance(rec: dict) -> float:
    pos = np.asarray(rec["positions"])
    nums = np.asarray(rec["numbers"])
    o = np.where(nums == 8)[0][-2:]
    return float(np.linalg.norm(pos[o[0]] - pos[o[1]])) if len(o) == 2 else float("nan")


def orr_adsorption(r: AtomsRelaxer, slab) -> dict:
    """Most stable O*, OH* (ontop, fcc) and OOH* (ontop) energies on the surface's top layer."""
    top = [at.index for at in slab if at.tag == 1]
    center = slab.cell.array[:2, :2].sum(0) / 2
    site = min(top, key=lambda i: np.linalg.norm(slab.positions[i, :2] - center))
    xy_top = slab.positions[site, :2]
    xy_fcc = _site_xy(slab, site, "fcc")
    out = {}
    out["e_slab_O_eV"] = min(r.run(_orr_adsorbate(slab, "O", xy))["energy"] for xy in (xy_fcc,))
    out["e_slab_OH_eV"] = min(r.run(_orr_adsorbate(slab, "OH", xy))["energy"] for xy in (xy_top, xy_fcc))
    rec = r.run(_orr_adsorbate(slab, "OOH", xy_top))
    out["e_slab_OOH_eV"] = rec["energy"]
    out["ooh_o_o_A"] = _o_o_distance(rec)
    return out


def orr_free_energies(row: dict) -> dict:
    """dG_O*, dG_OH*, dG_OOH* (vs H2O/H2, U = 0) and the limiting potential U_L of the 4e- path."""
    e, h2o, h2 = row["e_slab_eV"], row["e_H2O_eV"], row["e_H2_eV"]
    g_o = row["e_slab_O_eV"] - e - (h2o - h2) + ORR_CORR["O"]
    g_oh = row["e_slab_OH_eV"] - e - (h2o - 0.5 * h2) + ORR_CORR["OH"]
    g_ooh = row["e_slab_OOH_eV"] - e - (2 * h2o - 1.5 * h2) + ORR_CORR["OOH"]
    steps = [4 * E_ORR - g_ooh, g_ooh - g_o, g_o - g_oh, g_oh]
    return {"dG_O_eV": g_o, "dG_OH_eV": g_oh, "dG_OOH_eV": g_ooh, "limiting_potential_V": min(steps)}


def orr_descriptors(r: AtomsRelaxer, host: str, solute: str | None = None, ref: str = "Pt") -> dict:
    """Every raw energy the `orr-pt-alloy-v1` target needs, plus diagnostics.

    Activity is measured RELATIVE to Pt(111) computed by the same model in the same 2x2x4 cell,
    so each model's systematic adsorption-energy bias cancels in ddG_OH*."""
    from ase.build import bulk

    a_ref, _ = relaxed_lattice_constant(r, ref)
    ref_slab = make_skin_slab(ref, a_ref)
    e_ref = r.run(ref_slab)["energy"]
    e_ref_oh = orr_adsorption(r, ref_slab)["e_slab_OH_eV"]
    if solute:
        a0 = float(np.cbrt(abs(np.linalg.det(bulk(host, "fcc", cubic=True).cell.array))))
        rec = r.run(l12_bulk(host, solute, a0), relax_cell=True)
        a = float(np.cbrt(abs(np.linalg.det(np.asarray(rec["cell"])))))
        _, eps_host = relaxed_lattice_constant(r, host)
        e_form = (rec["energy"] - 3 * eps_host - elemental_energy_per_atom(r, solute)) / 4.0
    else:
        a, _ = relaxed_lattice_constant(r, host)
        e_form = 0.0
    slab = make_skin_slab(host, a, solute, skin=True)
    srec = r.run(slab)
    out = {
        "a_model_A": a,
        "e_slab_eV": srec["energy"],
        "e_ref_slab_eV": e_ref,
        "e_ref_slab_OH_eV": e_ref_oh,
        "e_H2O_eV": molecule_energy(r, "H2O"),
        "e_H2_eV": molecule_energy(r, "H2"),
        "formation_energy_eV_per_atom": e_form,
        "converged": bool(srec["converged"]),
    }
    out.update(orr_adsorption(r, slab))
    if solute:  # skin stability: pure-host top layer vs the solute segregated to the surface
        out["skin_segregation_eV"] = srec["energy"] - r.run(make_skin_slab(host, a, solute, skin=False))["energy"]
    else:
        out["skin_segregation_eV"] = 0.0
    out.update(orr_free_energies(out))
    bad = {k: out[k] for k in ("dG_O_eV", "dG_OH_eV", "dG_OOH_eV") if not -3.0 < out[k] < 8.0}
    if bad or not -3.0 < out["e_slab_OH_eV"] - out["e_slab_eV"] - (e_ref_oh - e_ref) < 3.0:
        # physical sanity bound: adsorption free energies outside it mean a diverged relaxation
        raise ValueError(f"unphysical adsorption energies {bad or 'ddG_OH'}: relaxation diverged")
    out["ddG_OH_vs_Pt_eV"] = (out["e_slab_OH_eV"] - out["e_slab_eV"]) - (e_ref_oh - e_ref)
    return out
