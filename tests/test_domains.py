"""The multi-domain harness: generic Lean claims, domain plugins, the Industrial Intelligence
Stack, L0-L5 maturity, governance, the evidence ledger and the candidate registry.
CPU only, no network, no model downloads."""

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ttp_arena import generic
from ttp_arena.certify import certify_generic, check_lean_file, lean_template_dir
from ttp_arena.commit import commit
from ttp_arena.target import builtin_targets, load_target

LEAN = lean_template_dir()
GENERIC_TARGETS = ["her_saa_v1", "pv_absorber_v1", "sc_conventional_v1", "sc_phonon_prescreen_v1",
                   "dielectric_capacitor_v1", "power_insulator_v1", "orr_pt_alloy_v1"]


# ----------------------------------------------------------------------------- targets and Lean sync
def test_generic_targets_are_builtin_and_lean_file_is_in_sync():
    assert set(GENERIC_TARGETS) <= set(builtin_targets())
    on_disk = (LEAN / "TtpArena" / "GenericTargets.lean").read_text(encoding="utf-8")
    assert on_disk == generic.render_targets_file(generic.generic_targets()), "run: python -m ttp_arena.generic"


def test_targets_are_locked_and_immutable():
    from ttp_arena.governance import check_targets

    assert check_targets() == []


def test_every_generic_target_is_well_formed():
    for name in GENERIC_TARGETS:
        t = load_target(name)
        ti = generic.target_to_ints(t)
        assert t["min_models"] >= 2 and ti["nRaw"] == len(t["raw"])
        assert all(q["den"] > 0 for q in ti["quantities"])
        assert t["domain"] in {"superconductor", "semiconductor", "catalyst", "capacitor", "fuel_cell", "insulator"}


def test_lean_ships_generic_checker_and_example():
    assert "TtpArena.Generic" in (LEAN / "TtpArena.lean").read_text()
    assert "import Claims.GenericExample" in (LEAN / "Claims.lean").read_text()


# ----------------------------------------------------------------------------- generic claims
def _her_rows(dg_shift=0.0, families=("mace:medium-mpa-0", "orb:orb_v3_conservative_inf_mpa")):
    base = dict(candidate_id="Pt1/Cu(111)", ok=True, is_control=False, elements="Cu-Pt", formula="PtCu",
                e_slab_eV=-120.5, e_H2_eV=-6.8, e_slab_CO_eV=-136.2, e_CO_eV=-14.6,
                substitution_energy_eV=-0.12, segregation_energy_eV=0.05)  # fmt: skip
    rows = []
    for i, m in enumerate(families):
        r = {**base, "model": m, "e_slab_H_eV": -124.19 + dg_shift + 0.01 * i}
        r["dG_H_eV"] = r["e_slab_H_eV"] - r["e_slab_eV"] - 0.5 * r["e_H2_eV"] + 0.24
        rows.append(r)
    return rows


def test_dG_H_is_rederived_exactly_from_raw_energies():
    t = load_target("her_saa_v1")
    q = generic.quantities_of(t)[0]
    r = _her_rows()[0]
    assert generic.quantity_value(q, r) == pytest.approx(r["dG_H_eV"])
    c = generic.build_claim(_her_rows(), "x", "", t)
    ti = generic.target_to_ints(t)
    num = sum(cf * c["models"][0]["raw"][i] for i, cf in ti["quantities"][0]["terms"]) + ti["quantities"][0]["const"]
    assert num / ti["quantities"][0]["den"] / 1e6 == pytest.approx(r["dG_H_eV"], abs=1e-6)


def test_generic_gates_worst_case_independence_and_forbidden():
    t = load_target("her_saa_v1")
    ti = generic.target_to_ints(t)
    ok = generic.build_claim(_her_rows(), "x", "", t)
    assert all(generic.evaluate_generic(ok, ti, t).values())
    weak = generic.build_claim(_her_rows(dg_shift=0.4), "x", "", t)  # dG_H ~ +0.35 eV: off the volcano top
    assert not generic.evaluate_generic(weak, ti, t)["activity"]
    one = {**ok, "models": ok["models"][:1]}
    assert not generic.evaluate_generic(one, ti, t)["independent_models"]
    same = generic.build_claim(_her_rows(families=("mace:a", "mace:b")), "x", "", t)
    assert not generic.evaluate_generic(same, ti, t)["independent_models"]
    hot = {**ok, "elements": ok["elements"] + [92]}  # uranium
    assert not generic.evaluate_generic(hot, ti, t)["no_forbidden_elements"]


