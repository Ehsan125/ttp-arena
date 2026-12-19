# Changelog

## 0.6.0

Documentation only; no code or results changed.

* README: the "How it works" diagram shows all five model families (MACE, Orb, SevenNet, CHGNet, MatterSim), the
  measured error correlation, the prior-art check, server-verified registration, the anchored evidence ledger and the
  A/B/C evidence classes that feed time to property.
* README: command table, verification ladder, limitations and roadmap updated to v0.5.0 behaviour and results.

## 0.5.0

Answers the audit of v0.4.0. No new domains, benchmarks or models: every change closes a gap the audit found.

* **TtP is tied to certificates.** TtP-DFT and TtP-Laboratory count a ledger record only if its `payload.certificate`
  is a Lean certificate for that candidate and commitment, its SHA-256 matches the one the record stored, and the
  independent Python re-check reaches the verdict (DFT numbers clear the target; the lab report passes the target's
  lab policy). `confirms: true` and a source string are no longer enough.
* **Publications are split.** A `publication` must state `payload.evidence`: `experimental` (class C) or
  `computational` (class A). A computational paper no longer counts as experimental evidence.
* **Public timestamps are verified, not assumed.** `ttp-arena verify-registration <url> --sha256 <hash>` reads GitHub's
  server-side `createdAt` of the pre-registration issue or comment, requires the hash in it and refuses edited posts.
  `check-submission --verify-timestamps` (run by CI on `submissions/`) makes it mandatory. `commit --publish OWNER/REPO`
  and `TTP_PUBLISH_REPO` for `ttp-arena run` open the issue automatically.
* **The ledger head is anchored automatically.** Every append rewrites `evidence/ledger.head.json`; `ledger verify`
  fails if the ledger ends before it. CI requires the ledger of every push and pull request to extend its published
  version (`ledger verify --against <base>`), so a record cannot be dropped even if the anchor is rewritten too.
* **Tamper campaign: 15 of 18** ([TAMPER.md](docs/TAMPER.md)). Dropping the newest ledger record and re-committing edited
  predictions are now caught (head anchor, CI prefix check, public registration). Still not caught, by design: a
  self-consistent re-commitment seen by the hash alone, rewriting both ledger files without the CI check, and a model
  output fabricated before committing (only an independent re-run exposes it).
* **Staged prior-art check** ([PRIOR_ART.md](docs/PRIOR_ART.md), `ttp-arena study novelty`): formula normalization,
  Materials Project structure matching, OpenAlex works with DOIs, property-specific mentions and a class that is never
  "novel" and always awaits a human verdict. Of the six battery candidates, three match a known MP structure
  (two NaVP2O7 entries and Na2MnCSO7), one is another polymorph of known NaVP2O7, two have no prior art found.
* **Candidate-level uncertainty** ([CALIBRATION.md](docs/CALIBRATION.md), `ttp-arena study calibration`): split-conformal
  90 % intervals on the committee-mean voltage. Calibrated on 396 Materials Project voltages the half-width is 0.32 V, yet
  that interval covers only 3 of the 6 measured voltages; on the six measurements alone it is unbounded.
* **Every run is preserved.** `ttp-arena run` archives each run, failed or abandoned ones included, under
  `results/<domain>/runs/` (configuration, stage return codes, log tails, output hashes), also when it dies on an exception.
  The v0.4.0 ferroelectric run that was discarded is now kept with its surviving outputs and a ledger record; its console
  logs had already been overwritten and are lost.

**Not done, because software cannot do it:** independent DFT of the six battery candidates (no DFT code was run;
the ledger still has 0 `dft` records), reproduction by outside researchers (all reproductions are still the
maintainer's), electrochemist review and execution of the lab protocol, more measured sodium voltages (the six rows
are quote-anchored to their sources; new rows need the same), a paired baseline for an acceleration factor, and scored
benchmarks for the domains without them. These remain the open L4/L5 items.

## 0.4.0

An evidence framework that answers an external audit, and eight new material domains on the same pipeline.

**Evidence framework**

