"""Generic, machine-checkable claims for every domain (superconductors, semiconductors, catalysts, ...).

The battery domain has a hand-written Lean checker (`TtpArena/Basic.lean`) that re-derives voltage,
capacity and energy from raw energies. Every other domain uses this generic layer, which keeps
the same guarantees with one small, domain-neutral language:

* Each model commits a vector of RAW outputs (integers, natural unit × 10^6), e.g. slab energies,
  a band gap, a phonon frequency.
* A target defines QUANTITIES as exact integer linear forms of the raw outputs,
  ``q = (Σ c_i · raw_i + const) / den``. That is enough to re-derive, for example,
  ΔG_H* = E(slab+H) − E(slab) − ½E(H2) + 0.24 eV inside the Lean kernel.
* GATES bound quantities for EVERY model (worst case); SPREADS require models to agree;
  independence counts model FAMILIES; forbidden elements are checked by atomic number.
* An optional LAB POLICY says when a measurement confirms the committed prediction.

``evaluate_generic`` is an independent Python implementation of exactly the rules of
``TtpArena/Generic.lean``; tests keep the two in sync and CI has the Lean kernel check every
certificate.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

from .chemistry import MODEL_FAMILY_ID

SCALE = 10**6

RADIOACTIVE = ["Tc", "Pm", "Po", "At", "Rn", "Fr", "Ra", "Ac", "Th", "Pa", "U", "Np", "Pu"]


def _z(symbol: str) -> int:
    from pymatgen.core import Element

    return int(Element(symbol).Z)


def _micro(x: float) -> int:
    return int(round(float(x) * SCALE))


def is_generic(target: dict) -> bool:
    return target.get("kind") == "generic"


def quantities_of(t: dict) -> list[dict]:
    """Quantities of a target; when none are given, every raw output is its own quantity."""
    return t.get("quantities") or [{"name": r, "terms": {r: 1}} for r in t["raw"]]


# ----------------------------------------------------------------------------- integer target
def target_to_ints(t: dict) -> dict:
    raw = list(t["raw"])
    qs = quantities_of(t)
    qnames = [q["name"] for q in qs]
    quantities = []
    for q in qs:
        den = int(q.get("den", 1))
        if den <= 0:
            raise ValueError(f"quantity {q['name']}: den must be positive")
        quantities.append(
            {
                "terms": [[raw.index(name), int(c)] for name, c in q["terms"].items()],
                "const": _micro(q.get("const", 0.0)),
                "den": den,
            }
        )
    bounds = [
        {
            "quantity": qnames.index(g["quantity"]),
            "lo": _micro(g["min"]) if g.get("min") is not None else None,
            "hi": _micro(g["max"]) if g.get("max") is not None else None,
        }
        for g in t.get("gates", [])
    ]
    spreads = [{"quantity": qnames.index(s["quantity"]), "max": _micro(s["max"])} for s in t.get("spreads", [])]
    lab = t.get("lab_policy") or {}
    lab_values = list(lab.get("values", []))
    lab_gates = []
    for g in lab.get("gates", []):
        near = None
        if g.get("near_quantity"):
            near = [qnames.index(g["near_quantity"]), _micro(g.get("tol", 0.0))]
        lab_gates.append(
            {
                "value": lab_values.index(g["value"]),
                "lo": _micro(g["min"]) if g.get("min") is not None else None,
                "hi": _micro(g["max"]) if g.get("max") is not None else None,
                "near": near,
            }
        )
    return {
        "name": t["name"],
        "domain": t["domain"],
        "nRaw": len(raw),
        "quantities": quantities,
        "bounds": bounds,
        "spreads": spreads,
        "minModels": int(t["min_models"]),
        "forbidden": sorted(_z(e) for e in t.get("forbidden_elements", [])),
        "labGates": lab_gates,
    }


# ----------------------------------------------------------------------------- float view (screens)
def quantity_value(q: dict, row: dict) -> float:
    total = sum(float(c) * float(row.get(name, math.nan)) for name, c in q["terms"].items()) + float(q.get("const", 0.0))
    return total / float(q.get("den", 1))


def gate_report(row: dict, t: dict) -> dict[str, bool]:
    """Float version of the same gates for ONE model's row (used to rank screens; claims use integers)."""
    out = {}
    qs = {q["name"]: q for q in quantities_of(t)}
    elements = [e for e in str(row.get("elements", "")).split("-") if e]
    out["no_forbidden_elements"] = not any(e in t.get("forbidden_elements", []) for e in elements)
    for g in t.get("gates", []):
        v = quantity_value(qs[g["quantity"]], row)
        ok = not math.isnan(v)
        if ok and g.get("min") is not None:
            ok = v >= g["min"] - 1e-12
        if ok and g.get("max") is not None:
            ok = v <= g["max"] + 1e-12
        out[g.get("gate", g["quantity"])] = bool(ok)
    return out


