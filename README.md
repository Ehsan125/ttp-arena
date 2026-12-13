<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Ehsan125/ttp-arena/main/assets/logo-lockup-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/Ehsan125/ttp-arena/main/assets/logo-lockup-light.svg">
    <img alt="TTP Arena: discover anything, prove everything" src="https://raw.githubusercontent.com/Ehsan125/ttp-arena/main/assets/logo-lockup-light.svg" width="340">
  </picture>
</p>

<p align="center">
  <a href="https://pypi.org/project/ttp-arena/"><img alt="PyPI" src="https://img.shields.io/pypi/v/ttp-arena?color=8B5CF6&label=pypi"></a>
  <a href="https://pypi.org/project/ttp-arena/"><img alt="Python" src="https://img.shields.io/pypi/pyversions/ttp-arena?color=22D3EE"></a>
  <a href="https://github.com/Ehsan125/ttp-arena/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Ehsan125/ttp-arena/actions/workflows/ci.yml/badge.svg"></a>
  <a href="docs/VERIFY.md"><img alt="Claims checked with Lean 4" src="https://img.shields.io/badge/claims-checked%20with%20Lean%204-FFC531"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-34D399"></a>
</p>

<h3 align="center">AI proposes. Independent models agree. Lean proves. The lab confirms.</h3>

<p align="center">
  <b>The open harness for verifiable scientific discovery</b>, for 🔋 batteries · 🧲 superconductors · 💡 semiconductors · ⚗️ catalysts.<br>
  Screen materials with several independent AI models on one GPU, pre-register every prediction with a hash,<br>
  and back every claim with a machine-checked proof, so anyone, anywhere, can check it.
</p>

<p align="center">
  <a href="#-quick-start">Quick start</a> ·
  <a href="#-domains">Domains</a> ·
  <a href="#-how-it-works">How it works</a> ·
  <a href="#-verify-someone-elses-claim">Verify a claim</a> ·
  <a href="#-leaderboard">Leaderboard</a> ·
  <a href="#-contribute">Contribute</a> ·
  <a href="#-roadmap">Roadmap</a>
</p>

---

## Why this exists

AI models now propose new battery materials faster than anyone can test them. Most of those claims
are hard to trust:

* **They grade their own homework.** A screen is usually scored against a reference that the same
  pipeline computed.
