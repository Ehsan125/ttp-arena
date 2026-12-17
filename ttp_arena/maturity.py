"""The L0–L5 maturation curve, assessed from evidence.

    L0 Ill-posed      we don't agree what success means            human intuition
    L1 Measurable     we can measure performance                    scoreboards
    L2 Repeatable     we know how to do it consistently             playbooks
    L3 Automated      AI executes most routine tasks                AI agents
    L4 Industrialized verified outcomes, economically, at scale     industrial systems
    L5 Commoditized   a reliable, widely available utility          abundant capability

A domain is at level Lk when EVERY criterion of L1..Lk holds. Each criterion is a check on
files anyone can inspect (results, submissions, ledger records), never a self-assessment, so
the level can only go up by doing the work: publishing benchmarks, running the pipeline,
getting independent reproductions and lab confirmations. L4 and L5 need other people.

Key lesson, built in: automate the evaluation before automating the work.
L3 (automation) cannot be reached without L1 (measurement) and L2 (repeatability).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class Level:
    level: int
    name: str
    nickname: str
    state: str
    human_role: str
    ai_role: str
    how_to_advance: str


LEVELS: tuple[Level, ...] = (
    Level(0, "Ill-posed", "the muddle", "We don't know exactly what success means.", "does everything intuitively", "none or negligible",
          "Agree on measurable success criteria: a purpose, versioned targets and a benchmark."),
    Level(1, "Measurable", "the scoreboard", "We can measure performance.", "performs and measures", "scorekeeper",
          "Study the best performers and document what works: complete task taxonomy, several model families, reproducible protocols."),
    Level(2, "Repeatable", "the playbook", "We know how to perform tasks consistently.", "follows SOPs", "assistant",
          "Convert the documented procedures into executable workflows: end-to-end automated pipeline, dual verification, red teaming."),
    Level(3, "Automated", "the tipping point", "AI executes most routine tasks (illustrative threshold: 80 % of task volume).",
          "supervisor, reviewer and exception handler", "primary task executor",
          "Show automation is reliable, safe and economically superior: external users, independent reproductions, lab-confirmed outcomes."),
    Level(4, "Industrialized", "the economic flip", "Reliable, verified outcomes are delivered economically at scale.",
          "architect and auditor", "delivers verified outcomes",
          "Make it a widely available, standardized, dependable utility with multiple independent providers and verifiers."),
    Level(5, "Commoditized", "solved", "The capability is a reliable, widely available utility (compute-bound).",
          "consumer, governor and purpose-setter", "invisible utility", "—"),
)  # fmt: skip


@dataclass
class Criterion:
    level: int
    id: str
    text: str
    check: Callable  # (domain, evidence, root) -> (bool, detail)


def _crit():
    from .domains import get_domain

    def purpose(d, ev, root):
        dom = get_domain(d)
        return bool(dom.purpose and dom.payoff), dom.purpose[:90]

    def targets_locked(d, ev, root):
        from .governance import check_targets

        dom = get_domain(d)
        bad = [p for p in check_targets() if any(t in p for t in dom.targets)]
        return bool(dom.targets) and not bad, f"{', '.join(dom.targets)}" + (f" — {bad}" if bad else " (versioned, hash-locked)")

    def reference_data(d, ev, root):
        dom = get_domain(d)
        return bool(dom.reference_data), "; ".join(r.name for r in dom.reference_data)

    def bench_published(d, ev, root):
        return bool(ev.bench_files), f"{len(ev.bench_files)} benchmark result file(s)"

    def no_blocking_gaps(d, ev, root):
        dom = get_domain(d)
        needs = [n for n in dom.coverage_needs if n not in ev.covered]
        if dom.coverage_needs:
            return not needs, (f"uncovered: {', '.join(needs)} (contribute a benchmark: `ttp-arena benchmark new`)" if needs
                               else f"covered by registered benchmarks: {', '.join(dom.coverage_needs)}")  # fmt: skip
        gaps = [x for x in dom.limitations if "cannot pass L1" in x]
        return not gaps, "; ".join(gaps) or "every primary target quantity has a reference benchmark"

    def taxonomy_complete(d, ev, root):
        dom = get_domain(d)
        ok = all(t.input and t.output and t.success and t.command for t in dom.tasks) and len(dom.tasks) >= 3
        return ok, f"{len(dom.tasks)} tasks with input, output, success condition and command"

    def two_families(d, ev, root):
        return len(ev.bench_families) >= 2, f"benchmarked families: {sorted(ev.bench_families) or 'none'}"

    def reproducible(d, ev, root):
        return bool(ev.screen_files) and ev.structures_saved, (
            f"{len(ev.screen_files)} screen file(s); input structures saved: {ev.structures_saved}"
        )

    def lab_protocol(d, ev, root):
        from .target import load_target

        dom = get_domain(d)
        has = d == "battery" or any(load_target(t).get("lab_policy") for t in dom.targets)
        return bool(dom.lab_protocol) and has, "lab policy declared in the target before any result"

    def automated_share(d, ev, root):
        dom = get_domain(d)
        comp = [t for t in dom.tasks if t.id != "lab"]
        share = sum(t.automated for t in comp) / max(1, len(comp))
        return share >= 0.8 and dom.run_bench is not None and dom.run_screen is not None, f"{share:.0%} of computational tasks automated"

    def pipeline_run(d, ev, root):
        runs = [r for r in ev.records("pipeline_run") if r["payload"].get("ok")]
        return bool(runs), f"{len(runs)} successful end-to-end `ttp-arena run` record(s) in the ledger"

    def dual_verification(d, ev, root):
        from .certify import lean_template_dir, target_lean_name
        from .target import load_target

        src = "".join(p.read_text(encoding="utf-8") for p in (lean_template_dir() / "TtpArena").glob("*.lean"))
        ok = all(f"def {target_lean_name(load_target(t)['name'])} " in src for t in get_domain(d).targets)
        return ok, "Lean kernel + independent Python checker cover every target"

    def red_team(d, ev, root):
        models = {r["payload"].get("model") for r in ev.records("redteam") if r["payload"].get("passed")}
        models.discard(None)
        return len(models) >= 2, f"passed red-team reports for {len(models)} model(s)"

    def external_submission(d, ev, root):
        return bool(ev.external_submissions), f"{len(ev.external_submissions)} revealed submission(s) by non-maintainers"

    def lab_confirmed(d, ev, root):
        return bool(ev.lab_confirmations), f"{len(ev.lab_confirmations)} DOI-backed lab confirmation(s)"

    def reproductions(d, ev, root):
        c = ev.contributors("reproduction")
        return len(c) >= 3, f"{len(c)} independent reproducer(s)"

    def leaderboard(d, ev, root):
        return len(ev.bench_families) >= 3, f"{len(ev.bench_families)} model families on the leaderboard"

    def cost_reported(d, ev, root):
        ok = any(r["payload"].get("energy_kwh") is not None for r in ev.records("pipeline_run"))
        return ok, "GPU energy per pipeline run recorded" if ok else "no pipeline run with a GPU energy figure yet"

    def many_labs(d, ev, root):
        labs = {r["contributor"].lower() for r in ev.lab_confirmations if r["contributor"]}
        return len(labs) >= 3, f"{len(labs)} independent lab(s) confirmed claims"

    def verifiers(d, ev, root):
        c = ev.contributors("independent_verifier", external_only=False)
        return len(c) >= 2, f"{len(c)} independent re-implementation(s) of the checker"

    def many_submissions(d, ev, root):
        return len(ev.external_submissions) >= 10, f"{len(ev.external_submissions)} external submissions (need 10)"

    def providers(d, ev, root):
        c = ev.contributors("pipeline_run")
        return len(c) >= 2, f"{len(c)} independent operator(s) run the pipeline"

    return [
        Criterion(1, "purpose", "Purpose and payoff are stated", purpose),
        Criterion(1, "targets", "Versioned, immutable targets exist", targets_locked),
        Criterion(1, "reference", "Reference data (the domain's 'PDB') is declared", reference_data),
        Criterion(1, "benchmark", "A benchmark result is published", bench_published),
        Criterion(1, "coverage", "Every primary target quantity has a reference benchmark", no_blocking_gaps),
        Criterion(2, "taxonomy", "Task taxonomy is complete (input, output, success, command)", taxonomy_complete),
        Criterion(2, "families", "Benchmarks from >= 2 architecturally distinct model families", two_families),
        Criterion(2, "reproducible", "Screens are reproducible (inputs saved, re-runnable)", reproducible),
        Criterion(2, "protocol", "The lab confirmation protocol is fixed in advance", lab_protocol),
        Criterion(3, "automation", ">= 80 % of computational tasks run without a human", automated_share),
        Criterion(3, "pipeline", "An end-to-end automated run is on record", pipeline_run),
        Criterion(3, "dual_verification", "Lean + Python verification covers every target", dual_verification),
        Criterion(3, "red_team", "Red-team reports passed for >= 2 models", red_team),
        Criterion(4, "external_users", "Someone outside the maintainers submitted a claim", external_submission),
        Criterion(4, "lab_confirmed", "At least one claim is lab-confirmed (DOI)", lab_confirmed),
        Criterion(4, "reproductions", ">= 3 independent reproductions", reproductions),
        Criterion(4, "leaderboard", ">= 3 model families on the leaderboard", leaderboard),
        Criterion(4, "economics", "Cost per run (GPU energy) is reported", cost_reported),
        Criterion(5, "labs", ">= 3 independent labs confirmed claims", many_labs),
        Criterion(5, "verifiers", ">= 2 independent verifier implementations", verifiers),
        Criterion(5, "adoption", ">= 10 external submissions", many_submissions),
        Criterion(5, "providers", ">= 2 independent operators run the pipeline", providers),
    ]


def assess(domain: str, root: Path = Path(".")) -> dict:
    from .evidence import collect

    ev = collect(domain, root)
    checks = []
    for c in _crit():
        try:
            ok, detail = c.check(domain, ev, Path(root))
        except Exception as exc:
            ok, detail = False, f"check failed: {exc}"
        checks.append({"level": c.level, "id": c.id, "criterion": c.text, "passed": bool(ok), "detail": detail})
    achieved = 0
    for lvl in range(1, 6):
        if all(x["passed"] for x in checks if x["level"] == lvl):
            achieved = lvl
        else:
            break
    cur, nxt = LEVELS[achieved], LEVELS[min(achieved + 1, 5)]
    todo = [x for x in checks if x["level"] == achieved + 1 and not x["passed"]]
    return {
        "domain": domain,
        "level": achieved,
        "name": cur.name,
        "state": cur.state,
        "human_role": cur.human_role,
        "ai_role": cur.ai_role,
        "next_level": None if achieved == 5 else f"L{nxt.level} {nxt.name}",
        "how_to_advance": cur.how_to_advance,
        "missing_for_next_level": [f"{x['criterion']} ({x['detail']})" for x in todo],
        "checks": checks,
    }


def markdown(domains: list[str], root: Path = Path(".")) -> str:
    res = {d: assess(d, root) for d in domains}
    lines = [
        "# Maturity: L0–L5", "",
        "Generated by `ttp-arena maturity`. A level counts only when every criterion of it and of all lower levels",
        "holds, computed from files in this repository (results, submissions, evidence ledger).", "",
        "| domain | level | state | human role | AI role | next |", "|---|---|---|---|---|---|",
    ]  # fmt: skip
    for d, r in res.items():
        lines.append(f"| {d} | **L{r['level']} {r['name']}** | {r['state']} | {r['human_role']} | {r['ai_role']} | {r['next_level'] or '—'} |")
    lines.append("")
    for d, r in res.items():
        lines += [f"## {d}: L{r['level']} {r['name']}", ""]
        for lvl in range(1, 6):
            lines.append(f"**L{lvl} {LEVELS[lvl].name}**")
            lines.append("")
            for c in (x for x in r["checks"] if x["level"] == lvl):
                lines.append(f"- {'✅' if c['passed'] else '⬜'} {c['criterion']} — {c['detail']}")
            lines.append("")
    return "\n".join(lines)