# ----------------------------------------------------------------------------- claims
def build_claim(model_rows: list[dict], candidate_id: str, commitment: str, t: dict) -> dict:
    if not model_rows:
        raise ValueError(f"No rows for {candidate_id}")
    elements = sorted({_z(e) for e in str(model_rows[0].get("elements", "")).split("-") if e})
    models = []
    for r in model_rows:
        fam = str(r["model"]).split(":", 1)[0].lower()
        raw = []
        for name in t["raw"]:
            v = r.get(name)
            if v is None or (isinstance(v, float) and math.isnan(v)):
                raise ValueError(f"{r['model']}: no value for '{name}' of {candidate_id} (missing evidence)")
            raw.append(_micro(v))
        models.append({"family": MODEL_FAMILY_ID[fam], "name": str(r["model"]), "raw": raw})
    return {"candidate": candidate_id, "commitment": commitment, "domain": t["domain"], "elements": elements, "models": models}


def _num(q: dict, raw: list[int]) -> int:
    return sum(c * (raw[i] if i < len(raw) else 0) for i, c in q["terms"]) + q["const"]


def _lo_ok(lo, num, den) -> bool:
    return lo is None or lo * den <= num


def _hi_ok(hi, num, den) -> bool:
    return hi is None or num <= hi * den


def evaluate_generic(c: dict, ti: dict, t: dict | None = None) -> dict[str, bool]:
    """Exactly `GClaim.clears` in Lean, split into named gates (names from the JSON target if given)."""
    qs = ti["quantities"]
    ms = c["models"]
    fams = [m["family"] for m in ms]
    out = {
        "complete_evidence": all(len(m["raw"]) == ti["nRaw"] for m in ms),
        "independent_models": len(ms) >= ti["minModels"] and len(set(fams)) == len(fams),
        "no_forbidden_elements": not any(z in c["elements"] for z in ti["forbidden"]),
    }
    names = [g.get("gate", g["quantity"]) for g in (t or {}).get("gates", [])] or [f"gate{i}" for i in range(len(ti["bounds"]))]
    for name, b in zip(names, ti["bounds"]):
        q = qs[b["quantity"]] if b["quantity"] < len(qs) else None
        out[name] = q is not None and q["den"] > 0 and all(
            _lo_ok(b["lo"], _num(q, m["raw"]), q["den"]) and _hi_ok(b["hi"], _num(q, m["raw"]), q["den"]) for m in ms
        )
    snames = [f"{s['quantity']}_models_agree" for s in (t or {}).get("spreads", [])] or [f"spread{i}" for i in range(len(ti["spreads"]))]
    for name, s in zip(snames, ti["spreads"]):
        q = qs[s["quantity"]] if s["quantity"] < len(qs) else None
        out[name] = q is not None and q["den"] > 0 and all(
            _num(q, a["raw"]) - _num(q, b["raw"]) <= s["max"] * q["den"] for a in ms for b in ms
        )
    return out


def evaluate_generic_lab(r: dict, c: dict, ti: dict) -> bool:
    """Exactly `GLab.confirms` in Lean."""
    if not r["phasePure"] or not ti["labGates"]:
        return False
    qs = ti["quantities"]
    for g in ti["labGates"]:
        if g["value"] >= len(r["values"]):
            return False
        v = r["values"][g["value"]]
        if not (_lo_ok(g["lo"], v, 1) and _hi_ok(g["hi"], v, 1)):
            return False
        if g["near"] is not None:
            qi, tol = g["near"]
            q = qs[qi] if qi < len(qs) else None
            if q is None or q["den"] <= 0:
                return False
            nums = [_num(q, m["raw"]) for m in c["models"]]
            if not (any(n <= (v + tol) * q["den"] for n in nums) and any((v - tol) * q["den"] <= n for n in nums)):
                return False
    return True


def lab_to_ints(lab: dict, candidate: str, t: dict) -> dict:
    names = (t.get("lab_policy") or {}).get("values", [])
    missing = [n for n in names if n not in lab.get("values", {})]
    if missing:
        raise ValueError(f"lab report lacks values {missing}")
    return {
        "candidate": candidate,
        "source": lab["source"],
        "phasePure": bool(lab["phase_pure"]),
        "values": [_micro(lab["values"][n]) for n in names],
    }


# ----------------------------------------------------------------------------- Lean rendering
def _lean_str(s: str) -> str:
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _li(n: int) -> str:
    return f"({n})" if n < 0 else str(n)


def _opt(x) -> str:
    return "none" if x is None else f"some {_li(x)}"


