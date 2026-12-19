"""v0.4.0: evidence framework and the eight new domains. No GPU, no network."""

import gzip
import json
import math

import numpy as np
import pandas as pd
import pytest
from pathlib import Path
from pymatgen.core import Lattice, Structure

from ttp_arena import evidence_levels, ledger, studies, ttp
from ttp_arena.commit import canonical_bytes, commit, digest, verify
from ttp_arena.domains import get_domain
from ttp_arena.generic import build_claim, evaluate_generic, gate_report, target_to_ints
from ttp_arena.target import load_target

NEW = ["thermoelectric", "photovoltaic", "magnetic", "piezoelectric", "ferroelectric", "mof", "hea", "two_d"]


@pytest.mark.parametrize("name", NEW)
def test_new_domain_is_complete(name):
    from ttp_arena.benchmarks import benchmark_dirs, load

    d = get_domain(name)
    known = {load(p)["name"] for p in benchmark_dirs().values()}
    assert d.run_screen and d.run_bench and d.reproduce
    assert d.benchmarks and set(d.benchmarks) <= known
    assert d.limitations and d.lab_protocol and d.actuation
    assert load_target(d.targets[0])["domain"] == name
    covered = {c for p in benchmark_dirs().values() if load(p)["domain"] == name for c in load(p)["covers"]}
    assert set(d.coverage_needs) <= covered


def _row(target, **kw):
    """A row in the middle of every gate."""
    row = {}
    for q in target["raw"]:
        row[q] = 0.0
    for g in target["gates"]:
        lo, hi = g.get("min"), g.get("max")
        if g["quantity"] in row:
            row[g["quantity"]] = (lo + hi) / 2 if lo is not None and hi is not None else (lo + 0.1 * abs(lo) + 0.01 if lo is not None else hi - 0.1 * abs(hi) - 0.01)
    return {**row, "elements": "Fe-N", "ok": True, **kw}


@pytest.mark.parametrize("name", [n for n in NEW if n not in ("ferroelectric", "hea")])
def test_gates_python_float_and_integer_agree(name):
    t = load_target(get_domain(name).targets[0])
    rows = [_row(t, model="mace:a"), _row(t, model="orb:b")]
    assert all(gate_report(rows[0], t).values())
    claim = build_claim(rows, "x", "", t)
    assert all(evaluate_generic(claim, target_to_ints(t), t).values())
    for g in t["gates"]:
        bad = dict(rows[0])
        bad[g["quantity"]] = g["min"] - 0.5 if "min" in g else g["max"] + 0.5
        assert not all(gate_report(bad, t).values()), g["gate"]
        assert not all(evaluate_generic(build_claim([bad, rows[1]], "x", "", t), target_to_ints(t), t).values())


def test_derived_quantities_are_recomputed_from_raw():
    t = load_target("pb_free_ferroelectric_v1")
    row = {"e_polar_eV_per_atom": -8.010, "e_nonpolar_eV_per_atom": -8.0, "polarization_uC_cm2": 30.0, "band_gap_eV": 2.0,
           "e_above_hull_eV_per_atom": 0.0, "min_phonon_freq_meV": 0.0, "elements": "Ba-O-Ti"}  # fmt: skip
    assert all(gate_report(row, t).values())
    assert not gate_report({**row, "e_polar_eV_per_atom": -8.001}, t)["double_well"]  # 1 meV: too shallow
    h = load_target("refractory_hea_v1")
    row = {"h_mix_eV_per_atom": 0.0, "ts_mix_1273K_eV_per_atom": 0.17, "e_bcc_eV_per_atom": -9.0, "e_fcc_eV_per_atom": -8.9, "density_g_cm3": 7.0,
           "pugh_G_over_K": 0.3, "elements": "Nb-Ti-V-Zr"}  # fmt: skip
    assert all(gate_report(row, h).values())
    assert not gate_report({**row, "e_fcc_eV_per_atom": -9.1}, h)["bcc_preferred"]


# ---------------------------------------------------------------- physics helpers
def test_alloy_entropy_density_and_hill():
    from ttp_arena.alloys import KB_EV, counts, density_g_cm3, entropy_term_eV, hill, parse_formula, random_alloy

    f = parse_formula("Hf1 Nb1 Ta1 Ti1 Zr1")
    assert entropy_term_eV(f, 1000) == pytest.approx(KB_EV * 1000 * math.log(5))
    assert sum(counts(parse_formula("Al0.3 Hf1 Nb1"), 54).values()) == 54
    a, b = random_alloy("Nb1 Ti1 Zr1", "bcc"), random_alloy("Nb1 Ti1 Zr1", "bcc")
    assert len(a) == 54 and a.get_chemical_symbols() == b.get_chemical_symbols()  # same cell for every model
    assert density_g_cm3(a) == pytest.approx(6.63, rel=0.05)  # measured
    iso = hill(300.0, 100.0, 100.0)  # isotropic: C44 = (C11 − C12)/2
    assert iso["shear_modulus_GPa"] == pytest.approx(100) and iso["youngs_modulus_GPa"] == pytest.approx(250)
    assert math.isnan(hill(100.0, 120.0, 50.0)["youngs_modulus_GPa"])  # Born-unstable


