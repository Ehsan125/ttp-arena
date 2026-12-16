"""Capacitor, insulator and fuel-cell domains: physics formulas, re-derivations, slabs and claims.
CPU only, no network, no model downloads."""

import math

import numpy as np
import pytest

from ttp_arena import generic
from ttp_arena.target import load_target


# ----------------------------------------------------------------------------- physics
def test_kim_breakdown_law_and_energy_density():
    from ttp_arena.dielectrics import breakdown_field_MV_per_m, energy_density_J_per_cm3

    assert breakdown_field_MV_per_m(0.0, 30.0) == pytest.approx(24.442)  # metals: the law's floor
    eb = breakdown_field_MV_per_m(6.0, 27.0)  # an Al2O3-like insulator
    assert eb == pytest.approx(24.442 * math.exp(0.315 * math.sqrt(162.0)))
    # 1/2 eps0 eps_r E^2: eps_r = 10 at 1000 MV/m stores 44.27 J/cm3
    assert energy_density_J_per_cm3(10.0, 1000.0) == pytest.approx(44.2709, rel=1e-4)


def test_slack_model_matches_morelli_slack_form():
    from ttp_arena.dielectrics import slack_kappa_W_mK

    th_a, g, m, d, n = 395.0, 1.06, 28.1, 2.72, 2  # Si
    a = 2.43e-6 / (1 - 0.514 / g + 0.228 / g**2)
    ref = a * m * th_a**3 * d * n ** (1 / 3) / (g**2 * 300)
    assert slack_kappa_W_mK(th_a * n ** (1 / 3), g, m, d**3, n) == pytest.approx(ref)
    assert math.isnan(slack_kappa_W_mK(500, 0.0, 28, 20, 2))  # no gamma, no answer


def test_last_dos_peak_finds_the_highest_peak():
    from ttp_arena.dielectrics import last_dos_peak_meV

    rng = np.random.default_rng(0)
    f = np.concatenate([rng.normal(20, 1, 4000), rng.normal(60, 1, 2000), [75.0]])  # a lone outlier is not a peak
    assert last_dos_peak_meV(f) == pytest.approx(60, abs=1.0)


# ----------------------------------------------------------------------------- re-derivations
def _cap_row(**kw):
    from ttp_arena.dielectrics import breakdown_field_MV_per_m, energy_density_J_per_cm3

    r = {"model": "mace:x", "band_gap_eV": 4.1, "omega_max_THz": 23.0, "log10_eps_r": 1.3}
    r["breakdown_field_MV_per_m"] = breakdown_field_MV_per_m(r["band_gap_eV"], r["omega_max_THz"])
    r["energy_density_J_per_cm3"] = energy_density_J_per_cm3(10 ** r["log10_eps_r"], r["breakdown_field_MV_per_m"])
    r.update(kw)
    return r


def test_capacitor_recheck_catches_inflated_numbers():
    from ttp_arena.domains.capacitor import recheck

    assert recheck(_cap_row()) == []
    assert recheck(_cap_row(breakdown_field_MV_per_m=900.0))
    assert recheck(_cap_row(energy_density_J_per_cm3=99.0))


def test_insulator_recheck_catches_inflated_kappa():
    from ttp_arena.dielectrics import slack_kappa_W_mK
    from ttp_arena.domains.insulator import recheck

    r = _cap_row(theta_D_K=1000.0, gruneisen=0.8, mean_mass_amu=20.5, volume_per_atom_A3=10.4, n_atoms_cell=4)
    r["log10_kappa_W_mK"] = math.log10(slack_kappa_W_mK(1000.0, 0.8, 20.5, 10.4, 4))
    assert recheck(r) == []
    r["log10_kappa_W_mK"] += 0.5
    assert recheck(r)


def test_thermal_reference_table_is_complete():
    from ttp_arena.domains.insulator import prototype, reference_table

    ref = reference_table()
    assert len(ref) >= 15 and (ref["kappa_W_mK"] > 0).all() and ref["source"].str.len().min() > 5
    for _, r in ref.iterrows():
        atoms = prototype(r)
        assert sorted(set(atoms.get_chemical_symbols())) == sorted(set(__import__("pymatgen.core").core.Composition(r["formula"]).as_dict()))


