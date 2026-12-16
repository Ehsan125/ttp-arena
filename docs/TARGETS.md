# Targets

Every target is versioned JSON in `ttp_arena/targets/`, hash-locked in `LOCK.json`, written before any
results and mirrored in Lean (`Targets.lean` for the battery, `GenericTargets.lean` for every other domain).
Thresholds change only by publishing a new version. The battery target is described in [TARGET.md](../TARGET.md).
This file is generated: `python -m ttp_arena.generic --docs docs/TARGETS.md`.

## `dielectric-capacitor-v1` (capacitor)

High-energy-density linear dielectric for capacitors: wide band gap, high static permittivity, high intrinsic breakdown field and stored energy, thermodynamically and dynamically stable, free of lead, cadmium, arsenic, mercury, thallium and beryllium. Breakdown field (Kim law) and energy density are re-derived in Python from the committed gap, phonon cutoff and permittivity; Lean checks every gate for every model.

Raw outputs committed per model: `band_gap_eV`, `log10_eps_r`, `omega_max_THz`, `breakdown_field_MV_per_m`, `energy_density_J_per_cm3`, `e_above_hull_eV_per_atom`, `min_phonon_freq_meV`.

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| wide_gap | `band_gap_eV` | 3.0 |  | low leakage at high field and temperature (PBE scale) |
| high_permittivity | `log10_eps_r` | 1.176 |  | eps_r >= 15 (log10 15 = 1.176): beyond Al2O3 and SiO2 |
| breakdown_field | `breakdown_field_MV_per_m` | 400.0 |  | intrinsic breakdown field >= 400 MV/m |
| energy_density | `energy_density_J_per_cm3` | 15.0 |  | intrinsic stored energy >= 15 J/cm3 |
| thermodynamic_stability | `e_above_hull_eV_per_atom` |  | 0.05 | plausibly synthesizable |
| dynamical_stability | `min_phonon_freq_meV` | -0.5 |  | no imaginary modes at 0 K |
| models agree | `log10_eps_r` spread | | 0.25 | independent permittivity heads agree within a factor of 1.8 |
| models agree | `band_gap_eV` spread | | 0.5 | independent gap heads agree within 0.5 eV |
| independent models | distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu, Cd, Hg, Tl, Pb, As, Be |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `relative_permittivity_1kHz` | 15.0 |  |  | permittivity of a dense sample |
| `breakdown_strength_MV_per_m` | 200.0 |  |  | Weibull breakdown strength of real samples (below the intrinsic bound) |
| `discharged_energy_density_J_per_cm3` | 5.0 |  |  | recoverable energy from unipolar D-E loops |
| `discharge_efficiency` | 0.9 |  |  | linear dielectric: little hysteresis loss |
| `loss_tangent_1kHz` |  | 0.01 |  | low dielectric loss |

A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data).

## `her-saa-v1` (catalyst)

Hydrogen-evolution catalyst: a single-atom alloy (or pure metal) surface with near-thermoneutral hydrogen binding, a dopant that stays dissolved and at the surface, and tolerance to CO poisoning. dG_H* is re-derived in Lean from the raw slab and H2 energies.

Raw outputs committed per model: `e_slab_eV`, `e_slab_H_eV`, `e_H2_eV`, `e_slab_CO_eV`, `e_CO_eV`, `substitution_energy_eV`, `segregation_energy_eV`.

Derived in Lean: `dG_H_eV` — dG_H* = E(slab+H) - E(slab) - 1/2 E(H2) + 0.24 eV (Norskov ZPE/entropy correction); `dE_CO_eV`

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| activity | `dG_H_eV` | -0.15 | 0.15 | top of the HER volcano (Sabatier principle) |
| selectivity_co_tolerance | `dE_CO_eV` | -1.5 |  | CO must not bind so strongly that it blocks the H sites |
| alloy_stability | `substitution_energy_eV` |  | 0.3 | the dopant dissolves in the host instead of clustering |
| surface_stability | `segregation_energy_eV` |  | 0.3 | the dopant is not driven into the bulk |
| models agree | `dG_H_eV` spread | | 0.15 | models must agree on hydrogen binding |
| independent models | distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `overpotential_mV_at_10mA_cm2` |  | 100.0 |  | activity: 10 mA/cm2 below 100 mV |
| `tafel_slope_mV_per_dec` |  | 80.0 |  | fast kinetics |
| `faradaic_efficiency_H2` | 0.95 |  |  | selectivity: electrons go to H2 |
| `stability_hours` | 24.0 |  |  | stability: 24 h at 10 mA/cm2 without > 10 % activity loss |

