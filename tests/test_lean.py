"""The Lean checker and the Python rules must agree. These tests need no Lean installation:
they check the tables are in sync, and that the Python mirror of the Lean logic reaches the
verdicts the Lean theorems state. CI additionally runs `lake build` to have the kernel check them."""

import json
import re
from pathlib import Path

import pandas as pd
import pytest

from ttp_arena.certify import (
    build_claim,
    check_lean_file,
    evaluate_claim,
    evaluate_lab,
    lean_template_dir,
    parse_lean_claim,
    render_lean,
    target_to_ints,
)
from ttp_arena.chemistry import MASS_MG, MODEL_FAMILY_ID, OX_RANGE
from ttp_arena.commit import commit
from ttp_arena.submission import check_submission
from ttp_arena.target import load_target

LEAN = lean_template_dir()


def _lean_table(fn: str) -> dict[str, int]:
    src = (LEAN / "TtpArena" / "Basic.lean").read_text(encoding="utf-8")
    block = src.split(f"def El.{fn} : El → Int", 1)[1].split("\n\n", 1)[0]
    return {k: int(v) for k, v in re.findall(r"\.(\w+) => (-?\d+)", block)}


def test_lean_element_tables_match_python():
    assert _lean_table("mass") == MASS_MG
    assert _lean_table("oxLo") == {k: v[0] for k, v in OX_RANGE.items()}
    assert _lean_table("oxHi") == {k: v[1] for k, v in OX_RANGE.items()}
    ctors = re.search(r"inductive El where\s+\|(.*?)deriving", (LEAN / "TtpArena" / "Basic.lean").read_text(encoding="utf-8"), re.S)
    assert set(re.findall(r"\w+", ctors.group(1))) == set(MASS_MG)


def test_lean_target_matches_json():
    src = (LEAN / "TtpArena" / "Targets.lean").read_text(encoding="utf-8")
    t = target_to_ints(load_target("na_cathode_v1"))
    for key in ["vMinMilli", "vMaxMilli", "eMinWhKg", "dVolMaxPermille", "eHullMaxMicro", "spreadMaxMilli", "minModels"]:
        assert int(re.search(rf"{key} := (\d+)", src).group(1)) == t[key], key
    assert re.findall(r"\.(\w+)", re.search(r"forbidden := \[(.*?)\]", src).group(1)) == t["forbidden"]
    assert f'name := "{t["name"]}"' in src


def test_family_ids_documented_in_lean():
    src = (LEAN / "TtpArena" / "Basic.lean").read_text(encoding="utf-8")
    for fam, i in MODEL_FAMILY_ID.items():
        assert f"{i} {fam}" in src


def test_example_certificate_python_agrees_with_lean_theorems():
    res = check_lean_file(LEAN / "Claims" / "Example.lean")
    assert res["clears"] and res["theorem_states"] and res["lab_confirms"] and res["agrees"]
    parsed = parse_lean_claim((LEAN / "Claims" / "Example.lean").read_text(encoding="utf-8"))
    one = {**parsed["claim"], "models": parsed["claim"]["models"][:1]}
    gates = evaluate_claim(one, target_to_ints(load_target()))
    assert not gates["independent_models"]  # matches theorem one_model_is_not_enough


def _screen_rows(model: str, e_dis: float, e_chg: float, mu: float, ehull: float = 0.01) -> dict:
    return dict(
        candidate_id="mp-1:Mn->Fe", model=model, ok=True, x_discharged=1.0, x_charged=0.0,
        framework_json=json.dumps({"Fe": 1.0, "O": 4.0, "P": 1.0}), e_dis_fu=e_dis, e_chg_fu=e_chg,
        mu_ion=mu, vol_dis_fu=75.0, vol_chg_fu=70.0, e_above_hull=ehull,
        voltage_V=-(e_dis - e_chg - mu), delta_volume=75 / 70 - 1,
    )


