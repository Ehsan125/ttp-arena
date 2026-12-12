"""Candidate generation: swap the redox-active transition metal of known Na frameworks.

This is deliberately the simplest generator that works, so results are easy to audit.
Better generators (MatterGen, Chemeleon, diffusion models, LLM proposers) plug in by writing
the same CSV columns; see CONTRIBUTING.md.
"""

from __future__ import annotations

from dataclasses import dataclass

from pymatgen.core import Composition, Structure

from .chemistry import charge_balance_feasible

REDOX_TM = {"Ti", "V", "Cr", "Mn", "Fe", "Co", "Ni", "Cu", "Nb", "Mo", "W"}
DEFAULT_SUBSTITUENTS = ["Ti", "V", "Cr", "Mn", "Fe", "Ni", "Cu"]


@dataclass
class Candidate:
    candidate_id: str
    template_battery_id: str
    old_tm: str
    new_tm: str
    discharged: Structure
    charged: Structure


def redox_metals(structure: Structure) -> list[str]:
    return sorted({el.symbol for el in structure.composition.elements if el.symbol in REDOX_TM})


def swap(structure: Structure, old: str, new: str) -> Structure:
    s = structure.copy()
    s.replace_species({old: new})
    return s


def oxidation_states_ok(comp: Composition) -> bool:
    """Charge balance is achievable with conservative oxidation-state ranges (same rule as the Lean checker)."""
    return charge_balance_feasible(comp)


def generate(
    template: dict,
    discharged: Structure,
    charged: Structure,
    substituents: list[str],
    forbidden: set[str],
) -> list[Candidate]:
    """Full substitution of the single redox TM in both endpoint structures of an MP electrode."""
    tms = redox_metals(discharged)
    if len(tms) != 1 or redox_metals(charged) != tms:
        return []
    old = tms[0]
    out = []
    for new in substituents:
        if new == old or new in forbidden:
            continue
        d = swap(discharged, old, new)
        c = swap(charged, old, new)
        cid = f"{template['battery_id']}:{old}->{new}"
        out.append(Candidate(cid, template["battery_id"], old, new, d, c))
    return out