def test_porosity_of_a_simple_cubic_crystal():
    from ttp_arena.porosity import porosity

    a = 6.0
    p = porosity(Structure(Lattice.cubic(a), ["C"], [[0, 0, 0]]), spacing=0.2)
    assert p["lcd_A"] == pytest.approx(a * math.sqrt(3) - 2 * 1.70, abs=0.15)  # body centre
    assert p["pld_A"] == pytest.approx(a * math.sqrt(2) - 2 * 1.70, abs=0.25)  # face window
    assert porosity(Structure(Lattice.cubic(2.5), ["C"], [[0, 0, 0]]))["pld_A"] == 0


def test_point_charge_polarization_of_a_tetragonal_perovskite():
    from ttp_arena.ferroelectrics import point_charge_polarization

    lat, sp = Lattice.cubic(4.0), ["Ba", "Ti", "O", "O", "O"]
    x = np.array([[0, 0, 0], [0.5, 0.5, 0.5], [0.5, 0.5, 0], [0.5, 0, 0.5], [0, 0.5, 0.5]], float)
    y = x.copy()
    y[1, 2] += 0.025  # Ti moves 0.1 Å
    p = point_charge_polarization(Structure(lat, sp, y), Structure(lat, sp, x))
    assert p == pytest.approx(4 * 0.1 / 64 * 1602.176634, rel=1e-3)
    assert point_charge_polarization(Structure(lat, sp, x), Structure(lat, sp, x)) == pytest.approx(0, abs=1e-9)


# ---------------------------------------------------------------- commitment attachments, provenance
def _files(tmp_path):
    csv = tmp_path / "m.csv"
    pd.DataFrame({"candidate_id": ["a", "b"], "model": ["mace:x"] * 2, "v": [1.0, 2.0]}).to_csv(csv, index=False)
    t = tmp_path / "target.json"
    t.write_text('{"min": 1}')
    return csv, t


def test_commitment_binds_attachments_and_keeps_the_old_scheme(tmp_path):
    csv, t = _files(tmp_path)
    info = commit([csv, t], tmp_path / "c")
    salt = json.loads(next((tmp_path / "c/private").glob("*.json")).read_text())["salt"]
    assert verify([csv, t], salt, info["sha256"])
    t.write_text('{"min": 0}')
    assert not verify([csv, t], salt, info["sha256"])
    rows = [{"candidate_id": "a", "model": "mace:x", "v": 1.0}, {"candidate_id": "b", "model": "mace:x", "v": 2.0}]
    old = json.dumps({"m.csv": rows}, sort_keys=True, separators=(",", ":")).encode()
    assert digest(canonical_bytes([csv]), "s") == digest(old, "s")  # v0.1–v0.3 commitments still verify


def test_inputs_roundtrip_is_deterministic(tmp_path):
    from ttp_arena.provenance import read_inputs, write_inputs

    s = Structure(Lattice.cubic(4.2), ["Na", "Cl"], [[0, 0, 0], [0.5, 0.5, 0.5]])
    a = write_inputs(tmp_path / "a.json.gz", {"x": {"structure": s.as_dict()}})
    assert a == write_inputs(tmp_path / "b.json.gz", {"x": {"structure": s.as_dict()}})
    assert read_inputs(tmp_path / "a.json.gz")["x"]["structure"] == s


def test_pipeline_refuses_screens_with_different_inputs(tmp_path):
    from ttp_arena.pipeline import write_attachments
    from ttp_arena.provenance import write_inputs

    sha = write_inputs(tmp_path / "inputs.json.gz", {})
    for n, h in (("mace", sha), ("orb", "0" * 64)):
        (tmp_path / f"{n}.csv").write_text("a\n1\n")
        (tmp_path / f"{n}.json").write_text(json.dumps({"model": n, "inputs_sha256": h}))
    with pytest.raises(SystemExit):
        write_attachments(tmp_path, [tmp_path / "mace.csv", tmp_path / "orb.csv"], {"name": "t"})