* **Commitments bind everything.** Besides the predictions, the hash now covers all input structures (`inputs.json.gz`), the exact
  target and the SHA-256 of every model checkpoint. Commitments of earlier versions still verify.
* **Input structures are mandatory.** Every new screen writes them before anything is computed. `ttp-arena reproduce --domain ...`
  needs no Materials Project key.
* **Time to property is defined and measured** (`ttp-arena ttp`, [docs/TTP.md](docs/TTP.md)), separately for computational
  reproduction, DFT and laboratory evidence. A maintainer's own re-run never counts.
* **Three evidence classes that are never merged:** A computational agreement, B independent computational validation,
  C experimental validation (`ttp_arena/evidence_levels.py`).
* **Five studies** (`ttp-arena study ...`): error correlation between model families, one model versus committees, a tamper
  campaign, gate sensitivity, and training/test overlap.
* **Run records.** `ttp-arena run` writes `run.json`: stages, wall times, GPU energy per model, commitment and certificates. It
  re-runs the closest candidates from the saved inputs, labelled `independent: false`.
* **Energy metering fixed.** Power is sampled with `nvidia-smi` when `pynvml` is missing. A run's total is reported only when every
  model was metered, never as a partial sum.
* **Wording.** "Independent models" became "architecturally distinct model families", because their errors are correlated.
* **Docs:** [NOVELTY](docs/NOVELTY.md), [TTP](docs/TTP.md), [LAB_PROTOCOL](docs/LAB_PROTOCOL.md), [REPRODUCE](docs/REPRODUCE.md),
  [RESEARCH_QUESTIONS](docs/RESEARCH_QUESTIONS.md).

**Eight new domains**: thermoelectric, photovoltaic, magnetic, piezoelectric, ferroelectric, MOF, high-entropy alloy, 2D.

* Targets and lab policies were committed and pushed before any screen ran, and are mirrored in Lean.
* Eight new property heads for each of the five families (40 heads): Seebeck coefficient, power factor, SLME, magnetization,
  piezoelectric coefficient, CO2 working capacity, monolayer gap and exfoliation energy.
* Native physics without heads for alloys (mixing enthalpy, density, elastic moduli) and ferroelectrics (double well, polarization).
* Thirteen new locked benchmarks, three of them **measured**: alloy densities, alloy Young's moduli and sodium-cathode voltages.
* **Recorded runs** (five families, committed before reveal): battery, high-entropy alloy, MOF, 2D, ferroelectric and magnetic.
  Piezoelectric, photovoltaic and thermoelectric ship as code and heads, but **have no recorded run yet**, and their four
  benchmarks (`jarvis-piezo-v1`, `jarvis-powerfactor-v1`, `jarvis-seebeck-v1`, `jarvis-slme-v1`) are not scored in this release.
  Both follow in a later release.

**Fixes**

* Known compounds whose formula the Materials Project orders differently (PbTe is `TePb`) are no longer dropped from the controls.
* The battery domain uses all five model families.
* **Ferroelectric cells are right-handed.** The stored Smidt pairs have left-handed cells. CHGNet and MatterSim divide by the
  signed volume, so their stress had the wrong sign; variable-cell relaxations collapsed and the GPU ran out of memory. A first
  recorded ferroelectric run failed this way and was discarded unpublished; the recorded run is the one after the fix.
  MACE, ORB and SevenNet were unaffected, and no other domain or benchmark has left-handed inputs.
* The red-team report no longer crashes on models that return float32 values (CHGNet, MatterSim).

## 0.3.0

Three new domains, two new independent model families, and an open **benchmark registry** whose
scores are Lean theorems.

