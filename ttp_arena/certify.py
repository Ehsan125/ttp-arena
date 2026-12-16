"""Turn committed predictions into a Lean certificate, and check claims in exact arithmetic.

`ttp-arena certify` collects one candidate's rows from every per-model screen CSV, converts the
raw model outputs to exact integers, and writes a Lean file whose theorem states that the
candidate clears the target. `lake build` then checks it with the Lean kernel.

`evaluate_claim` below is an independent Python implementation of the SAME integer rules, so
every claim is judged by two separate implementations (Python and Lean) that must agree.
"""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from importlib import resources
from pathlib import Path

import pandas as pd

from .chemistry import MASS_MG, MODEL_FAMILY_ID, OX_RANGE

SCALE = 10**6
FARADAY_MILLI = 26801481  # 26801.481 mAh/mol × 1000


# ----------------------------------------------------------------------------- integer claim
def target_to_ints(t: dict) -> dict:
    return {
        "name": t["name"],
        "vMinMilli": round(t["voltage_min_V"] * 1000),
        "vMaxMilli": round(t["voltage_max_V"] * 1000),
        "eMinWhKg": round(t["specific_energy_min_Wh_per_kg"]),
        "dVolMaxPermille": round(t["delta_volume_max"] * 1000),
        "eHullMaxMicro": round(t["ehull_max_eV_per_atom"] * 1e6),
        "spreadMaxMilli": round(t["committee_voltage_spread_max_V"] * 1000),
        "minModels": int(t["min_models"]),
        "forbidden": list(t["forbidden_elements"]),
    }


def build_claim(model_rows: list[dict], candidate_id: str, commitment: str, ion: str = "Na") -> dict:
    """Integer claim from per-model screen rows of ONE candidate."""
    if not model_rows:
        raise ValueError(f"No rows for {candidate_id}")
    first = model_rows[0]
    framework = json.loads(first["framework_json"])
    for r in model_rows[1:]:
        if json.loads(r["framework_json"]) != framework:
            raise ValueError("Models disagree on the framework composition; not the same candidate")
    models = []
    for r in model_rows:
        fam = str(r["model"]).split(":", 1)[0].lower()
        ehull = r.get("e_above_hull")
        if ehull is None or (isinstance(ehull, float) and math.isnan(ehull)):
            raise ValueError(
                f"{r['model']}: no e_above_hull for {candidate_id}. Re-run `ttp-arena screen` with a larger --hull-top."
            )
        models.append(
            {
                "family": MODEL_FAMILY_ID[fam],
                "name": str(r["model"]),
                "eDis": round(float(r["e_dis_fu"]) * 1e6),
                "eChg": round(float(r["e_chg_fu"]) * 1e6),
                "muIon": round(float(r["mu_ion"]) * 1e6),
                "volDis": round(float(r["vol_dis_fu"]) * 1000),
                "volChg": round(float(r["vol_chg_fu"]) * 1000),
                "eHull": round(float(ehull) * 1e6),
            }
        )
    return {
        "candidate": candidate_id,
        "commitment": commitment,
        "ion": ion,
        "framework": [[el, round(float(n) * SCALE)] for el, n in sorted(framework.items())],
        "xDis": round(float(first["x_discharged"]) * SCALE),
        "xChg": round(float(first["x_charged"]) * SCALE),
        "models": models,
    }


# ----------------------------------------------------------------------------- Python mirror of Lean
def _mass(comp) -> int:
    return sum(n * MASS_MG[e] for e, n in comp)


def _charge_ok(comp) -> bool:
    lo = sum(n * OX_RANGE[e][0] for e, n in comp)
    hi = sum(n * OX_RANGE[e][1] for e, n in comp)
    return lo <= 0 <= hi


