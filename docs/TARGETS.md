# Targets

Every target is versioned JSON in `ttp_arena/targets/`, hash-locked in `LOCK.json`, written before any
results and mirrored in Lean (`Targets.lean` for the battery, `GenericTargets.lean` for every other domain).
Thresholds change only by publishing a new version. The battery target is described in [TARGET.md](../TARGET.md).
This file is generated: `python -m ttp_arena.generic --docs docs/TARGETS.md`.

## `channel-2d-v1` (two_d)

Exfoliable monolayer semiconductor for transistor channels: exfoliation energy of at most 100 meV/atom, gap of 0.8 to 2.5 eV (semilocal scale), at most 150 meV/atom above the model's own bulk hull, no structural instability, for every model family.

Raw outputs committed per model: `log10_exfoliation_meV_atom`, `band_gap_2d_eV`, `e_above_hull_eV_per_atom`, `min_phonon_freq_meV`.

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| exfoliable | `log10_exfoliation_meV_atom` |  | 2.0 | <= 100 meV/atom: weakly bound layers |
| channel_gap | `band_gap_2d_eV` | 0.8 | 2.5 | on/off ratio without too large a supply voltage |
| thermodynamic_stability | `e_above_hull_eV_per_atom` |  | 0.15 | free-standing monolayers known to exist lie below this |
| dynamical_stability | `min_phonon_freq_meV` | -2.0 |  | the soft flexural branch of a 2D sheet is tolerated to -2 meV |
| models agree | `log10_exfoliation_meV_atom` spread | | 0.2 | models agree within a factor of 1.6 |
| models agree | `band_gap_2d_eV` spread | | 0.6 | gap heads agree within 0.6 eV |
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu, Pb, Cd, Hg, Tl, Be, As |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `thickness_nm` |  | 1.5 |  | AFM step of a monolayer |
| `mobility_cm2_Vs` | 10.0 |  |  | room temperature, contact resistance removed |
| `log10_on_off_ratio` | 5.0 |  |  | switching |
| `air_retention_pct` | 90.0 |  |  | PL or Raman after 24 h in air |
| `n_samples` | 2 |  |  | independent samples or devices |

A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data).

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
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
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
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `overpotential_mV_at_10mA_cm2` |  | 100.0 |  | activity: 10 mA/cm2 below 100 mV |
| `tafel_slope_mV_per_dec` |  | 80.0 |  | fast kinetics |
| `faradaic_efficiency_H2` | 0.95 |  |  | selectivity: electrons go to H2 |
| `stability_hours` | 24.0 |  |  | stability: 24 h at 10 mA/cm2 without > 10 % activity loss |

A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data).

## `mof-co2-v1` (mof)

Synthesized, non-toxic framework for CO2 capture: working capacity of at least 4 mol/kg between 0.1 and 2.5 bar at 298 K for every model family, pores that CO2 can enter after relaxation, framework volume kept within 5 %.

Raw outputs committed per model: `co2_working_capacity_mol_kg`, `pld_A`, `volume_change_pct`.

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| capacity | `co2_working_capacity_mol_kg` | 4.0 |  | twice a typical amine-free commercial sorbent swing |
| pore_access | `pld_A` | 3.3 |  | kinetic diameter of CO2 |
| framework_integrity | `volume_change_pct` | -5.0 | 5.0 | the framework survives relaxation |
| models agree | `co2_working_capacity_mol_kg` spread | | 1.5 | models agree within 1.5 mol/kg |
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu, Pb, Cd, Hg, Tl, Be, As |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `co2_working_capacity_mol_kg` | 3.0 |  |  | isotherm 0.1 to 2.5 bar, 298 K |
| `bet_area_m2_g` | 500.0 |  |  | pores are open after activation |
| `humid_retention_pct` | 80.0 |  |  | capacity kept after 24 h at 80 % RH |
| `n_samples` | 2 |  |  | independent samples or devices |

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
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `mass_activity_A_per_mg_PGM` | 0.44 |  |  | US DOE target at 0.9 V iR-free |
| `specific_activity_mA_per_cm2` | 0.72 |  |  | US DOE target at 0.9 V iR-free |
| `mass_activity_loss_30k_cycles` |  | 0.4 |  | US DOE durability target (30,000 cycles 0.6-0.95 V) |
| `h2o2_yield` |  | 0.05 |  | 4-electron selectivity (RRDE at 0.6 V) |

A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data).

## `pb-free-ferroelectric-v1` (ferroelectric)

Lead-free ferroelectric: polar phase 2 to 60 meV/atom below its non-polar parent for every model family (re-derived in Lean from the two raw energies), point-charge polarization of at least 10 uC/cm^2, insulating, stable.

Raw outputs committed per model: `e_polar_eV_per_atom`, `e_nonpolar_eV_per_atom`, `polarization_uC_cm2`, `band_gap_eV`, `e_above_hull_eV_per_atom`, `min_phonon_freq_meV`.

