"""Fast CPU tests: no GPU, no API key, no model download."""

import math

import pandas as pd
import pytest
from pymatgen.core import Composition

from ttp_arena.commit import commit, verify
from ttp_arena.target import apply_target, load_target
from ttp_arena.voltage import electrode_props, fractional_formula


def test_voltage_formula_and_supercell_invariance():
    # E(NaFePO4) = -50, E(FePO4) = -45, mu_Na = -1.3  ->  V = -(-50 + 45 + 1.3) = 3.7 V
    p = electrode_props(-50.0, Composition("NaFePO4"), 80.0, -45.0, Composition("FePO4"), 75.0, -1.3)
    assert p.voltage_V == pytest.approx(3.7)
    # Same physics in a 4x supercell of the discharged state must give the same answer
    p4 = electrode_props(-200.0, Composition("Na4Fe4P4O16"), 320.0, -45.0, Composition("FePO4"), 75.0, -1.3)
    assert p4.voltage_V == pytest.approx(3.7)
    assert p4.delta_volume == pytest.approx(p.delta_volume)


def test_capacity_matches_textbook_value():
    # NaFePO4 theoretical capacity is ~154 mAh/g
    p = electrode_props(-50.0, Composition("NaFePO4"), 80.0, -45.0, Composition("FePO4"), 75.0, -1.3)
    assert p.capacity_mAh_g == pytest.approx(154.2, abs=0.5)
    assert p.specific_energy_Wh_kg == pytest.approx(p.voltage_V * p.capacity_mAh_g)
    assert p.delta_volume == pytest.approx(80 / 75 - 1)


def test_partial_desodiation():
    # Na2FeP2O7 -> NaFeP2O7 (dx = 1)
    p = electrode_props(-90.0, Composition("Na2FeP2O7"), 100.0, -86.0, Composition("NaFeP2O7"), 97.0, -1.3)
    assert p.x_discharged == 2 and p.x_charged == 1
    assert p.voltage_V == pytest.approx(-(-90 + 86 + 1.3))


def test_mismatched_frameworks_raise():
    with pytest.raises(ValueError):
        electrode_props(-50.0, Composition("NaFePO4"), 80.0, -45.0, Composition("MnPO4"), 75.0, -1.3)


def test_fractional_formula():
    assert fractional_formula(Composition("Na2FeMnO4")) == "NaMn0.5Fe0.5O2"
    assert fractional_formula(Composition("NaFePO4")) == "NaFePO4"


def test_commit_roundtrip(tmp_path):
    df = pd.DataFrame(
        {"candidate_id": ["b", "a"], "formula": ["NaMnO2", "NaFeO2"], "voltage_V": [3.1, 2.9], "passes_target": [True, False]}
    )
    csv = tmp_path / "pred.csv"
    df.to_csv(csv, index=False)
    info = commit([csv], tmp_path / "commitments")
    reveal = next((tmp_path / "commitments" / "private").glob("*.reveal.json")).read_text()
    import json

    salt = json.loads(reveal)["salt"]
    assert verify([csv], salt, info["sha256"])
    assert not verify([csv], "wrong-salt", info["sha256"])
    df.loc[0, "voltage_V"] = 3.2  # tamper
    df.to_csv(csv, index=False)
    assert not verify([csv], salt, info["sha256"])


def test_target_gates_are_worst_case():
    t = load_target()
    base = dict(voltage_V=3.3, voltage_min_V=3.2, voltage_max_V=3.4, specific_energy_Wh_kg=420,
                specific_energy_min_Wh_kg=400, delta_volume=0.03, oxidation_ok=True, elements="Fe-Na-O-P",
                n_models=2, e_above_hull=0.01)
    df = pd.DataFrame(
        [
            base,
            {**base, "elements": "Co-Na-O"},
            {**base, "n_models": 1},
            {**base, "voltage_min_V": 2.7},  # the mean is fine, but one model falls below the window
            {**base, "voltage_min_V": 3.0, "voltage_max_V": 3.6},  # models disagree by 0.6 V
            {**base, "e_above_hull": math.nan},  # stability never computed -> not cleared
        ]
    )
    out = apply_target(df, t)
    assert list(out["passes_target"]) == [True, False, False, False, False, False]
    assert "no_forbidden_elements" in out.loc[1, "failed_gates"]
    assert "independent_models" in out.loc[2, "failed_gates"]
    assert "voltage_window" in out.loc[3, "failed_gates"]
    assert "models_agree" in out.loc[4, "failed_gates"]
    assert "stability" in out.loc[5, "failed_gates"]


def test_builtin_target_loads_from_package_data():
    from ttp_arena.target import builtin_targets

    assert "na_cathode_v1" in builtin_targets()
    assert load_target("na_cathode_v1")["name"] == "na-cathode-v1"


def test_charge_balance_ranges():
    from ttp_arena.chemistry import charge_balance_feasible

    assert charge_balance_feasible(Composition("NaFePO4"))
    assert charge_balance_feasible(Composition("FePO4"))
    assert charge_balance_feasible(Composition("NaMnO2")) and charge_balance_feasible(Composition("MnO2"))
    assert not charge_balance_feasible(Composition("FeO2"))  # would need Fe4+, excluded
    assert not charge_balance_feasible(Composition("CuO2"))  # would need Cu4+