def render_target(t: dict) -> str:
    from .certify import target_lean_name

    ti = target_to_ints(t)
    qs = ",\n      ".join(
        "{ terms := [" + ", ".join(f"({i}, {_li(c)})" for i, c in q["terms"]) + f"], const := {_li(q['const'])}, den := {q['den']} }}"
        for q in ti["quantities"]
    )
    bs = ",\n      ".join(f"{{ quantity := {b['quantity']}, lo := {_opt(b['lo'])}, hi := {_opt(b['hi'])} }}" for b in ti["bounds"])
    ss = ", ".join(f"{{ quantity := {s['quantity']}, maxSpread := {_li(s['max'])} }}" for s in ti["spreads"])
    ls = ",\n      ".join(
        f"{{ value := {g['value']}, lo := {_opt(g['lo'])}, hi := {_opt(g['hi'])}, near := "
        + ("none" if g["near"] is None else f"some ({g['near'][0]}, {_li(g['near'][1])})")
        + " }"
        for g in ti["labGates"]
    )
    doc = " ".join(str(t.get("description", "")).split())
    return f"""/-- {doc.replace('-/', '- /')}
    Mirrors `ttp_arena/targets/{t['name'].replace('-', '_')}.json` (checked by `tests/test_domains.py`). -/
def {target_lean_name(t['name'])} : GTarget :=
  {{ name := {_lean_str(t['name'])}
    domain := {_lean_str(t['domain'])}
    nRaw := {ti['nRaw']}
    quantities :=
     [ {qs} ]
    bounds :=
     [ {bs} ]
    spreads := [{ss}]
    minModels := {ti['minModels']}
    forbidden := [{', '.join(map(str, ti['forbidden']))}]
    labGates :=
     [ {ls} ] }}
"""


def render_targets_file(targets: list[dict]) -> str:
    body = "\n".join(render_target(t) for t in targets)
    return (
        "import TtpArena.Generic\n\n"
        "/-! Generic-domain targets. AUTO-GENERATED from `ttp_arena/targets/*.json` by\n"
        "    `python -m ttp_arena.generic`; a unit test fails if this file and the JSON differ. -/\n\n"
        "namespace TtpArena.Generic\n\n" + body + "\nend TtpArena.Generic\n"
    )


def render_lean(stem: str, c: dict, t: dict, lab: dict | None = None, expect_clears: bool = True, expect_lab: bool = True) -> str:
    from .certify import safe_doc, target_lean_name

    tname = target_lean_name(t["name"])
    models = ",\n        ".join(
        "{ " + f"family := {m['family']}, name := {_lean_str(m['name'])}\n          raw := [{', '.join(_li(x) for x in m['raw'])}]" + " }"
        for m in c["models"]
    )
    out = f"""import TtpArena
open TtpArena TtpArena.Generic

/-! Auto-generated by `ttp-arena certify`. Do not edit by hand: regenerate from the committed CSVs. -/

namespace Claims.{stem}

def claim : GClaim :=
  {{ candidate := {_lean_str(c['candidate'])}
    commitment := {_lean_str(c['commitment'])}
    domain := {_lean_str(c['domain'])}
    elements := [{', '.join(map(str, c['elements']))}]
    models :=
      [ {models} ] }}

/-- {'Hypothesis' if expect_clears else 'Negative result'}: {safe_doc(c['candidate'])} {'clears' if expect_clears else 'does NOT clear'} `{t['name']}`. -/
theorem {'clears_target' if expect_clears else 'rejected_by_target'} :
    claim.clears {tname} = {'true' if expect_clears else 'false'} := by decide
"""
    if lab is not None:
        out += f"""
def lab : GLab :=
  {{ candidate := {_lean_str(lab['candidate'])}
    source := {_lean_str(lab['source'])}
    phasePure := {'true' if lab['phasePure'] else 'false'}
    values := [{', '.join(_li(v) for v in lab['values'])}] }}

/-- The lab measurement {'confirms' if expect_lab else 'does NOT confirm'} the committed prediction. -/
theorem {'lab_confirms' if expect_lab else 'lab_does_not_confirm'} :
    lab.confirms claim {tname} = {'true' if expect_lab else 'false'} := by decide
"""
    return out + f"\nend Claims.{stem}\n"


_INT = r"\(?(-?\d+)\)?"


def _ints(s: str) -> list[int]:
    return [int(x) for x in re.findall(r"-?\d+", s)]