# ----------------------------------------------------------------------------- fuel-cell surfaces
def test_skin_slab_is_l12_and_segregated_copy_keeps_composition():
    from ttp_arena.surfaces import make_skin_slab

    a = 3.85
    skin = make_skin_slab("Pt", a, "Ni")
    seg = make_skin_slab("Pt", a, "Ni", skin=False)
    assert skin.get_chemical_formula() == seg.get_chemical_formula()
    assert all(at.symbol == "Pt" for at in skin if at.tag == 1)
    assert any(at.symbol == "Ni" for at in seg if at.tag == 1)
    ni = [at.index for at in skin if at.symbol == "Ni"]
    nn = a / math.sqrt(2)
    assert min(skin.get_distance(i, j, mic=True) for i in ni for j in ni if i < j) > 1.2 * nn  # no Ni-Ni bonds


def test_orr_free_energies_and_lean_quantities_agree():
    from ttp_arena.surfaces import ORR_CORR, orr_free_energies

    row = {"e_slab_eV": -100.0, "e_slab_O_eV": -105.0, "e_slab_OH_eV": -108.5, "e_slab_OOH_eV": -112.0,
           "e_H2O_eV": -14.2, "e_H2_eV": -6.8, "e_ref_slab_eV": -101.0, "e_ref_slab_OH_eV": -109.6,
           "skin_segregation_eV": -0.3, "formation_energy_eV_per_atom": -0.1}  # fmt: skip
    g = orr_free_energies(row)
    assert g["dG_O_eV"] == pytest.approx(-105 + 100 + 14.2 - 6.8 + ORR_CORR["O"])
    steps = [4.92 - g["dG_OOH_eV"], g["dG_OOH_eV"] - g["dG_O_eV"], g["dG_O_eV"] - g["dG_OH_eV"], g["dG_OH_eV"]]
    assert g["limiting_potential_V"] == pytest.approx(min(steps))
    t = load_target("orr_pt_alloy_v1")
    qs = {q["name"]: q for q in generic.quantities_of(t)}
    assert generic.quantity_value(qs["dG_O_eV"], row) == pytest.approx(g["dG_O_eV"])
    assert generic.quantity_value(qs["ddG_OH_vs_Pt_eV"], row) == pytest.approx((-108.5 + 100) - (-109.6 + 101))


def _orr_rows(ddg=0.15, families=("mace:medium-mpa-0", "chgnet:0.3.0", "mattersim:MatterSim-v1.0.0-5M.pth")):
    rows = []
    for i, m in enumerate(families):
        r = {"candidate_id": "Pt-skin/Pt3Ni(111)", "model": m, "ok": True, "is_control": False, "elements": "Ni-Pt",
             "e_slab_eV": -100.0, "e_ref_slab_eV": -101.0, "e_ref_slab_OH_eV": -109.6, "e_slab_O_eV": -105.0,
             "e_H2O_eV": -14.2, "e_H2_eV": -6.8, "skin_segregation_eV": -0.4, "formation_energy_eV_per_atom": -0.08}  # fmt: skip
        r["e_slab_OH_eV"] = -100.0 + (-109.6 + 101.0) + ddg + 0.01 * i
        rows.append(r)
    return rows


def test_orr_claim_clears_only_inside_the_volcano_window():
    t = load_target("orr_pt_alloy_v1")
    ti = generic.target_to_ints(t)
    good = generic.evaluate_generic(generic.build_claim(_orr_rows(0.15), "x", "", t), ti, t)
    assert all(good.values()), good
    too_strong = generic.evaluate_generic(generic.build_claim(_orr_rows(0.0), "x", "", t), ti, t)
    assert not too_strong["activity"]
    same_family = generic.evaluate_generic(generic.build_claim(_orr_rows(0.15, ("mace:a", "mace:b")), "x", "", t), ti, t)
    assert not same_family["independent_models"]


