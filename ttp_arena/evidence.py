"""What has actually happened in this repository, per domain: the facts the stack audit and the
maturity assessment are computed from. Nothing here is self-declared; every item points at a
file (results, submissions, ledger records) that anyone can inspect.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .ledger import DEFAULT_LEDGER, read, verify_chain


def maintainers(root: Path) -> set[str]:
    f = Path(root) / "MAINTAINERS.md"
    if not f.exists():
        return set()
    text = f.read_text(encoding="utf-8")
    return {h.lower() for h in re.findall(r"github\.com/([A-Za-z0-9-]+)", text)} | {
        h.lower() for h in re.findall(r"(?<![\w`])@([A-Za-z0-9-]{2,39})\b", text)
    }


@dataclass
class DomainEvidence:
    domain: str
    bench_files: list[Path] = field(default_factory=list)
    bench_families: set[str] = field(default_factory=set)
    covered: set[str] = field(default_factory=set)  # coverage tags of registered benchmarks with results
    screen_files: list[Path] = field(default_factory=list)
    structures_saved: bool = False
    submissions: list[dict] = field(default_factory=list)
    ledger: list[dict] = field(default_factory=list)
    ledger_ok: bool = True
    maintainers: set[str] = field(default_factory=set)

    def records(self, *kinds: str) -> list[dict]:
        return [r for r in self.ledger if r["kind"] in kinds]

    @property
    def external_submissions(self) -> list[dict]:
        return [s for s in self.submissions if s.get("author_github", "").lower() not in self.maintainers and s.get("revealed")]

    @property
    def lab_confirmations(self) -> list[dict]:
        return [r for r in self.records("experimental", "lab_record") if r["payload"].get("confirms") is True and r["source"]]

    def contributors(self, *kinds: str, external_only: bool = True) -> set[str]:
        c = {r["contributor"].lower() for r in self.records(*kinds) if r["contributor"]}
        return c - self.maintainers if external_only else c


def collect(domain: str, root: Path = Path("."), ledger: Path | None = None) -> DomainEvidence:
    from .calculators import parse_spec
    from .domains import domain_of_target
    from .target import load_target

    root = Path(root)
    ev = DomainEvidence(domain=domain, maintainers=maintainers(root))
    res = root / "results"
    bench_dir, screen_dir = (res / "bench", res / "screen") if domain == "battery" else (res / domain / "bench", res / domain / "screen")
    ev.bench_files = sorted(bench_dir.glob("*.json"))
    for f in ev.bench_files:
        try:
            meta = json.loads(f.read_text())
            if meta.get("metrics"):
                ev.bench_families.add(parse_spec(meta["model"])[0])
        except Exception:
            continue
    try:  # registered benchmarks (ttp_arena/benchmark_data/) of this domain count too, and declare coverage tags
        from .benchmarks import benchmark_dirs
        from .benchmarks import load as load_benchmark

        for d in benchmark_dirs().values():
            b = load_benchmark(d)
            files = sorted((root / "results" / "benchmarks" / b["name"]).glob("*.json"))
            if b["domain"] == domain or domain in b.get("also_domains", []):
                for f in files:
                    meta = json.loads(f.read_text())
                    if meta.get("metrics", {}).get("n"):
                        ev.bench_files.append(f)
                        ev.bench_families.add(parse_spec(meta["model"])[0])
            if files:
                ev.covered.update(b.get("covers", []) if b["domain"] == domain or domain in b.get("also_domains", []) else [])
    except Exception:
        pass
    ev.screen_files = sorted(p for p in screen_dir.glob("*.csv") if p.name != "committee.csv")
    ev.structures_saved = any((screen_dir / "structures").glob("*.json")) if (screen_dir / "structures").exists() else False
    for sj in sorted((root / "submissions").glob("*/submission.json")):
        try:
            s = json.loads(sj.read_text())
            if domain_of_target(load_target(s.get("target"))) == domain:
                s["revealed"] = (sj.parent / "reveal.json").exists()
                s["folder"] = sj.parent.name
                ev.submissions.append(s)
        except BaseException:
            continue
    lf = Path(ledger) if ledger else root / DEFAULT_LEDGER
    ev.ledger_ok, _ = verify_chain(lf)
    ev.ledger = [r for r in read(lf) if r["domain"] in (domain, "*")]
    return ev