def evaluate_claim(c: dict, t: dict) -> dict[str, bool]:
    """Exactly the rules of `Claim.clears` in Lean, gate by gate (`t` from `target_to_ints`)."""
    if any(e not in MASS_MG for e, _ in c["framework"]) or c["ion"] not in MASS_MG:
        return {"supported_elements": False}
    dx = c["xDis"] - c["xChg"]
    comp_dis = [(c["ion"], c["xDis"])] + [tuple(x) for x in c["framework"]]
    comp_chg = [(c["ion"], c["xChg"])] + [tuple(x) for x in c["framework"]]
    v_den = SCALE * dx
    cap_num, cap_den = dx * FARADAY_MILLI, _mass(comp_dis)

    def v_num(m):
        return dx * m["muIon"] - SCALE * (m["eDis"] - m["eChg"])

    ms = c["models"]
    fams = [m["family"] for m in ms]
    return {
        "chemistry_and_charge_balance": c["xChg"] >= 0
        and dx > 0
        and all(n >= 0 for _, n in c["framework"])
        and cap_den > 0
        and _charge_ok(comp_dis)
        and _charge_ok(comp_chg)
        and not any(e in t["forbidden"] for e, _ in comp_dis),
        "independent_models": len(ms) >= t["minModels"] and len(set(fams)) == len(fams),
        "models_agree": all(1000 * (v_num(a) - v_num(b)) <= t["spreadMaxMilli"] * v_den for a in ms for b in ms),
        "voltage_window": all(
            t["vMinMilli"] * v_den <= 1000 * v_num(m) <= t["vMaxMilli"] * v_den for m in ms
        ),
        "specific_energy": all(t["eMinWhKg"] * v_den * cap_den <= v_num(m) * cap_num for m in ms),
        "volume_change": all(
            m["volDis"] > 0
            and m["volChg"] > 0
            and 1000 * max(m["volDis"], m["volChg"]) <= (1000 + t["dVolMaxPermille"]) * min(m["volDis"], m["volChg"])
            for m in ms
        ),
        "stability": all(m["eHull"] <= t["eHullMaxMicro"] for m in ms),
    }


def lab_to_ints(lab: dict, candidate: str) -> dict:
    return {
        "candidate": candidate,
        "source": lab["source"],
        "phasePure": bool(lab["phase_pure"]),
        "vAvgMilli": round(float(lab["avg_voltage_V"]) * 1000),
        "capMilli": round(float(lab["capacity_mAh_g"]) * 1000),
        "cycles": int(lab["cycles"]),
    }


def evaluate_lab(r: dict, c: dict, tol_milli: int = 150, min_cap_pct: int = 60, min_cycles: int = 10) -> bool:
    """Exactly `LabReport.confirms` with `labPolicyV1`."""
    dx = c["xDis"] - c["xChg"]
    comp_dis = [(c["ion"], c["xDis"])] + [tuple(x) for x in c["framework"]]
    v_den, cap_num, cap_den = SCALE * dx, dx * FARADAY_MILLI, _mass(comp_dis)
    nums = [dx * m["muIon"] - SCALE * (m["eDis"] - m["eChg"]) for m in c["models"]]
    return (
        r["phasePure"]
        and r["cycles"] >= min_cycles
        and any(1000 * n <= (r["vAvgMilli"] + tol_milli) * v_den for n in nums)
        and any((r["vAvgMilli"] - tol_milli) * v_den <= 1000 * n for n in nums)
        and 1000 * min_cap_pct * cap_num <= 100 * r["capMilli"] * cap_den
    )


# ----------------------------------------------------------------------------- Lean rendering
def _lean_str(s: str) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _lean_int(n: int) -> str:
    return f"({n})" if n < 0 else str(n)


def safe_doc(s: str) -> str:
    return str(s).replace("-/", "- /").replace("/-", "/ -")


def target_lean_name(target_name: str) -> str:
    parts = target_name.replace("_", "-").split("-")
    return parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:])  # na-cathode-v1 -> naCathodeV1


