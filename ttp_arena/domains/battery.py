"""Battery plugin (the first application): voltage, capacity, stability, swelling.

Wraps the original sodium-ion cathode pipeline (`ttp_arena.pipelines`) and its hand-written
Lean checker (`TtpArena/Basic.lean`), which re-derives voltage, capacity, specific energy and
volume change from raw energies. Results keep their original paths (results/bench, results/screen).
"""

from __future__ import annotations

from pathlib import Path

from .base import Domain, Observable, ReferenceData, Task


def run_bench(model: str, out_dir: Path, cache_dir: Path, device: str | None = None, limit=None, seed: int = 0, relax: bool = True, max_atoms: int = 80, exp=None, **_):
    from ..pipelines import run_bench as _bench

    return _bench(model, out_dir, cache_dir, device, limit, relax, max_atoms, seed, exp)


def run_screen(model: str, out_dir: Path, cache_dir: Path, device: str | None = None, **kw):
    from ..pipelines import run_screen as _screen

    keep = {k: v for k, v in kw.items() if k in {"substituents", "forbidden", "max_templates", "max_atoms", "seed", "hull_top", "prior_art", "target"}}
    return _screen(model, out_dir, cache_dir, device, **keep)


DOMAIN = Domain(
    name="battery",
    title="Battery materials",
    purpose="Find sodium-ion cathode materials made of earth-abundant elements that store grid electricity more cheaply "
    "than lithium chemistries.",
    payoff="Cheap, safe, cobalt- and lithium-free storage for renewable grids.",
    tasks=[
        Task("calibrate", "model", "MAE vs every MP Na electrode", "bench metrics published", "ttp-arena bench"),
        Task("generate", "known Na frameworks", "substituted candidates", "charge-balanced", "ttp-arena screen"),
        Task("voltage", "discharged + charged structures", "average voltage, capacity, energy, volume change", "inside target windows", "ttp-arena screen"),
        Task("stability", "relaxed structure", "E above the model hull", "≤ 50 meV/atom", "ttp-arena screen --hull-top N"),
        Task("committee", "≥2 model screens", "worst-case gates", "independent families agree", "ttp-arena committee"),
        Task("verify", "committed CSVs", "Lean certificate", "kernel accepts", "ttp-arena certify"),
        Task("reproduce", "candidate id", "fresh re-run", "within tolerance", "ttp-arena reproduce"),
        Task("lab", "coin cell", "voltage, capacity, cycles", "LabReport.confirms labPolicyV1", "ttp-arena certify --lab report.json", automated=False),
    ],
    observables=[
        Observable("voltage_V", "V vs Na/Na+", "model", "average intercalation voltage"),
        Observable("capacity_mAh_g", "mAh/g", "model", "theoretical gravimetric capacity"),
        Observable("specific_energy_Wh_kg", "Wh/kg", "model", "voltage × capacity"),
        Observable("delta_volume", "-", "model", "swelling between charged and discharged states"),
        Observable("e_above_hull", "eV/atom", "model", "stability vs the model's own hull"),
        Observable("avg_voltage_V", "V", "lab", "coin-cell average discharge voltage"),
    ],
    reference_data=[
        ReferenceData("Materials Project Na insertion electrodes", "dft", "https://materialsproject.org/batteries", "bench (all electrodes) and screen controls", needs_key=True),
        ReferenceData("Experimental cathode voltages", "experimental", "data/experimental_reference.csv", "model and DFT vs experiment"),
    ],
    targets=["na_cathode_v1"],
    benchmark="Voltage MAE, Spearman and bootstrap CI against every Materials Project Na electrode (396 in the full bench).",
    models=["mace:medium-mpa-0", "orb:orb_v3_conservative_inf_mpa", "sevenn:7net-mf-ompa/mpa"],
    model_notes="Universal interatomic potentials (equivariant MACE and SevenNet, Orb v3) give total energies of both "
    "electrode states and the Na metal reference from ONE model, so each voltage is internally consistent.",
    actuation=["DFT (VASP MP-compatible) work order", "coin-cell synthesis + cycling protocol"],
    lab_protocol="Solid-state or sol-gel synthesis; XRD phase purity; coin cell vs Na metal, ≥ 10 cycles; measured average "
    "voltage inside the committed band ± 0.15 V and ≥ 60 % of theoretical capacity (labPolicyV1).",
    limitations=[
        "Voltages are model-level hypotheses; O2/molecular references are weak points of every uMLIP.",
        "Kinetics (ion mobility, rate capability) are not predicted.",
    ],
    primary_metric="vs_mp_dft.mae_V",
    status="first-application",
    run_bench=run_bench,
    run_screen=run_screen,
)
