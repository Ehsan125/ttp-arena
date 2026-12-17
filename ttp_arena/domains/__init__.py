"""Domain plugins: the science that sits on top of the shared TTP Arena core.

Built in: battery (first application), superconductor, semiconductor, catalyst, capacitor, fuel_cell, insulator,
and since v0.4.0 thermoelectric, photovoltaic, magnetic, piezoelectric, ferroelectric, mof, hea, two_d.
Anyone can add a domain without touching this repository: publish a package that exposes a
``Domain`` object under the ``ttp_arena.domains`` entry-point group, e.g. in pyproject.toml

    [project.entry-points."ttp_arena.domains"]
    solid_electrolyte = "ttp_solid_electrolyte:DOMAIN"

and ``ttp-arena domains`` lists it. ``ttp-arena new-domain NAME`` writes the skeleton.
"""

from __future__ import annotations

from importlib import import_module

from .base import Domain, Observable, ReferenceData, Task

BUILTIN = ["battery", "superconductor", "semiconductor", "catalyst", "capacitor", "fuel_cell", "insulator",
           "thermoelectric", "photovoltaic", "magnetic", "piezoelectric", "ferroelectric", "mof", "hea", "two_d"]  # fmt: skip

__all__ = ["Domain", "Observable", "ReferenceData", "Task", "BUILTIN", "all_domains", "get_domain", "domain_of_target"]


def _entry_point_domains() -> dict[str, Domain]:
    out: dict[str, Domain] = {}
    try:
        from importlib.metadata import entry_points

        for ep in entry_points(group="ttp_arena.domains"):
            try:
                d = ep.load()
                if isinstance(d, Domain):
                    out[d.name] = d
            except Exception:  # a broken third-party plugin must not break the core
                continue
    except Exception:
        pass
    return out


def all_domains() -> dict[str, Domain]:
    out = {name: import_module(f"{__name__}.{name}").DOMAIN for name in BUILTIN}
    for name, d in _entry_point_domains().items():
        out.setdefault(name, d)
    return out


def get_domain(name: str) -> Domain:
    ds = all_domains()
    if name not in ds:
        raise SystemExit(f"Unknown domain {name!r}. Available: {', '.join(ds)}")
    return ds[name]


def domain_of_target(target: dict) -> str:
    """Targets written before domains existed (na-cathode-v1) belong to the battery domain."""
    return target.get("domain", "battery")
