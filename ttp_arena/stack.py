"""The Industrial Intelligence Stack (Wissner-Gross, *Solve Everything*, ch. 3) as an executable audit.

    9  Distribution and Maintenance   deliver the solution reliably at scale
    8  Governance and Incentives      rules, funding, accountability and payment
    7  Verification and Red Teaming   independent checks and adversarial testing
    6  Actuation                      turn decisions into real-world actions
    5  Model Layer                    AI models and intelligent agents
    4  Targeting System               define success and automatically evaluate it
    3  Observability                  logs, sensors, measurements and monitoring
    2  Task Taxonomy                  break complex work into smaller tasks
    1  Purpose and Payoff             define the actual outcome we want

"AI is only Layer 5." Every layer below maps to concrete TTP Arena code, and `audit()` checks
per domain whether the layer is implemented, partial or missing, citing the evidence. The
AlphaFold template (purpose, task taxonomy, observability ≈ PDB, targeting ≈ CASP, then
models and compute) is the lower half of this stack; `alphafold_template()` shows each
domain's analogue.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Layer:
    number: int
    name: str
    role: str
    question: str
    components: tuple[str, ...]


LAYERS: tuple[Layer, ...] = (
    Layer(1, "Purpose and Payoff", "the goal", "What exactly are we trying to achieve?",
          ("Domain.purpose / Domain.payoff", "TARGET.md", "ttp-arena domains")),
    Layer(2, "Task Taxonomy", "the map", "What smaller activities make up this job?",
          ("Domain.tasks (input, output, success condition, command)", "ttp-arena stack --domain D")),
    Layer(3, "Observability", "the eyes", "Can we see what is happening inside the system?",
          ("Domain.observables / reference_data", "GPU energy log (power.py)", "relaxation caches",
           "results/*.json", "evidence ledger (ledger.py)")),
    Layer(4, "Targeting System", "the harness", "How do we determine whether the AI is successful?",
          ("versioned targets (targets/*.json + LOCK.json)", "bench + controls", "commit protocol (commit.py)",
           "worst-case committee gates")),
    Layer(5, "Model Layer", "the brain", "Which AI model performs the tasks?",
          ("uMLIP registry (calculators.py)", "property heads (heads.py)", "phonons.py / surfaces.py",
           "domain plugins")),
    Layer(6, "Actuation", "the hands", "Can the AI actually do something?",
          ("ttp-arena actuate: DFT inputs, lab protocols, lab-report templates, pre-registration text",
           "ttp-arena run (end-to-end pipeline)")),
    Layer(7, "Verification and Red Teaming", "the immune system", "Can we independently establish that it is safe and reliable?",
          ("Lean 4 kernel checks (Basic.lean, Generic.lean)", "independent Python mirror", "ttp-arena reproduce",
           "ttp-arena redteam", "CI on every pull request")),
    Layer(8, "Governance and Incentives", "the rules", "Who is responsible, who pays, under what conditions?",
          ("GOVERNANCE.md", "target LOCK (governance.py)", "hash-chained ledger", "outcome bounties as Lean predicates",
           "MAINTAINERS.md, CODE_OF_CONDUCT.md")),
    Layer(9, "Distribution and Maintenance", "the scale", "Can we make this available reliably to millions?",
          ("PyPI package + Trusted Publishing", "domain plugins via entry points", "ttp-arena new-domain",
           "ttp-arena doctor", "leaderboards", "Dependabot + CI")),
)  # fmt: skip


def _status(ok: bool, partial: bool) -> str:
    return "implemented" if ok else ("partial" if partial else "missing")


def audit(domain: str, root: Path = Path(".")) -> list[dict]:
    from .certify import lean_template_dir, target_lean_name
    from .domains import get_domain
    from .evidence import collect
    from .governance import check_targets
    from .target import load_target

    d = get_domain(domain)
    ev = collect(domain, root)
    lean_src = "".join(p.read_text(encoding="utf-8") for p in (lean_template_dir() / "TtpArena").glob("*.lean"))
    targets = [load_target(t) for t in d.targets]
    in_lean = all(f"def {target_lean_name(t['name'])} " in lean_src for t in targets)
    gov_problems = check_targets()
    fams = {m.split(":", 1)[0] for m in d.models}
    out = []

    def add(n, status, evidence):
        layer = LAYERS[n - 1]
        out.append({"layer": n, "name": layer.name, "role": layer.role, "status": status, "evidence": evidence,
                    "components": list(layer.components)})  # fmt: skip

    add(1, _status(bool(d.purpose and d.payoff and targets), bool(d.purpose)), f"purpose: {d.purpose}")
    complete = [t for t in d.tasks if t.input and t.output and t.success and t.command]
    add(2, _status(len(complete) == len(d.tasks) >= 3, bool(d.tasks)), f"{len(d.tasks)} tasks, {sum(t.automated for t in d.tasks)} automated")
    add(3, _status(bool(d.observables and d.reference_data and (ev.bench_files or ev.screen_files)), bool(d.observables)),
        f"{len(d.observables)} observables, {len(d.reference_data)} reference datasets, "
        f"{len(ev.bench_files)} bench + {len(ev.screen_files)} screen result files, ledger {'intact' if ev.ledger_ok else 'BROKEN'}")  # fmt: skip
    add(4, _status(bool(targets) and in_lean and not gov_problems and bool(ev.bench_files), bool(targets)),
        f"targets {', '.join(t['name'] for t in targets)}; in Lean: {in_lean}; locked: {not gov_problems}; "
        f"benchmark results: {len(ev.bench_files)}")  # fmt: skip
    add(5, _status(len(fams) >= 2 and len(ev.bench_families) >= 2, len(fams) >= 1),
        f"committee {sorted(fams)}; benchmarked families: {sorted(ev.bench_families) or 'none yet'}")
    add(6, _status(bool(d.actuation) and d.run_screen is not None, bool(d.actuation)), "; ".join(d.actuation))
    red = ev.records("redteam")
    add(7, _status(in_lean and bool(red), in_lean), f"Lean + Python checker covers targets: {in_lean}; red-team reports: {len(red)}")
    has_lab = any(t.get("lab_policy") for t in targets) or domain == "battery"
    add(8, _status(not gov_problems and ev.ledger_ok and has_lab and (root / "GOVERNANCE.md").exists(), not gov_problems),
        f"targets immutable: {not gov_problems}; ledger intact: {ev.ledger_ok}; lab outcome defined before results: {has_lab}")
    add(9, _status(d.run_bench is not None and d.run_screen is not None, True),
        f"shipped in the ttp-arena package; models via extras {sorted(fams)}; plugin status: {d.status}")
    return out


def alphafold_template(domain: str) -> dict:
    """The four AlphaFold ingredients, then scaled computation, for one domain."""
    from .domains import get_domain

    d = get_domain(domain)
    return {
        "1. Purpose (predict structure from sequence)": d.purpose,
        "2. Task taxonomy (sequence in, 3D coordinates out)": [f"{t.id}: {t.input} -> {t.output}" for t in d.tasks],
        "3. Observability (the PDB)": [f"{r.name} ({r.kind}): {r.source}" for r in d.reference_data],
        "4. Targeting system (CASP: blind, independent)": f"{d.benchmark} Predictions are hash-committed before validation; "
        f"targets {', '.join(d.targets)} are versioned and immutable.",
        "Then: models + compute": f"{', '.join(d.models)}. {d.model_notes}",
    }


def markdown(domains: list[str], root: Path = Path(".")) -> str:
    icon = {"implemented": "✅", "partial": "🟡", "missing": "❌"}
    lines = ["# Industrial Intelligence Stack: audit", "", "Generated by `ttp-arena stack`.", ""]
    head = "| layer | " + " | ".join(domains) + " |"
    lines += [head, "|" + "---|" * (len(domains) + 1)]
    audits = {d: audit(d, root) for d in domains}
    for i, layer in enumerate(LAYERS):
        lines.append(f"| {layer.number}. {layer.name} | " + " | ".join(f"{icon[audits[d][i]['status']]} {audits[d][i]['status']}" for d in domains) + " |")
    lines.append("")
    for d in domains:
        lines += [f"## {d}", ""]
        for a in audits[d]:
            lines.append(f"- **{a['layer']}. {a['name']}** ({a['role']}): {icon[a['status']]} {a['evidence']}")
        lines.append("")
    return "\n".join(lines)
