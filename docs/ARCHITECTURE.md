# Architecture: the harness for verifiable scientific discovery

> We don't want to be the people who discover every material. We want to build the infrastructure
> that allows anyone, anywhere, to discover materials, and prove that those discoveries are real.

TTP Arena starts from one idea: a problem is not solved when an AI can do it once. It is solved when the whole process becomes
measurable, repeatable, reliable, scalable and, eventually, cheap enough to run like a utility.
This document maps that framework onto code. Every concept below corresponds to a module or command
you can run, and two commands audit it per domain:

```bash
ttp-arena stack      # the nine layers of the Industrial Intelligence Stack: implemented / partial / missing
ttp-arena maturity   # L0–L5, computed from evidence in this repository, never self-declared
```

**TTP** stands for *time to property*: how long it takes to go from an idea to a verified material
property. The arena is infrastructure to measure that time, and potentially to shrink it; whether it does is an open
question ([TTP.md](TTP.md)).

---

## 1. From one problem to a class of problems

There are two ways to have impact.

| The hero | The harness builder |
|---|---|
| personally discovers one battery material | builds the environment in which thousands of people discover materials |
| impact is tied to one discovery | impact compounds through everyone else's contributions |
| builds a private evaluation pipeline | provides common rules everyone can reuse |

TTP Arena separates discovery into two independent responsibilities. **Researchers are free to
innovate** (new models, new generators, new candidates). **The infrastructure provides common
verification rules** (targets, pre-registration, proofs, reproduction, lab confirmation). Someone can
publish a completely new AI architecture tomorrow and only has to plug it in; they never rewrite the
verification system.

| Contributor | Contributes | Uses |
|---|---|---|
| AI researchers | prediction models (`calculators.py`, `heads.py`, `train-head`) | `bench`, leaderboards |
| Materials scientists | candidates and generators | `screen`, `registry`, `commit` |
| GPU contributors | compute | `run`, `reproduce`, energy logs |
| Computational scientists | DFT / DFPT / EPW checks | `ledger add --kind dft`, `actuate` work orders |
| Laboratories | experimental evidence | lab reports checked by Lean (`LabReport.confirms`, `GLab.confirms`) |
| Independent verifiers | Lean re-checks, reproductions, red teaming | `check`, `reproduce`, `redteam` |

What comes out is shared scientific knowledge: verified candidates, **failed predictions**,
experimental evidence and reproducible discoveries.

## 2. The extended architecture

```
┌─────────────────────────────────────────── TTP Core ───────────────────────────────────────────┐
│ Candidate registry · Benchmarking · Commit protocol · Evidence ledger · Reproducibility ·       │
│ Leaderboards · Lean 4 + Python dual verification · Governance · Maturity & stack audits        │
└──────┬────────────┬─────────────┬─────────────┬────────────┬────────────┬────────────┬─────────┘
    Battery    Superconductor Semiconductor  Catalyst    Capacitor   Fuel cell   Insulator   … your plugin
    voltage,   Tc, pressure,  band gap,      activity,   ε_r, E_b,   ORR activity gap, κ, E_b,  (`ttp-arena
    capacity,  Hc2, Jc        mobility,      selectivity energy      selectivity, stability   new-domain`)
    swelling                  stability      stability   density     durability
┌──────┴────────────┴─────────────┴─────────────┴────────────┴────────────┴────────────┴─────────┐
│ Shared scientific evidence infrastructure                                                       │
│ Computational results · Experimental data · DOI-backed publications · Independent lab records   │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```

| Core component | Module | Command |
|---|---|---|
| Candidate registry | `registry.py`: content-addressed key per crystal, deduplicated across people and generators | `ttp-arena registry add/list` |
| Benchmarking | domain `run_bench`, `metrics.py`, controls in every screen | `ttp-arena bench --domain D` |
| Commit protocol | `commit.py`: salted SHA-256 pre-registration | `ttp-arena commit` / `verify` |
| Evidence ledger | `ledger.py`: append-only, hash-chained, tiered evidence | `ttp-arena ledger add/verify/list` |
| Reproducibility | saved input structures, caches, `pack.py` manifest, `reproduce` | `ttp-arena reproduce`, `pack` |
| Leaderboards | `leaderboard.py`, per domain, primary metric + CI | `ttp-arena leaderboard` |
| Dual verification | `TtpArena/Basic.lean` (battery), `TtpArena/Generic.lean` (all other domains), Python mirrors | `ttp-arena certify`, `check` |