def test_missing_evidence_is_an_error_not_a_pass():
    t = load_target("sc_conventional_v1")
    row = dict(model="mace:m", elements="B-Mg", e_above_hull_eV_per_atom=0.0, min_phonon_freq_meV=1.0,
               omega_log_K=700.0, pressure_GPa=0.0, lambda_ep=float("nan"), mu_star=0.1, tc_allen_dynes_K=30.0)  # fmt: skip
    with pytest.raises(ValueError, match="missing evidence"):
        generic.build_claim([row], "MgB2", "", t)


def test_generic_example_certificate_python_agrees_with_lean():
    res = check_lean_file(LEAN / "Claims" / "GenericExample.lean")
    assert res["clears"] and res["theorem_states"] and res["lab_confirms"] and res["agrees"], res


def test_generic_lab_policy_near_band():
    t = load_target("sc_conventional_v1")
    ti = generic.target_to_ints(t)
    rows = []
    for m, tc in (("mace:m", 30.0), ("orb:o", 34.0)):
        rows.append(dict(model=m, elements="B-Mg", e_above_hull_eV_per_atom=0.0, min_phonon_freq_meV=1.0, omega_log_K=700.0,
                         pressure_GPa=0.0, lambda_ep=0.8, mu_star=0.1, tc_allen_dynes_K=tc))  # fmt: skip
    c = generic.build_claim(rows, "MgB2", "", t)
    good = {"source": "doi", "phase_pure": True, "values": {"tc_zero_resistance_K": 39.0, "shielding_fraction": 0.9,
            "upper_critical_field_T": 15.0, "critical_current_A_per_cm2": 1e5, "pressure_GPa": 0.0}}  # fmt: skip
    assert generic.evaluate_generic_lab(generic.lab_to_ints(good, "MgB2", t), c, ti)
    far = {**good, "values": {**good["values"], "tc_zero_resistance_K": 50.0}}  # outside 30–34 K ± 10 K
    assert not generic.evaluate_generic_lab(generic.lab_to_ints(far, "MgB2", t), c, ti)
    filament = {**good, "values": {**good["values"], "shielding_fraction": 0.01}}
    assert not generic.evaluate_generic_lab(generic.lab_to_ints(filament, "MgB2", t), c, ti)


def test_render_parse_roundtrip():
    t = load_target("her_saa_v1")
    c = generic.build_claim(_her_rows(), "Pt1/Cu(111)", "ab" * 32, t)
    src = generic.render_lean("Cx", c, t)
    assert generic.parse_lean_claim(src)["claim"] == c
    assert "claim.clears herSaaV1 = true" in src


# ----------------------------------------------------------------------------- committee -> certify -> submission
def test_generic_committee_certify_and_submission(tmp_path):
    from ttp_arena.committee import merge_generic
    from ttp_arena.submission import check_submission

    t = load_target("her_saa_v1")
    rows = _her_rows()
    sub = tmp_path / "submissions" / "2026-12-13_someone_saa"
    sub.mkdir(parents=True)
    files = []
    for r in rows:
        f = sub / f"{r['model'].split(':')[0]}.csv"
        pd.DataFrame([r]).to_csv(f, index=False)
        files.append(f)
    g, calib = merge_generic(files, t)
    assert bool(g.iloc[0]["passes_target"]) and calib["n_passing"] == 1

    res = certify_generic(files, "Pt1/Cu(111)", t, "ab" * 32, tmp_path / "lean", build=False)
    assert res["python_clears"] and check_lean_file(Path(res["lean_file"]))["agrees"]

    info = commit(files, tmp_path / "commitments")
    pub = json.loads(Path(info["public_file"]).read_text())
    (sub / "commitment.json").write_text(json.dumps(pub))
    (sub / "submission.json").write_text(json.dumps({"author_github": "someone", "target": "her_saa_v1",
        "commitment_sha256": pub["sha256"], "commitment_url": "https://example.org/1", "candidates": ["Pt1/Cu(111)"]}))  # fmt: skip
    (sub / "reveal.json").write_text(next((tmp_path / "commitments" / "private").glob("*.json")).read_text())
    out = check_submission(sub, tmp_path / "lean2")
    assert out["state"] == "REVEALED" and out["candidates"][0]["clears_target"] is True, out


