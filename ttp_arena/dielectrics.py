"""Dielectric and thermal physics shared by the capacitor and insulator domains.

Everything here is computed from ONE model at a time (a uMLIP backbone plus its own property heads):

* ``breakdown_field_MV_per_m``: intrinsic dielectric breakdown field from the phenomenological law
  of Kim, Pilania and Ramprasad (Chem. Mater. 28, 1304 (2016)), fitted to first-principles
  intrinsic breakdown fields of 82 insulators:

        E_b = 24.442 · exp(0.315 · sqrt(E_g · ω_max))   [MV/m, E_g in eV (PBE), ω_max in THz]

  E_g comes from the family's band-gap head, ω_max (the phonon cutoff) from the same family's
  finite-displacement phonons. It is an intrinsic upper bound; real films fail earlier (defects).
* ``energy_density_J_per_cm3``: stored energy of a linear dielectric, U = ½ ε0 ε_r E_b².
* ``slack_kappa_W_mK``: lattice thermal conductivity from the Slack model (Morelli & Slack, in
  *High Thermal Conductivity Materials*, Springer 2006; the form also used by AFLOW-AGL):

        κ = A(γ) · M̄ · θ_a³ · δ · n^{1/3} / (γ² · T),    A(γ) = 2.43·10⁻⁶ / (1 − 0.514/γ + 0.228/γ²)

  in W/(m·K), with M̄ the mean atomic mass (amu), δ³ the volume per atom (Å³), n the number of
  atoms in the primitive cell, θ_a = θ_D n^{-1/3} the acoustic Debye temperature and γ the
  Grüneisen parameter. θ_D and γ are both computed by the model: γ = −dlnθ_D/dlnV from phonons at
  ±2 % volume (quasi-harmonic approximation).
* ``last_dos_peak``: the highest-frequency peak of the phonon DOS, the quantity of the public
  Matbench ``matbench_phonons`` task (DFPT, Petretto et al.), used to benchmark ω_max.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

EPS0 = 8.8541878128e-12  # F/m
THZ_PER_MEV = 0.2417989242  # 1 meV = 0.2418 THz
CM1_PER_MEV = 8.065543937

KIM_A_MV_PER_M = 24.442
KIM_B = 0.315


# Applicability domain of the Kim law. It was fitted on hydrogen-free binary insulators; the
# stiffest, widest-gap members (diamond, c-BN, BeO, LiF) have E_g·ω_max of roughly 200-350 eV·THz.
# Outside the domain (any H: X-H stretches near 100 THz; or E_g·ω_max > 350) the law extrapolates
# exponentially and is not used: E_b is NaN, so every E_b gate fails instead of passing on an artefact.
KIM_MAX_PRODUCT_EV_THZ = 350.0
KIM_EXCLUDED_ELEMENTS = frozenset({"H"})


def breakdown_field_MV_per_m(gap_eV: float, omega_max_THz: float, symbols=None) -> float:
    g, w = max(float(gap_eV), 0.0), max(float(omega_max_THz), 0.0)
    if g * w > KIM_MAX_PRODUCT_EV_THZ or (symbols is not None and KIM_EXCLUDED_ELEMENTS & set(symbols)):
        return float("nan")
    return KIM_A_MV_PER_M * math.exp(KIM_B * math.sqrt(g * w))


def energy_density_J_per_cm3(eps_r: float, field_MV_per_m: float) -> float:
    e = float(field_MV_per_m) * 1e6
    return 0.5 * EPS0 * float(eps_r) * e * e / 1e6  # J/m^3 -> J/cm^3


def slack_kappa_W_mK(theta_D_K: float, gamma: float, mean_mass_amu: float, volume_per_atom_A3: float, n_atoms: int, T: float = 300.0,
                     theta_acoustic_K: float | None = None) -> float:  # fmt: skip
    """Morelli–Slack κ. θ_a is the acoustic Debye temperature: computed from the acoustic branches when
    given (`theta_acoustic_K`), else Slack's approximation θ_a = θ_D·n^(-1/3)."""
    if not (theta_D_K > 0 and gamma > 0 and mean_mass_amu > 0 and volume_per_atom_A3 > 0 and n_atoms > 0):
        return float("nan")
    theta_a = theta_acoustic_K if theta_acoustic_K and theta_acoustic_K > 0 else theta_D_K * n_atoms ** (-1.0 / 3.0)
    a = 2.43e-6 / (1 - 0.514 / gamma + 0.228 / gamma**2)
    return a * mean_mass_amu * theta_a**3 * volume_per_atom_A3 ** (1 / 3) * n_atoms ** (1 / 3) / (gamma**2 * T)


def last_dos_peak_meV(freqs_meV: np.ndarray, sigma_meV: float = 1.0, floor: float = 0.05) -> float:
    """Highest-frequency local maximum of a Gaussian-smoothed DOS whose height is >= `floor` x max."""
    f = np.asarray(freqs_meV, dtype=float).ravel()
    f = f[f > 0.5]
    if len(f) == 0:
        return float("nan")
    grid = np.linspace(0, f.max() + 5 * sigma_meV, 2000)
    dos = np.zeros_like(grid)
    for chunk in np.array_split(f, max(1, len(f) // 5000)):
        dos += np.exp(-0.5 * ((grid[:, None] - chunk[None, :]) / sigma_meV) ** 2).sum(1)
    peaks = [i for i in range(1, len(grid) - 1) if dos[i] >= dos[i - 1] and dos[i] > dos[i + 1] and dos[i] >= floor * dos.max()]
    return float(grid[peaks[-1]]) if peaks else float(f.max())


def structure_terms(atoms) -> dict:
    n = len(atoms)
    return {
        "n_atoms_cell": n,
        "mean_mass_amu": float(np.mean(atoms.get_masses())),
        "volume_per_atom_A3": float(atoms.get_volume() / n),
    }


def lattice_dynamics(atoms, calc, model_spec: str, cache_dir: str | Path, gruneisen: bool = False, strain: float = 0.02) -> dict:
    """Phonons of a relaxed structure (and optionally of ±`strain` volume copies, positions relaxed
    at fixed cell) with ONE model: ω_max, min frequency, θ_D, last DOS peak, and γ = −dlnθ_D/dlnV."""
    from .phonons import phonon_properties

    ph = phonon_properties(atoms, calc, model_spec, cache_dir, with_dos_peak=True, with_acoustic=gruneisen)
    out = {
        "min_phonon_freq_meV": ph["min_phonon_freq_meV"],
        "max_phonon_freq_meV": ph["max_phonon_freq_meV"],
        "omega_max_THz": ph["max_phonon_freq_meV"] * THZ_PER_MEV,
        "last_dos_peak_cm1": ph["last_dos_peak_meV"] * CM1_PER_MEV,
        "theta_D_K": ph["theta_D_K"],
        **structure_terms(atoms),
    }
    if gruneisen:
        from .calculators import model_tag
        from .surfaces import AtomsRelaxer

        r = AtomsRelaxer(calc, model_spec, Path(cache_dir) / f"atoms_{model_tag(model_spec)}.jsonl", fmax=0.01, steps=300)
        thetas, vols = [], []
        for s in (-strain, strain):
            a = atoms.copy()
            a.set_cell(a.cell.array * (1 + s) ** (1 / 3), scale_atoms=True)
            rec = r.run(a, relax_cell=False)
            b = a.copy()
            b.positions = np.asarray(rec["positions"])
            p = phonon_properties(b, calc, model_spec, cache_dir, supercell=tuple(ph["supercell"]), with_acoustic=True)
            thetas.append(p["theta_acoustic_K"])
            vols.append(b.get_volume())
        out["theta_acoustic_K"] = ph["theta_acoustic_K"]
        if all(t > 0 for t in thetas):  # acoustic Grüneisen parameter: γ_a = −dlnθ_a/dlnV
            out["gruneisen"] = -(math.log(thetas[1]) - math.log(thetas[0])) / (math.log(vols[1]) - math.log(vols[0]))
        else:
            out["gruneisen"] = float("nan")
        out["kappa_W_mK"] = slack_kappa_W_mK(out["theta_D_K"], out["gruneisen"], out["mean_mass_amu"], out["volume_per_atom_A3"],
                                             out["n_atoms_cell"], theta_acoustic_K=out["theta_acoustic_K"])  # fmt: skip
        out["log10_kappa_W_mK"] = math.log10(out["kappa_W_mK"]) if out["kappa_W_mK"] > 0 else float("nan")
    return out


# ----------------------------------------------------------------------------- re-derivations
def recheck_breakdown_and_energy(row: dict, eps_col: str = "log10_eps_r") -> list[str]:
    """The Lean layer gates E_b and U as committed numbers; Python re-derives both (exp, sqrt)."""
    errs = []

    def ok(k):
        return k in row and row[k] == row[k]

    if ok("band_gap_eV") and ok("omega_max_THz") and ok("breakdown_field_MV_per_m"):
        eb = breakdown_field_MV_per_m(row["band_gap_eV"], row["omega_max_THz"])
        if eb != eb:
            errs.append(f"{row.get('model')}: committed E_b {row['breakdown_field_MV_per_m']} outside the Kim law's domain (E_g·ω_max > {KIM_MAX_PRODUCT_EV_THZ})")
            return errs
        if abs(eb - float(row["breakdown_field_MV_per_m"])) > 1e-6 * max(1.0, eb):
            errs.append(f"{row.get('model')}: committed E_b {row['breakdown_field_MV_per_m']:.4f} != Kim law {eb:.4f} MV/m")
        if ok(eps_col) and ok("energy_density_J_per_cm3"):
            u = energy_density_J_per_cm3(10 ** float(row[eps_col]), float(row["breakdown_field_MV_per_m"]))
            if abs(u - float(row["energy_density_J_per_cm3"])) > 1e-6 * max(1.0, u):
                errs.append(f"{row.get('model')}: committed U {row['energy_density_J_per_cm3']:.4f} != ½ε0εrE² {u:.4f} J/cm3")
    return errs


def recheck_kappa(row: dict) -> list[str]:
    errs = recheck_breakdown_and_energy(row)
    keys = ("theta_D_K", "gruneisen", "mean_mass_amu", "volume_per_atom_A3", "n_atoms_cell", "log10_kappa_W_mK")
    if all(k in row and row[k] == row[k] for k in keys):
        ta = row.get("theta_acoustic_K")
        k = slack_kappa_W_mK(row["theta_D_K"], row["gruneisen"], row["mean_mass_amu"], row["volume_per_atom_A3"], int(row["n_atoms_cell"]),
                             theta_acoustic_K=ta if ta == ta else None)  # fmt: skip
        if not (k > 0) or abs(math.log10(k) - float(row["log10_kappa_W_mK"])) > 1e-6:
            errs.append(f"{row.get('model')}: committed log10 κ {row['log10_kappa_W_mK']:.5f} != Slack {math.log10(k) if k > 0 else k}")
    return errs
