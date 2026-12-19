"""Time to property (TtP), operationalized.

For one candidate and one property,

    TtP_X = t(first evidence of class X that VERIFIES the registered prediction) − t(registration)

* t(registration): ``created_utc`` of the hash commitment that contains the prediction. The hash must be
  public (a push, an issue) for others to rely on that time; the commitment file in the git history is the proof.
* verification (X):
    computational   a `reproduction` record with verdict REPRODUCED by someone who is NOT a maintainer
    dft             a `dft` record (class B) whose ``payload.certificate`` is a Lean certificate, built from the
                    DFT numbers, that names THIS candidate and commitment and clears the registered target
    laboratory      an `experimental` / `lab_record` (class C) whose ``payload.certificate`` is a Lean certificate
                    with the lab report inside, for THIS candidate and commitment, that passes the target's lab policy
  Since v0.5.0 a ``confirms`` flag is never taken on trust: the certificate is re-checked with the independent
  Python rules, its SHA-256 must match the one the ledger record stored, and a record without one does not count.
* a maintainer's own re-run is reported separately as ``self_rerun``. It never counts as TtP.
* evidence dated before the registration is refused: it cannot verify a prediction that did not exist.
* no evidence → ``None`` (open), never zero and never an estimate.

`acceleration factor` AF = TtP(baseline) / TtP(arena), as in the self-driving-lab literature (Adesiji et al.,
Digital Discovery 5, 14 (2026)), is only defined when both workflows reached the SAME class of evidence.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

STAGES = ("computational", "dft", "laboratory")


def parse_time(s: str) -> dt.datetime:
    for fmt in ("%Y%m%dT%H%M%SZ", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return dt.datetime.strptime(s, fmt).replace(tzinfo=dt.timezone.utc)
        except ValueError:
            continue
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def certificate_check(record: dict, root: Path = Path("."), commitment: str | None = None) -> dict:
    """Re-check the certificate a dft / lab record points to. ``ok`` only if every link holds."""
    from .certify import check_lean_file
    from .ledger import sha256_file

    rel = (record.get("payload") or {}).get("certificate")
    if not rel:
        return {"ok": False, "why": "no certificate"}
    f = Path(root) / rel
    if not f.exists():
        return {"ok": False, "why": f"certificate {rel} not found"}
    if (record.get("files") or {}).get(f.name) != sha256_file(f):
        return {"ok": False, "why": "certificate differs from the file the ledger record hashed"}
    if commitment and commitment not in f.read_text(encoding="utf-8"):
        return {"ok": False, "why": "certificate does not name the registered commitment"}
    try:
        c = check_lean_file(f)
    except Exception as exc:
        return {"ok": False, "why": f"certificate unreadable: {exc}"[:200]}
    if c.get("candidate") != record.get("candidate") or not c.get("agrees"):
        return {"ok": False, "why": "certificate is for another candidate or its verdict does not re-check"}
    if record["kind"] == "dft":
        return {"ok": bool(c.get("clears")), "why": "" if c.get("clears") else "DFT numbers do not clear the target"}
    return {"ok": c.get("lab_confirms") is True, "why": "" if c.get("lab_confirms") else "lab report does not pass the lab policy"}


def stage_of(record: dict, maintainers: set[str], root: Path = Path("."), commitment: str | None = None) -> str | None:
    p = record.get("payload", {})
    who = (record.get("contributor") or "").lower()
    if record["kind"] == "reproduction" and p.get("verdict") == "REPRODUCED":
        return "self_rerun" if (not who or who in maintainers) else "computational"
    stage = {"dft": "dft", "experimental": "laboratory", "lab_record": "laboratory"}.get(record["kind"])
    if stage and record.get("source") and certificate_check(record, root, commitment)["ok"]:
        return stage
    return None


def candidate_ttp(candidate: str, registered_utc: str, records: list[dict], maintainers: set[str], root: Path = Path("."), commitment: str | None = None) -> dict:
    t0 = parse_time(registered_utc)
    out: dict = {"candidate": candidate, "registered_utc": registered_utc, "self_rerun_hours": None, **{f"ttp_{s}_hours": None for s in STAGES}}
    for r in sorted((r for r in records if r["candidate"] == candidate), key=lambda r: r["time_utc"]):
        stage = stage_of(r, maintainers, root, commitment)
        hours = (parse_time(r["time_utc"]) - t0).total_seconds() / 3600
        if stage is None or hours < 0:
            continue
        key = "self_rerun_hours" if stage == "self_rerun" else f"ttp_{stage}_hours"
        if out[key] is None:
            out[key] = round(hours, 4)
    return out


def acceleration_factor(baseline_hours: float | None, arena_hours: float | None) -> float | None:
    return None if not baseline_hours or not arena_hours else baseline_hours / arena_hours


def stage_costs(run: dict) -> dict:
    """Measured wall time and GPU energy per stage of one pipeline run, and what verification adds to screening."""
    t = {"generate_and_screen": 0.0, "calibrate": 0.0, "verify": 0.0, "reproduce": 0.0}
    for s in run["steps"]:
        t[{"screen": "generate_and_screen", "bench": "calibrate", "reproduce": "reproduce"}.get(s["stage"], "verify")] += s["seconds"]
    e = run.get("energy_by_model_kwh") or {}
    total = sum(e.values()) if e and all(v is not None for v in e.values()) else None  # unmeasured is not zero, and never a partial sum
    n_pass = run.get("n_passing") or 0
    screening = t["generate_and_screen"]
    return {"hours": {k: round(v / 3600, 4) for k, v in t.items()}, "screen_kwh": total,
            "verification_overhead_fraction": round(t["verify"] / screening, 5) if screening else None,
            "kwh_per_surviving_candidate": total / n_pass if total is not None and n_pass else None}  # fmt: skip


def report(root: Path = Path(".")) -> list[dict]:
    """TtP of every candidate that cleared its target in a recorded run."""
    from .evidence import maintainers
    from .ledger import DEFAULT_LEDGER, read

    root = Path(root)
    recs, m = read(root / DEFAULT_LEDGER), maintainers(root)
    out = []
    for f in sorted((root / "results").glob("**/screen/run.json")):
        run = json.loads(f.read_text())
        for c in run.get("certificates", []):
            out.append({"domain": run["domain"], "target": run["target"], **candidate_ttp(c["candidate"], run["registered_utc"], recs, m, root, run.get("commitment"))})
    return out


def markdown(root: Path = Path(".")) -> str:
    root = Path(root)
    h = lambda x: "open" if x is None else f"{x:.2f} h"  # noqa: E731
    lines = ["# Time to property: measured", "", "Generated by `ttp-arena ttp --write docs/TTP_REPORT.md`. Definitions: [TTP.md](TTP.md).", "",
             "`open` = no qualifying evidence yet. A maintainer's own re-run is shown for transparency and is **not** TtP-Computational.", ""]  # fmt: skip
    rows = report(root)
    if rows:
        lines += ["| domain | candidate | registered (UTC) | self re-run | TtP-Computational | TtP-DFT | TtP-Laboratory |", "|---|---|---|---|---|---|---|"]
        lines += [f"| {r['domain']} | `{r['candidate']}` | {r['registered_utc']} | {h(r['self_rerun_hours'])} | {h(r['ttp_computational_hours'])} | "
                  f"{h(r['ttp_dft_hours'])} | {h(r['ttp_laboratory_hours'])} |" for r in rows]  # fmt: skip
    else:
        lines.append("No candidate has cleared a target in a recorded run.")
    lines += ["", "## Cost of every recorded run", "",
              "Measured on one RTX 4090. *Verification* = committee, commitment, Lean certificates and work orders.", "",
              "| domain | models | candidates | pass | screen (h) | calibrate (h) | verify (h) | self re-run (h) | verification / screening | screen energy (kWh) | kWh per survivor |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]  # fmt: skip
    for f in sorted((root / "results").glob("**/screen/run.json")):
        run = json.loads(f.read_text())
        c = stage_costs(run)
        hh, e = c["hours"], c["screen_kwh"]
        lines.append(f"| {run['domain']} | {len(run['models'])} | {run.get('n_candidates')} | {run.get('n_passing')} | {hh['generate_and_screen']:.3f} | {hh['calibrate']:.3f} | "
                     f"{hh['verify']:.3f} | {hh['reproduce']:.3f} | {100 * (c['verification_overhead_fraction'] or 0):.1f} % | {'not measured' if e is None else f'{e:.3f}'} | "
                     f"{'' if c['kwh_per_surviving_candidate'] is None else format(c['kwh_per_surviving_candidate'], '.3f')} |")  # fmt: skip
    return "\n".join(lines) + "\n"