Derived in Lean: `double_well_meV` — 1000 x (E(non-polar) - E(polar))

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| double_well | `double_well_meV` | 2.0 | 60.0 | deep enough to survive, shallow enough to switch |
| polarization | `polarization_uC_cm2` | 10.0 |  | useful remanent polarization |
| insulating | `band_gap_eV` | 1.5 |  | leakage (PBE scale) |
| thermodynamic_stability | `e_above_hull_eV_per_atom` |  | 0.05 | plausibly synthesizable |
| dynamical_stability | `min_phonon_freq_meV` | -0.5 |  | no imaginary modes at 0 K |
| models agree | `double_well_meV` spread | | 15.0 | models agree within 15 meV/atom |
| models agree | `polarization_uC_cm2` spread | | 15.0 | models agree within 15 uC/cm^2 |
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu, Pb, Cd, Hg, Tl, Be |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `remanent_polarization_uC_cm2` | 5.0 |  |  | PUND-corrected |
| `leakage_A_cm2` |  | 0.001 |  | at the coercive field |
| `switching_cycles_log10` | 6.0 |  |  | endurance >= 1e6 cycles |
| `n_samples` | 2 |  |  | independent samples or devices |

A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data).

## `pb-free-piezo-v1` (piezoelectric)

Lead-free piezoelectric insulator: largest piezoelectric stress coefficient of at least 1 C/m^2 for every model family, in a point group that allows the effect, stable.

Raw outputs committed per model: `log10_eij_max`, `piezo_class`, `band_gap_eV`, `e_above_hull_eV_per_atom`, `min_phonon_freq_meV`.

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| response | `log10_eij_max` | 0.0 |  | max |e_ij| >= 1 C/m^2 |
| symmetry_allowed | `piezo_class` | 1.0 |  | one of the 20 piezoelectric point groups |
| insulating | `band_gap_eV` | 1.5 |  | holds the poling field (PBE scale) |
| thermodynamic_stability | `e_above_hull_eV_per_atom` |  | 0.05 | plausibly synthesizable |
| dynamical_stability | `min_phonon_freq_meV` | -0.5 |  | no imaginary modes at 0 K |
| models agree | `log10_eij_max` spread | | 0.3 | models agree within a factor of 2 |
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu, Pb, Cd, Hg, Tl, Be |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `d33_pC_N` | 10.0 |  |  | Berlincourt meter, cross-checked by resonance |
| `loss_tangent_1kHz` |  | 0.05 |  | low loss |
| `n_samples` | 2 |  |  | independent samples or devices |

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
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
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
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Pb, Cd, Hg, Tl, Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `optical_gap_eV` | 1.0 | 1.8 |  | Shockley-Queisser sweet spot |
| `hall_mobility_cm2_per_Vs` | 10.0 |  |  | mobility: carriers reach the contacts |
| `stability_hours` | 100.0 |  |  | stability: absorption retained >= 90 % for 100 h in air |

A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data).

## `pv-slme-v1` (photovoltaic)

Non-toxic thin-film absorber with a spectroscopic limited maximum efficiency (SLME, TBmBJ scale) of at least 20 % for every model family, stable.

Raw outputs committed per model: `slme_pct`, `band_gap_eV`, `e_above_hull_eV_per_atom`, `min_phonon_freq_meV`.

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| efficiency | `slme_pct` | 20.0 |  | radiative efficiency ceiling worth a device |
| band_gap_window | `band_gap_eV` | 0.3 | 1.7 | PBE-scale solar window (PBE underestimates gaps) |
| thermodynamic_stability | `e_above_hull_eV_per_atom` |  | 0.05 | plausibly synthesizable |
| dynamical_stability | `min_phonon_freq_meV` | -0.5 |  | no imaginary modes at 0 K |
| models agree | `slme_pct` spread | | 8.0 | models agree within 8 percentage points |
| models agree | `band_gap_eV` spread | | 0.4 | gap heads agree within 0.4 eV |
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu, Pb, Cd, Hg, Tl, Be, As |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `optical_gap_eV` | 1.0 | 1.8 |  | Shockley-Queisser window |
| `pce_pct` | 5.0 |  |  | AM1.5G, masked, both scan directions |
| `stability_hours` | 100.0 |  |  | at maximum power point |
| `n_samples` | 2 |  |  | independent samples or devices |

A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data).

## `re-free-magnet-v1` (magnetic)

Rare-earth-free hard-magnet candidate: uniaxial crystal, saturation magnetization of at least 1 T in the ferromagnetic state for every model family, stable. Anisotropy and Curie temperature are lab gates: no interatomic potential predicts them.

