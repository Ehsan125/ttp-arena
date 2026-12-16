"""Actuation (Industrial Intelligence Stack, layer 6): turn a committee decision into real work orders.

For every candidate that clears its target, ``ttp-arena actuate`` writes a folder that a DFT
group or a lab can pick up without talking to anyone:

    work_orders/<domain>/<stem>/
        README.md            what to do, the exact gates, how to report back
        structure.cif        the model-relaxed structure (when available)
        dft/                 MP-compatible VASP inputs (POTCAR.spec only: POTCARs are licensed)
        lab_report.json      the lab-report template the Lean checker will read
        preregistration.md   text for the public pre-registration issue

The arena never triggers external actions itself (no e-mails, no API calls to labs): people
stay in the loop for anything that leaves the machine.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

DFT_NOTES = {
    "battery": "Relax both electrode states (MPRelaxSet), then compute the average voltage with the MP compatibility scheme.",
    "superconductor": "Relax (MPRelaxSet), then DFPT + Wannier interpolation (Quantum ESPRESSO + EPW) for alpha^2F(omega), "
    "lambda and omega_log. Commit lambda and mu* with `--evidence` and re-run the screen.",
    "semiconductor": "Relax (MPRelaxSet), then an HSE06 band gap (MPHSEBSSet) and effective masses.",
    "catalyst": "Slab + adsorbate relaxations with RPBE or BEEF-vdW, same slab model as the screen; report dG_H* and dE_CO*.",
    "capacitor": "Relax (MPRelaxSet), then DFPT (LEPSILON = .TRUE., IBRION = 8) for eps_inf, eps_ionic and Born charges; "
    "HSE06 band gap; phonon cutoff from the same DFPT run. Report eps_total, E_g and omega_max.",
    "insulator": "Relax (MPRelaxSet), then second- and third-order force constants (phonopy + phono3py, or ShengBTE) and the "
    "Boltzmann-transport lattice thermal conductivity at 300 K; HSE06 band gap.",
    "thermoelectric": "Relax (MPRelaxSet); electron-phonon limited transport (EPW or AMSET) for S, sigma and PF at 300-800 K; kappa_L from "
    "second- and third-order force constants (phono3py).",
    "photovoltaic": "Relax (MPRelaxSet); HSE06 + SOC gap and absorption spectrum, recomputed SLME; formation energies of the dominant defects.",
    "magnetic": "Relax every collinear FM and AFM ordering (the model only saw FM); magnetocrystalline anisotropy K1 with spin-orbit coupling; "
    "exchange constants and a Monte Carlo Curie temperature.",
    "piezoelectric": "Relax (tight), then DFPT piezoelectric and elastic tensors (LEPSILON + IBRION = 6/8); report max |e_ij| and d = e C^-1.",
    "ferroelectric": "Relax the polar phase and its parent; Berry-phase polarization along the interpolated path (one smooth branch); NEB switching barrier.",
    "mof": "Relax with PBE-D3(BJ); DDEC6 charges; grand-canonical Monte Carlo CO2 isotherm at 298 K (0.01-2.5 bar) with a validated force field.",
    "hea": "Relax >= 3 special quasi-random structures per lattice with spin-polarized PBE; elastic tensor; CALPHAD or cluster expansion including intermetallics.",
    "two_d": "Exfoliation energy with a vdW functional (rVV10 or optB88-vdW); HSE06 monolayer gap; phonons with a 2D Coulomb cut-off.",
    "fuel_cell": "Skin slab (same 2x2x4 cell as the screen) + O*, OH*, OOH* with RPBE or BEEF-vdW and implicit solvation; "
    "Pt(111) reference in the same setup; report dG_O*, dG_OH*, dG_OOH* and ddG_OH* vs Pt.",
}


def _lab_template(target: dict, candidate: str) -> dict:
    lab = target.get("lab_policy")
    if lab:
        return {"candidate": candidate, "source": "DOI or public lab-notebook URL with raw data", "phase_pure": False,
                "values": {v: None for v in lab["values"]}}  # fmt: skip
    return {"candidate": candidate, "source": "DOI or URL", "phase_pure": False, "avg_voltage_V": None, "capacity_mAh_g": None, "cycles": None}


def _gates_text(target: dict) -> str:
    if target.get("kind") == "generic":
        lines = [f"- `{g.get('gate', g['quantity'])}`: {g['quantity']} "
                 + (f">= {g['min']} " if g.get("min") is not None else "") + (f"<= {g['max']}" if g.get("max") is not None else "")
                 + (f"  ({g['why']})" if g.get("why") else "") for g in target.get("gates", [])]  # fmt: skip
        lab = target.get("lab_policy") or {}
        if lab:
            lines.append("\nLab policy:")
            for g in lab.get("gates", []):
                cond = []
                if g.get("min") is not None:
                    cond.append(f">= {g['min']}")
                if g.get("max") is not None:
                    cond.append(f"<= {g['max']}")
                if g.get("near_quantity"):
                    cond.append(f"within {g.get('tol')} of the committed {g['near_quantity']} band")
                lines.append(f"- {g['value']} {' and '.join(cond)}" + (f"  ({g['why']})" if g.get("why") else ""))
        return "\n".join(lines)
    return "See TARGET.md (na-cathode-v1) and `LabReport.confirms` with `labPolicyV1`."


def write_work_orders(committee_csv: Path, target: dict, out_dir: Path, structures_dir: Path | None = None, commitment: str = "") -> list[Path]:
    from .domains import domain_of_target, get_domain
    from .pipelines import candidate_file_stem

    domain = domain_of_target(target)
    d = get_domain(domain)
    g = pd.read_csv(committee_csv)
    hits = g[(g["passes_target"] == True) & (g.get("is_control", False) == False)]  # noqa: E712
    from .provenance import INPUTS, read_inputs

    bundle = Path(committee_csv).parent / INPUTS
    inputs = read_inputs(bundle) if len(hits) and bundle.exists() else {}
    written = []
    for _, row in hits.iterrows():
        cid = row["candidate_id"]
        stem = candidate_file_stem(cid)
        folder = Path(out_dir) / domain / stem
        folder.mkdir(parents=True, exist_ok=True)
        structure = None
        if structures_dir:
            f = Path(structures_dir) / f"{stem}.json"
            if f.exists():
                from pymatgen.core import Structure

                data = json.loads(f.read_text())
                structure = Structure.from_dict(data.get("discharged") or data.get("structure") or data)
            elif cid in inputs:
                roles = inputs[cid]
                structure = roles.get("discharged") or roles.get("structure") or roles.get("polar") or next(iter(roles.values()))
        if structure is not None:
            structure.to(filename=str(folder / "structure.cif"))
            try:
                from pymatgen.io.vasp.sets import MPRelaxSet

                MPRelaxSet(structure).write_input(folder / "dft", potcar_spec=True)
            except Exception as exc:  # inputs are a convenience; the README still says what to compute
                (folder / "dft_inputs_error.txt").write_text(str(exc))
        (folder / "lab_report.json").write_text(json.dumps(_lab_template(target, cid), indent=2))
        (folder / "README.md").write_text(
            f"# Work order: `{cid}`\n\nDomain: **{d.title}** · target: **{target['name']}** · commitment: `{commitment or 'see commitments/'}`\n\n"
            f"The model committee predicts that this candidate clears the target. That is a hypothesis, not a discovery.\n\n"
            f"## 1. Independent DFT\n\n{DFT_NOTES.get(domain, 'Recompute the target quantities with DFT.')}\n\n"
            f"Report it with `ttp-arena ledger add --kind dft --candidate '{cid}' --source <DOI/URL>`.\n\n"
            f"## 2. Lab\n\n{d.lab_protocol}\n\nThe claim is confirmed only if every gate holds:\n\n{_gates_text(target)}\n\n"
            f"Fill in `lab_report.json` and run `ttp-arena certify --domain {domain} ... --lab lab_report.json`: the Lean kernel decides.\n"
            f"Negative results are published too.\n"
        )
        (folder / "preregistration.md").write_text(
            f"Pre-registration: `{cid}` ({domain}, target `{target['name']}`)\n\nsha256: `{commitment}`\n\n"
            "Predictions were committed before any validation. Reveal follows as a pull request under submissions/.\n"
        )
        written.append(folder)
    return written
