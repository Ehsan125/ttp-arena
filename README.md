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

<h3 align="center">AI proposes. Distinct models must agree. Lean checks. The lab decides.</h3>

<p align="center">
  <b>An open, executable audit trail for AI materials prediction</b>, in 15 material domains:<br>
  🔋 batteries · 🧲 superconductors · 💡 semiconductors · ⚗️ catalysts · 🔌 capacitors · ⛽ fuel cells · 🧱 insulators ·<br>
  ♨️ thermoelectrics · ☀️ photovoltaics · 🧭 magnets · 🎛️ piezoelectrics · 💾 ferroelectrics · 🕸️ MOFs · 🔩 high-entropy alloys · 📄 2D materials.<br>
  Screen with several architecturally distinct AI models on one GPU, pre-register predictions, inputs and targets with one hash,<br>
  and back every claim with a machine-checked certificate that anyone can re-check.
</p>

<p align="center">
  <a href="#-quick-start">Quick start</a> ·
  <a href="#-domains">Domains</a> ·
  <a href="#-how-it-works">How it works</a> ·
  <a href="#-verify-someone-elses-claim">Verify a claim</a> ·
  <a href="#-benchmarks">Benchmarks</a> ·
  <a href="#-leaderboard">Leaderboard</a> ·
  <a href="#-contribute">Contribute</a> ·
  <a href="#-roadmap">Roadmap</a>
</p>

---

## Why this exists

AI models now propose new materials faster than anyone can test them. Most of those claims
are hard to trust:

* **They grade their own homework.** A screen is usually scored against a reference that the same
  pipeline computed.
