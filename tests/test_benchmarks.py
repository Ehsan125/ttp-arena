"""The benchmark registry: locked, sourced, and scored identically; certificates match Python exactly."""

import json
import shutil
from pathlib import Path

import pandas as pd
import pytest

from ttp_arena import benchmarks as B


def test_every_builtin_benchmark_is_valid_and_locked():
    assert B.benchmark_dirs(), "no built-in benchmarks"
    assert B.check_benchmarks() == []


def test_lock_detects_an_edited_reference(tmp_path):
    name, d = next(iter(B.benchmark_dirs().items()))
    copy = tmp_path / name
    shutil.copytree(d, copy)
    h = B.benchmark_hash(copy)
    ref = copy / "reference.csv"
    lines = ref.read_text().splitlines()
    head, first = lines[0], lines[1].split(",")
    first[1] = str(float(first[1]) + 0.001)
    ref.write_text("\n".join([head, ",".join(first), *lines[2:]]) + "\n")
    assert B.benchmark_hash(copy) != h


def test_sources_and_licenses_are_declared():
    for d in B.benchmark_dirs().values():
        b = B.load(d)
        assert b["kind"] in B.KINDS
        assert any(k in b["source"] for k in ("doi", "DOI", "http", "et al", "Slack")), b["name"]
        assert b["license"]


def test_certified_mae_is_the_smallest_integer_bound():
    refs, preds = [0, 10, -5], [1, 7, -5]
    n, total, bound = B.certified_mae(refs, preds)
    assert (n, total) == (3, 4)
    assert bound * n >= total and (bound - 1) * n < total


def test_failed_rows_are_dropped_and_counted():
    df = pd.DataFrame({"id": ["a", "b", "c"], "value": [1.0, 2.0, 3.0], "prediction": [1.5, float("nan"), 2.0]})
    r, p = B.integers(df)
    assert len(r) == 2
    m = B.score(df.assign(prediction=[1.5, float("nan"), 2.0]), "eV")
    assert m["n_failed"] == 1


def test_lean_rendering_is_sharded_and_self_consistent(monkeypatch):
    monkeypatch.setattr(B, "SHARD", 3)
    b = {"name": "toy-v1", "version": 1, "kind": "dft", "unit": "eV"}
    refs, preds = [1, 2, 3, 4, 5, 6, 7], [1, 3, 1, 4, 9, 6, -7]
    files = B.render_lean(b, "mace:medium-mpa-0", refs, preds, "0" * 64, 1)
    stem = B.stem_of(b, "mace:medium-mpa-0")
    assert set(files) == {stem, f"{stem}_s0", f"{stem}_s1", f"{stem}_s2"}
    n, total, bound = B.certified_mae(refs, preds)
    assert f"total := {total}" in files[stem] and f"maeIs {bound}" in files[stem]
    shard_sums = [int(files[f"{stem}_s{k}"].split("shard.sum = ")[1].split()[0]) for k in range(3)]
    assert sum(shard_sums) == total


def test_new_scaffolds_a_valid_benchmark(tmp_path):
    csv = tmp_path / "in.csv"
    csv.write_text("id,value,formula\nx1,1.0,MgO\nx2,2.5,AlN\n")
    d = B.new("my-bench-v1", "insulator", "log10_kappa_W_mK", "log10 W/(m K)", "experimental", "doi:10.0000/example", "CC BY 4.0",
              "slack_kappa", csv, "toy", ["thermal_conductivity"], root=tmp_path)  # fmt: skip
    b = B.load(d)
    assert B.validate(b) == [] and b["covers"] == ["thermal_conductivity"]


def test_unknown_evaluator_is_rejected(tmp_path):
    csv = tmp_path / "in.csv"
    csv.write_text("id,value\na,1\n")
    with pytest.raises(SystemExit):
        B.new("bad-v1", "insulator", "q", "u", "dft", "doi:x", "CC0", "no_such_evaluator", csv, "toy", root=tmp_path)


def test_committed_results_match_their_certificates():
    root = Path(__file__).resolve().parents[1] / "results"
    for d in B.benchmark_dirs().values():
        b = B.load(d)
        for r in B.check(b["name"], root):
            assert r["reference_matches_lock"], (b["name"], r["model"])
            assert r["certificate_agrees"] in (True, None), (b["name"], r["model"])


def _catbench_case(oh_bond=0.97, height=2.0, shift=0.0):
    from ase.build import add_adsorbate, fcc111
    from ase.io.jsonio import encode

    from ttp_arena.catbench import geometry_problem

    slab = fcc111("Pt", size=(2, 2, 3), vacuum=10.0)
    ads = slab.copy()
    add_adsorbate(ads, "O", height, "ontop")
    ads.append("H")
    ads.positions[-1] = ads.positions[-2] + [0, 0, oh_bond]
    ads.positions[: len(slab), 0] += shift  # a different frame must not matter

    def db(a):
        row = {"numbers": a.numbers, "positions": a.positions, "cell": a.cell.array, "pbc": a.pbc}
        return encode({"1": row, "ids": [1], "nextid": 2})

    ads.positions[len(slab):, 0] += shift
    structures = {"s": db(slab), "a": db(ads), "w": db(slab[:0]), "h": db(slab[:0])}
    reactions = {"Pt12_x -> OH*": {"raw": {"star": {"stoi": -1, "ref": "s"}, "OHstar": {"stoi": 1, "ref": "a"},
                                            "H2Ogas": {"stoi": -1, "ref": "w"}, "H2gas": {"stoi": 0.5, "ref": "h"}},
                                    "ref_ads_eng": 0.1, "adsorbate_indices": [len(slab), len(slab) + 1]}}  # fmt: skip
    return geometry_problem(reactions, structures, "Pt12_x -> OH*")


def test_catbench_geometry_filter():
    assert _catbench_case() is None
    assert _catbench_case(shift=1.3) is None
    assert "dissociated" in _catbench_case(oh_bond=2.4)
    assert "desorbed" in _catbench_case(height=4.0)
