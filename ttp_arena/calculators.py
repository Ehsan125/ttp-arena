"""Registry of universal machine-learning interatomic potentials (uMLIPs).

Model spec format:  ``family[:variant]``

    mace:medium-mpa-0                      (pip install ".[mace]")
    orb:orb_v3_conservative_inf_mpa        (pip install ".[orb]")
    sevenn:7net-mf-ompa/mpa                (pip install ".[sevenn]")   variant = model/modal
    mattersim:MatterSim-v1.0.0-5M.pth      (pip install ".[mattersim]")
    uma:uma-s-1p1/omat                     (pip install ".[uma]")      variant = model/task, gated on Hugging Face
    chgnet:0.3.0                           (pip install ".[chgnet]")   charge-informed (magnetic moments), MPtrj

Voltages are computed entirely from ONE model's energies (both electrode states and the
Na metal reference), so each model is internally consistent even if its training data used
different DFT settings than the Materials Project.

Adding a model = adding one branch to ``load_calculator``. That is the easiest first PR.
"""

from __future__ import annotations

import os

DEFAULTS: dict[str, str] = {
    "mace": "medium-mpa-0",
    "orb": "orb_v3_conservative_inf_mpa",
    "sevenn": "7net-mf-ompa/mpa",
    "mattersim": "MatterSim-v1.0.0-5M.pth",
    "uma": "uma-s-1p1/omat",
    "chgnet": "0.3.0",
}


def parse_spec(spec: str) -> tuple[str, str]:
    family, _, variant = spec.partition(":")
    family = family.strip().lower()
    if family not in DEFAULTS:
        raise ValueError(f"Unknown model family '{family}'. Known: {', '.join(DEFAULTS)}")
    return family, (variant.strip() or DEFAULTS[family])


def model_tag(spec: str) -> str:
    """Filesystem-safe tag, e.g. 'mace-medium-mpa-0'."""
    family, variant = parse_spec(spec)
    safe = "".join(c if c.isalnum() or c in "-_." else "-" for c in variant)
    return f"{family}-{safe}"


def default_device() -> str:
    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


def load_calculator(spec: str, device: str | None = None):
    """Return an ASE calculator for the given model spec."""
    family, variant = parse_spec(spec)
    device = device or default_device()

    if family == "mace":
        from mace.calculators import mace_mp

        # float32 is ~10x faster than float64 on GeForce cards and is fine for fmax=0.05 relaxations.
        dtype = os.environ.get("TTP_MACE_DTYPE", "float32")
        return mace_mp(model=variant, device=device, default_dtype=dtype)

    if family == "orb":
        from orb_models.forcefield import pretrained
        from orb_models.forcefield.calculator import ORBCalculator

        loader = getattr(pretrained, variant, None)
        if loader is None:
            options = [n for n in dir(pretrained) if n.startswith("orb_")]
            raise ValueError(f"Unknown orb model '{variant}'. Options: {options}")
        orbff = loader(device=device, precision=os.environ.get("TTP_ORB_PRECISION", "float32-high"))
        return ORBCalculator(orbff, device=device)

    if family == "sevenn":
        from sevenn.calculator import SevenNetCalculator

        model, _, modal = variant.partition("/")
        kwargs = {"model": model, "device": device}
        if modal:
            kwargs["modal"] = modal
        return SevenNetCalculator(**kwargs)

    if family == "mattersim":
        from mattersim.forcefield import MatterSimCalculator

        return MatterSimCalculator(load_path=variant, device=device)

    if family == "uma":
        from fairchem.core import FAIRChemCalculator, pretrained_mlip

        model, _, task = variant.partition("/")
        predictor = pretrained_mlip.get_predict_unit(model, device=device)
        return FAIRChemCalculator(predictor, task_name=task or "omat")

    if family == "chgnet":
        from chgnet.model import CHGNet
        from chgnet.model.dynamics import CHGNetCalculator

        return CHGNetCalculator(CHGNet.load(model_name=variant, use_device=device, verbose=False), use_device=device)

    raise AssertionError("unreachable")