Raw outputs committed per model: `mu0_Ms_T`, `uniaxial`, `e_above_hull_eV_per_atom`, `min_phonon_freq_meV`.

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| magnetization | `mu0_Ms_T` | 1.0 |  | theoretical energy product ceiling >= 199 kJ/m^3 |
| easy_axis_possible | `uniaxial` | 1.0 |  | hexagonal, trigonal or tetragonal |
| thermodynamic_stability | `e_above_hull_eV_per_atom` |  | 0.05 | plausibly synthesizable |
| dynamical_stability | `min_phonon_freq_meV` | -0.5 |  | no imaginary modes at 0 K |
| models agree | `mu0_Ms_T` spread | | 0.2 | models agree within 0.2 T |
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu, Pb, Cd, Hg, Tl, Be, La, Ce, Pr, Nd, Sm, Eu, Gd, Tb, Dy, Ho, Er, Tm, Yb, Lu, Y, Sc, Pt, Pd, Rh, Ir, Ru, Os, Au, Re |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `mu0_Ms_T` | 0.8 |  |  | measured at 300 K |
| `anisotropy_K1_MJ_m3` | 1.0 |  |  | uniaxial anisotropy |
| `curie_temperature_K` | 550.0 |  |  | motor operating range |
| `n_samples` | 2 |  |  | independent samples or devices |

A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data).

## `refractory-hea-v1` (hea)

Light refractory bcc high-entropy alloy: mixing enthalpy inside the solid-solution window, ideal-entropy free energy of mixing of at most -0.05 eV/atom at 1273 K (re-derived in Lean), bcc below fcc, ductile by the Pugh criterion, density of at most 8.5 g/cm^3, for every model family.

Raw outputs committed per model: `h_mix_eV_per_atom`, `ts_mix_1273K_eV_per_atom`, `e_bcc_eV_per_atom`, `e_fcc_eV_per_atom`, `density_g_cm3`, `pugh_G_over_K`.

Derived in Lean: `g_mix_1273K_eV_per_atom` — dH - T dS; `bcc_minus_fcc_eV_per_atom` — E(bcc) - E(fcc)

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| mixing_enthalpy | `h_mix_eV_per_atom` | -0.155 | 0.052 | empirical solid-solution window -15 to +5 kJ/mol |
| entropy_stabilized | `g_mix_1273K_eV_per_atom` |  | -0.05 | ideal free energy of mixing at 1273 K |
| bcc_preferred | `bcc_minus_fcc_eV_per_atom` |  | 0.0 | bcc is the lower-energy lattice |
| light | `density_g_cm3` |  | 8.5 | at or below nickel superalloys |
| ductile | `pugh_G_over_K` | 0.0 | 0.571 | Pugh criterion K/G >= 1.75 |
| models agree | `density_g_cm3` spread | | 0.4 | models agree within 0.4 g/cm^3 |
| models agree | `h_mix_eV_per_atom` spread | | 0.05 | models agree within 50 meV/atom |
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu, Pb, Cd, Hg, Tl, Be, Co, Re, Os |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `single_bcc_phase_fraction_pct` | 98.0 |  |  | XRD + EBSD after homogenization |
| `density_g_cm3` |  | 8.5 | `density_g_cm3` ± 0.3 | Archimedes |
| `compressive_yield_1273K_MPa` | 300.0 |  |  | hot strength |
| `compressive_strain_298K_pct` | 10.0 |  |  | room-temperature ductility |
| `n_samples` | 2 |  |  | independent samples or devices |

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
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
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
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu |

## `thermoelectric-v1` (thermoelectric)

Lead-free thermoelectric: large Seebeck coefficient and power factor (600 K, 1e20 cm^-3, constant relaxation time) with a low Slack lattice thermal conductivity at 300 K, stable. zT is a lab gate because no model here predicts the carrier relaxation time.

Raw outputs committed per model: `seebeck_uV_K`, `log10_power_factor`, `log10_kappa_W_mK`, `e_above_hull_eV_per_atom`, `min_phonon_freq_meV`.

| model gate (every model) | quantity | min | max | why |
|---|---|---|---|---|
| seebeck | `seebeck_uV_K` | 150.0 |  | |S| of a good degenerate semiconductor |
| power_factor | `log10_power_factor` | 3.0 |  | PF >= 1000 uW/(m K^2) |
| low_thermal_conductivity | `log10_kappa_W_mK` |  | 0.477121 | kappa_L <= 3 W/(m K) at 300 K |
| thermodynamic_stability | `e_above_hull_eV_per_atom` |  | 0.05 | plausibly synthesizable |
| dynamical_stability | `min_phonon_freq_meV` | -0.5 |  | no imaginary modes at 0 K |
| models agree | `log10_power_factor` spread | | 0.3 | models agree on the power factor within a factor of 2 |
| models agree | `log10_kappa_W_mK` spread | | 0.5 | models agree on kappa within a factor of 3.2 |
| distinct models | architecturally distinct families | 2 | | one model's blind spot is not a discovery |
| forbidden elements | | | | Tc, Pm, Po, At, Rn, Fr, Ra, Ac, Th, Pa, U, Np, Pu, Pb, Cd, Hg, Tl, Be, As |

| lab gate (confirmation) | min | max | near committed band | why |
|---|---|---|---|---|
| `zT_max` | 1.0 |  |  | figure of merit from S, sigma, kappa on the same sample |
| `seebeck_uV_K` | 100.0 |  |  | measured |S| at 600 K |
| `n_samples` | 2 |  |  | independent samples or devices |

A lab report also needs a phase-pure sample and a source (DOI or public notebook with raw data).
