"""Ferroelectric double wells: pairs of a polar crystal and its non-polar parent.

* Reference pairs: Smidt et al., Sci. Data 7, 72 (2020), doi:10.1038/s41597-020-0407-9 (MIT-licensed
  repository): site-matched non-polar and polar structures, DFT energies along the path, Berry-phase
  polarization. The 'smooth' category (continuous polarization branch) is used.
* The energy difference ΔE = E(polar) − E(non-polar) is a total-energy difference, so interatomic
  potentials predict it directly.
* Polarization: potentials have no electrons, so P is the point-charge estimate
  P = |Σ q_i Δr_i| / V with nominal oxidation states, benchmarked against the Berry phase.
"""

from __future__ import annotations

import gzip
import json
from importlib import resources
from pathlib import Path

import numpy as np

UC_PER_CM2 = 1602.176634  # e/Å² → µC/cm²


def pairs_file() -> Path:
    return Path(str(resources.files("ttp_arena").joinpath("benchmark_data/smidt_double_well_v1/pairs.json.gz")))


def load_pairs() -> dict[str, dict]:
    """The pairs, every cell right-handed (the stored drawing data are left-handed; see `right_handed`)."""
    from pymatgen.core import Structure

    with gzip.open(pairs_file(), "rt") as fh:
        pairs = json.load(fh)
    for v in pairs.values():
        for part in ("polar", "nonpolar"):
            if np.linalg.det(np.asarray(v[part]["lattice"]["matrix"], dtype=float)) < 0:
                v[part] = right_handed(Structure.from_dict(v[part])).as_dict()
    return pairs


def right_handed(structure):
    """The same crystal with a right-handed cell: a and b swapped, every Cartesian position kept.

    A left-handed cell has a negative determinant. Models that divide the strain derivative by the SIGNED
    volume (CHGNet, MatterSim) then return the stress with the wrong sign, and a variable-cell relaxation
    runs away from equilibrium until the cell collapses."""
    from pymatgen.core import Lattice, Structure

    m = np.asarray(structure.lattice.matrix, dtype=float)
    if np.linalg.det(m) >= 0:
        return structure
    return Structure(Lattice(m[[1, 0, 2]]), structure.species, structure.cart_coords,
                     coords_are_cartesian=True, site_properties=structure.site_properties or None)  # fmt: skip


def structure_from_plot(d: dict):
    """The repository stores each image as drawing data: cell edges and Cartesian sites per element."""
    from pymatgen.core import Lattice, Structure

    edges = []
    for e in d["unitcell"]:
        e = np.asarray(e, dtype=float)
        p, q = e[:, 0], e[:, 1]
        if np.allclose(p, 0, atol=1e-9) or np.allclose(q, 0, atol=1e-9):
            edges.append(q - p if np.allclose(p, 0, atol=1e-9) else p - q)
    if len(edges) != 3:
        raise ValueError("cannot identify the three lattice vectors")
    sp, xyz = [], []
    for el in sorted(d["atoms"]):
        a = d["atoms"][el]
        for x, y, z in zip(a["x"], a["y"], a["z"]):
            sp.append(el)
            xyz.append([x, y, z])
    return right_handed(Structure(Lattice(edges), sp, xyz, coords_are_cartesian=True))


def nominal_charges(structure) -> np.ndarray | None:
    guess = structure.composition.oxi_state_guesses(max_sites=-1)
    if not guess:
        return None
    return np.array([guess[0][site.specie.symbol] for site in structure])


def point_charge_polarization(polar, nonpolar) -> float:
    """µC/cm²; NaN when no charge-balanced set of oxidation states exists."""
    q = nominal_charges(polar)
    if q is None:
        return float("nan")
    d = np.asarray(polar.frac_coords) - np.asarray(nonpolar.frac_coords)
    d -= np.round(d)
    d -= np.average(d, axis=0, weights=[s.specie.atomic_mass for s in polar])  # remove rigid drift
    return float(np.linalg.norm(q @ (d @ np.asarray(polar.lattice.matrix))) / polar.volume * UC_PER_CM2)


def relax_parent(structure, calc, fmax: float = 0.01, steps: int = 300):
    """Relax the non-polar parent WITHOUT letting it break its symmetry (else it falls into the polar well)."""
    from ase.constraints import FixSymmetry
    from ase.filters import FrechetCellFilter
    from ase.optimize import FIRE
    from pymatgen.io.ase import AseAtomsAdaptor

    atoms = AseAtomsAdaptor.get_atoms(structure)
    atoms.calc = calc
    atoms.set_constraint(FixSymmetry(atoms, symprec=0.01))
    opt = FIRE(FrechetCellFilter(atoms), logfile=None)
    conv = bool(opt.run(fmax=fmax, steps=steps))
    e = float(atoms.get_potential_energy())
    atoms.set_constraint()
    return AseAtomsAdaptor.get_structure(atoms), e, conv
