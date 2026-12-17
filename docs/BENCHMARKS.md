# Benchmarks: open reference sets, kernel-checked scores

A leaderboard is only as good as what it measures. TTP Arena keeps its reference sets in an
open **benchmark registry** (`ttp_arena/benchmark_data/`). Every model is scored against the same
locked rows, by the same evaluator, and every score is a **Lean theorem**. Anyone can add a
benchmark, and everyone can verify every score without trusting us.

```bash
ttp-arena benchmark list                   # what is registered, how many rows, locked or not
ttp-arena benchmark run NAME --model SPEC  # evaluate one model (results/benchmarks/NAME/)
ttp-arena benchmark certify NAME --model SPEC   # write the Lean certificate and build it
ttp-arena benchmark verify                 # rebuild every committed certificate with the Lean kernel
ttp-arena benchmark check                  # Python re-check: locks, references, certificate sums
bash scripts/run_benchmarks.sh             # every benchmark x every installed model family
```

## Registered benchmarks

22 benchmarks, 50,770 rows.

### v0.3.0

| benchmark | domain | kind | rows | quantity | source |
|---|---|---|---|---|---|
| `kappa-300k-exp-v1` | insulator | experimental | 19 | log10 κ(300 K) | measured values; per-row sources (Slack; Morelli & Slack 2006; Chen et al. *Science* 2020; Kang et al. *Nano Lett.* 2017) |
| `matbench-phonons-v1` | insulator, capacitor | DFT (DFPT) | 167 | last phonon-DOS peak (cm⁻¹) | Matbench `matbench_phonons` fold 0, cells ≤ 8 atoms (Petretto et al., *Sci. Data* 2018) |
| `matbench-dielectric-v1` | capacitor | DFT (DFPT) | 953 | refractive index | Matbench `matbench_dielectric` fold 0 (Petousis et al., *Sci. Data* 2017) |
| `mp-dfpt-permittivity-v1` | capacitor | DFT (DFPT) | 1,457 | log10 ε_r (static) | Materials Project DFPT tensors, held-out fold 0 |
| `matbench-mp-gap-v1` | semiconductor | DFT (PBE) | 21,223 | band gap (eV) | Matbench `matbench_mp_gap` fold 0 (Dunn et al., *npj Comput. Mater.* 2020) |
| `mp-pt-pd-formation-v1` | fuel_cell | DFT (GGA) | 94 | formation energy (eV/atom) | every Pt–M and Pd–M compound on the MP convex hull |
| `mamun2019-oh-v1` | fuel_cell | DFT (BEEF-vdW) | 1,211 | ΔE(OH*) (eV) | Mamun et al., *Sci. Data* 6, 76 (2019), via CatBench (Zenodo 10.5281/zenodo.20814633) |
| `mamun2019-o-v1` | fuel_cell | DFT (BEEF-vdW) | 5,662 | ΔE(O*) (eV) | same |
| `mamun2019-h-v1` | catalyst | DFT (BEEF-vdW) | 7,035 | ΔE(H*) (eV) | same |

### Added in v0.4.0

| benchmark | domain | kind | rows | quantity | source |
|---|---|---|---|---|---|
| `na-voltage-exp-v1` | battery | **experimental** | 6 | average voltage vs Na/Na⁺ (V) | measured voltages compiled by Vepa, arXiv:2606.23725 (per-row DOIs) |
| `hea-density-exp-v1` | hea | **experimental** | 22 | density (g/cm³) | Borg et al., *Sci. Data* 7, 430 (2020) |
| `hea-youngs-exp-v1` | hea | **experimental** | 32 | Young's modulus (GPa) | same |
| `smidt-double-well-v1` | ferroelectric | DFT | 45 | double-well depth (meV/atom) | Smidt et al., *Sci. Data* 7, 72 (2020) |
| `smidt-polarization-v1` | ferroelectric | DFT (Berry phase) | 45 | polarization (µC/cm²) | same |
| `jarvis-seebeck-v1` | thermoelectric | DFT | 2,800 | Seebeck coefficient, 600 K (µV/K) | JARVIS-DFT 3D, Choudhary et al. (2020) |
| `jarvis-powerfactor-v1` | thermoelectric | DFT | 2,800 | log10 power factor | same |
| `jarvis-magnetization-v1` | magnetic | DFT | 2,800 | µ₀M_s (T) | same |
| `jarvis-slme-v1` | photovoltaic | DFT (TBmBJ) | 1,949 | SLME (%) | same |
| `jarvis-piezo-v1` | piezoelectric | DFT (DFPT) | 501 | log10 largest e_ij | same |
| `jarvis-2d-gap-v1` | two_d | DFT (OptB88vdW) | 221 | monolayer band gap (eV) | JARVIS-DFT 2D |
| `matbench-jdft2d-v1` | two_d | DFT | 128 | log10 exfoliation energy | Matbench fold 0 |
| `hmof-co2-v1` | mof | simulation (GCMC) | 1,600 | CO₂ working capacity (mol/kg) | hMOF, Bobbitt et al. (2016) |

Read these with care:

* `na-voltage-exp-v1` has **six** rows. It can show a large error; it cannot rank models.
* `hea-youngs-exp-v1` keeps two implausibly low values (16.6 and 36 GPa) exactly as compiled. They inflate every model's error.
  Removing them after seeing scores would be tuning the benchmark.
* The JARVIS, hMOF and Matbench rows are held-out fold 0: no shipped head was trained on them. The potentials themselves may have
  seen the structures ([OVERLAP.md](OVERLAP.md)).
* `hmof-co2-v1` is a classical simulation, not a measurement.

