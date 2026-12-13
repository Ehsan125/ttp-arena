"""Prior-art triage: how often does a composition already appear in the literature?

A 2026 pre-registered study (arXiv:2606.23725) found that at least 70% of a sodium
substitution space it screened was already published. Checking this BEFORE claiming a
"discovery" is the single cheapest way to stay honest.

Uses the free OpenAlex API. Only the chemical formula is sent. Set OPENALEX_MAILTO to your
own address if you want OpenAlex's faster "polite pool" (optional).
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import requests

API = "https://api.openalex.org/works"


def openalex_hits(formula: str, context: str = "sodium cathode", timeout: float = 20.0) -> int | None:
    params = {"search": f'"{formula}" {context}', "per-page": 1}
    mailto = os.environ.get("OPENALEX_MAILTO")
    if mailto:
        params["mailto"] = mailto
    try:
        r = requests.get(API, params=params, timeout=timeout, headers={"User-Agent": "ttp-arena/0.1"})
        r.raise_for_status()
        return int(r.json()["meta"]["count"])
    except Exception:
        return None


def prior_art_counts(formulas: list[str], cache_dir: str | Path, context: str = "sodium cathode") -> dict[str, int | None]:
    """Paper counts per formula. Each domain passes its own search context (e.g. "superconductor")."""
    cache = Path(cache_dir) / "openalex_counts.json"
    store = json.loads(cache.read_text()) if cache.exists() else {}

    def key(f: str) -> str:  # the original battery cache keys stay valid
        return f if context == "sodium cathode" else f"{context}|{f}"

    for f in formulas:
        if store.get(key(f)) is not None:
            continue
        store[key(f)] = openalex_hits(f, context)
        time.sleep(0.2)  # be polite
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(store, indent=1))
    return {f: store.get(key(f)) for f in formulas}