def render_lean(
    stem: str,
    c: dict,
    target_name: str,
    lab: dict | None = None,
    expect_clears: bool = True,
    expect_lab: bool = True,
) -> str:
    """Lean source for one claim. Negative results are certified too (`... = false`)."""
    fw = ", ".join(f"(.{e}, {_lean_int(n)})" for e, n in c["framework"])
    models = ",\n        ".join(
        "{ "
        + f"family := {m['family']}, name := {_lean_str(m['name'])}\n"
        + f"          eDis := {_lean_int(m['eDis'])}, eChg := {_lean_int(m['eChg'])}, muIon := {_lean_int(m['muIon'])}\n"
        + f"          volDis := {_lean_int(m['volDis'])}, volChg := {_lean_int(m['volChg'])}, eHull := {_lean_int(m['eHull'])} "
        + "}"
        for m in c["models"]
    )
    tname = target_lean_name(target_name)
    out = f"""import TtpArena
open TtpArena

/-! Auto-generated by `ttp-arena certify`. Do not edit by hand: regenerate from the committed CSVs. -/

namespace Claims.{stem}

def claim : Claim :=
  {{ candidate := {_lean_str(c['candidate'])}
    commitment := {_lean_str(c['commitment'])}
    ion := .{c['ion']}
    framework := [{fw}]
    xDis := {_lean_int(c['xDis'])}
    xChg := {_lean_int(c['xChg'])}
    models :=
      [ {models} ] }}

/-- {'Hypothesis' if expect_clears else 'Negative result'}: {safe_doc(c['candidate'])} {'clears' if expect_clears else 'does NOT clear'} `{target_name}`. -/
theorem {'clears_target' if expect_clears else 'rejected_by_target'} :
    claim.clears {tname} = {'true' if expect_clears else 'false'} := by decide
"""
    if lab is not None:
        out += f"""
def lab : LabReport :=
  {{ candidate := {_lean_str(lab['candidate'])}
    source := {_lean_str(lab['source'])}
    phasePure := {'true' if lab['phasePure'] else 'false'}
    vAvgMilli := {_lean_int(lab['vAvgMilli'])}
    capMilli := {_lean_int(lab['capMilli'])}
    cycles := {lab['cycles']} }}

/-- The lab measurement {'confirms' if expect_lab else 'does NOT confirm'} the committed prediction. -/
theorem {'lab_confirms' if expect_lab else 'lab_does_not_confirm'} :
    lab.confirms claim labPolicyV1 = {'true' if expect_lab else 'false'} := by decide
"""
    out += f"\nend Claims.{stem}\n"
    return out


def lean_template_dir() -> Path:
    return Path(str(resources.files("ttp_arena").joinpath("lean")))


def write_certificate(lean_dir: Path, stem: str, lean_src: str) -> Path:
    """Write Claims/<stem>.lean into a Lean project (created from the bundled template if absent)."""
    lean_dir = Path(lean_dir)
    if not (lean_dir / "lakefile.toml").exists():
        shutil.copytree(lean_template_dir(), lean_dir, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".lake", "build"))
    else:  # keep the checker library in step with the installed package (a stale copy would check stale rules)
        tpl = lean_template_dir()
        for src in [tpl / "TtpArena.lean", *sorted((tpl / "TtpArena").glob("*.lean"))]:
            dst = lean_dir / src.relative_to(tpl)
            if not dst.exists() or dst.read_bytes() != src.read_bytes():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
    (lean_dir / "Claims").mkdir(parents=True, exist_ok=True)
    path = lean_dir / "Claims" / f"{stem}.lean"
    path.write_text(lean_src, encoding="utf-8")
    root = lean_dir / "Claims.lean"
    line = f"import Claims.{stem}"
    text = root.read_text(encoding="utf-8") if root.exists() else ""
    if line not in text.splitlines():
        root.write_text(text.rstrip("\n") + "\n" + line + "\n", encoding="utf-8")
    return path


def run_lake(lean_dir: Path) -> tuple[bool | None, str]:
    """Run `lake build` if Lean is installed. Returns (ok, log); ok is None if lake is missing."""
    lake = shutil.which("lake")
    if lake is None:
        return None, "lake not found: install Lean (https://lean-lang.org/install) and run `lake build`."
    p = subprocess.run([lake, "build"], cwd=lean_dir, capture_output=True, text=True)
    return p.returncode == 0, (p.stdout + p.stderr)[-4000:]