Why the v0.3.0 sets: Matbench is the community standard for structure-to-property models, with fixed
splits. The Materials Project DFPT set is the largest consistent dielectric dataset. The
Mamun et al. set is the largest consistent DFT adsorption-energy set on bimetallic surfaces; it
underlies the OC20/CatBench evaluations. The thermal-conductivity table is measured, not
computed, because a domain cannot pass L1 against its own approximations. The property-head
benchmarks use the held-out Matbench fold 0, which no shipped head was trained on.

The Mamun benchmarks keep about 98 % of the published OH*/O*/H* reactions. The input file is
pinned by SHA-256 and matches Zenodo's published MD5. Every reaction energy was re-derived as Σν·E_DFT
and agrees with the published value to 10⁻⁴ eV. A model-independent geometry check
(`ttp_arena.catbench.geometry_problem`) removes mislabelled rows: a dissociated or desorbed
adsorbate, an adsorbate below the top layer, or a reconstructed slab. That last check compares
sorted interatomic distances, so it does not depend on the frame the structures are stored in.

Scores for every model family are in [LEADERBOARD.md](LEADERBOARD.md#registered-benchmarks). For
surface benchmarks, the leaderboard also reports the MAE on surfaces without a GGA+U metal:

> **Finding (v0.3.0).** Every Materials-Project-trained potential fails for O-containing adsorbates
> on surfaces with Co, Cr, Fe, Mn, Mo, Ni, V or W. The Materials Project computes oxides of these
> metals with GGA+U, so the models learn the +U energy scale whenever O sits near them, even on a
> metallic surface. On `mamun2019-o-v1`, MACE's MAE is 0.32 eV without such a metal and 4.7 eV
> with one. The fuel-cell domain therefore refuses Pt₃Ni/Pt₃Co-type candidates in its recheck
> until a family trained on surface data is added.

## What a benchmark is

```
ttp_arena/benchmark_data/<name>/
  benchmark.json   name, version, domain, quantity, unit, kind (experimental | dft | literature),
                   source (DOI), license, evaluator, description, covers (coverage tags),
                   optional inputs {url, file, sha256} for large external data
  reference.csv    id, value (+ inputs the evaluator needs)
  *.json.gz        optional structures (byte-reproducible)
ttp_arena/benchmark_data/LOCK.json   SHA-256 of every released benchmark
```

Rules, enforced by `ttp-arena benchmark check`, `ttp-arena governance` and CI:

1. **Immutable once locked.** Any change to a locked benchmark fails CI. A correction is a new
   version (`-v2`), and the old one stays, so old scores stay comparable.
2. **Sourced and licensed.** Every benchmark names its origin (DOI) and license. Experimental and
   computed references are labelled as such; the leaderboard shows the kind.
3. **Reproducible.** `scripts/build_benchmarks.py` rebuilds the built-in folders byte for byte
   from their primary sources. External inputs are pinned by SHA-256; a mirror with different
   bytes is refused.
4. **Same evaluation for everybody.** An evaluator (`@evaluator` in `ttp_arena/benchmarks.py`)
   turns a model into one prediction per row: `head:<property>`, `phonon_last_peak`,
   `slack_kappa`, `formation_energy`, `adsorption_energy`, `electrode_voltage`, `alloy:density`,
   `alloy:youngs` or `ferroelectric_pair:*`.
5. **Failures count.** A row a model fails on is not silently dropped. It is listed as `failed`
   next to the MAE on the leaderboard.

## What Lean proves

For every (benchmark, model) pair, `ttp-arena benchmark certify` writes the locked reference values
and the model's predictions as integers (natural unit × 10⁶) into Lean modules:

* `Bench_<id>_s<k>.lean`, one per shard of at most 2,000 rows. `shard_sum` states the exact sum
  of |prediction − reference|. The kernel recomputes it from the raw lists (`decide +kernel`).
* `Bench_<id>.lean` holds the summary. It contains:
  * the benchmark name, the reference SHA-256 from `LOCK.json`, the model and its family;
  * `total_from_shards`, which states that the total is the sum of the shard theorems;
  * `mae_is`, which states that the MAE in micro-units is exactly the printed number: the
    smallest integer bound with `total ≤ bound·n` (see `Score.maeIs` in `TtpArena/Bench.lean`).

Change one prediction, one reference value or the claimed total, and the build fails. The
certificates are committed next to the results (`results/benchmarks/<name>/lean/`), so
`ttp-arena benchmark verify` rebuilds them on any machine with Lean 4 installed.

What Lean does *not* prove: that the predictions came from the model named. That is what
re-running is for: `ttp-arena benchmark run` is deterministic, and the result files carry the
GPU, wall time and energy.

## Contribute a benchmark

1. Put the data in a CSV with `id,value` (and whatever the evaluator needs, e.g. `formula`,
   `prototype`, `a_A`). It must come from a citable, openly licensed source, with one row per
   independent measurement or calculation.
2. `ttp-arena benchmark new NAME-v1 --domain D --reference data.csv --quantity Q --unit U --kind K --source DOI --license L --evaluator E --description "..." [--covers tag]`
3. `ttp-arena benchmark run NAME-v1 --model SPEC` for at least two model families, then
   `ttp-arena benchmark certify NAME-v1 --model SPEC` for each.
4. Open a pull request with the benchmark folder, `results/benchmarks/NAME-v1/` and its `lean/` folder.
5. A maintainer reviews the source and the license, runs `ttp-arena benchmark lock`, and merges.
   The leaderboard (`ttp-arena leaderboard --write docs/LEADERBOARD.md`) picks it up.

**Coverage tags.** A domain lists the quantities it needs a reference for in `coverage_needs`
(for example, the fuel-cell domain needs `activity`). A registered benchmark with results whose
`covers` includes that tag closes the gap in the maturity report. This is how reference data
moves a domain from L0 to L1.
