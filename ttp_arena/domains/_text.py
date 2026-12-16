"""Text shared by the v0.4.0 domains."""

MODELS = ["mace:medium-mpa-0", "orb:orb_v3_conservative_inf_mpa", "sevenn:7net-mf-ompa/mpa", "chgnet:0.3.0", "mattersim:MatterSim-v1.0.0-5M.pth"]
MODEL_NOTES = (
    "Five architecturally distinct families. They are NOT statistically independent: most are trained on Materials-Project-style "
    "PBE data, so their errors correlate (measured per benchmark in docs/INDEPENDENCE.md)."
)


def tasks(domain: str, steps: list[tuple[str, str, str, str]], dft: tuple[str, str], lab: tuple[str, str]):
    """generate → (domain steps) → stability → verify → reproduce, plus the two human steps."""
    from .base import Task

    screen = f"ttp-arena screen --domain {domain}"
    out = [Task("generate", "public database", "candidate structures + controls", "inputs.json.gz written before any model runs", screen),
           Task("relax", "structure", "relaxed structure", "converged", screen)]  # fmt: skip
    out += [Task(i, a, b, c, screen) for i, a, b, c in steps]
    out += [
        Task("dft", "candidate", dft[0], dft[1], f"ttp-arena actuate --domain {domain}", automated=False),
        Task("verify", "committed CSVs", "Lean certificate + Python check", "kernel accepts", f"ttp-arena certify --domain {domain}"),
        Task("reproduce", "inputs.json.gz", "fresh evaluation in an empty cache", "within the domain's tolerances", f"ttp-arena reproduce --domain {domain}"),
        Task("lab", lab[0], lab[1], f"lab policy of the {domain} target", "ttp-arena certify --lab report.json", automated=False),
    ]
    return out