def parse_lean_claim(text: str) -> dict:
    def one(pattern: str, s: str = text):
        m = re.search(pattern, s)
        return m.group(1) if m else None

    claim_src = text.split("def lab", 1)[0]
    models_src = claim_src.split("models :=", 1)[1]
    fams = re.findall(r"\bfamily := (\d+)", models_src)
    names = re.findall(r'\bname := "((?:[^"\\]|\\.)*)"', models_src)
    raws = re.findall(r"\braw := \[(.*?)\]", models_src)
    claim = {
        "candidate": one(r'candidate := "((?:[^"\\]|\\.)*)"', claim_src),
        "commitment": one(r'commitment := "([0-9a-fA-F]*)"', claim_src),
        "domain": one(r'domain := "((?:[^"\\]|\\.)*)"', claim_src),
        "elements": _ints(one(r"elements := \[(.*?)\]", claim_src) or ""),
        "models": [{"family": int(f), "name": n, "raw": _ints(r)} for f, n, r in zip(fams, names, raws)],
    }
    out = {
        "claim": claim,
        "target": one(r"claim\.clears (\w+) = (?:true|false)"),
        "expect_clears": one(r"claim\.clears \w+ = (true|false)") == "true",
        "lab": None,
    }
    if "def lab" in text:
        lab_src = text.split("def lab", 1)[1]
        out["lab"] = {
            "candidate": one(r'candidate := "((?:[^"\\]|\\.)*)"', lab_src),
            "source": one(r'source := "((?:[^"\\]|\\.)*)"', lab_src),
            "phasePure": one(r"phasePure := (true|false)", lab_src) == "true",
            "values": _ints(one(r"values := \[(.*?)\]", lab_src) or ""),
        }
        out["expect_lab"] = one(r"lab\.confirms claim \w+ = (true|false)") == "true"
    return out


def generic_targets() -> list[dict]:
    from .target import builtin_targets, load_target

    return [t for t in (load_target(n) for n in builtin_targets()) if is_generic(t)]


def write_lean_targets(lean_root: Path | None = None) -> Path:
    from .certify import lean_template_dir

    root = Path(lean_root) if lean_root else lean_template_dir()
    path = root / "TtpArena" / "GenericTargets.lean"
    path.write_text(render_targets_file(generic_targets()), encoding="utf-8")
    return path


# ----------------------------------------------------------------------------- docs
def _cell(x) -> str:
    return "" if x is None else f"{x}"


def target_markdown(t: dict) -> str:
    """One section of docs/TARGETS.md, generated from the target JSON (never edited by hand)."""
    out = [f"## `{t['name']}` ({t['domain']})", "", " ".join(str(t.get("description", "")).split()), ""]
    out.append("Raw outputs committed per model: " + ", ".join(f"`{r}`" for r in t["raw"]) + ".")
    out.append("")
    derived = [q for q in t.get("quantities", []) if list(q["terms"]) != [q["name"]]]
    if derived:
        out.append("Derived in Lean: " + "; ".join(f"`{q['name']}`" + (f" — {q['why']}" if q.get("why") else "") for q in derived))
        out.append("")
    out += ["| model gate (every model) | quantity | min | max | why |", "|---|---|---|---|---|"]
    for g in t.get("gates", []):
        out.append(f"| {g.get('gate', g['quantity'])} | `{g['quantity']}` | {_cell(g.get('min'))} | {_cell(g.get('max'))} | {g.get('why', '')} |")
    for s in t.get("spreads", []):
        out.append(f"| models agree | `{s['quantity']}` spread | | {s['max']} | {s.get('why', '')} |")
    out.append("| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |")
    out.append(f"| forbidden elements | | | | {', '.join(t.get('forbidden_elements', []))} |")
    lab = t.get("lab_policy")
    if lab:
        out += ["", "| lab gate (confirmation) | min | max | near committed band | why |", "|---|---|---|---|---|"]
        for g in lab["gates"]:
            near = f"`{g['near_quantity']}` ± {g.get('tol', 0.0)}" if g.get("near_quantity") else ""
            out.append(f"| `{g['value']}` | {_cell(g.get('min'))} | {_cell(g.get('max'))} | {near} | {g.get('why', '')} |")
        out += ["", "A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data)."]
    return "\n".join(out) + "\n"


TARGETS_HEADER = """# Targets

Every target is versioned JSON in `ttp_arena/targets/`, hash-locked in `LOCK.json`, written before any
results and mirrored in Lean (`Targets.lean` for the battery, `GenericTargets.lean` for every other domain).
Thresholds change only by publishing a new version. The battery target is described in [TARGET.md](../TARGET.md).
This file is generated: `python -m ttp_arena.generic --docs docs/TARGETS.md`.
"""


def targets_markdown() -> str:
    return TARGETS_HEADER + "".join("\n" + target_markdown(t) for t in generic_targets())


if __name__ == "__main__":  # python -m ttp_arena.generic [--docs docs/TARGETS.md]  -> regenerate GenericTargets.lean
    import sys

    print(write_lean_targets())
    print(json.dumps([t["name"] for t in generic_targets()]))
    if "--docs" in sys.argv:
        Path(sys.argv[sys.argv.index("--docs") + 1]).write_text(targets_markdown(), encoding="utf-8")
