"""What a scientific domain must declare to plug into the TTP Arena harness.

A domain is the AlphaFold template made explicit (see docs/ARCHITECTURE.md):

    Purpose  →  Task taxonomy  →  Observability (the "PDB")  →  Targeting system (the "CASP")
             →  Models  →  Actuation  →  Verification  →  Governance  →  Distribution

The core (candidate registry, benchmarking, commit protocol, evidence ledger, Lean checker,
reproducibility, leaderboards) is shared; a domain supplies only its science: what it wants,
how the work splits into tasks, which data it is measured against, which targets judge it,
which models fit it and how a lab confirms it. Third parties can ship a domain as its own
package through the ``ttp_arena.domains`` entry-point group (``ttp-arena new-domain``).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Callable


@dataclass
class Task:
    """Layer 2, task taxonomy: one well-defined unit of work with an input, an output and a test."""

    id: str
    input: str
    output: str
    success: str
    command: str
    automated: bool = True


@dataclass
class Observable:
    """Layer 3, observability: a measured or computed quantity and where it comes from."""

    name: str
    unit: str
    source: str  # model | dft | lab | evidence
    description: str = ""


@dataclass
class ReferenceData:
    """A dataset the domain is measured against (AlphaFold's PDB analogue)."""

    name: str
    kind: str  # experimental | dft | literature
    source: str  # URL / DOI / citation
    used_for: str
    needs_key: bool = False


@dataclass
class Domain:
    name: str
    title: str
    purpose: str  # Layer 1: the outcome that ultimately counts
    payoff: str  # Layer 1: why anyone should care
    tasks: list[Task]
    observables: list[Observable]
    reference_data: list[ReferenceData]
    targets: list[str]  # Layer 4: built-in target names
    benchmark: str  # Layer 4: the blind/independent test (AlphaFold's CASP analogue)
    models: list[str]  # Layer 5: default committee
    model_notes: str  # why these architectures fit this domain
    actuation: list[str]  # Layer 6: work orders this domain can emit
    lab_protocol: str  # Layer 6/7: how a lab confirms a claim
    limitations: list[str]  # the antithesis: what the models cannot tell us (yet)
    coverage_needs: list[str] = field(default_factory=list)  # tags a registered benchmark with results must cover for L1
    primary_metric: str = ""  # bench metric used by the leaderboard (lower is better unless prefixed '-')
    status: str = "new"  # first-application | new | community
    benchmarks: list[str] = field(default_factory=list)  # registered benchmarks that score this domain
    run_bench: Callable | None = field(default=None, repr=False)
    run_screen: Callable | None = field(default=None, repr=False)
    recheck: Callable | None = field(default=None, repr=False)  # extra Python re-derivations for a claim row
    reproduce: Callable | None = field(default=None, repr=False)  # (model, candidate, csvs, inputs file, device) -> verdict

    def summary(self) -> dict:
        d = asdict(self)
        for k in ("run_bench", "run_screen", "recheck", "reproduce"):
            d.pop(k, None)
        d["implements"] = {
            "bench": self.run_bench is not None,
            "screen": self.run_screen is not None,
            "recheck": self.recheck is not None,
            "reproduce": self.reproduce is not None or self.name == "battery",
        }
        return d