# ---------------------------------------------------------------- TtP and evidence classes
def _rec(kind, who, t, source="", **payload):
    return {"kind": kind, "contributor": who, "time_utc": t, "candidate": "x", "payload": payload, "source": source, "tier": 1}


def test_ttp_never_counts_a_self_rerun_or_backdated_evidence():
    recs = [
        _rec("reproduction", "owner", "2026-01-01T01:00:00Z", verdict="REPRODUCED"),
        _rec("reproduction", "stranger", "2025-12-31T00:00:00Z", verdict="REPRODUCED"),  # before registration
        _rec("reproduction", "stranger", "2026-01-01T05:00:00Z", verdict="NOT_REPRODUCED"),
        _rec("dft", "stranger", "2026-01-02T00:00:00Z", source="", confirms=True),  # no source
    ]
    r = ttp.candidate_ttp("x", "20260101T000000Z", recs, {"owner"})
    assert r["self_rerun_hours"] == 1 and r["ttp_computational_hours"] is None and r["ttp_dft_hours"] is None and r["ttp_laboratory_hours"] is None
    recs += [_rec("reproduction", "stranger", "2026-01-01T06:00:00Z", verdict="REPRODUCED"), _rec("experimental", "lab", "2026-01-11T00:00:00Z", source="doi:x", confirms=True)]
    r = ttp.candidate_ttp("x", "20260101T000000Z", recs, {"owner"})
    assert r["ttp_computational_hours"] == 6 and r["ttp_laboratory_hours"] is None  # `confirms` without a certificate is not evidence
    assert ttp.acceleration_factor(None, 5) is None and ttp.acceleration_factor(100, 5) == 20


def test_evidence_classes_are_never_merged():
    s = evidence_levels.candidate_status([{"tier": 1}, {"tier": 1}, {"tier": 3}])
    assert s == {"A": 2, "B": 0, "C": 1}
    assert evidence_levels.of_benchmark("dft") == "A" and evidence_levels.of_benchmark("experimental") == "C"


# ---------------------------------------------------------------- studies
def test_error_correlation_separates_shared_from_independent_errors():
    rng = np.random.default_rng(0)
    ref = pd.Series(rng.normal(size=4000))
    shared = rng.normal(size=4000)
    ind = pd.DataFrame({k: ref + rng.normal(size=4000) for k in "abc"})
    dep = pd.DataFrame({k: ref + shared + 0.1 * rng.normal(size=4000) for k in "abc"})
    i, d = studies.correlation_of(ref, ind, 50), studies.correlation_of(ref, dep, 50)
    assert abs(i["mean_rho"]) < 0.05 and i["n_effective"] == pytest.approx(3, abs=0.3) and i["tail_lift"] == pytest.approx(1, abs=0.2)
    assert d["mean_rho"] > 0.95 and d["n_effective"] < 1.1 and d["tail_lift"] > 3


def test_decision_metrics():
    m = studies.decision_metrics(np.array([1, 1, 0, 0], bool), np.array([1, 0, 1, 0], bool))
    assert (m["precision"], m["recall"], m["fpr"]) == (0.5, 0.5, 0.5)


@pytest.mark.parametrize("name", ["na_cathode_v1", "thermoelectric_v1", "mof_co2_v1"])
def test_gate_variants_move_one_gate_and_never_the_original(name):
    t = load_target(name)
    before = json.dumps(t, sort_keys=True)
    v = studies.gate_variants(t)
    assert len(v) > 20 and all(json.dumps(x[2], sort_keys=True) != before for x in v)
    assert json.dumps(t, sort_keys=True) == before


def test_tamper_campaign_on_a_synthetic_run(tmp_path):
    from ttp_arena.provenance import write_inputs

    t = load_target("mof_co2_v1")
    run = tmp_path / "run"
    run.mkdir()
    rows = [{**_row(t), "candidate_id": c, "is_control": False, "model": "mace:a"} for c in ("p", "q")]
    pd.DataFrame(rows).to_csv(run / "mace.csv", index=False)
    pd.DataFrame({"candidate_id": ["p", "q"], "is_control": [False] * 2, "passes_target": [True, False]}).to_csv(run / "committee.csv", index=False)
    s = Structure(Lattice.cubic(4.2), ["Na", "Cl"], [[0, 0, 0], [0.5, 0.5, 0.5]])
    write_inputs(run / "inputs.json.gz", {"p": {"structure": s.as_dict()}})
    (run / "target.json").write_text(json.dumps(t))
    (run / "checkpoints.json").write_text(json.dumps({"mace": {"sha256": "ab" * 32}}))
    (run / "run.json").write_text(json.dumps({"domain": "mof", "certificates": []}))
    names = ["mace.csv", "committee.csv", "inputs.json.gz", "target.json", "checkpoints.json"]
    info = commit([run / n for n in names], tmp_path / "c")
    rep = studies.tamper(run, info["public_file"], next((tmp_path / "c/private").glob("*.json")))
    assert rep["as_expected"] and rep["n_caught"] >= 7
    assert any(not a["caught"] for a in rep["attacks"])  # the report keeps what the hash cannot see


