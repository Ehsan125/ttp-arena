"""Three evidence classes that are never merged, and how the rest of the arena maps onto them.

    A  computational agreement     a model agrees with EXISTING computed reference data (DFT, GCMC)
    B  independent computation     a separately configured calculation validates THIS prediction
    C  experimental validation     the material, or a measured reference value, from a laboratory

Class A says a model imitates its reference. It says nothing about reality: Vepa (arXiv:2606.23725) found
Materials Project voltages ~0.54 V below measurement for two NaCoPO4 polymorphs. A re-run of the same model
by someone else is reproduction (tier 1), not validation: it stays in class A.
"""

from __future__ import annotations

CLASSES = {
    "A": ("computational agreement", "predictions agree with existing computational reference data"),
    "B": ("independent computational validation", "another, independently configured method validates the prediction"),
    "C": ("experimental validation", "a laboratory measurement"),
}
BENCHMARK_KIND = {"dft": "A", "literature": "A", "experimental": "C"}
LEDGER_TIER = {-1: None, 0: "A", 1: "A", 2: "B", 3: "C", 4: "C"}
PUBLICATION_CLASS = {"experimental": "C", "computational": "A"}  # a published calculation is not a measurement


def of_benchmark(kind: str) -> str:
    return BENCHMARK_KIND[kind]


def label(letter: str) -> str:
    return f"{letter} ({CLASSES[letter][0]})"


def class_of(record: dict) -> str | None:
    """Evidence class of one ledger record. A publication counts as C only if it reports a MEASUREMENT."""
    if record.get("kind") == "publication":
        return PUBLICATION_CLASS.get((record.get("payload") or {}).get("evidence"))  # unlabelled: no class
    return LEDGER_TIER.get(record["tier"])


def candidate_status(records: list[dict]) -> dict:
    """Per class, how many ledger records a candidate has. A higher class never fills in a lower one, or vice versa."""
    out = {k: 0 for k in CLASSES}
    for r in records:
        c = class_of(r)
        if c:
            out[c] += 1
    return out
