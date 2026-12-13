# Changelog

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