* **They are edited after the fact.** Nobody can tell which predictions were made *before* validation.
* **They are often not new.** A 2026 pre-registered study ([arXiv:2606.23725](https://arxiv.org/abs/2606.23725))
  checked an ML sodium-voltage screen against experiment, and the screen failed. It also found that
  at least 70 % of the substitution space it screened had already been published.

**TTP Arena** turns a claim like "my model found a better cathode" into something a stranger can check
in minutes. **TTP stands for *time to property*:** how long it takes to go from an idea to a verified
material property. The arena exists to make that time shorter.

| Problem | What TTP Arena does |
|---|---|
| One model's blind spots | **Multi-model agreement.** A candidate counts only if independent ML potentials (MACE, Orb, SevenNet, MatterSim, UMA) agree on it. Every gate is applied to the *worst* model. |
| Predictions edited later | **Pre-registration.** `ttp-arena commit` publishes a salted SHA-256 of every prediction *before* anyone validates them. |
| "Trust me" arithmetic | **Lean-checked claims.** Every claim compiles to a [Lean 4](https://lean-lang.org) theorem. The Lean kernel re-derives voltage, capacity, energy and volume change in exact integer arithmetic and checks every gate. |
| Unreproducible runs | **Reproducibility bundle.** Exact package versions, GPU, driver and a SHA-256 manifest. `ttp-arena reproduce` re-runs any candidate from scratch. |
| Hidden calibration | **Built-in controls.** Every screen re-predicts known Materials Project electrodes, so its error bar is always visible. |
| Hidden cost | **Energy metering.** Every run logs GPU kWh, so you can compare predictions per kWh. |

> *"We don't want to be the people who discover every material. We want to build the infrastructure
> that allows anyone, anywhere, to discover materials, and prove that those discoveries are real."*
>
> TTP Arena follows the Industrial Intelligence Stack and the L0–L5 maturation curve of Alex
> Wissner-Gross's [*Solve Everything*](https://www.solveeverything.org). Batteries were the first
> application; the same core now runs four domains, and anyone can add a fifth.
> See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 🧩 Domains

| Domain | Question | Models | Benchmark | Target |
|---|---|---|---|---|
| 🔋 **Battery** (first application) | voltage, capacity, stability, swelling | MACE, Orb, SevenNet uMLIPs | 396 MP Na electrodes | [`na-cathode-v1`](TARGET.md) |
| 🧲 **Superconductor** | Tc, pressure, critical field, current | the same uMLIPs as phonon engines (θ_D, ω_log, stability under pressure) + Allen–Dynes | Debye temperatures of 26 elements vs experiment | [`sc-phonon-prescreen-v1`, `sc-conventional-v1`](docs/TARGETS.md) |
| 💡 **Semiconductor** | band gap, mobility, stability | band-gap heads on frozen MACE / Orb / SevenNet features (shipped) | Matbench `mp_gap` fold 0 (21k crystals) | [`pv-absorber-v1`](docs/TARGETS.md) |
| ⚗️ **Catalyst** | activity, selectivity, stability | uMLIPs on single-atom-alloy slabs: ΔG_H\*, ΔE_CO\*, substitution, segregation | fcc lattice constants vs experiment | [`her-saa-v1`](docs/TARGETS.md) |

```bash
ttp-arena domains                                   # every installed domain, including plugins
ttp-arena run --domain catalyst --quick             # bench → screen → committee → commit → certify → work orders
ttp-arena stack                                     # the 9-layer Industrial Intelligence Stack, audited per domain
ttp-arena maturity                                  # L0–L5, computed from evidence in the repository
ttp-arena new-domain thermoelectric                 # scaffold your own domain plugin
```

The live reports: [STACK.md](docs/STACK.md) · [MATURITY.md](docs/MATURITY.md) · [LEADERBOARD.md](docs/LEADERBOARD.md) · [GOVERNANCE.md](GOVERNANCE.md).

## ⚡ Quick start

```bash
pip install "ttp-arena[mace]"      # or [orb], [sevenn], [mattersim], [uma]
ttp-arena demo                     # first result in minutes, no API key needed
```

```text
formula  voltage_V  capacity_mAh_g  specific_energy_Wh_kg  delta_volume  converged  seconds
 NaFeO2      3.748         241.817                906.303         0.254       True     5.35
 NaMnO2      2.541         243.812                619.469         0.266       True     5.90
 NaCrO2      3.246         250.517                813.225         0.358       True     6.55
 NaNiO2      3.330         235.758                785.010         0.300       True     6.16
```
<sub>MACE medium-mpa-0 on a laptop CPU. A GPU is much faster.</sub>

> The demo is a smoke test that removes *all* sodium from layered NaMO₂. The real experiments
> (`bench`, `screen`) use Materials Project charge and discharge end members.

<details>
<summary><b>Full weekend run on one RTX 4090 (Ubuntu 24.04)</b></summary>

```bash
sudo apt update && sudo apt install -y python3-venv python3-dev build-essential git
nvidia-smi                                      # must show your GPU
git clone https://github.com/Ehsan125/ttp-arena && cd ttp-arena
bash scripts/setup_ubuntu.sh mace orb sevenn    # one venv per model family (their torch pins conflict)
export MP_API_KEY=...                           # free key: https://next-gen.materialsproject.org/api
bash scripts/weekend.sh                         # calibrate, screen, agree, commit, certify, bundle
```

The script resumes after a crash, because every relaxation is cached. For a faster first pass, run
`BENCH_LIMIT=150 MAX_TEMPLATES=20 bash scripts/weekend.sh`.

</details>

## 🧭 How it works

```mermaid
flowchart LR
    A["Known Na electrodes<br/>(Materials Project)"] --> B["Substitute<br/>earth-abundant metals"]
    B --> M1["MACE"] & M2["Orb"] & M3["SevenNet"]
    M1 & M2 & M3 --> C{"Agreement +<br/>worst-case gates"}
    C --> D["SHA-256 commitment<br/>posted publicly"]
    D --> E["Reveal PR"]
    E --> F["CI: hash check +<br/>Lean kernel proof"]
    F --> G["Reproduce → DFT → Lab"]
```

| Step | Command | Needs | Output |
|---|---|---|---|
| First result | `ttp-arena demo` | nothing | layered-oxide voltages, timing, GPU energy |
| Calibrate | `ttp-arena bench` | free MP key | MAE, Spearman and bootstrap CI against **every** Materials Project Na electrode |
| Discover | `ttp-arena screen` | free MP key | candidates with voltage, capacity, volume change, model hull, prior-art count |
| Agree | `ttp-arena committee` | 2+ screens | candidates that clear every gate for *every* model |
| Pre-register | `ttp-arena commit` | none | a public hash that proves the predictions came before validation |
| Prove | `ttp-arena certify` | Lean (optional) | a Lean theorem per candidate, checked by `lake build` |
| Check | `ttp-arena check` / `check-submission` | none | the same verdict from an independent Python implementation |
| Reproduce | `ttp-arena reproduce` | GPU or CPU | a fresh re-run of one candidate compared with the committed numbers |
| Bundle | `ttp-arena pack` | none | a zip anyone can audit |
| Act | `ttp-arena actuate` | none | DFT inputs, lab protocol and lab-report template per passing candidate |
| Record | `ttp-arena ledger add` | a source | append-only, hash-chained evidence: DFT, experiment, publication, lab |
| Attack | `ttp-arena redteam` | GPU or CPU | invariance, extensivity, force-consistency and tamper probes |

Every command takes `--domain`; other domains' claims are checked by the generic Lean checker
`TtpArena/Generic.lean`, which re-derives quantities such as ΔG_H\* from raw model energies.

### The first target: `na-cathode-v1`

A sodium-ion cathode made from earth-abundant elements, with no cobalt and no lithium. It must
deliver 2.8 to 4.3 V and at least 350 Wh/kg, change volume by at most 8 %, sit within 50 meV/atom
of the convex hull, and get agreement from at least 2 independent model families within 0.25 V.
See [TARGET.md](TARGET.md). Targets are versioned JSON, mirrored in Lean.

## ✅ Verify someone else's claim

Every claim moves up the same ladder. Each rung is something **you** can check.

| Level | Meaning | How to check it |
|---|---|---|
| 0 · Sealed | A hash was posted publicly, with a timestamp | The *Pre-registration* issue |
| 1 · Revealed | The files match the hash exactly | `ttp-arena verify files... --reveal reveal.json` |
| 2 · Certified | The numbers clear every gate, proved by the Lean kernel | `lake build` (CI does this on every PR) |
| 3 · Reproduced | An independent GPU gets the same numbers | `ttp-arena reproduce --candidate ID --against *.csv` |
| 4 · DFT-validated | Independent DFT agrees | inputs and outputs attached to the issue |
| 5 · Lab-confirmed | Synthesized and cycled, inside the committed error band | a `lab_confirms` theorem in Lean |

A certificate is plain Lean, and anyone can read it:

```lean
def claim : Claim :=
  { candidate := "mp-12345:Mn->Fe"
    commitment := "9f2c…"                       -- the hash posted BEFORE validation
    ion := .Na
    framework := [(.Fe, 1000000), (.P, 1000000), (.O, 4000000)]
    xDis := 1000000, xChg := 0
    models := [ { family := 1, name := "mace:medium-mpa-0", eDis := -52310000, ... },
                { family := 2, name := "orb:orb_v3_conservative_inf_mpa", ... } ] }

theorem clears_target : claim.clears naCathodeV1 = true := by decide
```

There is no Lean on your machine? `ttp-arena check Claims/*.lean` re-checks the same certificate with
a separate Python implementation of the rules. The full guide is in [docs/VERIFY.md](docs/VERIFY.md).

> **What a proof does and does not mean.** Lean proves that the committed model outputs satisfy the
> target, with exact arithmetic and no rounding tricks. It does **not** prove the models are right.
> That is what reproduction, DFT and the lab are for. Only level 5 counts as a discovery.

## 🏆 Leaderboard

All results below were produced on **one RTX 4090** (Ubuntu 24.04) with three independent ML potential
families, one virtualenv each. Every number is re-generated by `ttp-arena leaderboard` from committed
result files; the full tables with confidence intervals are in [docs/LEADERBOARD.md](docs/LEADERBOARD.md).

### Model calibration (lower is better; best per domain in bold)

| Model | 🔋 Battery<br><sub>voltage MAE vs DFT, 396 Na electrodes</sub> | 🧲 Superconductor<br><sub>Debye temperature MAE vs experiment, 26 elements</sub> | 💡 Semiconductor<br><sub>band-gap MAE, Matbench `mp_gap` fold 0 (21,223)</sub> | ⚗️ Catalyst<br><sub>fcc lattice constant MAE vs experiment</sub> |
|---|---|---|---|---|
| Orb v3 conservative | **0.135 V** | 96.7 K | **0.140 eV** | 0.041 Å |
| SevenNet-MF-OMPA | 0.137 V | **83.2 K** | 0.173 eV | **0.041 Å** |
| MACE-MPA-0 | 0.175 V | 92.2 K | 0.200 eV | 0.041 Å |

Rank correlation with the reference is ≥ 0.92 (Spearman) for every model in every domain. Every model
passes all 35 red-team probes (rotation, translation, permutation, extensivity, smoothness, force
consistency, determinism, out-of-distribution, tamper resistance); reports in [`results/redteam/`](results/redteam/).

### Screens: what three independent models agreed on

| Domain | Target | Candidates | Pass every gate for every model | Notes |
|---|---|---|---|---|
| 🧲 Superconductor | `sc-phonon-prescreen-v1` | 77 | **9** | AlB₂-type diborides (AlB₂, NbB₂, ScB₂, TiB₂, VB₂, ZrB₂) and rocksalt TiC, TiN, ZrC: hull-stable, dynamically stable, ω_log 345–560 K. All are known compounds; λ from DFPT decides Tc (work orders written). |
| ⚗️ Catalyst | `her-saa-v1` | 136 | **5** | Au₁/Cu, Ga₁/Cu, Pd₁/Ag, Sn₁/Cu, Zn₁/Cu(111): \|ΔG_H\*\| ≤ 0.15 eV, stable, CO-tolerant, models within 0.15 eV. Lean certificates and DFT/lab work orders written. |
| 💡 Semiconductor | `pv-absorber-v1` | 143 | **0** | An honest negative: dynamical stability fails for 153 of 158 rows (worst case over models), because cubic halide (double) perovskites are unstable at 0 K (octahedral tilts); the rest miss the gap or hull gates. Only the control CuI passes. |

Each screen was hash-committed (`commitments/<domain>/`) before this README was written.

### Findings the harness surfaced

* **Shared blind spot:** all three models predict bcc **Nb and V dynamically unstable**, though both are
  stable superconductors. Agreement between these models cannot catch this; it is recorded in the
  evidence ledger and in the superconductor domain's limitations.
* **Systematic softening:** every model underestimates Debye temperatures (bias −77 to −91 K), i.e.
  uMLIP phonons are too soft, as expected from PBE-trained potentials.

### Claims

| Claim | Candidate | Models | Level | Submitted by |
|---|---|---|---|---|
| *open* | **Be the first.** Pre-register a claim and climb the ladder. | | | |

### Maturity (computed from evidence, never self-declared)

| Domain | Level | What is missing for the next level |
|---|---|---|
| 🧲 Superconductor | **L3 Automated** | an outside submission, a DOI-backed lab confirmation, 3 independent reproductions |
| 💡 Semiconductor | **L3 Automated** | the same |
| 🔋 Battery | **L1 Measurable** | a published, reproducible screen and an end-to-end run on record |
| ⚗️ Catalyst | **L0 Ill-posed** | a DOI-backed ΔG_H\* reference set (activity cannot be calibrated yet) — [contribute one](CONTRIBUTING.md) |

See [docs/MATURITY.md](docs/MATURITY.md) and [docs/STACK.md](docs/STACK.md). Levels L4 and L5 can only be
reached by people outside the maintainers: that is the point.

## 🤝 Contribute

Pick the level that fits you. Every contribution is a pull request, and CI checks it automatically.

* 🖥️ **Have a GPU?** Benchmark a model nobody has scored yet: `ttp-arena bench --model ...`.
* 🧪 **Have a claim?** Pre-register it, then reveal it as a folder in `submissions/`.
* 🔁 **Want to check others?** Run `ttp-arena reproduce` on someone's candidate and report the result.
* 📚 **Read papers?** Add measured voltages to `data/experimental_reference.csv`. This is the
  most valuable contribution, because it ties the predictions to reality.
* 🧠 **Know a new model?** Adding one to `ttp_arena/calculators.py` takes about 5 lines.
* ⚛️ **Run DFT, or have a lab?** Validate a committed candidate. This is the step that counts.
* 🧮 **Know Lean?** Prove more general theorems about the checker in `ttp_arena/lean/TtpArena/Theorems.lean`.

Start with [CONTRIBUTING.md](CONTRIBUTING.md). Maintainers review PRs as described in [MAINTAINERS.md](MAINTAINERS.md).

## ⚠️ Honest limitations

* Every number is a **model prediction**. Even DFT is off by a few tenths of a volt against experiment,
  and ML potentials add their own error on top.
* The default generator substitutes a single redox metal. It mostly finds **known chemistry**, which
  is why the prior-art column is there.
* The model-consistent hull is only a screening signal. Molecular references such as O₂ are a weak point.
* MACE runs in float32 on GeForce cards for speed. Re-check final candidates with `TTP_MACE_DTYPE=float64`.
* Magnetism, temperature, kinetics, conductivity and cost are not modelled yet. Each is an open issue.
* **Superconductors:** ML potentials see phonons but not electrons. λ (and so Tc) comes from committed
  DFPT/EPW evidence, never from the model; ω_log uses the α²F ∝ F(ω) approximation.
* **Semiconductors:** heads learn PBE gaps, which underestimate optical gaps; mobility needs a lab.
* **Catalysts:** vacuum slabs, no solvent, field or coverage effects. No activity reference data ships yet,
  so the catalyst domain stays at L0 until someone contributes a DOI-backed ΔG_H\* set.

## 🗺️ Roadmap

* **Now:** four domains on one core; every domain's maturity level is computed, not claimed.
* **2027:** a public leaderboard of ML potentials on sodium voltages against DFT *and* experiment,
  and the first lab-confirmed candidate.
* **2028 to 2030:** self-driving labs pick up committed candidates automatically, and time to property
  drops from months to days.
* **2030 to 2035:** the same rails cover every battery chemistry and every domain the community adds:
  superconductors, semiconductors, catalysts, solid electrolytes, thermoelectrics. The scoreboard, not a
  press release, is how the field learns what works. The full roadmap is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#9-roadmap-to-2035).

## Acknowledgements and citation

This project builds on the [Materials Project](https://materialsproject.org) (data under CC BY 4.0),
[ASE](https://wiki.fysik.dtu.dk/ase/), [pymatgen](https://pymatgen.org), [Lean 4](https://lean-lang.org),
and the authors of MACE, Orb, SevenNet, MatterSim and UMA. Please cite the Materials Project and the
papers of the models you use. To cite TTP Arena itself, use [CITATION.cff](CITATION.cff).

## License

[MIT](LICENSE). Free for any use. Contributions are made under the same license.