### The fifteen built-in domains

| Domain | Properties | Models (one virtualenv per family on the RTX 4090 box) | What the models cannot decide (committed evidence or lab) |
|---|---|---|---|
| **Battery** (first application) | voltage, capacity, stability, swelling | MACE-MPA-0, Orb v3 conservative, SevenNet-MF-OMPA as uMLIPs | kinetics; final truth is a coin cell |
| **Superconductor** | Tc, pressure, critical field, critical current | the same uMLIPs as **phonon engines** (finite-displacement force constants → θ_D, ω_log, dynamical stability; relaxation under pressure) | electron–phonon coupling λ (DFPT/EPW), Hc2 and Jc (lab) |
| **Semiconductor** | band gap, mobility, stability | **band-gap heads**: MLPs trained on frozen MACE / Orb / SevenNet features (Matbench `mp_gap`), plus the same backbones for hull and phonons | mobility (lab Hall measurement), HSE-level gaps |
| **Catalyst** | activity, selectivity, stability | uMLIPs on fcc(111) slabs: ΔG_H\*, ΔE_CO\*, substitution and segregation energies; UMA (OC20 task) recommended as catalysis specialist | solvent, field and coverage effects; H\* calibrated on Mamun et al. (DFT, not measured activity) |
| **Capacitor** | permittivity, breakdown field, energy density, stability | **dielectric heads** per family (refractive index on Matbench `dielectric`, ε_total on MP DFPT, band gap) on frozen MACE / Orb / SevenNet / CHGNet / MatterSim features; the same backbones for phonons (ω_max) and hull; intrinsic breakdown from the Kim–Pilania–Ramprasad law | ferroelectric/anharmonic ε, dielectric loss, extrinsic breakdown (lab) |
| **Fuel cell** | ORR activity, 4e⁻ selectivity, skin and alloy stability | five uMLIP families on Pt-/Pd-skin L1₂ alloy slabs: ΔΔG_OH\* vs Pt with the same model, ΔG_O\*, ΔG_OOH\*, U_L, segregation and formation energies | solvent, potential and coverage effects; nanoparticle shape; MP-trained potentials fail for O/OH near GGA+U metals (measured, recheck refuses them) |
| **Insulator** | band gap, breakdown field, thermal conductivity, stability | band-gap heads + **phonons at three volumes** per family: θ_D, Grüneisen γ, Slack κ(300 K); MatterSim (finite-T training) and CHGNet join the three original families | κ beyond the Slack model (phono3py/BTE work orders), extrinsic breakdown (lab) |

| **Thermoelectric** | Seebeck coefficient, power factor, lattice κ | transport heads (JARVIS) + quasi-harmonic phonons (Slack κ) | relaxation time, dopability, zT (lab) |
| **Photovoltaic** | SLME, band gap, stability | SLME and band-gap heads, hull, phonons | defects, contacts, device efficiency (lab) |
| **Magnetic** | saturation magnetization, stability, uniaxial lattice | magnetization head, hull, phonons | anisotropy, Curie temperature, magnetic order |
| **Piezoelectric** | largest e_ij, band gap, point group | piezo head (the weakest in the package), symmetry, hull, phonons | d₃₃, losses, depolarization |
| **Ferroelectric** | double-well depth, polarization, stability | potentials on polar/non-polar pairs; point-charge polarization | Born charges, coercive field, T_C |
| **MOF** | CO₂ working capacity, pore size, framework stability | capacity head (hMOF, GCMC), geometry of the model-relaxed framework | chemisorption, water stability, measured uptake |
| **High-entropy alloy** | mixing free energy, bcc preference, density, elastic moduli | potentials on seeded quasi-random supercells | short-range order, intermetallics, yield strength |
| **2D material** | exfoliation energy, monolayer gap, stability | exfoliation and 2D-gap heads, phonons | dispersion, quasi-particle gap, mobility |

