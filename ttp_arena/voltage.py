"""Intercalation-electrode properties from total energies.

For a host framework F and working ion A (Na), with energies normalised per framework
formula unit:

    V_avg = -[ E(A_x1 F) - E(A_x0 F) - (x1 - x0) * mu_A ] / (x1 - x0)      (volts, e = 1)

where mu_A is the energy per atom of the metallic ion reference (bcc Na) from the SAME model.
This is the standard average-voltage expression (Aydinol & Ceder 1997) used by the
Materials Project battery explorer, so results are directly comparable.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from ase.build import bulk
from pymatgen.core import Composition, Element
from pymatgen.io.ase import AseAtomsAdaptor

FARADAY_MAH_PER_MOL = 96485.33212 / 3.6  # 26801.48 mAh per mol of electrons


def framework(comp: Composition, ion: str = "Na") -> Composition:
    return Composition({el: amt for el, amt in comp.items() if el.symbol != ion})


@dataclass
class ElectrodeProps:
    framework: str
    x_discharged: float
    x_charged: float
    voltage_V: float
    capacity_mAh_g: float
    specific_energy_Wh_kg: float
    delta_volume: float  # max(V_c, V_d) / min(V_c, V_d) - 1, the Materials Project definition
    # Raw per-framework-unit quantities: exactly what the Lean checker re-derives everything from.
    e_dis_fu: float = float("nan")  # eV per framework formula unit, discharged state
    e_chg_fu: float = float("nan")
    vol_dis_fu: float = float("nan")  # Å^3 per framework formula unit
    vol_chg_fu: float = float("nan")
    framework_json: str = ""  # {"Fe": 1.0, "P": 1.0, "O": 4.0}

    def as_dict(self) -> dict:
        return asdict(self)


def electrode_props(
    e_dis: float,
    comp_dis: Composition,
    vol_dis: float,
    e_chg: float,
    comp_chg: Composition,
    vol_chg: float,
    mu_ion: float,
    ion: str = "Na",
) -> ElectrodeProps:
    comp_dis, comp_chg = Composition(comp_dis), Composition(comp_chg)
    fw_d, f_d = framework(comp_dis, ion).get_reduced_composition_and_factor()
    fw_c, f_c = framework(comp_chg, ion).get_reduced_composition_and_factor()
    if not fw_d.almost_equals(fw_c):
        raise ValueError(f"Frameworks differ: {fw_d.reduced_formula} vs {fw_c.reduced_formula}")

    x_d = comp_dis[ion] / f_d
    x_c = comp_chg[ion] / f_c
    dx = x_d - x_c
    if dx <= 1e-8:
        raise ValueError("Discharged state must contain more working ion than the charged state")

    e_d, e_c = e_dis / f_d, e_chg / f_c
    voltage = -(e_d - e_c - dx * mu_ion) / dx

    mass_discharged = (fw_d + Composition({ion: x_d})).weight  # g/mol per framework unit
    capacity = dx * FARADAY_MAH_PER_MOL / float(mass_discharged)
    v_d, v_c = vol_dis / f_d, vol_chg / f_c
    dvol = max(v_d, v_c) / min(v_d, v_c) - 1.0

    return ElectrodeProps(
        framework=fw_d.reduced_formula,
        x_discharged=round(x_d, 6),
        x_charged=round(x_c, 6),
        voltage_V=voltage,
        capacity_mAh_g=capacity,
        specific_energy_Wh_kg=voltage * capacity,
        delta_volume=dvol,
        e_dis_fu=e_d,
        e_chg_fu=e_c,
        vol_dis_fu=v_d,
        vol_chg_fu=v_c,
        framework_json=json.dumps({el.symbol: round(amt, 6) for el, amt in fw_d.items()}, sort_keys=True),
    )


def ion_reference_structure(ion: str = "Na"):
    """bcc Na (or another metallic ion) as a pymatgen Structure, ready for relaxation."""
    crystal = {"Na": ("bcc", 4.23), "Li": ("bcc", 3.44), "K": ("bcc", 5.23)}
    if ion not in crystal:
        raise ValueError(f"No metallic reference defined for {ion}")
    kind, a = crystal[ion]
    return AseAtomsAdaptor.get_structure(bulk(ion, kind, a=a, cubic=True))


def ion_chemical_potential(relaxer, ion: str = "Na") -> float:
    rec = relaxer.run(ion_reference_structure(ion), relax=True)
    return rec["energy_per_atom"]


def fractional_formula(comp: Composition, ion: str = "Na") -> str:
    """Formula normalised to one working ion, written the way papers write it, e.g. NaFe0.5Mn0.5O2."""
    comp = Composition(comp)
    n = comp[ion] if comp[ion] > 0 else 1.0
    scaled = comp / n
    parts = []
    for el in sorted(scaled.elements, key=lambda e: (e.symbol != ion, Element(e.symbol).X)):
        amt = scaled[el]
        if abs(amt - 1) < 1e-6:
            parts.append(el.symbol)
        elif abs(amt - round(amt)) < 1e-6:
            parts.append(f"{el.symbol}{int(round(amt))}")
        else:
            parts.append(f"{el.symbol}{amt:.3f}".rstrip("0").rstrip("."))
    return "".join(parts)