def certify(
    screen_csvs: list[Path],
    candidate_id: str,
    target: dict,
    commitment: str,
    lean_dir: Path,
    lab_json: Path | None = None,
    build: bool = True,
) -> dict:
    from .pipelines import candidate_file_stem

    rows = []
    for p in screen_csvs:
        df = pd.read_csv(p)
        hit = df[(df["candidate_id"] == candidate_id) & (df["ok"] == True)]  # noqa: E712
        rows += hit.to_dict(orient="records")
    claim = build_claim(rows, candidate_id, commitment)
    t_int = target_to_ints(target)
    gates = evaluate_claim(claim, t_int)
    lab = None
    lab_ok = None
    if lab_json:
        lab = lab_to_ints(json.loads(Path(lab_json).read_text()), candidate_id)
        lab_ok = evaluate_lab(lab, claim)
    stem = candidate_file_stem(candidate_id)
    src = render_lean(stem, claim, target["name"], lab, expect_clears=all(gates.values()), expect_lab=bool(lab_ok))
    path = write_certificate(lean_dir, stem, src)
    (Path(lean_dir) / "Claims" / f"{stem}.json").write_text(json.dumps({"claim": claim, "lab": lab}, indent=1))
    result = {
        "candidate": candidate_id,
        "lean_file": str(path),
        "python_gates": gates,
        "python_clears": all(gates.values()),
        "python_lab_confirms": lab_ok,
    }
    if build:
        ok, log = run_lake(Path(lean_dir))
        result["lean_build_ok"] = ok
        result["lean_log_tail"] = log[-1500:]
    return result


# ----------------------------------------------------------------------------- read a Lean claim back
def parse_lean_claim(text: str) -> dict:
    """Read a certificate written by `render_lean` back into Python, so anyone WITHOUT Lean
    installed can re-check it with the independent Python implementation (`ttp-arena check`)."""
    import re

    num = r"\(?(-?\d+)\)?"

    def one(pattern: str, s: str = text):
        m = re.search(pattern, s)
        return m.group(1) if m else None

    claim_src = text.split("def lab", 1)[0]
    models_src = claim_src.split("models :=", 1)[1]
    fields = {k: re.findall(rf"\b{k} := {num}", models_src) for k in ["family", "eDis", "eChg", "muIon", "volDis", "volChg", "eHull"]}
    names = re.findall(r'\bname := "((?:[^"\\]|\\.)*)"', models_src)
    models = [
        {"name": names[i], **{k: int(v[i]) for k, v in fields.items()}} for i in range(len(fields["family"]))
    ]
    claim = {
        "candidate": one(r'candidate := "((?:[^"\\]|\\.)*)"', claim_src),
        "commitment": one(r'commitment := "([0-9a-fA-F]*)"', claim_src),
        "ion": one(r"ion := \.(\w+)", claim_src),
        "framework": [[e, int(n)] for e, n in re.findall(rf"\(\.(\w+), {num}\)", one(r"framework := \[(.*?)\]", claim_src) or "")],
        "xDis": int(one(rf"xDis := {num}", claim_src)),
        "xChg": int(one(rf"xChg := {num}", claim_src)),
        "models": models,
    }
    result = {
        "claim": claim,
        "target": one(r"claim\.clears (\w+) = (?:true|false)"),
        "expect_clears": one(r"claim\.clears \w+ = (true|false)") == "true",
        "lab": None,
    }
    if "def lab" in text:
        lab_src = text.split("def lab", 1)[1]
        result["lab"] = {
            "candidate": one(r'candidate := "((?:[^"\\]|\\.)*)"', lab_src),
            "source": one(r'source := "((?:[^"\\]|\\.)*)"', lab_src),
            "phasePure": one(r"phasePure := (true|false)", lab_src) == "true",
            "vAvgMilli": int(one(rf"vAvgMilli := {num}", lab_src)),
            "capMilli": int(one(rf"capMilli := {num}", lab_src)),
            "cycles": int(one(r"cycles := (\d+)", lab_src)),
        }
        result["expect_lab"] = one(r"lab\.confirms claim \w+ = (true|false)") == "true"
    return result


def target_by_lean_name(lean_name: str) -> dict:
    from .target import builtin_targets, load_target

    for n in builtin_targets():
        t = load_target(n)
        if target_lean_name(t["name"]) == lean_name:
            return t
    raise ValueError(f"No built-in target whose Lean name is {lean_name}")


