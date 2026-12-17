"""Experiments: `demo` (offline smoke test), `bench` (calibrate), `screen` (discover), `reproduce` (check)."""

from __future__ import annotations

import json
import random
from pathlib import Path

import pandas as pd
from pymatgen.core import Lattice, Structure
from tqdm import tqdm

from .calculators import load_calculator, model_tag
from .metrics import score_bench
from .power import GpuEnergyMeter
from .relax import Relaxer
from .substitute import DEFAULT_SUBSTITUENTS, generate, oxidation_states_ok, redox_metals
from .voltage import electrode_props, fractional_formula, ion_chemical_potential


def _setup(
    model: str, cache_dir: Path, device: str | None, fmax: float, steps: int, use_cache: bool = True
) -> tuple[Relaxer, float]:
    calc = load_calculator(model, device)
    cache = cache_dir / f"relax_{model_tag(model)}.jsonl" if use_cache else None
    relaxer = Relaxer(calc, model, fmax=fmax, steps=steps, cache_path=cache)
    mu_na = ion_chemical_potential(relaxer, "Na")
    return relaxer, mu_na


def _pair(relaxer: Relaxer, discharged: Structure, charged: Structure, mu: float, relax: bool) -> dict:
    rd = relaxer.run(discharged, relax=relax)
    rc = relaxer.run(charged, relax=relax)
    props = electrode_props(
        rd["energy"], discharged.composition, rd["volume"], rc["energy"], charged.composition, rc["volume"], mu
    )
    return {
        **props.as_dict(),
        "mu_ion": mu,
        "ok": rd["ok"] and rc["ok"],
        "converged": rd["converged"] and rc["converged"],
        "seconds": round(rd["seconds"] + rc["seconds"], 2),
        "e_per_atom_discharged": rd["energy_per_atom"],
        "_relaxed_discharged": rd["structure"],
        "_energy_discharged": rd["energy"],
    }


def candidate_file_stem(candidate_id: str) -> str:
    """Filesystem- and Lean-safe stable name for a candidate id."""
    import hashlib

    return "C" + hashlib.sha256(candidate_id.encode()).hexdigest()[:12]


def _write(df: pd.DataFrame, path: Path, meta: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df[[c for c in df.columns if not c.startswith("_")]].to_csv(path, index=False)
    path.with_suffix(".json").write_text(json.dumps(meta, indent=2, default=str))


# --------------------------------------------------------------------------------------- demo
def o3_layered(metal: str, a: float = 3.0, c: float = 16.0, z_o: float = 0.235) -> Structure:
    """alpha-NaFeO2-type (O3, R-3m) NaMO2 primitive cell."""
    s = Structure.from_spacegroup(
        "R-3m", Lattice.hexagonal(a, c), ["Na", metal, "O"], [[0, 0, 0.5], [0, 0, 0], [0, 0, z_o]]
    )
    return s.get_primitive_structure()


def run_demo(model: str, out_dir: Path, cache_dir: Path, device: str | None, metals: list[str]) -> pd.DataFrame:
    """Offline first-light test: O3 NaMO2 -> MO2 voltages. No API key, ~minutes on a GPU."""
    with GpuEnergyMeter() as meter:
        relaxer, mu = _setup(model, cache_dir, device, fmax=0.05, steps=300)
        rows = []
        for m in tqdm(metals, desc="demo"):
            d = o3_layered(m)
            c = d.copy()
            c.remove_species(["Na"])
            r = _pair(relaxer, d, c, mu, relax=True)
            rows.append({"metal": m, "formula": f"Na{m}O2", **r})
    df = pd.DataFrame(rows)
    meta = {"model": model, "mu_Na_eV": mu, "energy": meter.summary(len(df))}
    _write(df, out_dir / "demo" / f"{model_tag(model)}.csv", meta)
    return df


# --------------------------------------------------------------------------------------- bench
def _usable(e: dict) -> bool:
    return bool(e.get("id_charge")) and bool(e.get("id_discharge")) and e.get("average_voltage") is not None


def run_bench(
    model: str,
    out_dir: Path,
    cache_dir: Path,
    device: str | None = None,
    limit: int | None = None,
    relax: bool = True,
    max_atoms: int = 80,
    seed: int = 0,
    exp_ref: Path | None = None,
) -> dict:
    """Calibrate a model: predict the voltage of every Materials Project Na electrode and compare."""
    from .mp_data import fetch_electrodes, fetch_structures

    electrodes = sorted((e for e in fetch_electrodes(cache_dir) if _usable(e)), key=lambda e: e["battery_id"])
    structures = fetch_structures([e["id_charge"] for e in electrodes] + [e["id_discharge"] for e in electrodes], cache_dir)
    electrodes = [
        e
        for e in electrodes
        if e["id_charge"] in structures
        and e["id_discharge"] in structures
        and max(len(structures[e["id_charge"]]), len(structures[e["id_discharge"]])) <= max_atoms
    ]
    if limit and limit < len(electrodes):
        electrodes = sorted(random.Random(seed).sample(electrodes, limit), key=lambda e: e["battery_id"])

    rows = []
    with GpuEnergyMeter() as meter:
        relaxer, mu = _setup(model, cache_dir, device, fmax=0.05, steps=300)
        for e in tqdm(electrodes, desc=f"bench {model}"):
            base = {
                "battery_id": e["battery_id"],
                "framework_formula": e["framework_formula"],
                "id_discharge": e["id_discharge"],
                "id_charge": e["id_charge"],
                "mp_voltage_V": e["average_voltage"],
                "mp_capacity_mAh_g": e["capacity_grav"],
                "mp_delta_volume": e["max_delta_volume"],
            }
            try:
                r = _pair(relaxer, structures[e["id_discharge"]], structures[e["id_charge"]], mu, relax)
                rows.append({**base, **r, "error": ""})
            except Exception as exc:  # keep going; failures are data too
                rows.append({**base, "ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]})

    df = pd.DataFrame(rows)
    df["model"] = model
    exp = pd.read_csv(exp_ref) if exp_ref and Path(exp_ref).exists() else None
    metrics = score_bench(df, exp)
    meta = {
        "model": model,
        "relax": relax,
        "max_atoms": max_atoms,
        "seed": seed,
        "limit": limit,
        "mu_Na_eV": mu,
        "metrics": metrics,
        "energy": meter.summary(len(df)),
    }
    _write(df, out_dir / "bench" / f"{model_tag(model)}{'' if relax else '-static'}.csv", meta)
    return meta


# --------------------------------------------------------------------------------------- screen
def run_screen(
    model: str,
    out_dir: Path,
    cache_dir: Path,
    device: str | None = None,
    substituents: list[str] | None = None,
    forbidden: set[str] | None = None,
    max_templates: int | None = 60,
    max_atoms: int = 60,
    max_elements: int = 5,
    seed: int = 0,
    hull_top: int = 30,
    prior_art: bool = True,
    target: dict | None = None,
) -> pd.DataFrame:
    """Substitute earth-abundant redox metals into known Na frameworks and predict their properties.

    Each template's own (unsubstituted) electrode is included as a control row, so every screen
    carries its own calibration against Materials Project DFT.
    """
    from .hull import e_above_hull, model_phase_diagram, structure_elements
    from .mp_data import fetch_electrodes, fetch_known_formulas, fetch_structures
    from .prior_art import prior_art_counts
    from .provenance import INPUTS, load_with_checkpoints, share_inputs, software_record
    from .target import gate_report, load_target

    substituents = substituents or DEFAULT_SUBSTITUENTS
    forbidden = forbidden or {"Co"}
    target = target or load_target()

    electrodes = sorted((e for e in fetch_electrodes(cache_dir) if _usable(e)), key=lambda e: e["battery_id"])
    structures = fetch_structures([e["id_charge"] for e in electrodes] + [e["id_discharge"] for e in electrodes], cache_dir)
    templates = []
    for e in electrodes:
        sd, sc = structures.get(e["id_discharge"]), structures.get(e["id_charge"])
        if sd is None or sc is None or max(len(sd), len(sc)) > max_atoms:
            continue
        if len(sd.composition.elements) > max_elements or len(redox_metals(sd)) != 1:
            continue
        templates.append(e)
    if max_templates and max_templates < len(templates):
        templates = sorted(random.Random(seed).sample(templates, max_templates), key=lambda e: e["battery_id"])

    jobs = []  # (candidate_id, template, discharged, charged, is_control, mp_voltage)
    for e in templates:
        sd, sc = structures[e["id_discharge"]], structures[e["id_charge"]]
        jobs.append((f"{e['battery_id']}:control", e, sd, sc, True, e["average_voltage"]))
        for cand in generate(e, sd, sc, substituents, forbidden):
            jobs.append((cand.candidate_id, e, cand.discharged, cand.charged, False, None))

    # Every exact input structure, saved BEFORE anything is computed: re-running never needs the Materials Project.
    inputs_sha, shared = share_inputs(
        out_dir / "screen" / INPUTS, {cid: {"discharged": sd.as_dict(), "charged": sc.as_dict()} for cid, _, sd, sc, _, _ in jobs}
    )
    jobs = [(cid, e, shared[cid]["discharged"], shared[cid]["charged"], ctrl, v) for cid, e, _, _, ctrl, v in jobs]

    rows = []
    with GpuEnergyMeter() as meter:
        (relaxer, mu), checkpoints = load_with_checkpoints(lambda: _setup(model, cache_dir, device, fmax=0.05, steps=300))
        for cid, e, sd, sc, is_control, mp_v in tqdm(jobs, desc=f"screen {model}"):
            comp_d = sd.composition
            base = {
                "candidate_id": cid,
                "template_battery_id": e["battery_id"],
                "is_control": is_control,
                "mp_voltage_V": mp_v,
                "formula": fractional_formula(comp_d),
                "reduced_formula": comp_d.reduced_formula,
                "elements": "-".join(sorted(el.symbol for el in comp_d.elements)),
                "oxidation_ok": oxidation_states_ok(comp_d) and oxidation_states_ok(sc.composition),
            }
            try:
                r = _pair(relaxer, sd, sc, mu, relax=True)
                rows.append({**base, **r, "error": ""})
            except Exception as exc:
                rows.append({**base, "ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]})
        df = pd.DataFrame(rows)

        # Funnel: the expensive model-consistent hull only for the most promising candidates.
        df["e_above_hull"] = float("nan")
        df["decomposition"] = ""
        pre = df[(df["ok"] == True) & (~df["is_control"])].copy()  # noqa: E712
        if len(pre):
            pre_gates = pre.apply(lambda r: gate_report(r, {**target, "ehull_max_eV_per_atom": 1e9}), axis=1)
            keep = [all(v for k, v in g.items() if k not in ("stability", "independent_models", "models_agree")) for g in pre_gates]
            pre = pre[keep].sort_values("specific_energy_Wh_kg", ascending=False).head(hull_top)
        diagrams: dict[str, object] = {}
        for idx, row in tqdm(list(pre.iterrows()), desc="hull", leave=False):
            relaxed = row["_relaxed_discharged"]
            elems = structure_elements(relaxed)
            key = "-".join(elems)
            try:
                if key not in diagrams:
                    diagrams[key] = model_phase_diagram(elems, relaxer, cache_dir)
                eh, decomp = e_above_hull(diagrams[key], relaxed.composition, row["_energy_discharged"])
                df.loc[idx, "e_above_hull"] = eh
                df.loc[idx, "decomposition"] = decomp
            except Exception as exc:
                df.loc[idx, "decomposition"] = f"error: {exc}"[:120]
        energy = meter.summary(len(df))

    known = fetch_known_formulas(sorted(set(df["reduced_formula"])), cache_dir)
    df["known_in_mp"] = df["reduced_formula"].map(lambda f: ";".join(known.get(f, [])))
    if prior_art:
        counts = prior_art_counts(sorted(set(df.loc[~df["is_control"], "formula"])), cache_dir)
        df["openalex_hits"] = df["formula"].map(counts)
    df["model"] = model
    meta = {
        "model": model,
        "n_templates": len(templates),
        "n_candidates": int((~df["is_control"]).sum()),
        "substituents": substituents,
        "forbidden": sorted(forbidden),
        "seed": seed,
        "mu_Na_eV": mu,
        "inputs_sha256": inputs_sha,
        "checkpoints": checkpoints,
        "software": software_record(),
        "control_metrics": score_bench(df[df["is_control"]].assign(ok=lambda d: d["ok"].fillna(False))),
        "energy": energy,
    }
    _write(df, out_dir / "screen" / f"{model_tag(model)}.csv", meta)
    return df


# --------------------------------------------------------------------------------------- reproduce
def _regenerate(candidate_id: str, cache_dir: Path) -> tuple[Structure, Structure]:
    """Rebuild a candidate's input structures from Materials Project and its id ('<battery_id>:<Old>-><New>')."""
    from .mp_data import fetch_electrodes, fetch_structures

    battery_id, _, change = candidate_id.rpartition(":")
    e = next((x for x in fetch_electrodes(cache_dir) if x["battery_id"] == battery_id), None)
    if e is None:
        raise SystemExit(f"Unknown battery_id {battery_id!r} in Materials Project")
    st = fetch_structures([e["id_discharge"], e["id_charge"]], cache_dir)
    sd, sc = st[e["id_discharge"]], st[e["id_charge"]]
    if change == "control":
        return sd, sc
    new = change.split("->")[-1]
    for cand in generate(e, sd, sc, [new], set()):
        if cand.candidate_id == candidate_id:
            return cand.discharged, cand.charged
    raise SystemExit(f"Could not regenerate {candidate_id}")


def reproduce(
    model: str,
    candidate_id: str,
    against: list[Path],
    structures_dir: Path | None,
    cache_dir: Path,
    device: str | None = None,
    tol_v: float = 0.05,
    tol_dvol: float = 0.01,
) -> dict:
    """Re-relax one candidate from its saved inputs (no cache) and compare with the committed numbers."""
    from .provenance import INPUTS, read_inputs, sha256_file

    src = Path(structures_dir) if structures_dir else None
    bundle = src if src is not None and src.is_file() else (src / INPUTS if src else Path(against[0]).parent / INPUTS)
    f = src / f"{candidate_file_stem(candidate_id)}.json" if src is not None and src.is_dir() else None
    if bundle.exists():
        roles = read_inputs(bundle).get(candidate_id)
        if roles is None:
            raise SystemExit(f"{candidate_id!r} is not in {bundle}")
        sd, sc = roles["discharged"], roles["charged"]
        source = f"{bundle} (sha256 {sha256_file(bundle)})"
    elif f is not None and f.exists():
        data = json.loads(f.read_text())
        sd, sc = Structure.from_dict(data["discharged"]), Structure.from_dict(data["charged"])
        source = str(f)
    else:
        sd, sc = _regenerate(candidate_id, cache_dir)
        source = "regenerated from Materials Project"
    relaxer, mu = _setup(model, cache_dir, device, fmax=0.05, steps=300, use_cache=False)
    r = _pair(relaxer, sd, sc, mu, relax=True)
    keys = ["voltage_V", "capacity_mAh_g", "specific_energy_Wh_kg", "delta_volume", "e_dis_fu", "e_chg_fu", "mu_ion"]
    ours = {k: r[k] for k in keys}
    claimed = None
    for p in against:
        df = pd.read_csv(p)
        hit = df[(df["candidate_id"] == candidate_id) & (df["model"] == model)]
        if len(hit):
            claimed = hit.iloc[0].to_dict()
            break
    out = {"candidate_id": candidate_id, "model": model, "structures": source, "reproduced": ours}
    if claimed is None:
        out["verdict"] = "NO_CLAIM_FOUND"
        return out
    dv = ours["voltage_V"] - float(claimed["voltage_V"])
    ddv = ours["delta_volume"] - float(claimed["delta_volume"])
    out["claimed"] = {k: claimed.get(k) for k in keys}
    out["difference"] = {"voltage_V": dv, "delta_volume": ddv}
    out["tolerance"] = {"voltage_V": tol_v, "delta_volume": tol_dvol}
    out["verdict"] = "REPRODUCED" if abs(dv) <= tol_v and abs(ddv) <= tol_dvol else "NOT_REPRODUCED"
    return out
