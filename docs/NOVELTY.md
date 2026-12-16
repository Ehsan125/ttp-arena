# What is new here, and what is not

TTP Arena did not invent arenas for interatomic potentials, materials benchmarks, pre-registration or autonomous laboratories.
Its contribution is one **open, executable audit trail** that ties a registered prediction to its inputs, checkpoints, a
kernel-checked verdict, and the evidence that later confirms or refutes it.

*What we could read is stated. "Not described" means that we did not find it in the text we had access to, not that it does not exist.*

| Work | What it already does | What TTP Arena adds | Evidence in this repository | Experiment still needed |
|---|---|---|---|---|
| **MLIP Arena** (Chiang et al., [arXiv:2509.20630](https://arxiv.org/abs/2509.20630)) | an open arena for MLIPs: equations of state, molecular dynamics, reactivity, CO₂ in MOFs, speed | the unit is a *claim about a material*, not a model. Pre-registration, formal gates and work orders are not described there | [`commitments/`](../commitments), [TARGETS.md](TARGETS.md) | none for the distinction; their physics tests would strengthen ours |
| **Matbench Discovery** (Riebesell et al., [Nat. Mach. Intell. 7, 836 (2025)](https://doi.org/10.1038/s42256-025-01055-1)) | the standard ranking of models for finding stable crystals, 215,488 filtered WBM structures | application gates over several properties, multi-family unanimity with *measured* error correlation, certificates for each claim. We do not replace its stability ranking | [INDEPENDENCE.md](INDEPENDENCE.md), [COMMITTEE.md](COMMITTEE.md) | our committee scored on the WBM test set |
| **Matbench** (Dunn et al., [npj Comput. Mater. 6, 138 (2020)](https://doi.org/10.1038/s41524-020-00406-3)) | standard property-prediction tasks and folds | we reuse its tasks and fold protocol; scores become Lean theorems | [BENCHMARKS.md](BENCHMARKS.md) | – |
| **A-Lab** (Szymanski et al., [Nature 624, 86 (2023)](https://doi.org/10.1038/s41586-023-06734-w), with a published correction) | autonomous synthesis and characterization: real materials | nothing on synthesis; we have **no laboratory**. A tamper-evident record of what was predicted before the synthesis | [`actuate`](../ttp_arena/actuate.py), lab policies in [TARGETS.md](TARGETS.md) | a lab that takes a registered work order |
| **Self-driving-lab benchmarks** (Adesiji et al., [Digital Discovery 5, 14 (2026)](https://doi.org/10.1039/d5dd00337g)) | metrics for how much a self-driving lab accelerates a campaign | timestamps tied to commitments, and separate TtP per evidence class | [TTP.md](TTP.md) | a paired baseline (none yet) |
| **Pre-registered sodium-cathode study** (Vepa, [arXiv:2606.23725](https://arxiv.org/abs/2606.23725)) | pre-registered test of ML sodium voltages against experiment; found them not screening-grade (raw MAE 0.668 V, n = 6) | the registration is executable, general (15 domains) and machine-checked. Its measured voltages are our `na-voltage-exp-v1` benchmark | [LEADERBOARD.md](LEADERBOARD.md), [RESEARCH_QUESTIONS.md](RESEARCH_QUESTIONS.md) | more than six measured electrodes |
| **ML screen of sodium cathodes with DFT validation** (Wudil, Batteries & Supercaps 9, e70396 (2026)) | 12,823 compounds screened to 15 candidates, with first-principles validation | registration before validation. They have DFT validation and **we do not** | `ttp-arena actuate` writes the DFT work orders | DFT on our survivors |

## What we do not claim

* Not the first arena, benchmark, pre-registered screen or formally verified computation.
* Not a discovery. No candidate has been validated by DFT or in a laboratory.
* Not faster. No acceleration factor has been measured ([TTP.md](TTP.md)).
* Not independent models. They are *architecturally distinct*, and their errors are strongly correlated ([INDEPENDENCE.md](INDEPENDENCE.md)).
* Lean proves arithmetic and gate logic. It does not prove physics.
