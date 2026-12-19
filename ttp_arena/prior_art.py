"""Prior-art triage and a staged novelty check.

A paper count is a search indicator, not proof of novelty. ``novelty`` (v0.5.0) therefore runs five stages
and never returns "novel":

1. composition: the formula is normalized (reduced formula; Hill and element-sorted spellings for search);
2. structure: every Materials Project entry of that composition is compared with the candidate's structure
   (pymatgen StructureMatcher), so a known polymorph and a new polymorph of a known composition are told apart;
3. literature: OpenAlex works for every spelling, with DOI, title and year (not just a count);
4. property: which of those works mention the predicted property in title or abstract;
5. classification: KNOWN_STRUCTURE, KNOWN_COMPOSITION_OTHER_POLYMORPH, PROPERTY_REPORTED, MENTIONED_ONLY or
   NO_PRIOR_ART_FOUND, always with ``needs_human_review = true`` and an empty ``human_verdict`` for a reviewer.
   Absence of a hit is absence of evidence, not evidence of novelty (other names, other databases, patents).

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


# ----------------------------------------------------------------------------- staged novelty check
def formula_spellings(formula: str) -> dict:
    from pymatgen.core import Composition

    c = Composition(formula)
    red = c.reduced_formula
    return {"reduced": red, "spellings": sorted({red, c.hill_formula.replace(" ", ""), c.alphabetical_formula.replace(" ", ""), formula})}


def mp_structure_match(structure, mpr=None) -> dict:
    from pymatgen.analysis.structure_matcher import StructureMatcher

    from .mp_data import get_mpr

    red = structure.composition.reduced_formula
    try:
        mpr = mpr or get_mpr()
        docs = mpr.materials.summary.search(formula=red, fields=["material_id", "structure"])
    except Exception as exc:
        return {"mp_ids": None, "same_structure": None, "error": f"{type(exc).__name__}"}
    sm = StructureMatcher(ltol=0.3, stol=0.5, angle_tol=10, scale=True, attempt_supercell=True)
    ids = [str(d.material_id) for d in docs]
    same = [str(d.material_id) for d in docs if sm.fit(structure, d.structure)]
    return {"mp_ids": ids, "same_structure": same}


def openalex_works(query: str, per_page: int = 25, timeout: float = 20.0) -> list[dict] | None:
    params = {"search": query, "per-page": per_page, "select": "doi,title,publication_year,abstract_inverted_index"}
    if os.environ.get("OPENALEX_MAILTO"):
        params["mailto"] = os.environ["OPENALEX_MAILTO"]
    try:
        r = requests.get(API, params=params, timeout=timeout, headers={"User-Agent": "ttp-arena"})
        r.raise_for_status()
    except Exception:
        return None
    out = []
    for w in r.json().get("results", []):
        words = sorted(((i, k) for k, v in (w.get("abstract_inverted_index") or {}).items() for i in v))
        out.append({"doi": w.get("doi"), "title": w.get("title") or "", "year": w.get("publication_year"), "abstract": " ".join(k for _, k in words)})
    return out


def classify(structure_stage: dict, works: list[dict], property_hits: list[dict]) -> str:
    if structure_stage.get("same_structure"):
        return "KNOWN_STRUCTURE"
    if structure_stage.get("mp_ids"):
        return "KNOWN_COMPOSITION_OTHER_POLYMORPH"
    if property_hits:
        return "PROPERTY_REPORTED"
    if works:
        return "MENTIONED_ONLY"
    return "NO_PRIOR_ART_FOUND"


def novelty(candidate: str, structure, property_terms: list[str], context: str = "", mpr=None) -> dict:
    """Five-stage prior-art record for one candidate. See the module docstring."""
    comp = formula_spellings(structure.composition.reduced_formula)
    st = mp_structure_match(structure, mpr)
    works, failed = {}, False
    for f in comp["spellings"]:
        got = openalex_works(f'"{f}" {context}'.strip())
        failed |= got is None
        for w in got or []:
            works.setdefault(w["doi"] or w["title"], w)
        time.sleep(0.2)
    terms = [t.lower() for t in property_terms]
    hits = [w for w in works.values() if any(t in (w["title"] + " " + w["abstract"]).lower() for t in terms)]
    strip = lambda w: {k: w[k] for k in ("doi", "title", "year")}  # noqa: E731
    return {"candidate": candidate, "composition": comp, "structure": st, "n_works": len(works), "literature_search_complete": not failed,
            "property_terms": property_terms, "property_works": [strip(w) for w in hits], "works": [strip(w) for w in works.values()],
            "class": classify(st, list(works.values()), hits), "needs_human_review": True, "human_verdict": None}  # fmt: skip