def test_superconductor_recheck_catches_wrong_tc():
    from ttp_arena.domains.superconductor import recheck
    from ttp_arena.phonons import allen_dynes_tc

    tc = allen_dynes_tc(700.0, 0.8, 0.1)
    assert recheck({"omega_log_K": 700.0, "lambda_ep": 0.8, "mu_star": 0.1, "tc_allen_dynes_K": tc}) == []
    assert recheck({"omega_log_K": 700.0, "lambda_ep": 0.8, "mu_star": 0.1, "tc_allen_dynes_K": tc + 5}) != []


# ----------------------------------------------------------------------------- physics
def test_allen_dynes_reference_value_and_limits():
    from ttp_arena.phonons import allen_dynes_tc

    # omega_log 300 K, lambda 1, mu* 0.1:  250 K * exp(-2.08/0.838) = 20.9 K
    assert allen_dynes_tc(300.0, 1.0, 0.1) == pytest.approx(250 * math.exp(-2.08 / 0.838))
    assert allen_dynes_tc(300.0, 0.1, 0.13) == 0.0  # coupling below the Coulomb threshold
    assert allen_dynes_tc(300.0, 1.5, 0.1) > allen_dynes_tc(300.0, 1.0, 0.1)


def test_debye_moment_is_exact_for_a_debye_spectrum():
    from ttp_arena.phonons import K_B_EV, moments

    theta = 400.0
    e_max = theta * K_B_EV
    # Debye DOS g(E) ∝ E² on [0, E_D]: sample by inverse CDF, E = E_D u^(1/3)
    u = (np.arange(200000) + 0.5) / 200000
    m = moments(e_max * np.cbrt(u), floor_meV=0.0)
    assert m["theta_D_K"] == pytest.approx(theta, rel=1e-3)
    assert 0 < m["omega_log_K"] < theta


def test_matbench_folds_match_sklearn():
    from ttp_arena.heads import matbench_folds

    folds = matbench_folds(1003)
    assert sorted(np.concatenate(folds).tolist()) == list(range(1003))
    sk = pytest.importorskip("sklearn.model_selection")
    ref = [test for _, test in sk.KFold(5, shuffle=True, random_state=18012019).split(np.arange(1003))]
    for a, b in zip(folds, ref):
        assert sorted(a.tolist()) == sorted(b.tolist())


def test_prototypes_have_the_right_chemistry():
    from ttp_arena.domains.semiconductor import double_perovskite, zincblende
    from ttp_arena.domains.superconductor import a15, alb2, h3x, rocksalt

    assert a15("Nb", "Sn").composition.reduced_formula == "Nb3Sn"
    assert alb2("Mg").composition.reduced_formula == "MgB2"
    assert rocksalt("Nb", "N").composition.reduced_formula == "NbN"
    assert h3x("S").composition.reduced_formula == "H3S"
    dp = double_perovskite("Cs", "Ag", "Bi", "Br")
    assert dp.composition.reduced_formula == "Cs2AgBiBr6" and len(dp) == 10
    assert zincblende("Ga", "As").composition.reduced_formula == "GaAs"


# ----------------------------------------------------------------------------- domains, stack, maturity
def test_domains_declare_every_layer():
    from ttp_arena.domains import all_domains, domain_of_target

    ds = all_domains()
    assert set(ds) >= {"battery", "superconductor", "semiconductor", "catalyst", "capacitor", "fuel_cell", "insulator"}
    for name, d in ds.items():
        assert d.purpose and d.payoff and len(d.tasks) >= 3 and d.observables and d.reference_data
        assert d.targets and all(domain_of_target(load_target(t)) == name for t in d.targets)
        assert len({m.split(":")[0] for m in d.models}) >= 2
        assert d.actuation and d.lab_protocol and d.limitations and d.run_bench and d.run_screen


def test_stack_audit_has_nine_layers_and_alphafold_template():
    from ttp_arena.stack import LAYERS, alphafold_template, audit

    assert [layer.number for layer in LAYERS] == list(range(1, 10))
    a = audit("catalyst", Path("."))
    assert [x["layer"] for x in a] == list(range(1, 10))
    assert all(x["status"] in {"implemented", "partial", "missing"} for x in a)
    tpl = alphafold_template("superconductor")
    assert any("PDB" in k for k in tpl) and any("CASP" in k for k in tpl)