The eight domains from Thermoelectric on were added in v0.4.0 and run with all five families. They share one driver
(`ttp_arena/domains/driver.py`).

Every domain is a `Domain` object (`ttp_arena/domains/base.py`) that declares the layers of the
stack below. Third parties publish their own domain through the `ttp_arena.domains` entry point.

## 3. The Industrial Intelligence Stack, layer by layer

"AI is only Layer 5. The other layers turn a model into a reliable industrial capability."

| # | Layer | Role | TTP Arena implementation |
|---|---|---|---|
| 9 | Distribution and Maintenance | the scale | PyPI with Trusted Publishing, domain plugins via entry points, `new-domain` scaffold, `doctor`, Dependabot + CI, leaderboards |
| 8 | Governance and Incentives | the rules | [GOVERNANCE.md](../GOVERNANCE.md), immutable targets (`targets/LOCK.json`), hash-chained ledger, outcome bounties as Lean predicates, maintainers and code of conduct |
| 7 | Verification and Red Teaming | the immune system | Lean 4 kernel + independent Python checker, `reproduce`, `redteam` (invariance, extensivity, force consistency, tamper probes), CI on every PR |
| 6 | Actuation | the hands | `actuate`: DFT input decks, lab protocols, lab-report templates, pre-registration text; `run` executes the whole funnel |
| 5 | Model Layer | the brain | uMLIP registry (`calculators.py`), property heads (`heads.py`), phonons (`phonons.py`), surfaces (`surfaces.py`), committee of architecturally distinct families |
| 4 | Targeting System | the harness | versioned targets with worst-case gates, benchmarks with controls, pre-registration, agreement (spread) gates, lab policies fixed in advance |
| 3 | Observability | the eyes | declared observables, the hash-locked benchmark registry (`ttp_arena/benchmark_data/`, Lean-certified scores, `coverage_needs`/`covers` tags), GPU energy per run, relaxation and phonon caches, result JSONs, evidence ledger |
| 2 | Task Taxonomy | the map | `Domain.tasks`: input, output, success condition and command for every unit of work |
| 1 | Purpose and Payoff | the goal | `Domain.purpose` / `payoff`; e.g. "find Co- and Li-free Na cathodes that store grid electricity more cheaply" |

Workflow, bottom to top: define the outcome → break it into tasks → collect measurable evidence →
build automated evaluation → run models → connect them to real-world actions → verify and attack-test
continuously → align funding and accountability → distribute and maintain as a reliable service.

## 4. The maturation curve: L0 → L5

| Level | State | Human role | AI role | How a TTP domain gets there |
|---|---|---|---|---|
| L0 Ill-posed | we don't agree what success means | does everything intuitively | none | (start) |
| L1 Measurable | we can measure performance | performs and measures | scorekeeper | purpose, locked targets, declared reference data, a published benchmark covering every primary target quantity |
| L2 Repeatable | we know how to do it consistently | follows SOPs | assistant | complete task taxonomy, benchmarks from ≥ 2 model families, reproducible screens, lab protocol fixed in advance |
| L3 Automated | AI executes most routine tasks | supervisor and exception handler | primary executor | ≥ 80 % of computational tasks automated (an illustrative threshold), an end-to-end `run` on record, Lean + Python verification, red-team reports for ≥ 2 models |
| L4 Industrialized | verified outcomes, economically, at scale | architect and auditor | delivers verified outcomes | external submissions, a DOI-backed lab confirmation, ≥ 3 independent reproductions, ≥ 3 families on the leaderboard, cost per run reported |
| L5 Commoditized | a widely available utility | consumer, governor, purpose-setter | invisible utility | ≥ 3 independent labs, ≥ 2 independent verifier implementations, ≥ 10 external submissions, ≥ 2 independent operators |

