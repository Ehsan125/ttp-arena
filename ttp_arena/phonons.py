"""Lattice dynamics from any uMLIP: finite-displacement phonons with ASE (no extra dependency).

Outputs, all from ONE model's force constants:

* ``min_phonon_freq_meV`` – the lowest frequency on a q-mesh; negative means imaginary
  (a dynamical instability). Acoustic modes at Γ are excluded because the mesh is shifted.
* ``theta_D_K`` – Debye temperature from the second moment of the phonon DOS,
  θ_D = sqrt(5/3 ⟨(ħω)²⟩) / k_B (exact for a Debye solid).
* ``theta_acoustic_K`` – the same second moment over the three acoustic branches only (the
  lowest three bands at every q). This is the θ_a of Slack's thermal-conductivity model; for
  molecular-ion crystals (nitrates, azides, phosphates) the full-spectrum θ_D is dominated by stiff
  internal modes that carry almost no heat.
* ``omega_log_K`` – Allen–Dynes logarithmic average frequency under the constant-coupling
  approximation α²F(ω) ∝ F(ω): ω_log = exp[∫ ln ω F(ω)/ω dω / ∫ F(ω)/ω dω]. The true α²F needs
  electron–phonon matrix elements (DFPT/EPW); this is the phonon-only estimate and is labelled
  as such everywhere it is used.

Force constants are cached on disk per (structure, model), so a re-run is free.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

K_B_EV = 8.617333262e-5  # eV/K


def auto_supercell(atoms, min_length: float = 9.0, max_atoms: int = 256) -> tuple[int, int, int]:
    """Smallest supercell whose lattice vectors are all >= min_length Å, shrunk if it gets too big."""
    lengths = atoms.cell.lengths()
    sc = [max(1, math.ceil(min_length / L)) for L in lengths]
    while len(atoms) * int(np.prod(sc)) > max_atoms and max(sc) > 1:
        sc[int(np.argmax(sc))] -= 1
    return tuple(sc)


def allen_dynes_tc(omega_log_K: float, lam: float, mu_star: float = 0.10) -> float:
    """McMillan–Allen–Dynes critical temperature (K), without the strong-coupling f1·f2 factors:

        Tc = ω_log / 1.2 · exp[ −1.04 (1 + λ) / (λ − μ* (1 + 0.62 λ)) ]
    """
    den = lam - mu_star * (1.0 + 0.62 * lam)
    if not (omega_log_K > 0 and den > 0):
        return 0.0
    return omega_log_K / 1.2 * math.exp(-1.04 * (1.0 + lam) / den)


def moments(freqs_eV: np.ndarray, floor_meV: float = 0.5) -> dict:
    """θ_D and ω_log (K) from a flat list of mode energies ħω in eV (q-mesh, uniform weights)."""
    f = np.asarray(freqs_eV, dtype=float)
    pos = f[f > floor_meV * 1e-3]
    if len(pos) == 0:
        return {"theta_D_K": float("nan"), "omega_log_K": float("nan"), "omega_mean_meV": float("nan")}
    theta = math.sqrt(5.0 / 3.0 * float(np.mean(pos**2))) / K_B_EV
    w = 1.0 / pos
    omega_log = math.exp(float(np.sum(w * np.log(pos)) / np.sum(w))) / K_B_EV
    return {"theta_D_K": theta, "omega_log_K": omega_log, "omega_mean_meV": float(np.mean(pos)) * 1e3}


def _fingerprint(atoms, model_spec: str, sc, delta: float) -> str:
    payload = json.dumps(
        {
            "model": model_spec,
            "numbers": atoms.numbers.tolist(),
            "cell": np.round(atoms.cell.array, 4).tolist(),
            "pos": np.round(atoms.get_scaled_positions() % 1.0, 4).tolist(),
            "sc": list(sc),
            "delta": delta,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode()).hexdigest()[:20]


def phonon_properties(
    atoms,
    calc,
    model_spec: str,
    cache_dir: str | Path,
    supercell: tuple[int, int, int] | None = None,
    delta: float = 0.01,
    mesh: int = 12,
    with_dos_peak: bool = False,
    with_acoustic: bool = False,
) -> dict:
    """Finite-displacement phonons on a relaxed structure. Returns the quantities listed above
    (plus ``last_dos_peak_meV``, the highest DOS peak, when ``with_dos_peak``)."""
    from ase.dft.kpoints import monkhorst_pack
    from ase.phonons import Phonons

    sc = supercell or auto_supercell(atoms)
    # v2: mean minimum images. Without them, even supercells give spurious imaginary acoustic modes
    # near Gamma (Au, Fe, Pt, ... at -2 to -4 meV); this was found by the Debye-temperature benchmark.
    key = _fingerprint(atoms, model_spec, sc, delta) + "-v2"
    work = Path(cache_dir) / "phonons" / key
    summary = work / "summary.json"
    if summary.exists():
        cached = json.loads(summary.read_text())
        if (not with_dos_peak or "last_dos_peak_meV" in cached) and (not with_acoustic or "theta_acoustic_K" in cached):
            return cached  # otherwise: force constants are on disk, only the missing quantity is added
    work.mkdir(parents=True, exist_ok=True)
    a = atoms.copy()
    a.calc = calc
    ph = Phonons(a, calc, supercell=sc, delta=delta, name=str(work / "fc"), use_mean_minimum_images=True)
    ph.run()
    ph.read(acoustic=True)
    q = monkhorst_pack((mesh, mesh, mesh))
    omega = np.asarray(ph.band_structure(q, verbose=False))  # eV; imaginary modes come back negative
    out = {
        "supercell": list(sc),
        "n_q": int(len(q)),
        "min_phonon_freq_meV": float(omega.min()) * 1e3,
        "max_phonon_freq_meV": float(omega.max()) * 1e3,
        **moments(omega.ravel()),
        "theta_acoustic_K": moments(np.sort(omega, axis=1)[:, :3].ravel())["theta_D_K"],
    }
    if with_dos_peak:
        from .dielectrics import last_dos_peak_meV

        out["last_dos_peak_meV"] = last_dos_peak_meV(omega.ravel() * 1e3)
    summary.write_text(json.dumps(out, indent=1))
    return out
