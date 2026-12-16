"""Thermoelectric plugin: Seebeck coefficient, power factor and lattice thermal conductivity.

A good thermoelectric conducts charge but not heat: zT = S²σT / (κ_e + κ_L). Per model family:

* |S| and power factor   heads on frozen features, trained on JARVIS-DFT BoltzTraP transport
                         (600 K, 10²⁰ cm⁻³, constant relaxation time)
* κ_L(300 K)             the model's own phonons at three volumes → Morelli–Slack (as in `insulator`)
* stability              hull and phonons from the same model

zT itself is NOT gated: it needs the carrier relaxation time, which no model here predicts.
"""

from __future__ import annotations

import math
from pathlib import Path

from . import driver
from ._text import MODEL_NOTES, MODELS, tasks
from .base import Domain, Observable, ReferenceData
from .common import mp_candidates

CONTROLS = ["PbTe", "Bi2Te3", "SnSe", "GeTe", "Mg3Sb2", "Mg2Si", "CoSb3"]


def candidates(cache_dir: Path) -> list[driver.Candidate]:
    q = {"band_gap": (0.05, 1.5), "energy_above_hull": (0, 0.02), "nsites": (2, 10), "num_elements": (2, 3)}
    return mp_candidates("thermoelectric_v1", cache_dir, q, CONTROLS, n=60)


def evaluate(ctx, inputs: dict, base: dict) -> dict:
    rec, row = ctx.relax(inputs["structure"])
    row.update(ctx.predict(rec["structure"]))
    row.update(ctx.phonons(rec["structure"], gruneisen=True))
    return row


def recheck(row: dict) -> list[str]:
    from ..dielectrics import recheck_kappa

    return recheck_kappa({k: v for k, v in row.items() if k != "breakdown_field_MV_per_m"})


def rank(r: dict) -> float:
    k, pf = r.get("log10_kappa_W_mK", math.nan), r.get("log10_power_factor", math.nan)
    return pf - (k if k == k else 3.0)


SCREEN = driver.Screen("thermoelectric", candidates, evaluate, heads=["seebeck", "power_factor", "band_gap"], rank=rank,
                       context="thermoelectric", tolerances={"seebeck_uV_K": 10.0, "log10_power_factor": 0.05, "log10_kappa_W_mK": 0.1, "min_phonon_freq_meV": 0.5})  # fmt: skip

DOMAIN = driver.wire(Domain(
    name="thermoelectric",
    title="Thermoelectrics",
    purpose="Find stable, lead-free semiconductors with a high power factor and a low lattice thermal conductivity, to turn waste heat into electricity.",
    payoff="More than half of primary energy is lost as heat; solid-state converters recover part of it with no moving parts.",
    tasks=tasks("thermoelectric", [
        ("transport", "relaxed structure", "|S| and power factor from each family's heads", "|S| ≥ 150 µV/K and PF ≥ 1 mW/(m K²) for every model"),
        ("thermal", "phonons at three volumes", "Slack κ_L at 300 K", "≤ 3 W/(m·K) for every model"),
        ("stability", "energy, phonons", "E above hull, min frequency", "≤ 50 meV/atom, no imaginary modes"),
    ], ("electron–phonon limited transport (EPW / AMSET) and κ_L from third-order force constants", "independent evidence"),
       ("spark-plasma-sintered pellet", "S, σ, κ, zT from 300 to 800 K")),
    observables=[
        Observable("seebeck_uV_K", "µV/K", "model", "largest |S| over n and p doping, 600 K, 1e20 cm^-3"),
        Observable("log10_power_factor", "log10 µW/(m K²)", "model", "constant-relaxation-time power factor"),
        Observable("log10_kappa_W_mK", "log10 W/(m·K)", "model", "Slack lattice thermal conductivity at 300 K"),
        Observable("zT_max", "-", "lab", "figure of merit from S, σ and κ measured on the SAME sample"),
    ],
    reference_data=[
        ReferenceData("JARVIS-DFT thermoelectrics", "dft", "https://doi.org/10.6084/m9.figshare.6815699 (Choudhary et al., npj Comput. Mater. 6, 173 (2020))", "train + blind test of the transport heads"),
        ReferenceData("Room-temperature thermal conductivities", "experimental", "ttp_arena/reference/thermal_conductivity_300K.csv", "κ benchmark (shared with insulator)"),
    ],
    targets=["thermoelectric_v1"],
    benchmark="|S| and log10 power factor on a held-out fifth of 14,000 JARVIS-DFT crystals; κ against 19 measured crystals.",
    models=MODELS, model_notes=MODEL_NOTES,
    actuation=["EPW / AMSET transport + phono3py work order", "SPS pellet with S, σ, κ protocol"],
    lab_protocol="Phase purity by XRD; density ≥ 95 %; S and σ on the same bar (ZEM-type, 300–800 K, heating and cooling), κ = D·ρ·C_p by laser "
    "flash in the same direction; at least 2 samples; round-trip hysteresis reported; zT uncertainty stated (typically 15–20 %).",
    limitations=[
        "The power factor assumes a constant relaxation time, so its absolute value is only a screening signal.",
        "Doping to 1e20 cm^-3 is assumed possible; dopability is not checked.",
        "Slack's κ_L is a semi-empirical estimate at 300 K; the transport heads are at 600 K.",
    ],
    coverage_needs=["seebeck", "power_factor"], primary_metric="jarvis_powerfactor_v1.mae", recheck=recheck,
), SCREEN, ["jarvis-seebeck-v1", "jarvis-powerfactor-v1"])  # fmt: skip