* **Domains** (seven in total):
  * **Capacitor** (`capacitor`): dielectric energy storage. Permittivity and refractive-index heads
    on frozen backbone features (Materials Project DFPT, Matbench `matbench_dielectric`). Model
    phonons give the cutoff frequency. Breakdown field from the Kim–Pilania–Ramprasad law,
    E_b = 24.442·exp(0.315·√(E_g·ω_max)). Stored energy U = ½ε₀ε_rE_b². Target
    `dielectric-capacitor-v1`, with lab gates for ε_r, breakdown, energy density, efficiency and tan δ.
  * **Fuel cell** (`fuel_cell`): oxygen-reduction catalysts. Pt- and Pd-skin L1₂ alloys,
    O*/OH*/OOH* free energies (computational hydrogen electrode), limiting potential, ΔG_OH* vs
    Pt(111), skin segregation and alloy formation energy. Target `orr-pt-alloy-v1`, with DOE 2025
    lab gates for mass activity, specific activity, durability and H₂O₂ yield.
  * **Insulator** (`insulator`): thermally conductive electrical insulators. Quasi-harmonic
    Grüneisen parameter from phonons at ±2 % volume, plus the Debye temperature, give the
    Morelli–Slack κ(300 K). Breakdown field from the gap. Target `power-insulator-v1`, with lab
    gates for κ, dielectric strength, resistivity and tan δ.
* **Model families:** CHGNet (`[chgnet]`, family 6) and MatterSim (family 4), now in every
  domain. Property heads are trained for all five families: band gap, refractive index and
  permittivity, 15 heads in total.
* **Benchmark registry** (`ttp_arena/benchmark_data/`, `ttp-arena benchmark list|run|certify|verify|check|lock|new`):
  * Hash-locked, sourced (DOI) and licensed reference sets. `scripts/build_benchmarks.py`
    rebuilds them byte-identically.
  * Nine benchmarks ship:
    * Matbench `mp_gap`, `dielectric` and `phonons`;
    * Materials Project DFPT permittivity;
    * measured κ(300 K) of 19 crystals;
    * Materials Project Pt/Pd alloy formation energies;
    * Mamun et al. (2019) OH*, O* and H* adsorption energies (CatBench, Zenodo; MD5-verified
      input). Mislabelled rows are removed by a model-independent geometry filter.
  * Every score is a Lean theorem (`TtpArena/Bench.lean`): sharded exact error sums
    (`decide +kernel`), `total_from_shards`, and a tight `mae_is`. Certificates are committed
    next to each result.
  * `coverage_needs` / `covers` tags tie benchmarks to the maturity criterion *coverage*. The
    catalyst and fuel-cell domains are now calibrated on activity.
  * Contributors can add benchmarks: `ttp-arena benchmark new`; see docs/BENCHMARKS.md.
* **Leaderboard:** registered benchmarks (with failure counts and Lean marks) are appended to
  `docs/LEADERBOARD.md`.
* **Physics corrections found by the benchmarks:**
  * Slack κ now uses the acoustic Debye temperature θ_a (second moment of the three lowest
    bands) and an acoustic γ = −d ln θ_a / d ln V. The full-spectrum version put molecular-ion
    salts (nitrates, azides) at 1,000+ W/(m·K). κ(300 K) log10 MAE on 19 measured crystals:
    Orb 0.19, SevenNet 0.23, MatterSim 0.26, MACE 0.27, CHGNet 1.32.
  * The Kim–Pilania–Ramprasad law has an applicability domain: no H, and E_g·ω_max ≤ 350 eV·THz.
    Outside it, E_b is NaN rather than an extrapolation (H₃F₂ previously came out at 729,000 MV/m).
  * GGA+U: `mamun2019-o-v1` shows every MP-trained potential is off by eV for O* on surfaces
    containing Co, Cr, Fe, Mn, Mo, Ni, V or W. The fuel-cell recheck refuses such solutes,
    and the leaderboard reports MAE with and without them.
* **Results (all honest negatives):** capacitor 0 of 73 candidates pass (HfO₂ fails only on
  soft modes of −4 to −7 meV); fuel cell 0 of 40; insulator 0 of 69. In the insulator screen
  even the diamond, c-BN, AlN, SiC and BeO controls fail at least one gate.
* **Fixes:**
  * Out-of-memory and CUDA errors are re-raised instead of being recorded as model failures.
  * Slabs are fully periodic, which Orb requires.
  * Unphysical adsorption energies from diverged relaxations are rejected.
  * Relaxation caches serialize NumPy scalars (CHGNet).
  * Lean certificate projects keep their checker library in step with the package.