def test_maturity_is_computed_from_evidence(tmp_path):
    from ttp_arena import ledger
    from ttp_arena.maturity import LEVELS, assess

    assert [lv.level for lv in LEVELS] == [0, 1, 2, 3, 4, 5]
    empty = assess("superconductor", tmp_path)
    assert empty["level"] == 0 and empty["missing_for_next_level"]
    # publish a benchmark: L1 for a domain without blocking gaps
    bench = tmp_path / "results" / "superconductor" / "bench"
    bench.mkdir(parents=True)
    for fam in ("mace:x", "orb:y"):
        (bench / f"{fam.split(':')[0]}.json").write_text(json.dumps({"model": fam, "metrics": {"theta_D_vs_experiment": {"mae_K": 40}}}))
    assert assess("superconductor", tmp_path)["level"] >= 1
    # the catalyst domain cannot claim L1 without an activity reference
    cbench = tmp_path / "results" / "catalyst" / "bench"
    cbench.mkdir(parents=True)
    (cbench / "mace.json").write_text(json.dumps({"model": "mace:x", "metrics": {"a": 1}}))
    assert assess("catalyst", tmp_path)["level"] == 0
    # L4 evidence cannot be self-declared by maintainers
    lf = tmp_path / "evidence" / "ledger.jsonl"
    ledger.append("experimental", "superconductor", "Tc confirmed", "MgB2", "https://doi.org/x", "somelab", {"confirms": True}, ledger=lf)
    assert ledger.verify_chain(lf)[0]


# ----------------------------------------------------------------------------- ledger, registry, governance
def test_ledger_is_append_only(tmp_path):
    from ttp_arena import ledger

    lf = tmp_path / "ledger.jsonl"
    ledger.append("computational", "battery", "screen", "c1", ledger=lf)
    ledger.append("dft", "battery", "PBE check", "c1", "https://doi.org/10.1/x", ledger=lf)
    assert ledger.verify_chain(lf)[0]
    assert ledger.evidence_profile("c1", lf)["highest_tier"] == 2
    with pytest.raises(ValueError):
        ledger.append("experimental", "battery", "no source", "c1", ledger=lf)
    lines = lf.read_text().splitlines()
    rec = json.loads(lines[0])
    rec["summary"] = "edited"
    lf.write_text(json.dumps(rec, sort_keys=True) + "\n" + lines[1] + "\n")
    assert not ledger.verify_chain(lf)[0]


def test_registry_deduplicates_the_same_crystal(tmp_path):
    from ttp_arena import registry
    from ttp_arena.domains.superconductor import alb2

    reg = tmp_path / "reg.jsonl"
    s = alb2("Mg")
    r1, new1 = registry.register("superconductor", s, "a", path=reg)
    assert new1 and r1["key"].startswith("ttp-")
    s2 = s.copy()
    s2.make_supercell([2, 1, 1])
    r3, new3 = registry.register("superconductor", s2, "c", path=reg)
    assert not new3 and r3["key"] == r1["key"]


def test_redteam_harness_probes_pass():
    from ttp_arena.redteam import harness_probes

    assert all(p["passed"] for p in harness_probes())


def test_new_domain_scaffold(tmp_path):
    from ttp_arena.scaffold import new_domain

    root = new_domain("thermoelectric", tmp_path)
    t = json.loads((root / "ttp_thermoelectric" / "targets" / "thermoelectric_v1.json").read_text())
    assert generic.target_to_ints(t)["nRaw"] == 1
    assert 'thermoelectric = "ttp_thermoelectric:DOMAIN"' in (root / "pyproject.toml").read_text()


def test_cli_parses_every_new_command():
    from ttp_arena.cli import build_parser

    p = build_parser()
    for argv in (["domains"], ["stack", "--json"], ["maturity", "--domain", "battery"], ["alphafold", "--domain", "catalyst"],
                 ["run", "--domain", "semiconductor", "--quick"], ["redteam"], ["ledger", "verify"], ["registry", "list"],
                 ["leaderboard"], ["governance"], ["new-domain", "x"], ["doctor"],
                 ["screen", "--domain", "superconductor", "--pressure-gpa", "0"], ["bench", "--domain", "catalyst"]):  # fmt: skip
        assert p.parse_args(argv).cmd == argv[0]


def test_redteam_model_probes_serialize_float32_models():
    """CHGNet and MatterSim return numpy float32; the report must still be JSON (v0.4.0 red-team crash)."""
    import json

    import numpy as np
    from ase.calculators.lj import LennardJones

    from ttp_arena.redteam import model_probes

    class Float32LJ(LennardJones):
        def calculate(self, *args, **kwargs):
            super().calculate(*args, **kwargs)
            self.results["energy"] = np.float32(self.results["energy"])

    json.dumps(model_probes(Float32LJ(sigma=2.0, rc=5.0)))