The four transformations: **intuition → measurement** (L0→L1), **individual expertise → standard
procedures** (L1→L2), **manual → machine execution** (L2→L3), **labour economics → outcome
economics** (L3→L4→L5).

The live status is in [MATURITY.md](MATURITY.md), regenerated by `ttp-arena maturity --write docs/MATURITY.md`.
Every criterion is computed from files anyone can inspect, so a level can only rise by doing the
work, and L4 and L5 require other people. The key architectural insight: **TTP Arena does not need
to discover a material to mature. It needs to become more reliable at letting other people discover
and verify materials.** That is the difference between a scientific experiment and scientific
infrastructure.

L5 is a proposed end state, not a guarantee. Physical constraints, regulation, liability and the
need for real synthesis may keep some domains below it.

## 5. The AlphaFold template

The table shows the seven older domains; `ttp-arena alphafold --domain D` prints it for all fifteen.

AlphaFold's lesson is not its network; it is the process that made the breakthrough possible.
Four ingredients came first, then scaled computation:

| Ingredient | AlphaFold | Battery | Superconductor | Semiconductor | Catalyst | Capacitor | Fuel cell | Insulator |
|---|---|---|---|---|---|---|---|---|
| 1. Purpose | structure from sequence | cheap Na cathodes | high-Tc conventional SC at ambient pressure | lead-free PV absorber | Pt-lean HER catalyst | high-energy-density, lead-free capacitor dielectric | Pt-lean ORR cathode | Be-free, heat-conducting power insulator |
| 2. Task taxonomy | sequence in, coordinates out | structures in, V / capacity / ΔV / E_hull out | structure in, phonons / Tc out | structure in, gap / E_hull out | slab in, ΔG_H\* / ΔE_CO\* out | structure in, ε / E_g / ω_max / E_b / U out | skin slab in, ΔΔG_OH\* / ΔG_O\* / U_L out | structure in, E_g / γ / κ / E_b out |
| 3. Observability (the **PDB**) | Protein Data Bank | MP Na electrodes, experimental voltages | Kittel Debye temperatures, known SC controls | Matbench `mp_gap` (106k), MP gaps | experimental lattice constants, pure-metal controls | Matbench `dielectric`, MP DFPT ε (7k), Matbench `phonons` | MP Pt–M / Pd–M formation energies, Mamun et al. OH\*/O\* (6.9k DFT reactions) | measured κ(300 K) of 19 crystals, Matbench `phonons` |
| 4. Targeting (the **CASP**) | blind, independent evaluation | pre-registered, Lean-checked gates; lab policy | same | same | same | same | same | same |
| Then: models + compute | Evoformer on TPUs | 3 uMLIP families on one GPU | uMLIPs as phonon engines | heads on frozen uMLIPs | uMLIPs on slabs | 5 families: dielectric heads + phonons | 5 uMLIP families on alloy slabs | 5 families: quasi-harmonic phonons |

`ttp-arena alphafold --domain D` prints this mapping for any domain, including plugins.

### The dog-house evolution, applied to TTP Arena

1. **The first box: define the purpose.** "Better batteries" becomes a versioned target with numbers (`na-cathode-v1`).
2. **The requirements: task taxonomy.** The target becomes specific properties and computational tasks (`Domain.tasks`).
3. **The sensors: observability.** An open benchmark registry anyone can extend (every score a Lean theorem), controls in every screen, energy logs, the evidence ledger.
4. **The standard winter test: targeting.** Thresholds are fixed *before* evaluating any design and never edited afterwards (`LOCK.json`, pre-registration). Nobody grades their own homework.
5. **The improvements: models and compute.** Several architecturally distinct model families, compared on public benchmarks.
6. **The production design: reproducibility.** Commitments, saved structures, packs and certificates let a stranger rebuild the result.
7. **The summer test: new conditions.** Domains, pressures, labs and red-team probes challenge predictions outside the conditions they were tuned on; a new domain (superconductors) is the test of whether the methodology generalizes.

| Don't build | Build instead |
|---|---|
| one AI model that predicts every property | a registry of specialised domain models |
| one universal benchmark | domain-specific, rigorous benchmarks |
| one generic definition of success | scientific targets per domain |
| predictions presented as discoveries | separate computational and experimental evidence (ledger tiers) |
| a closed scoreboard controlled by one model developer | open, independently reproducible evaluation |

## 6. The harness that builds harnesses

A scientific community configures a new domain with seven things, and the core supplies the rest:

1. the scientific domain and its purpose,
2. a candidate representation (crystal, slab, molecule, …),
3. AI prediction models,
4. mathematical acceptance criteria (a target with gates),
5. independent verification procedures,
6. experimental validation protocols (a lab policy),
7. public evidence and reproducibility standards.

`ttp-arena new-domain solid_electrolyte` writes that package. Its stack audit and maturity start at L0
like everyone else's.

## 7. Why open verification matters now: the lock-in

Benchmarks, data rights and compute supply chains chosen today become the standards that decades
inherit, the way QWERTY outlived the typewriter. An evaluation that rewards convincing answers
steers capital and talent towards persuasion; one that rewards **independently verified
discoveries** steers them towards science. TTP Arena's choices are deliberate: open targets,
pre-registration, kernel-checked claims, published negative results and evidence tiers that never
let a prediction pass as a discovery.

The strategic question is not only "can AI solve scientific problems?" but also "who decides which
problems, which evidence counts, and who controls the infrastructure?" Our answer: open targets,
open evidence, open code.

## 8. The argument in five steps

| Stage | The general framework | TTP Arena |
|---|---|---|
| Hypothesis | expertise can be industrialized if work becomes measurable, decomposable and executable | AI can accelerate materials discovery |
| Thesis | build the Industrial Intelligence Stack | build a system that verifies AI-generated discoveries |
| Antithesis | automation alone does not create a solved domain: wrong outputs, unusual conditions, cost, safety | one system or researcher cannot solve every problem; uMLIPs cannot see electrons, solvents or kinetics; predictions are not discoveries |
| Interthesis | standardized procedures, rigorous targets, adversarial verification, governance, independent evaluation | shared core, domain plugins, committees of architecturally distinct models, Lean proofs, red teaming, evidence tiers |
| Rethesis | a domain matures into an industrialized, then commoditized service when outputs are reliable, repeatable, affordable and independently verifiable | reusable verification infrastructure across domains, where an unknown researcher makes a discovery that would have been harder to establish without it |

### Three lessons built into the code

1. **Automate the evaluation before automating the work.** Targets, benchmarks and checkers exist before screens; L3 cannot be reached without L1 and L2.
2. **AI is only one layer.** The model registry is one module among the stack's nine layers.
3. **Solved does not mean humans are unnecessary.** Humans set purposes (targets), handle exceptions (red-team failures, disagreements), run labs and govern.

## 9. Roadmap to 2035

| Horizon | Milestones |
|---|---|
| 2026–2027 | battery at L3 with external submissions; benchmarks from ≥ 5 families in every domain; λ evidence pipeline (EPW work orders); DOI-backed HER and ORR activity references; DFPT permittivity and BTE thermal-conductivity evidence for capacitor and insulator hits; first community plugin |
| 2028–2029 | first lab-confirmed claims (L4 battery); independent verifier re-implementation; solid-oxide fuel-cell electrolytes, and solid-electrolyte plugins; outcome bounties paid against Lean predicates |
| 2030–2032 | several independent operators and labs per domain (L4 across domains); self-driving-lab actuation through the work-order format; generative models as first-class candidate sources |
| 2033–2035 | a widely adopted, interoperable verification utility (L5 where physics and regulation allow): any claim of an AI-discovered material arrives with a TTP commitment, certificate and evidence trail |

Illustrative future domains are not validated capabilities until their own maturity report says so.
