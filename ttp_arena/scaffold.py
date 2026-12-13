"""`ttp-arena new-domain NAME`: the harness that builds harnesses.

Writes a ready-to-publish plugin package. A community (thermoelectrics, solid electrolytes,
magnets, MOFs for carbon capture, ...) fills in its science; the core supplies the registry,
commit protocol, Lean checker, evidence ledger, leaderboards and maturity assessment.
"""

from __future__ import annotations

import json
from pathlib import Path

PYPROJECT = """[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[project]
name = "ttp-{name}"
version = "0.1.0"
description = "TTP Arena domain plugin: {title}"
requires-python = ">=3.11"
dependencies = ["ttp-arena>=0.2"]

[project.entry-points."ttp_arena.domains"]
{name} = "ttp_{pkg}:DOMAIN"

[tool.setuptools.package-data]
ttp_{pkg} = ["targets/*.json"]
"""

INIT = '''"""TTP Arena domain plugin: {title}.

Fill in every field: the stack audit (`ttp-arena stack --domain {name}`) and the maturity
assessment (`ttp-arena maturity --domain {name}`) read them.
"""

from pathlib import Path

import pandas as pd

from ttp_arena.domains import Domain, Observable, ReferenceData, Task
from ttp_arena.domains.common import results_dir, write_result


def run_bench(model, out_dir, cache_dir, device=None, **kw):
    """Compare the model with your reference data; write results/{name}/bench/<model>.csv/.json with 'metrics'."""
    raise NotImplementedError


def run_screen(model, out_dir, cache_dir, device=None, **kw):
    """Write results/{name}/screen/<model>.csv with columns candidate_id, model, ok, elements, is_control,
    and one column per raw output named in your target."""
    raise NotImplementedError


DOMAIN = Domain(
    name="{name}",
    title="{title}",
    purpose="TODO: the outcome that ultimately counts (Layer 1).",
    payoff="TODO: who benefits, and how.",
    tasks=[Task("generate", "TODO", "TODO", "TODO", "ttp-arena screen --domain {name}")],
    observables=[Observable("TODO_quantity", "unit", "model")],
    reference_data=[ReferenceData("TODO dataset", "experimental", "DOI or URL", "bench")],
    targets=["{pkg}_v1"],
    benchmark="TODO: the blind, independent test (your CASP).",
    models=["mace:medium-mpa-0", "orb:orb_v3_conservative_inf_mpa"],
    model_notes="TODO: why these architectures fit this domain.",
    actuation=["TODO work order"],
    lab_protocol="TODO: how a lab confirms a claim.",
    limitations=["TODO: what the models cannot tell us."],
    primary_metric="TODO.mae",
    status="community",
    run_bench=run_bench,
    run_screen=run_screen,
)
'''


def new_domain(name: str, out_dir: Path, title: str | None = None) -> Path:
    pkg = name.replace("-", "_")
    title = title or name.replace("-", " ").title()
    root = Path(out_dir) / f"ttp-{name}"
    (root / f"ttp_{pkg}" / "targets").mkdir(parents=True, exist_ok=True)
    (root / "pyproject.toml").write_text(PYPROJECT.format(name=name, pkg=pkg, title=title))
    (root / f"ttp_{pkg}" / "__init__.py").write_text(INIT.format(name=name, pkg=pkg, title=title))
    target = {
        "name": f"{name}-v1", "domain": name, "kind": "generic",
        "description": "TODO. Written before any results; never edited after release (publish -v2 instead).",
        "raw": ["TODO_quantity"],
        "gates": [{"gate": "TODO", "quantity": "TODO_quantity", "min": 0.0, "why": "TODO"}],
        "spreads": [{"quantity": "TODO_quantity", "max": 0.1}],
        "min_models": 2, "forbidden_elements": [],
        "lab_policy": {"values": ["TODO_measured"], "gates": [{"value": "TODO_measured", "near_quantity": "TODO_quantity", "tol": 0.1}]},
    }  # fmt: skip
    (root / f"ttp_{pkg}" / "targets" / f"{pkg}_v1.json").write_text(json.dumps(target, indent=2) + "\n")
    (root / "README.md").write_text(
        f"# ttp-{name}\n\nA [TTP Arena](https://github.com/Ehsan125/ttp-arena) domain plugin for {title}.\n\n"
        "```bash\npip install -e .\nttp-arena domains            # lists it\n"
        f"ttp-arena stack --domain {name}\nttp-arena maturity --domain {name}\n```\n\n"
        "To use the Lean checker, copy your target JSON into `ttp_arena/targets/` in a pull request to the\n"
        "core (targets become part of the shared, immutable registry) or render it locally with\n"
        "`ttp_arena.generic.render_target`.\n"
    )
    return root