A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data).

## `orr-pt-alloy-v1` (fuel_cell)

Oxygen-reduction cathode for PEM fuel cells: binds OH* 0.05-0.30 eV more weakly than Pt(111) with the same model (top of the ORR volcano), selective for the 4-electron path, with a stable skin and a stable alloy. ddG_OH* is re-derived in Lean from four raw slab energies and dG_O* from raw slab and molecule energies.

Raw outputs committed per model: `e_slab_eV`, `e_slab_OH_eV`, `e_ref_slab_eV`, `e_ref_slab_OH_eV`, `e_slab_O_eV`, `e_H2O_eV`, `e_H2_eV`, `skin_segregation_eV`, `formation_energy_eV_per_atom`.

Derived in Lean: `ddG_OH_vs_Pt_eV` — [E(OH*)-E(*)] - [E_Pt(OH*)-E_Pt(*)]: H2O/H2 references and ZPE-TS corrections cancel; `dG_O_eV` — dG_O* = E(O*) - E(*) - [E(H2O) - E(H2)] + 0.05 eV (Norskov 2004)

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| activity | `ddG_OH_vs_Pt_eV` | 0.05 | 0.3 | weaker OH* binding than Pt, but not past the volcano top |
| selectivity_4e | `dG_O_eV` |  | 3.02 | O-O scission beats H2O2 release (3.52 eV) by at least 0.5 eV |
| skin_stability | `skin_segregation_eV` |  | 0.0 | the pure skin is the stable termination |
| alloy_stability | `formation_energy_eV_per_atom` |  | 0.0 | the ordered alloy is stable against its elements |
| models agree | `ddG_OH_vs_Pt_eV` spread | | 0.15 | models must agree on OH* binding relative to Pt |
| independent models | distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `mass_activity_A_per_mg_PGM` | 0.44 |  |  | US DOE target at 0.9 V iR-free |
| `specific_activity_mA_per_cm2` | 0.72 |  |  | US DOE target at 0.9 V iR-free |
| `mass_activity_loss_30k_cycles` |  | 0.4 |  | US DOE durability target (30,000 cycles 0.6-0.95 V) |
| `h2o2_yield` |  | 0.05 |  | 4-electron selectivity (RRDE at 0.6 V) |

A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data).

## `power-insulator-v1` (insulator)

Thermally conducting, beryllium-free electrical insulator for power electronics: wide band gap, high intrinsic breakdown field, lattice thermal conductivity of at least 100 W/(m K) at 300 K, thermodynamically and dynamically stable. Slack thermal conductivity and the breakdown field are re-derived in Python from committed phonon quantities; Lean checks every gate for every model.

Raw outputs committed per model: `band_gap_eV`, `log10_kappa_W_mK`, `omega_max_THz`, `breakdown_field_MV_per_m`, `e_above_hull_eV_per_atom`, `min_phonon_freq_meV`.

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| wide_gap | `band_gap_eV` | 3.5 |  | electrical insulation (PBE scale; experiment is higher) |
| thermal_conductivity | `log10_kappa_W_mK` | 2.0 |  | kappa >= 100 W/(m K) at 300 K (Slack model) |
| breakdown_field | `breakdown_field_MV_per_m` | 300.0 |  | intrinsic breakdown field >= 300 MV/m |
| thermodynamic_stability | `e_above_hull_eV_per_atom` |  | 0.05 | plausibly synthesizable |
| dynamical_stability | `min_phonon_freq_meV` | -0.5 |  | no imaginary modes at 0 K |
| models agree | `log10_kappa_W_mK` spread | | 0.35 | independent force fields agree on kappa within a factor of 2.2 |
| models agree | `band_gap_eV` spread | | 0.5 | independent gap heads agree within 0.5 eV |
| independent models | distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu, Be, Cd, Hg, Tl, Pb, As |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `thermal_conductivity_W_mK` | 100.0 |  |  | laser flash on a dense ceramic at 25 C |
| `dielectric_strength_kV_per_mm` | 15.0 |  |  | AC dielectric strength (IEC 60243-1), AlN-substrate class |
| `log10_volume_resistivity_ohm_cm` | 13.0 |  |  | volume resistivity >= 1e13 ohm cm |
| `loss_tangent_1MHz` |  | 0.001 |  | low dielectric loss for switching frequencies |

A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data).

## `pv-absorber-v1` (semiconductor)