def test_new_families_are_registered():
    from ttp_arena.calculators import DEFAULTS, model_tag
    from ttp_arena.chemistry import MODEL_FAMILY_ID
    from ttp_arena.heads import PROPERTIES

    assert {"chgnet", "mattersim"} <= set(DEFAULTS) and len(set(MODEL_FAMILY_ID.values())) == len(MODEL_FAMILY_ID)
    assert model_tag("chgnet:0.3.0") == "chgnet-0.3.0"
    assert {"band_gap", "refractive_index", "permittivity"} <= set(PROPERTIES)


def test_fuel_cell_cannot_claim_l1_without_activity_coverage(tmp_path):
    import json

    from ttp_arena.maturity import assess

    b = tmp_path / "results" / "fuel_cell" / "bench"
    b.mkdir(parents=True)
    for fam in ("mace", "orb"):
        (b / f"{fam}.json").write_text(json.dumps({"model": f"{fam}:x", "metrics": {"formation_energy_vs_mp": {"mae_eV_per_atom": 0.05}}}))
    assert assess("fuel_cell", tmp_path)["level"] == 0


def test_registered_benchmark_coverage_closes_the_gap(tmp_path, monkeypatch):
    """A registered benchmark with results, whose `covers` tags match coverage_needs, lifts the L1 blocker."""
    import json

    from ttp_arena import benchmarks as B
    from ttp_arena.evidence import collect
    from ttp_arena.maturity import _crit

    reg = tmp_path / "registry"
    for name, tag in (("oh-v1", "activity"), ("o-v1", "selectivity")):
        d = reg / name
        d.mkdir(parents=True)
        (d / "reference.csv").write_text("id,value\na,1.0\n")
        (d / "benchmark.json").write_text(json.dumps({"name": name, "version": 1, "domain": "fuel_cell", "quantity": "dE", "unit": "eV",
            "kind": "dft", "source": "doi:x", "license": "CC BY 4.0", "evaluator": "adsorption_energy", "description": "t", "covers": [tag]}))
        r = tmp_path / "results" / "benchmarks" / name
        r.mkdir(parents=True)
        (r / "mace-x.json").write_text(json.dumps({"model": "mace:x", "metrics": {"n": 1, "mae": 0.1}}))
    monkeypatch.setattr(B, "builtin_dir", lambda: reg)
    ev = collect("fuel_cell", tmp_path)
    assert {"activity", "selectivity"} <= ev.covered
    gap = next(c for c in _crit() if c.id == "coverage")
    ok, detail = gap.check("fuel_cell", ev, tmp_path)
    assert ok, detail


def test_kim_law_refuses_to_extrapolate():
    import math

    from ttp_arena.dielectrics import breakdown_field_MV_per_m

    assert math.isnan(breakdown_field_MV_per_m(8.0, 110.0))  # O-H / F-H stretches: far outside the fitted range
    assert math.isnan(breakdown_field_MV_per_m(4.0, 20.0, ["La", "H", "O", "O"]))  # hydrogen-containing
    assert math.isfinite(breakdown_field_MV_per_m(6.0, 27.0, ["Al", "Al", "O", "O", "O"]))


def test_fuel_cell_refuses_plus_u_solutes():
    from ttp_arena.domains.fuel_cell import recheck

    assert recheck({"solute": "Ni", "model": "m"})
    assert recheck({"solute": "Y", "model": "m"}) == []


def test_slack_uses_acoustic_debye_temperature_when_given():
    from ttp_arena.dielectrics import slack_kappa_W_mK

    approx = slack_kappa_W_mK(1200.0, 0.8, 20.0, 10.0, 8)  # θ_a ≈ θ_D·n^(-1/3) = 600 K
    direct = slack_kappa_W_mK(1200.0, 0.8, 20.0, 10.0, 8, theta_acoustic_K=300.0)
    assert direct == pytest.approx(approx / 8)  # κ ∝ θ_a³