def check_lean_file(path: Path) -> dict:
    """Python re-check of a Lean certificate. `agrees` is True when Python reaches the same verdict
    the Lean theorem states; Lean (`lake build`) remains the authority."""
    if "GClaim" in Path(path).read_text(encoding="utf-8"):
        return check_generic_lean_file(path)
    parsed = parse_lean_claim(Path(path).read_text(encoding="utf-8"))
    t = target_to_ints(target_by_lean_name(parsed["target"]))
    gates = evaluate_claim(parsed["claim"], t)
    out = {
        "file": str(path),
        "candidate": parsed["claim"]["candidate"],
        "gates": gates,
        "clears": all(gates.values()),
        "theorem_states": parsed["expect_clears"],
    }
    agrees = out["clears"] == parsed["expect_clears"]
    if parsed["lab"] is not None:
        out["lab_confirms"] = evaluate_lab(parsed["lab"], parsed["claim"])
        agrees = agrees and out["lab_confirms"] == parsed["expect_lab"]
    out["agrees"] = agrees
    return out


# ----------------------------------------------------------------------------- generic domains
def certify_generic(
    screen_csvs: list[Path],
    candidate_id: str,
    target: dict,
    commitment: str,
    lean_dir: Path,
    lab_json: Path | None = None,
    build: bool = True,
) -> dict:
    """Lean certificate for a superconductor / semiconductor / catalyst / plugin-domain claim."""
    from . import generic
    from .domains import get_domain
    from .pipelines import candidate_file_stem

    rows = []
    for p in screen_csvs:
        df = pd.read_csv(p)
        rows += df[(df["candidate_id"] == candidate_id) & (df["ok"] == True)].to_dict(orient="records")  # noqa: E712
    claim = generic.build_claim(rows, candidate_id, commitment, target)
    ti = generic.target_to_ints(target)
    gates = generic.evaluate_generic(claim, ti, target)
    d = get_domain(target["domain"])
    rechecks = [e for r in rows for e in (d.recheck(r) if d.recheck else [])]
    lab = lab_ok = None
    if lab_json:
        lab = generic.lab_to_ints(json.loads(Path(lab_json).read_text()), candidate_id, target)
        lab_ok = generic.evaluate_generic_lab(lab, claim, ti)
    stem = candidate_file_stem(candidate_id)
    src = generic.render_lean(stem, claim, target, lab, all(gates.values()), bool(lab_ok))
    path = write_certificate(lean_dir, stem, src)
    (Path(lean_dir) / "Claims" / f"{stem}.json").write_text(json.dumps({"claim": claim, "lab": lab}, indent=1))
    result = {
        "candidate": candidate_id,
        "domain": target["domain"],
        "lean_file": str(path),
        "python_gates": gates,
        "python_clears": all(gates.values()) and not rechecks,
        "python_rechecks": rechecks,
        "python_lab_confirms": lab_ok,
    }
    if build:
        ok, log = run_lake(Path(lean_dir))
        result["lean_build_ok"] = ok
        result["lean_log_tail"] = log[-1500:]
    return result


def check_generic_lean_file(path: Path) -> dict:
    from . import generic

    parsed = generic.parse_lean_claim(Path(path).read_text(encoding="utf-8"))
    t = target_by_lean_name(parsed["target"])
    ti = generic.target_to_ints(t)
    gates = generic.evaluate_generic(parsed["claim"], ti, t)
    out = {
        "file": str(path),
        "candidate": parsed["claim"]["candidate"],
        "domain": parsed["claim"]["domain"],
        "gates": gates,
        "clears": all(gates.values()),
        "theorem_states": parsed["expect_clears"],
    }
    agrees = out["clears"] == parsed["expect_clears"]
    if parsed["lab"] is not None:
        out["lab_confirms"] = generic.evaluate_generic_lab(parsed["lab"], parsed["claim"], ti)
        agrees = agrees and out["lab_confirms"] == parsed["expect_lab"]
    out["agrees"] = agrees
    return out