Non-toxic, stable photovoltaic absorber. The band-gap window is on the PBE scale the models are trained on (0.7-1.7 eV); PBE underestimates experimental gaps, so the lab gate uses the measured optical gap instead.

Raw outputs committed per model: `band_gap_eV`, `e_above_hull_eV_per_atom`, `min_phonon_freq_meV`.

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| band_gap_window | `band_gap_eV` | 0.7 | 1.7 | PBE-scale window for a single-junction absorber |
| thermodynamic_stability | `e_above_hull_eV_per_atom` |  | 0.05 | plausibly synthesizable |
| dynamical_stability | `min_phonon_freq_meV` | -0.5 |  | no imaginary modes at 0 K |
| models agree | `band_gap_eV` spread | | 0.3 | independent gap heads must agree within 0.3 eV |
| independent models | distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Pb, Cd, Hg, Tl, Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `optical_gap_eV` | 1.0 | 1.8 |  | Shockley-Queisser sweet spot |
| `hall_mobility_cm2_per_Vs` | 10.0 |  |  | mobility: carriers reach the contacts |
| `stability_hours` | 100.0 |  |  | stability: absorption retained >= 90 % for 100 h in air |

A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data).

## `sc-conventional-v1` (superconductor)

Conventional superconductor at near-ambient pressure with Allen-Dynes Tc >= 20 K. Phonons (omega_log) come from each uMLIP; the electron-phonon coupling lambda and mu* must come from committed electronic-structure evidence (DFPT/EPW), never from a guess.

Raw outputs committed per model: `e_above_hull_eV_per_atom`, `min_phonon_freq_meV`, `omega_log_K`, `pressure_GPa`, `lambda_ep`, `mu_star`, `tc_allen_dynes_K`.

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| thermodynamic_stability | `e_above_hull_eV_per_atom` |  | 0.05 | plausibly synthesizable |
| dynamical_stability | `min_phonon_freq_meV` | -0.5 |  | no imaginary modes |
| near_ambient_pressure | `pressure_GPa` |  | 1.0 | practical |
| coupling_evidence | `lambda_ep` | 0.01 |  | lambda must be supplied by an electron-phonon calculation |
| mu_star_range | `mu_star` | 0.08 | 0.2 | Coulomb pseudopotential inside the conventional range |
| critical_temperature | `tc_allen_dynes_K` | 20.0 |  | above liquid-hydrogen temperature; Python re-derives Tc from omega_log, lambda and mu* |
| models agree | `tc_allen_dynes_K` spread | | 10.0 | models must agree on Tc within 10 K |
| independent models | distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `tc_zero_resistance_K` |  |  | `tc_allen_dynes_K` ± 10.0 | measured Tc inside the committed band +/- 10 K |
| `tc_zero_resistance_K` | 20.0 |  |  | the target itself |
| `shielding_fraction` | 0.1 |  |  | Meissner shielding proves bulk superconductivity, not a filament |
| `upper_critical_field_T` | 1.0 |  |  | critical field: usable in a magnet or device |
| `critical_current_A_per_cm2` | 10000.0 |  |  | critical current: carries useful current |
| `pressure_GPa` |  | 1.0 |  | measured at near-ambient pressure |

A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data).

## `sc-phonon-prescreen-v1` (superconductor)

Phonon-side prerequisites for a conventional (electron-phonon) superconductor at near-ambient pressure: thermodynamically and dynamically stable, with a high logarithmic phonon frequency, agreed by independent models. Clearing it means: worth an electron-phonon (DFPT/EPW) calculation. It is NOT a Tc claim.

Raw outputs committed per model: `e_above_hull_eV_per_atom`, `min_phonon_freq_meV`, `omega_log_K`, `pressure_GPa`.

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| thermodynamic_stability | `e_above_hull_eV_per_atom` |  | 0.05 | plausibly synthesizable (model hull, enthalpy at the screening pressure) |
| dynamical_stability | `min_phonon_freq_meV` | -0.5 |  | no imaginary phonon modes beyond numerical noise |
| phonon_energy_scale | `omega_log_K` | 300.0 |  | Tc scales with omega_log in Allen-Dynes theory; MgB2-class materials sit far above this bar |
| near_ambient_pressure | `pressure_GPa` |  | 1.0 | useful materials must not need a diamond-anvil cell |
| models agree | `omega_log_K` spread | | 100.0 | if the models disagree on the phonons, the answer is 'don't know' |
| independent models | distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu |
