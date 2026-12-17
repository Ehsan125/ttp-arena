"""Random solid solutions with ONE interatomic potential: mixing enthalpy, density, elastic moduli.

A high-entropy alloy has no single crystal structure, so every model sees the same seeded special
quasi-random supercell (the decoration whose nearest-neighbour pair statistics are closest to a
random alloy among ``TRIES`` seeded shuffles). Everything else is the model's own physics:

    ΔH_mix = E(alloy)/N − Σ c_i E_i(elemental ground state)          [eV/atom]
    −TΔS   = k_B T Σ c_i ln c_i                                       (ideal configurational entropy)
    C_ij   from stresses at ±0.5 % strain, cubic average → Voigt–Reuss–Hill K, G, E
"""

from __future__ import annotations

import math
import re

import numpy as np

KB_EV = 8.617333262e-5
TRIES = 400
EV_A3_GPA = 160.21766


def parse_formula(formula: str) -> dict[str, float]:
    """'Al0.5 Co1 Cr1' → atomic fractions."""
    c = {e: float(x or 1) for e, x in re.findall(r"([A-Z][a-z]?)([\d.]*)", formula)}
    t = sum(c.values())
    return {e: v / t for e, v in sorted(c.items())}


def counts(frac: dict[str, float], n: int) -> dict[str, int]:
    """Integer site counts by largest remainder."""
    raw = {e: f * n for e, f in frac.items()}
    out = {e: int(math.floor(v)) for e, v in raw.items()}
    for e in sorted(raw, key=lambda e: (-(raw[e] - out[e]), e))[: n - sum(out.values())]:
        out[e] += 1
    return out


def random_alloy(formula: str, lattice: str, seed: int = 0):
    """Seeded quasi-random supercell (bcc 3×3×3 = 54 atoms, fcc 3×3×3 = 108 atoms) as ASE Atoms."""
    from ase.build import bulk
    from ase.neighborlist import neighbor_list
    from pymatgen.core import Element

    frac = parse_formula(formula)
    volume = sum(f * float(Element(e).molar_volume) / 0.602214076 for e, f in frac.items())  # Vegard start, Å³/atom
    a = (volume * (2 if lattice == "bcc" else 4)) ** (1 / 3)
    atoms = bulk("Fe", lattice, a=a, cubic=True).repeat(3)
    symbols = np.array([e for e, k in counts(frac, len(atoms)).items() for _ in range(k)])
    i, j = neighbor_list("ij", atoms, a * (1.05 if lattice == "bcc" else 0.8))
    kinds = sorted(set(symbols))
    c = np.array([np.mean(symbols == k) for k in kinds])
    rng = np.random.default_rng(seed)
    best, best_s = math.inf, symbols
    for _ in range(TRIES):
        s = rng.permutation(symbols)
        z = np.searchsorted(kinds, s)
        p = np.zeros((len(kinds), len(kinds)))
        np.add.at(p, (z[i], z[j]), 1.0 / len(i))
        err = float(np.abs(p - np.outer(c, c)).sum())
        if err < best:
            best, best_s = err, s
    atoms.set_chemical_symbols(list(best_s))
    return atoms


def entropy_term_eV(frac: dict[str, float], T: float) -> float:
    """T·ΔS_mix of the ideal solution, eV/atom (positive)."""
    return -KB_EV * T * sum(x * math.log(x) for x in frac.values() if x > 0)


def density_g_cm3(atoms) -> float:
    return float(atoms.get_masses().sum() / atoms.get_volume() * 1.66053907)


def elastic_moduli(atoms, calc, relaxer, strain: float = 0.005) -> dict:
    """Cubic-averaged C11, C12, C44 (GPa) and the Voigt–Reuss–Hill moduli of a relaxed supercell."""

    def stress(eps) -> np.ndarray:
        a = atoms.copy()
        a.set_cell(a.cell.array @ (np.eye(3) + eps), scale_atoms=True)
        b = a.copy()
        b.positions = np.asarray(relaxer.run(a, relax_cell=False)["positions"])
        b.calc = calc
        return b.get_stress(voigt=True) * EV_A3_GPA

    c11, c12, c44 = [], [], []
    for k in range(3):
        e = np.zeros((3, 3))
        e[k, k] = strain
        d = (stress(e) - stress(-e)) / (2 * strain)
        c11.append(d[k])
        c12 += [d[m] for m in range(3) if m != k]
        i, j = [(1, 2), (0, 2), (0, 1)][k]
        s = np.zeros((3, 3))
        s[i, j] = s[j, i] = strain / 2
        c44.append((stress(s) - stress(-s))[3 + k] / (2 * strain))
    return hill(float(np.mean(c11)), float(np.mean(c12)), float(np.mean(c44)))


def hill(c11: float, c12: float, c44: float) -> dict:
    k = (c11 + 2 * c12) / 3
    out = {"C11_GPa": c11, "C12_GPa": c12, "C44_GPa": c44, "bulk_modulus_GPa": k}
    if c11 - c12 <= 0 or c44 <= 0 or k <= 0:  # Born criterion violated: mechanically unstable
        return {**out, "shear_modulus_GPa": math.nan, "youngs_modulus_GPa": math.nan, "pugh_G_over_K": math.nan}
    gv = (c11 - c12 + 3 * c44) / 5
    gr = 5 * (c11 - c12) * c44 / (4 * c44 + 3 * (c11 - c12))
    g = (gv + gr) / 2
    return {**out, "shear_modulus_GPa": g, "youngs_modulus_GPa": 9 * k * g / (3 * k + g), "pugh_G_over_K": g / k}
