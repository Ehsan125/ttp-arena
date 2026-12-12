"""Build examples/submission_example/: a complete, valid submission with ILLUSTRATIVE numbers.

It shows contributors the exact layout CI expects, and CI checks it on every run.
The numbers are made up (an NaFePO4-like olivine, two model families); it is not a claim.

    python examples/make_example_submission.py
"""

import json
import shutil
import tempfile
from pathlib import Path

import pandas as pd

from ttp_arena.commit import commit

HERE = Path(__file__).parent / "submission_example"
CID = "example-olivine:Mn->Fe"


def row(model: str, e_dis: float, e_chg: float, mu: float, v_dis: float, v_chg: float, ehull: float) -> dict:
    v = -(e_dis - e_chg - mu)
    cap = 26801.48 / 173.805
    return dict(
        candidate_id=CID, template_battery_id="example-olivine", is_control=False, mp_voltage_V=None,
        formula="NaFePO4", reduced_formula="NaFePO4", elements="Fe-Na-O-P", oxidation_ok=True,
        framework="FePO4", x_discharged=1.0, x_charged=0.0, voltage_V=v, capacity_mAh_g=cap,
        specific_energy_Wh_kg=v * cap, delta_volume=max(v_dis, v_chg) / min(v_dis, v_chg) - 1,
        e_dis_fu=e_dis, e_chg_fu=e_chg, vol_dis_fu=v_dis, vol_chg_fu=v_chg,
        framework_json=json.dumps({"Fe": 1.0, "O": 4.0, "P": 1.0}, sort_keys=True), mu_ion=mu,
        ok=True, converged=True, e_above_hull=ehull, model=model, error="",
    )


def main() -> None:
    if HERE.exists():
        shutil.rmtree(HERE)
    HERE.mkdir(parents=True)
    screens = {
        "mace-medium-mpa-0.csv": row("mace:medium-mpa-0", -52.31, -48.0, -1.31, 75.0, 70.0, 0.012),
        "orb-orb_v3_conservative_inf_mpa.csv": row("orb:orb_v3_conservative_inf_mpa", -51.88, -47.5, -1.30, 75.5, 70.2, 0.020),
    }
    for name, r in screens.items():
        pd.DataFrame([r]).to_csv(HERE / name, index=False)
    with tempfile.TemporaryDirectory() as tmp:
        info = commit([HERE / n for n in screens], tmp)
        public = json.loads(Path(info["public_file"]).read_text())
        reveal = next((Path(tmp) / "private").glob("*.reveal.json")).read_text()
    (HERE / "commitment.json").write_text(json.dumps(public, indent=2) + "\n")
    (HERE / "reveal.json").write_text(reveal)
    (HERE / "lab").mkdir()
    (HERE / "lab" / "example.json").write_text(json.dumps(
        {"source": "https://example.org/illustrative-only", "phase_pure": True,
         "avg_voltage_V": 2.95, "capacity_mAh_g": 140.0, "cycles": 20}, indent=2) + "\n")
    (HERE / "submission.json").write_text(json.dumps({
        "title": "ILLUSTRATIVE EXAMPLE - not a real claim",
        "author_github": "example",
        "target": "na_cathode_v1",
        "commitment_sha256": public["sha256"],
        "commitment_url": "https://github.com/Ehsan125/ttp-arena/issues/1",
        "candidates": [CID],
        "lab_reports": {CID: "lab/example.json"},
    }, indent=2) + "\n")
    print(f"wrote {HERE} (sha256 {public['sha256'][:12]}...)")


if __name__ == "__main__":
    main()
