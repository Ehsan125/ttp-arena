"""Geometric porosity of a periodic framework on a grid (pure NumPy/SciPy, no Zeo++ binary).

* LCD: diameter of the largest sphere that fits anywhere in the pores;
* PLD: diameter of the largest sphere that can travel through the crystal, i.e. the largest d for
  which the region {distance to the nearest atom surface >= d/2} is connected to its own periodic image;
* void fraction: share of the cell outside the atoms' van der Waals spheres.
"""

from __future__ import annotations

import numpy as np

# CSD-style van der Waals radii (Å) used by Zeo++; missing metals fall back to 2.0
VDW = {"H": 1.09, "C": 1.70, "N": 1.55, "O": 1.52, "F": 1.47, "Cl": 1.75, "Br": 1.85, "I": 1.98, "S": 1.80, "P": 1.80, "Si": 2.10,
       "Zn": 1.39, "Cu": 1.40, "Ni": 1.63, "Mg": 1.73, "Cd": 1.58, "Ag": 1.72, "Li": 1.82, "Na": 2.27, "K": 2.75}  # fmt: skip


def surface_distance_grid(structure, spacing: float = 0.5) -> np.ndarray:
    from scipy.spatial import cKDTree

    lat = np.asarray(structure.lattice.matrix)
    shape = [max(4, int(np.ceil(x / spacing))) for x in structure.lattice.abc]
    axes = [np.arange(n) / n for n in shape]
    frac = np.stack(np.meshgrid(*axes, indexing="ij"), -1).reshape(-1, 3)
    pts = frac @ lat
    f = np.asarray(structure.frac_coords) % 1.0
    radii = np.array([VDW.get(site.specie.symbol, 2.0) for site in structure])
    # periodic images that can be nearest to a grid point: ±1 cell, ±2 along short axes
    heights = structure.volume / np.array([np.linalg.norm(np.cross(lat[1], lat[2])), np.linalg.norm(np.cross(lat[2], lat[0])), np.linalg.norm(np.cross(lat[0], lat[1]))])
    reach = [int(np.ceil(14.0 / h)) for h in heights]
    shifts = np.array([[i, j, k] for i in range(-reach[0], reach[0] + 1) for j in range(-reach[1], reach[1] + 1) for k in range(-reach[2], reach[2] + 1)])
    out = np.full(len(pts), np.inf)
    for r in np.unique(radii):  # one tree per radius: nearest surface = min over radii of (distance - r)
        x = ((f[radii == r][None] + shifts[:, None]).reshape(-1, 3)) @ lat
        out = np.minimum(out, cKDTree(x).query(pts, workers=-1)[0] - r)
    return out.reshape(shape)


def _percolates(mask: np.ndarray) -> bool:
    from scipy.ndimage import label
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    for axis in range(3):  # tile twice along one axis; periodic in the other two
        m = np.concatenate([mask, mask], axis=axis)
        lab, n = label(m)
        if n == 0:
            return False
        a, b = [], []
        for ax in range(3):
            if ax == axis:
                continue
            p, q = np.take(lab, 0, ax).ravel(), np.take(lab, -1, ax).ravel()
            hit = (p > 0) & (q > 0)
            a.append(p[hit]), b.append(q[hit])
        a, b = np.concatenate(a), np.concatenate(b)
        _, comp = connected_components(coo_matrix((np.ones(len(a)), (a, b)), shape=(n + 1, n + 1)), directed=False)
        c = np.where(lab > 0, comp[lab], -1)
        first, second = np.split(c, 2, axis=axis)
        if np.any((first == second) & (first >= 0)):
            return True
    return False


def porosity(structure, spacing: float = 0.3) -> dict:
    d = surface_distance_grid(structure, spacing)
    lo, hi = 0.0, max(0.0, float(d.max()))
    if hi <= 0 or not _percolates(d >= 0):
        pld = 0.0
    else:
        for _ in range(12):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if _percolates(d >= mid) else (lo, mid)
        pld = 2 * lo
    return {"lcd_A": 2 * max(0.0, float(d.max())), "pld_A": pld, "void_fraction_geom": float((d > 0).mean())}