* **They are edited after the fact.** Nobody can tell which predictions were made *before* validation.
* **They are often not new.** A 2026 pre-registered study ([arXiv:2606.23725](https://arxiv.org/abs/2606.23725))
  checked an ML sodium-voltage screen against experiment, and the screen failed. It also found that
  at least 70 % of the substitution space it screened had already been published.

**TTP Arena** turns a claim like "my model found a better cathode" into something a stranger can check
in minutes. **TTP stands for *time to property*:** how long it takes to go from an idea to a verified
material property. The arena is infrastructure to *measure* that time, and potentially to shorten it. No speed-up is
claimed: that needs a paired baseline nobody has run yet ([docs/TTP.md](docs/TTP.md)).

> **Status of the evidence.** Everything here is **computational**. No candidate has been validated by DFT, reproduced by an
> outside group or made in a laboratory. How this differs from MLIP Arena, Matbench Discovery, A-Lab and others is in
> [docs/NOVELTY.md](docs/NOVELTY.md).

| Problem | What TTP Arena does |
|---|---|
| One model's blind spots | **Multi-model agreement.** A candidate counts only if architecturally distinct ML potentials (MACE, Orb, SevenNet, CHGNet, MatterSim, UMA) agree on it. Every gate is applied to the *worst* model. Their errors are correlated, and we measure how much ([INDEPENDENCE](docs/INDEPENDENCE.md)). |
| Self-made yardsticks | **An open benchmark registry.** Hash-locked reference sets from Matbench, the Materials Project, Mamun et al. and measured data; every model is scored the same way, and every score is a Lean theorem. Anyone can add a benchmark. |
| Predictions edited later | **Pre-registration.** `ttp-arena commit` publishes a salted SHA-256 of every prediction, **input structure, target and model checkpoint** *before* anyone validates them. |
| "Trust me" arithmetic | **Lean-checked claims.** Every claim compiles to a [Lean 4](https://lean-lang.org) theorem. The Lean kernel re-derives voltage, capacity, energy and volume change in exact integer arithmetic and checks every gate. |
| Unreproducible runs | **Reproducibility bundle.** Exact package versions, GPU, driver and a SHA-256 manifest. `ttp-arena reproduce` re-runs any candidate from scratch. |
| Hidden calibration | **Built-in controls.** Every screen re-predicts known Materials Project electrodes, so its error bar is always visible. |
| Hidden cost | **Energy metering.** Every run logs GPU kWh, so you can compare predictions per kWh. |

> *"We don't want to be the people who discover every material. We want to build the infrastructure
> that allows anyone, anywhere, to discover materials, and prove that those discoveries are real."*
>
> TTP Arena is organized as an Industrial Intelligence Stack with an L0–L5 maturation curve.
> Batteries were the first application; the same core now runs 15 domains, and anyone can add another.
> See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## 🧩 Domains

| Domain | Question | Models | Benchmark | Target |
|---|---|---|---|---|
| 🔋 **Battery** (first application) | voltage, capacity, stability, swelling | five uMLIP families | 396 MP Na electrodes; 6 **measured** voltages | [`na-cathode-v1`](TARGET.md) |
| 🧲 **Superconductor** | Tc, pressure, critical field, current | the same uMLIPs as phonon engines (θ_D, ω_log, stability under pressure) + Allen–Dynes | Debye temperatures of 26 elements vs experiment | [`sc-phonon-prescreen-v1`, `sc-conventional-v1`](docs/TARGETS.md) |
| 💡 **Semiconductor** | band gap, mobility, stability | band-gap heads on frozen MACE / Orb / SevenNet features (shipped) | Matbench `mp_gap` fold 0 (21k crystals) | [`pv-absorber-v1`](docs/TARGETS.md) |
| ⚗️ **Catalyst** | activity, selectivity, stability | uMLIPs on single-atom-alloy slabs: ΔG_H\*, ΔE_CO\*, substitution, segregation | fcc lattice constants vs experiment; H\* adsorption, Mamun et al. (7,035 DFT reactions) | [`her-saa-v1`](docs/TARGETS.md) |
| 🔌 **Capacitor** | permittivity, breakdown field, energy density | permittivity and refractive-index heads on frozen backbones, model phonons; Kim–Pilania–Ramprasad breakdown law; U = ½ε₀ε_rE_b² | Materials Project DFPT ε (1,457), Matbench `dielectric` (953), Matbench `phonons` (167) | [`dielectric-capacitor-v1`](docs/TARGETS.md) |
| ⛽ **Fuel cell** | ORR activity, 4e⁻ selectivity, skin and alloy stability | Pt/Pd-skin L1₂ slabs: ΔG_O\*, ΔG_OH\*, ΔG_OOH\*, limiting potential, segregation | OH\*/O\* adsorption, Mamun et al. (1,211 / 5,662); Pt–M/Pd–M formation energies (94) | [`orr-pt-alloy-v1`](docs/TARGETS.md) |
| 🧱 **Insulator** | thermal conductivity, breakdown field, gap | phonons at three volumes → acoustic Debye temperature and Grüneisen γ → Morelli–Slack κ(300 K) | measured κ(300 K) of 19 crystals; Matbench `phonons` | [`power-insulator-v1`](docs/TARGETS.md) |
| ♨️ **Thermoelectric** (new) | Seebeck, power factor, lattice κ | transport heads + model phonons → Slack κ | JARVIS-DFT Seebeck and power factor (2,800 each) | [`thermoelectric-v1`](docs/TARGETS.md) |
| ☀️ **Photovoltaic** (new) | efficiency limit (SLME), gap, stability | SLME and gap heads | JARVIS-DFT SLME (1,949) | [`pv-slme-v1`](docs/TARGETS.md) |
| 🧭 **Magnetic** (new) | saturation magnetization, easy axis, no rare earths | magnetization head + symmetry | JARVIS-DFT magnetization (2,800) | [`re-free-magnet-v1`](docs/TARGETS.md) |
| 🎛️ **Piezoelectric** (new) | stress coefficient, lead-free | piezo head + point-group gate | JARVIS-DFT tensors (501) | [`pb-free-piezo-v1`](docs/TARGETS.md) |
| 💾 **Ferroelectric** (new) | double well, polarization, gap | native energies of polar and non-polar phases | Smidt et al. double wells and polarizations (45 each) | [`pb-free-ferroelectric-v1`](docs/TARGETS.md) |
| 🕸️ **MOF** (new) | CO₂ working capacity, pore access, framework integrity | CO₂ head + pore geometry of the relaxed framework | GCMC uptake of 1,600 hypothetical MOFs | [`mof-co2-v1`](docs/TARGETS.md) |
| 🔩 **High-entropy alloy** (new) | mixing free energy, density, ductility | native energies and stresses of quasi-random cells | **measured** density (22) and Young's modulus (32) | [`refractory-hea-v1`](docs/TARGETS.md) |
| 📄 **2D material** (new) | exfoliation energy, monolayer gap | heads + monolayer phonons and hull | Matbench `jdft2d` (128), JARVIS 2D gaps (221) | [`channel-2d-v1`](docs/TARGETS.md) |

```bash
ttp-arena domains                                   # every installed domain, including plugins
ttp-arena run --domain catalyst --quick             # bench → screen → committee → commit → certify → work orders
ttp-arena stack                                     # the 9-layer Industrial Intelligence Stack, audited per domain
ttp-arena maturity                                  # L0–L5, computed from evidence in the repository
ttp-arena ttp                                       # time to property: hours from registration to each class of evidence
ttp-arena study correlation                         # are the models' errors independent? (also: committee, tamper, sensitivity, overlap)
ttp-arena new-domain solid_electrolyte               # scaffold your own domain plugin
```

The live reports: [STACK.md](docs/STACK.md) · [MATURITY.md](docs/MATURITY.md) · [LEADERBOARD.md](docs/LEADERBOARD.md) · [GOVERNANCE.md](GOVERNANCE.md).

## ⚡ Quick start

```bash
pip install "ttp-arena[mace]"      # or [orb], [sevenn], [chgnet], [mattersim], [uma]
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
LAYER_ON=.venv-sevenn bash scripts/setup_ubuntu.sh chgnet mattersim   # reuse the installed torch/CUDA stack
export MP_API_KEY=...                           # free key: https://next-gen.materialsproject.org/api
bash scripts/weekend.sh                         # calibrate, screen, agree, commit, certify, bundle
bash scripts/all_domains.sh                     # every domain end to end, then red team and reports
bash scripts/run_benchmarks.sh                  # every registered benchmark x every family, Lean-certified
```

The script resumes after a crash, because every relaxation is cached. For a faster first pass, run
`BENCH_LIMIT=150 MAX_TEMPLATES=20 bash scripts/weekend.sh`.

</details>

## 🧭 How it works

```mermaid
flowchart LR
    A["Known materials of a domain<br/>(Materials Project, JARVIS, …)"] --> B["Generate candidates<br/>(substitution, pools)"]
    B --> M1["MACE"] & M2["Orb"] & M3["SevenNet"] & M4["CHGNet"] & M5["MatterSim"]
    M1 & M2 & M3 & M4 & M5 --> C{"Committee: every gate<br/>on the WORST model"}
    K["Benchmarks vs DFT and<br/>measured data; error<br/>correlation (N_eff)"] -.-> C
    C --> N["Prior-art check: MP structure<br/>match + literature (human verdict)"]
    C --> D["SHA-256 commitment<br/>(predictions, inputs, target,<br/>checkpoints)"]
    D --> R["Public GitHub issue:<br/>server-verified timestamp"]
    R --> F["CI: hash + Lean kernel +<br/>independent Python re-check"]
    F --> L[("Evidence ledger: hash chain,<br/>anchored head, every run kept")]
    L --> G["Class A: reproduce<br/>→ Class B: DFT certificate<br/>→ Class C: lab certificate"]
    G --> T["Time to property<br/>per evidence class"]
```

Five architecturally distinct families vote, but they are trained on similar data: their errors are
correlated (about 1.1–1.2 effective models out of 5 on sodium voltages, [INDEPENDENCE](docs/INDEPENDENCE.md)).
Agreement is therefore class A evidence only; classes B and C need a different method or a measurement.

| Step | Command | Needs | Output |
|---|---|---|---|
| First result | `ttp-arena demo` | nothing | layered-oxide voltages, timing, GPU energy |
| Calibrate | `ttp-arena bench` | free MP key | MAE, Spearman and bootstrap CI against **every** Materials Project Na electrode |
| Discover | `ttp-arena screen` | free MP key | candidates with voltage, capacity, volume change, model hull, prior-art count |
| Prior art | `ttp-arena study novelty` | free MP key | structure match against MP, literature with DOIs, a class that awaits a human verdict |
| Agree | `ttp-arena committee` | 2+ screens | candidates that clear every gate for *every* model |
| Pre-register | `ttp-arena commit --publish OWNER/REPO` | `gh` | a hash over predictions, inputs, target and checkpoints, posted as a GitHub issue |
| Date it | `ttp-arena verify-registration URL --sha256 H` | none | GitHub's server time of the registration; refused if the post lacks the hash or was edited |
| Prove | `ttp-arena certify` | Lean (optional) | a Lean theorem per candidate, checked by `lake build` |
| Check | `ttp-arena check` / `check-submission` | none | the same verdict from an independent Python implementation |
| Reproduce | `ttp-arena reproduce` | GPU or CPU | a fresh re-run of one candidate compared with the committed numbers |
| Bundle | `ttp-arena pack` | none | a zip anyone can audit |
| Act | `ttp-arena actuate` | none | DFT inputs, lab protocol and lab-report template per passing candidate |
| Record | `ttp-arena ledger add` / `ledger verify --against main` | a source | append-only, hash-chained evidence with an anchored head; DFT and lab records count only with a certificate |
| Calibrate a candidate | `ttp-arena study calibration` | none | conformal voltage intervals per candidate, and whether they cover measurements |
| Attack | `ttp-arena redteam` | GPU or CPU | invariance, extensivity, force-consistency and tamper probes |

Every command takes `--domain`; other domains' claims are checked by the generic Lean checker
`TtpArena/Generic.lean`, which re-derives quantities such as ΔG_H\* from raw model energies.

### The first target: `na-cathode-v1`

A sodium-ion cathode made from earth-abundant elements, with no cobalt and no lithium. It must
deliver 2.8 to 4.3 V and at least 350 Wh/kg, change volume by at most 8 %, sit within 50 meV/atom
of the convex hull, and get agreement from at least 2 distinct model families within 0.25 V.
See [TARGET.md](TARGET.md). Targets are versioned JSON, mirrored in Lean.

## ✅ Verify someone else's claim

Every claim moves up the same ladder. Each rung is something **you** can check.

| Level | Meaning | How to check it |
|---|---|---|
| 0 · Sealed | A hash was posted publicly, with a timestamp | `ttp-arena verify-registration` (GitHub server time, unedited post) |
| 1 · Revealed | The files match the hash exactly | `ttp-arena verify files... --reveal reveal.json` |
| 2 · Certified | The numbers clear every gate, proved by the Lean kernel | `lake build` (CI does this on every PR) |
| 3 · Reproduced | Someone outside the project gets the same numbers ([guide](docs/REPRODUCE.md)) | `ttp-arena reproduce --candidate ID --against *.csv` |
| 4 · DFT-validated | Independent DFT agrees | a Lean certificate from the DFT numbers, linked from a `dft` ledger record |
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

## 📏 Benchmarks

A leaderboard is only as honest as its yardstick. TTP Arena keeps its yardsticks in an open
**benchmark registry**:

* Hash-locked reference sets from world-standard sources (Matbench, Materials Project DFPT,
  Mamun et al. via CatBench, measured thermal conductivities), each with its DOI and license.
* Every model family is scored by the same evaluator, on the same rows.
* Every score is a **Lean theorem**. The kernel re-adds the error sum over up to 21,223 rows (in
  shards) and proves the MAE printed below. Change one prediction and the proof fails.

```bash
ttp-arena benchmark list                                   # 9 benchmarks, 37,821 reference rows
ttp-arena benchmark run mamun2019-oh-v1 --model orb:orb_v3_conservative_inf_mpa
ttp-arena benchmark certify mamun2019-oh-v1 --model orb:orb_v3_conservative_inf_mpa   # MAE as a Lean theorem
ttp-arena benchmark verify                                 # rebuild every committed certificate
ttp-arena benchmark new my-set-v1 --reference my.csv ...   # contribute a benchmark (docs/BENCHMARKS.md)
```

Mean absolute error, lower is better; best per row in **bold**. All 45 scores are Lean-certified.

| Benchmark (rows) | Reference | MACE-MPA-0 | Orb v3 | SevenNet-MF-OMPA | CHGNet 0.3 | MatterSim 5M |
|---|---|---|---|---|---|---|
| `matbench-mp-gap-v1` (21,223) | band gap, PBE (eV) | 0.200 | **0.140** | 0.173 | 0.238 | 0.183 |
| `mp-dfpt-permittivity-v1` (1,457) | log10 ε_r, DFPT | 0.096 | **0.087** | 0.102 | 0.100 | 0.092 |
| `matbench-dielectric-v1` (953) | refractive index, DFPT | 0.177 | **0.144** | 0.179 | 0.176 | 0.163 |
| `matbench-phonons-v1` (167) | last phonon-DOS peak, DFPT (cm⁻¹) | 41.9 | 39.3 | **34.7** | 94.1 | 36.6 |
| `kappa-300k-exp-v1` (19) | log10 κ(300 K), **measured** | 0.272 | **0.186** | 0.227 | 1.322 (7 failed) | 0.258 |
| `mp-pt-pd-formation-v1` (94) | Pt/Pd alloy formation, GGA (eV/atom) | 0.045 | 0.045 | **0.044** | 0.069 | 0.051 |
| `mamun2019-h-v1` (7,035) | ΔE(H\*), BEEF-vdW (eV) | 0.215 | **0.157** | 0.320 | 0.315 | 0.359 |
| `mamun2019-oh-v1` (1,211) | ΔE(OH\*), BEEF-vdW (eV) | **0.265** | 0.411 | 0.434 | 0.374 | 0.592 |
| `mamun2019-o-v1` (5,662) | ΔE(O\*), BEEF-vdW (eV) | 1.870 | 4.591 | 4.730 | **1.101** | 6.570 |
| ↳ same, surfaces without a GGA+U metal | | 0.323 | **0.151** | 0.165 | 0.785 | 0.414 |

The full tables with 95 % confidence intervals, Spearman correlations and failure counts are in
[docs/LEADERBOARD.md](docs/LEADERBOARD.md#registered-benchmarks). The format, the rules and how to
contribute a benchmark are in [docs/BENCHMARKS.md](docs/BENCHMARKS.md).

## 🏆 Leaderboard

All results below were produced on **one RTX 4090** (Ubuntu 24.04) with five architecturally distinct ML potential
families (MACE, Orb, SevenNet, CHGNet, MatterSim), one virtualenv each. Every number is re-generated by `ttp-arena leaderboard` from committed
result files; the full tables with confidence intervals are in [docs/LEADERBOARD.md](docs/LEADERBOARD.md).

### Model calibration (lower is better; best per domain in bold)

| Model | 🔋 Battery<br><sub>voltage MAE vs DFT, 396 Na electrodes</sub> | 🧲 Superconductor<br><sub>Debye temperature MAE vs experiment, 26 elements</sub> | 💡 Semiconductor<br><sub>band-gap MAE, Matbench `mp_gap` fold 0 (21,223)</sub> | ⚗️ Catalyst<br><sub>fcc lattice constant MAE vs experiment</sub> |
|---|---|---|---|---|
| Orb v3 conservative | **0.135 V** | 96.7 K | **0.140 eV** | 0.041 Å |
| SevenNet-MF-OMPA | 0.137 V | **83.2 K** | 0.173 eV | **0.041 Å** |
| MACE-MPA-0 | 0.175 V | 92.2 K | 0.200 eV | 0.041 Å |

These v0.2.0 calibrations used three families; the registered benchmarks above cover all five
families, including every v0.3.0 domain. Rank correlation with the reference is ≥ 0.92 (Spearman)
for every model in every domain above. Every model
passes all 35 red-team probes (rotation, translation, permutation, extensivity, smoothness, force
consistency, determinism, out-of-distribution, tamper resistance); reports in [`results/redteam/`](results/redteam/).

### Screens: what the model families agreed on

| Domain | Target | Candidates | Pass every gate for every model | Notes |
|---|---|---|---|---|
| 🧲 Superconductor | `sc-phonon-prescreen-v1` | 77 | **9** | AlB₂-type diborides (AlB₂, NbB₂, ScB₂, TiB₂, VB₂, ZrB₂) and rocksalt TiC, TiN, ZrC: hull-stable, dynamically stable, ω_log 345–560 K. All are known compounds; λ from DFPT decides Tc (work orders written). |
| ⚗️ Catalyst | `her-saa-v1` | 136 | **5** | Au₁/Cu, Ga₁/Cu, Pd₁/Ag, Sn₁/Cu, Zn₁/Cu(111): \|ΔG_H\*\| ≤ 0.15 eV, stable, CO-tolerant, models within 0.15 eV. Lean certificates and DFT/lab work orders written. |
| 🔌 Capacitor | `dielectric-capacitor-v1` | 73 (5 families) | **0** | The closest is **HfO₂**, the industry's high-k dielectric (ε_r ≈ 20, E_b ≈ 520–610 MV/m, U ≈ 25–33 J/cm³ across models). It fails only dynamical stability: all five families find soft modes of −4 to −7 meV. These are a known artefact of finite-displacement phonons in polar, low-symmetry oxides without the non-analytic correction, and the strict prescreen does not forgive them. 72 of 73 candidates fail that gate. |
| ⛽ Fuel cell | `orr-pt-alloy-v1` | 40 (5 families) | **0** | No alloy binds OH\* 0.05–0.30 eV more weakly than Pt in *every* model. The models disagree by up to 0.6 eV. The classic DFT winners (Pt₃Ni, Pt₃Co skins) contain GGA+U metals, where the `mamun2019-o-v1` benchmark shows every MP-trained model is off by eV, so the recheck refuses them. For Pt₃Y, the models predict *stronger* binding than Pt. |
| 🧱 Insulator | `power-insulator-v1` | 69 (5 families) | **0** | Not even the controls pass: diamond, c-BN, AlN, SiC and BeO all fail at least one gate. Diamond fails because the MACE gap head returns 0 eV, Orb finds a −13 meV soft mode, and it sits outside the 30 candidates that get a hull. The κ physics itself is sound: κ(300 K) matches the 19 measured crystals to within a factor of 1.5–1.9 (log10 MAE 0.19–0.27) for four families. CHGNet is the weak link (log10 MAE 1.32, 7 of 19 failed), and a missing value counts as a failure, so AlN and BN drop out. |
| 💡 Semiconductor | `pv-absorber-v1` | 143 | **0** | An honest negative: dynamical stability fails for 153 of 158 rows (worst case over models), because cubic halide (double) perovskites are unstable at 0 K (octahedral tilts); the rest miss the gap or hull gates. Only the control CuI passes. |

Each screen was hash-committed (`commitments/<domain>/`) before this README was written.

### Findings the harness surfaced

* **Shared blind spot:** all three models predict bcc **Nb and V dynamically unstable**, though both are
  stable superconductors. Agreement between these models cannot catch this; it is recorded in the
  evidence ledger and in the superconductor domain's limitations.
* **Systematic softening:** every model underestimates Debye temperatures (bias −77 to −91 K), i.e.
  uMLIP phonons are too soft, as expected from PBE-trained potentials.
* **The GGA+U trap (new in v0.3.0):**
  * Every Materials-Project-trained potential fails for O\* on metal surfaces that contain Co,
    Cr, Fe, Mn, Mo, Ni, V or W. The MAE on `mamun2019-o-v1` jumps from 0.15–0.79 eV to
    1.1–6.6 eV.
  * The cause: the Materials Project computes oxides of these metals with GGA+U, so the models
    learn the +U energy scale whenever O sits near them, even on a metallic surface.
  * The finding is recorded in the evidence ledger, and the fuel-cell recheck now refuses such
    candidates.
* **CHGNet's anharmonicity is unreliable:** its Grüneisen parameters are negative or near zero
  for 7 of the 19 reference crystals, so κ is off by 1–2 orders of magnitude (log10 MAE 1.32 vs
  0.19–0.27 for the others).
* **Molecular-ion crystals need the acoustic θ_a:** with the full-spectrum Debye temperature, the
  Slack model put nitrates and azides at 1,000+ W/(m·K). The insulator domain now uses the acoustic
  branches, as Slack's model intends.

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
| ⚗️ Catalyst | **L1 Measurable** | the slab screens must save their input structures (L2); activity is now covered by the Mamun et al. benchmarks |
| 🔌 Capacitor | **L3 Automated** | an outside submission, a DOI-backed lab confirmation, 3 independent reproductions |
| ⛽ Fuel cell | **L1 Measurable** | the slab screens must save their input structures (L2) |
| 🧱 Insulator | **L3 Automated** | an outside submission, a DOI-backed lab confirmation, 3 independent reproductions |

See [docs/MATURITY.md](docs/MATURITY.md) and [docs/STACK.md](docs/STACK.md). Levels L4 and L5 can only be
reached by people outside the maintainers: that is the point.

## 🤝 Contribute

Pick the level that fits you. Every contribution is a pull request, and CI checks it automatically.

* 🖥️ **Have a GPU?** Benchmark a model nobody has scored yet: `ttp-arena bench --model ...`.
* 🧪 **Have a claim?** Pre-register it, then reveal it as a folder in `submissions/`.
* 🔁 **Want to check others?** Run `ttp-arena reproduce` on someone's candidate and report the result.
* 📏 **Have reference data?** Contribute a benchmark: `ttp-arena benchmark new` (see
  [docs/BENCHMARKS.md](docs/BENCHMARKS.md)). Every model is then scored against it, with Lean-certified
  scores. Measured data (permittivities, breakdown strengths, ORR activities, voltages) is the most
  valuable contribution, because it ties the predictions to reality.
* 🧠 **Know a new model?** Adding one to `ttp_arena/calculators.py` takes about 5 lines.
* ⚛️ **Run DFT, or have a lab?** Validate a committed candidate. This is the step that counts.
* 🧮 **Know Lean?** Prove more general theorems about the checker in `ttp_arena/lean/TtpArena/Theorems.lean`.

Start with [CONTRIBUTING.md](CONTRIBUTING.md). Maintainers review PRs as described in [MAINTAINERS.md](MAINTAINERS.md).

## ⚠️ Honest limitations

* Every number is a **model prediction**. Even DFT is off by a few tenths of a volt against experiment,
  and ML potentials add their own error on top.
* The default generator substitutes a single redox metal. It mostly finds **known chemistry**: of the six
  battery candidates that passed, three match a known Materials Project structure and one is another polymorph
  of a known composition ([PRIOR_ART](docs/PRIOR_ART.md)).
* Calibrated on 396 Materials Project voltages, a 90 % interval (±0.32 V) covers only 3 of 6 **measured**
  voltages ([CALIBRATION](docs/CALIBRATION.md)). Six measurements are too few to calibrate against experiment.
* So far there are no independent DFT records, no reproductions by outsiders and no lab results in the
  evidence ledger. The lab protocol has not been reviewed by an electrochemist.
* The model-consistent hull is only a screening signal. Molecular references such as O₂ are a weak point.
* MACE runs in float32 on GeForce cards for speed. Re-check final candidates with `TTP_MACE_DTYPE=float64`.
* Magnetism, temperature, kinetics, conductivity and cost are not modelled yet. Each is an open issue.
* **Superconductors:** ML potentials see phonons but not electrons. λ (and so Tc) comes from committed
  DFPT/EPW evidence, never from the model; ω_log uses the α²F ∝ F(ω) approximation.
* **Semiconductors:** heads learn PBE gaps, which underestimate optical gaps; mobility needs a lab.
* **Catalysts and fuel cells:**
  * Vacuum slabs, with no solvent, field or coverage effects.
  * Activity is calibrated against DFT (Mamun et al., BEEF-vdW), not against measured
    exchange currents or ORR activities.
  * O-containing adsorbates near GGA+U metals are outside every MP-trained model's validated
    domain.
* **Capacitors:**
  * Breakdown fields are intrinsic (Kim–Pilania–Ramprasad law). Real films break down at 2–10×
    lower fields.
  * The law is not applied outside its fitted range (any hydrogen, or E_g·ω_max > 350 eV·THz).
  * Permittivity heads learn DFPT, not measured ε_r.
* **Insulators:** Slack's model is a semi-empirical estimate (about ±50 %). Four-phonon
  scattering and defects are ignored.

## 🗺️ Roadmap

* **Now (v0.6.0):** fifteen domains on one core and five model families whose error correlation is measured.
  Pre-registrations dated by GitHub's server, an anchored evidence ledger, certificate-linked time to property,
  a staged prior-art check, and every run kept, failed ones included. Every domain's maturity level is computed, not claimed.
* **Next:** surface-trained model families (OC20-type) for catalysis and fuel cells; phonons with
  the non-analytic correction for polar dielectrics; experimental benchmarks for permittivity,
  breakdown strength and ORR activity, contributed through `ttp-arena benchmark new`.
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
Matbench, the CatBench collection and the Mamun et al. adsorption dataset (CC BY 4.0), and the
authors of MACE, Orb, SevenNet, CHGNet, MatterSim and UMA. Please cite the Materials Project and the
papers of the models you use. To cite TTP Arena itself, use [CITATION.cff](CITATION.cff).

## License

[MIT](LICENSE). Free for any use. Contributions are made under the same license.