* **Docs:** credits and quotations of third-party books were removed throughout. The project
  description is now domain-neutral ("materials for energy and electronics").

## 0.2.0

TTP Arena becomes **the harness for verifiable scientific discovery**: a shared core plus domain
plugins, organized as the Industrial Intelligence Stack with L0–L5 maturity (docs/ARCHITECTURE.md).

* **Domains.** `--domain battery | superconductor | semiconductor | catalyst` on `bench`, `screen`,
  `committee`, `certify`; third-party plugins through the `ttp_arena.domains` entry point and
  `ttp-arena new-domain`.
  * Superconductor: relaxation under pressure (enthalpy hull), finite-displacement phonons
    (dynamical stability, Debye temperature, Allen–Dynes ω_log), Tc from committed λ evidence;
    bench = Debye temperatures of 26 elements vs experiment. Targets `sc-phonon-prescreen-v1`,
    `sc-conventional-v1` (lab gates for Tc, Meissner shielding, Hc2, Jc).
  * Semiconductor: band-gap heads on frozen MACE / Orb / SevenNet features trained on Matbench
    `mp_gap` (shipped in `ttp_arena/heads/`), hull and phonon stability; lead-free halide double
    perovskites. Target `pv-absorber-v1` (lab gates for optical gap, Hall mobility, stability).
  * Catalyst: fcc(111) single-atom-alloy slabs, ΔG_H*, ΔE_CO*, substitution and segregation
    energies. Target `her-saa-v1` (lab gates for η10, Tafel slope, Faradaic efficiency, stability).
* **Generic Lean checker** (`TtpArena/Generic.lean`): integer linear quantities re-derived by the
  kernel (e.g. ΔG_H* from raw energies), worst-case bounds, agreement spreads, independence by
  family, lab policies; theorems `too_few_models_rejected` and `same_family_rejected` for all domains.
* **Industrial Intelligence Stack:** `ttp-arena stack` audits the nine layers per domain;
  `ttp-arena alphafold` maps a domain onto the AlphaFold template.
* **Maturity:** `ttp-arena maturity` computes L0–L5 from evidence in the repository.
* **Core:** evidence ledger (hash-chained, evidence tiers), candidate registry (content-addressed),
  leaderboards, red teaming (`redteam`), actuation work orders (`actuate`), governance checks and
  immutable target lock (`governance`, `targets/LOCK.json`), end-to-end pipeline (`run`), `doctor`.
* **First multi-domain results** (one RTX 4090, MACE / Orb / SevenNet): benchmarks and committee screens
  for superconductors (9 candidates pass the phonon prescreen), catalysts (5 single-atom alloys pass
  `her-saa-v1`) and semiconductors (0 pass `pv-absorber-v1`, a published negative result); red-team
  reports for all three models; a shared Nb/V phonon blind spot recorded in the evidence ledger.
* Phonons use ASE's mean minimum images (removes spurious imaginary acoustic modes in even supercells).
* New logo and slogan: *Discover anything. Prove everything.*
* Relaxer supports hydrostatic pressure; MP key also read from pymatgen's config
  (`pmg config --add PMG_MAPI_KEY ...`); prior-art search takes a domain context.

## 0.1.1

* `mp_data`: derive `battery_id` locally; the Materials Project API no longer serves it.

## 0.1.0

First public release.

* `demo`, `bench`, `screen`, `committee`: multi-model screening of sodium-ion cathodes with
  MACE, Orb, SevenNet, MatterSim and UMA.
* `commit` / `verify`: salted SHA-256 pre-registration.
* `certify` / `check` / `check-submission`: Lean 4 certificates for every claim, re-checked by an
  independent Python implementation. Lab reports are certified with `LabReport.confirms`.
* `reproduce`: independent re-run of a single candidate.
* `pack`: reproducibility bundle with a SHA-256 manifest and GPU energy log.
* Target `na_cathode_v1`.