def test_ferroelectric_pairs_are_site_matched():
    from ttp_arena.ferroelectrics import load_pairs

    for k, v in load_pairs().items():
        p, n = Structure.from_dict(v["polar"]), Structure.from_dict(v["nonpolar"])
        assert [x.specie for x in p] == [x.specie for x in n], k


def test_ferroelectric_pairs_are_right_handed_and_unchanged():
    """Left-handed cells flip the CHGNet/MatterSim stress sign and the cell collapses (v0.4.0 run, Dec 2026)."""
    import numpy as np

    from ttp_arena.ferroelectrics import load_pairs, pairs_file, right_handed

    with gzip.open(pairs_file(), "rt") as fh:
        raw = json.load(fh)
    for k, v in load_pairs().items():
        for part in ("polar", "nonpolar"):
            s, r = Structure.from_dict(v[part]), Structure.from_dict(raw[k][part])
            assert np.linalg.det(s.lattice.matrix) > 0, (k, part)
            assert abs(s.volume - r.volume) < 1e-6 and np.allclose(s.cart_coords, r.cart_coords), (k, part)
        p, n = Structure.from_dict(v["polar"]), Structure.from_dict(v["nonpolar"])
        same = [np.sign(np.linalg.det(raw[k][x]["lattice"]["matrix"])) for x in ("polar", "nonpolar")]
        assert same[0] == same[1], k  # both or neither re-based, so P compares like with like
        assert right_handed(p) is p


def test_desodiation_is_model_independent_and_exact():
    from ttp_arena.benchmarks import load

    b = load("na-voltage-exp-v1")
    with gzip.open(f"{b['_dir']}/structures.json.gz", "rt") as fh:
        pairs = json.load(fh)
    ref = pd.read_csv(f"{b['_dir']}/reference.csv").set_index("id")
    for k, v in pairs.items():
        d, c = Structure.from_dict(v["discharged"]).composition, Structure.from_dict(v["charged"]).composition
        assert 1 - c["Na"] / d["Na"] == pytest.approx(ref.loc[k, "fraction_na_removed"], abs=0.02), k
        assert {e: n for e, n in d.items() if e.symbol != "Na"} == {e: n for e, n in c.items() if e.symbol != "Na"}


def test_inputs_are_shared_to_the_byte(tmp_path):
    from pymatgen.core import Lattice, Structure

    from ttp_arena.provenance import share_inputs

    def make(eps, a=4.2):
        return {"x": {"bulk": Structure(Lattice.cubic(a), ["Na", "Cl"], [[0, 0, 0], [0.3 + eps, 0.5, 0.5]]).as_dict()}}

    f = tmp_path / "inputs.json.gz"
    h1, s1 = share_inputs(f, make(0.0))
    h2, s2 = share_inputs(f, make(1e-15))  # another numpy
    assert h1 == h2 and (s1["x"]["bulk"].frac_coords == s2["x"]["bulk"].frac_coords).all()
    assert share_inputs(f, make(0.0, a=4.3))[0] != h1  # really different inputs replace the file


def test_energy_summary_inside_the_block_is_measured():
    import time

    from ttp_arena.power import GpuEnergyMeter

    with GpuEnergyMeter() as m:
        time.sleep(0.15)
        s = m.summary(3)
    assert s["wall_seconds"] >= 0.1 and m.summary(3) == s


def test_unmeasured_energy_is_not_zero():
    from ttp_arena.ttp import stage_costs

    run = {"steps": [{"stage": "screen", "seconds": 10.0}], "n_passing": 1}
    assert stage_costs({**run, "energy_by_model_kwh": {"a": None, "b": None}})["screen_kwh"] is None
    assert stage_costs({**run, "energy_by_model_kwh": {"a": 0.1, "b": None}})["screen_kwh"] is None
    assert stage_costs({**run, "energy_by_model_kwh": {"a": 0.1, "b": 0.2}})["screen_kwh"] == pytest.approx(0.3)


# ---------------------------------------------------------------- v0.5.0: certificates, publications, anchors, novelty, calibration
def _lab_certificate(tmp_path):
    from ttp_arena.submission import check_submission

    r = check_submission(Path(__file__).parents[1] / "examples/submission_example", tmp_path / "lean")
    cid = r["candidates"][0]["candidate"]
    cert = next(f for f in (tmp_path / "lean/Claims").glob("*.lean") if cid in f.read_text())
    return cid, cert


def test_laboratory_ttp_needs_a_rechecked_candidate_certificate(tmp_path):
    from ttp_arena.ledger import sha256_file

    cid, cert = _lab_certificate(tmp_path)
    rel = str(cert.relative_to(tmp_path))
    rec = {"kind": "experimental", "contributor": "lab", "time_utc": "2026-01-11T00:00:00Z", "candidate": cid, "source": "doi:x", "tier": 3,
           "payload": {"certificate": rel}, "files": {cert.name: sha256_file(cert)}}  # fmt: skip
    assert ttp.stage_of(rec, set(), tmp_path) == "laboratory"
    assert ttp.stage_of({**rec, "candidate": "someone-else"}, set(), tmp_path) is None  # not this candidate
    assert ttp.stage_of({**rec, "files": {cert.name: "0" * 64}}, set(), tmp_path) is None  # not the file the ledger hashed
    assert ttp.stage_of({**rec, "payload": {"confirms": True}}, set(), tmp_path) is None  # no certificate
    assert ttp.stage_of(rec, set(), tmp_path, commitment="f" * 64) is None  # another registration
    cert.write_text(cert.read_text().replace("labPolicyV1 = true", "labPolicyV1 = false"))
    assert ttp.stage_of({**rec, "files": {cert.name: sha256_file(cert)}}, set(), tmp_path) is None  # verdict does not re-check


def test_publications_count_as_experimental_only_if_they_report_a_measurement(tmp_path):
    lf = tmp_path / "l.jsonl"
    with pytest.raises(ValueError):
        ledger.append("publication", "battery", "a paper", "c", "doi:1", ledger=lf)
    comp = ledger.append("publication", "battery", "DFT paper", "c", "doi:1", payload={"evidence": "computational"}, ledger=lf)
    exp = ledger.append("publication", "battery", "cycling paper", "c", "doi:2", payload={"evidence": "experimental"}, ledger=lf)
    assert evidence_levels.candidate_status([comp, exp]) == {"A": 1, "B": 0, "C": 1}


def test_ledger_head_anchor_and_public_prefix_catch_truncation(tmp_path):
    lf = tmp_path / "l.jsonl"
    for i in range(3):
        ledger.append("computational", "battery", f"r{i}", ledger=lf)
    full = ledger.read(lf)
    assert ledger.verify_chain(lf)[0]
    lf.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in full[:-1]))
    assert not ledger.verify_chain(lf)[0]  # the head anchor remembers the dropped record
    ledger.write_head(lf)
    assert ledger.verify_chain(lf)[0] and not ledger.verify_extends(full, ledger.read(lf))[0]
    assert ledger.verify_extends(full[:-1], full)[0]


def test_public_timestamp_refuses_urls_without_a_server_time():
    from ttp_arena.commit import public_timestamp

    assert public_timestamp("https://example.org/x", "ab")["verified"] is False


def test_conformal_quantile_is_unbounded_for_tiny_sets():
    from ttp_arena.studies import conformal_q

    assert conformal_q([0.1] * 6, 0.1) == float("inf") and conformal_q(list(range(1, 100)), 0.1) == 90


def test_novelty_classes_never_say_novel():
    from ttp_arena.prior_art import classify, formula_spellings

    assert classify({"same_structure": ["mp-1"], "mp_ids": ["mp-1"]}, [], []) == "KNOWN_STRUCTURE"
    assert classify({"same_structure": [], "mp_ids": ["mp-1"]}, [], []) == "KNOWN_COMPOSITION_OTHER_POLYMORPH"
    assert classify({"same_structure": [], "mp_ids": []}, [{}], [{}]) == "PROPERTY_REPORTED"
    assert classify({"same_structure": [], "mp_ids": []}, [], []) == "NO_PRIOR_ART_FOUND"
    assert formula_spellings("Na2V2P4O14")["reduced"] == "NaVP2O7"


def test_failed_runs_are_archived(tmp_path):
    from ttp_arena.pipeline import archive_run

    f = archive_run({"domain": "d", "ok": False, "finished_utc": "2026-01-01T00:00:00Z"}, tmp_path, "d")
    assert f.name.endswith("-FAILED") and json.loads((f / "run.json").read_text())["ok"] is False