def test_claim_render_parse_roundtrip_and_verdicts():
    rows = [_screen_rows("mace:medium-mpa-0", -52.31, -48.0, -1.31), _screen_rows("orb:v3", -51.88, -47.5, -1.30)]
    claim = build_claim(rows, "mp-1:Mn->Fe", "ab" * 32)
    t = target_to_ints(load_target())
    gates = evaluate_claim(claim, t)
    assert all(gates.values()), gates
    src = render_lean("Ctest", claim, "na-cathode-v1")
    assert "theorem clears_target" in src and "claim.clears naCathodeV1 = true" in src
    assert parse_lean_claim(src)["claim"] == claim

    # Disagreeing models (3.0 V vs 3.5 V) are rejected, and the certificate says so.
    bad = build_claim([rows[0], _screen_rows("orb:v3", -51.88, -47.0, -1.30)], "mp-1:Mn->Fe", "ab" * 32)
    g2 = evaluate_claim(bad, t)
    assert not g2["models_agree"]
    src2 = render_lean("Ctest2", bad, "na-cathode-v1", expect_clears=False)
    assert "claim.clears naCathodeV1 = false" in src2

    # Two variants of the SAME family are not independent.
    same = build_claim([rows[0], _screen_rows("mace:small", -52.3, -48.0, -1.31)], "mp-1:Mn->Fe", "")
    assert not evaluate_claim(same, t)["independent_models"]


def test_lab_policy():
    rows = [_screen_rows("mace:m", -52.31, -48.0, -1.31), _screen_rows("orb:o", -51.88, -47.5, -1.30)]
    claim = build_claim(rows, "mp-1:Mn->Fe", "")  # models predict 3.00 and 3.08 V, theoretical ~154 mAh/g
    lab = dict(candidate="x", source="doi", phasePure=True, vAvgMilli=2950, capMilli=140000, cycles=20)
    assert evaluate_lab(lab, claim)
    assert not evaluate_lab({**lab, "vAvgMilli": 2700}, claim)  # 0.3 V below every model
    assert not evaluate_lab({**lab, "capMilli": 80000}, claim)  # < 60 % of theoretical
    assert not evaluate_lab({**lab, "phasePure": False}, claim)
    assert not evaluate_lab({**lab, "cycles": 5}, claim)


def test_missing_hull_is_an_error_not_a_pass():
    r = _screen_rows("mace:m", -52.31, -48.0, -1.31, ehull=float("nan"))
    with pytest.raises(ValueError):
        build_claim([r], "mp-1:Mn->Fe", "")


def test_submission_end_to_end(tmp_path):
    sub = tmp_path / "submissions" / "2026-12-12_someone_demo"
    sub.mkdir(parents=True)
    rows = [_screen_rows("mace:medium-mpa-0", -52.31, -48.0, -1.31), _screen_rows("orb:v3", -51.88, -47.5, -1.30)]
    for r in rows:
        pd.DataFrame([r]).to_csv(sub / f"{r['model'].split(':')[0]}.csv", index=False)
    info = commit([sub / "mace.csv", sub / "orb.csv"], tmp_path / "commitments")
    pub = json.loads(Path(info["public_file"]).read_text())
    (sub / "commitment.json").write_text(json.dumps(pub))
    (sub / "submission.json").write_text(json.dumps({
        "author_github": "someone", "target": "na_cathode_v1", "commitment_sha256": pub["sha256"],
        "commitment_url": "https://github.com/x/y/issues/1", "candidates": ["mp-1:Mn->Fe"],
    }))
    lean_dir = tmp_path / "lean"
    assert check_submission(sub, lean_dir)["state"] == "SEALED"

    reveal = next((tmp_path / "commitments" / "private").glob("*.reveal.json"))
    (sub / "reveal.json").write_text(reveal.read_text())
    res = check_submission(sub, lean_dir)
    assert res["state"] == "REVEALED" and res["hash_verified"], res
    assert res["candidates"][0]["clears_target"] is True
    cert = lean_dir / res["candidates"][0]["lean"]
    assert cert.exists() and check_lean_file(cert)["agrees"]
    assert "import Claims." in (lean_dir / "Claims.lean").read_text()
    assert (lean_dir / "TtpArena" / "Basic.lean").exists()  # template copied

    # Editing a committed number after the fact is caught.
    df = pd.read_csv(sub / "orb.csv")
    df.loc[0, "e_dis_fu"] = -51.0
    df.to_csv(sub / "orb.csv", index=False)
    bad = check_submission(sub, lean_dir)
    assert bad["state"] == "INVALID" and "HASH MISMATCH" in " ".join(bad["errors"])
