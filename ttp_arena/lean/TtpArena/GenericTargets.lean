import TtpArena.Generic

/-! Generic-domain targets. AUTO-GENERATED from `ttp_arena/targets/*.json` by
    `python -m ttp_arena.generic`; a unit test fails if this file and the JSON differ. -/

namespace TtpArena.Generic

/-- Exfoliable monolayer semiconductor for transistor channels: exfoliation energy of at most 100 meV/atom, gap of 0.8 to 2.5 eV (semilocal scale), at most 150 meV/atom above the model's own bulk hull, no structural instability, for every model family.
    Mirrors `ttp_arena/targets/channel_2d_v1.json` (checked by `tests/test_domains.py`). -/
def channel2dV1 : GTarget :=
  { name := "channel-2d-v1"
    domain := "two_d"
    nRaw := 4
    quantities :=
     [ { terms := [(0, 1)], const := 0, den := 1 },
      { terms := [(1, 1)], const := 0, den := 1 },
      { terms := [(2, 1)], const := 0, den := 1 },
      { terms := [(3, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := none, hi := some 2000000 },
      { quantity := 1, lo := some 800000, hi := some 2500000 },
      { quantity := 2, lo := none, hi := some 150000 },
      { quantity := 3, lo := some (-2000000), hi := none } ]
    spreads := [{ quantity := 0, maxSpread := 200000 }, { quantity := 1, maxSpread := 600000 }]
    minModels := 2
    forbidden := [4, 33, 43, 48, 61, 80, 81, 82, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [ { value := 0, lo := none, hi := some 1500000, near := none },
      { value := 1, lo := some 10000000, hi := none, near := none },
      { value := 2, lo := some 5000000, hi := none, near := none },
      { value := 3, lo := some 90000000, hi := none, near := none },
      { value := 4, lo := some 2000000, hi := none, near := none } ] }

/-- High-energy-density linear dielectric for capacitors: wide band gap, high static permittivity, high intrinsic breakdown field and stored energy, thermodynamically and dynamically stable, free of lead, cadmium, arsenic, mercury, thallium and beryllium. Breakdown field (Kim law) and energy density are re-derived in Python from the committed gap, phonon cutoff and permittivity; Lean checks every gate for every model.
    Mirrors `ttp_arena/targets/dielectric_capacitor_v1.json` (checked by `tests/test_domains.py`). -/
def dielectricCapacitorV1 : GTarget :=
  { name := "dielectric-capacitor-v1"
    domain := "capacitor"
    nRaw := 7
    quantities :=
     [ { terms := [(0, 1)], const := 0, den := 1 },
      { terms := [(1, 1)], const := 0, den := 1 },
      { terms := [(2, 1)], const := 0, den := 1 },
      { terms := [(3, 1)], const := 0, den := 1 },
      { terms := [(4, 1)], const := 0, den := 1 },
      { terms := [(5, 1)], const := 0, den := 1 },
      { terms := [(6, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := some 3000000, hi := none },
      { quantity := 1, lo := some 1176000, hi := none },
      { quantity := 3, lo := some 400000000, hi := none },
      { quantity := 4, lo := some 15000000, hi := none },
      { quantity := 5, lo := none, hi := some 50000 },
      { quantity := 6, lo := some (-500000), hi := none } ]
    spreads := [{ quantity := 1, maxSpread := 250000 }, { quantity := 0, maxSpread := 500000 }]
    minModels := 2
    forbidden := [4, 33, 43, 48, 61, 80, 81, 82, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [ { value := 0, lo := some 15000000, hi := none, near := none },
      { value := 1, lo := some 200000000, hi := none, near := none },
      { value := 2, lo := some 5000000, hi := none, near := none },
      { value := 3, lo := some 900000, hi := none, near := none },
      { value := 4, lo := none, hi := some 10000, near := none } ] }

/-- Hydrogen-evolution catalyst: a single-atom alloy (or pure metal) surface with near-thermoneutral hydrogen binding, a dopant that stays dissolved and at the surface, and tolerance to CO poisoning. dG_H* is re-derived in Lean from the raw slab and H2 energies.
    Mirrors `ttp_arena/targets/her_saa_v1.json` (checked by `tests/test_domains.py`). -/
def herSaaV1 : GTarget :=
  { name := "her-saa-v1"
    domain := "catalyst"
    nRaw := 7
    quantities :=
     [ { terms := [(1, 2), (0, (-2)), (2, (-1))], const := 480000, den := 2 },
      { terms := [(3, 1), (0, (-1)), (4, (-1))], const := 0, den := 1 },
      { terms := [(5, 1)], const := 0, den := 1 },
      { terms := [(6, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := some (-150000), hi := some 150000 },
      { quantity := 1, lo := some (-1500000), hi := none },
      { quantity := 2, lo := none, hi := some 300000 },
      { quantity := 3, lo := none, hi := some 300000 } ]
    spreads := [{ quantity := 0, maxSpread := 150000 }]
    minModels := 2
    forbidden := [43, 61, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [ { value := 0, lo := none, hi := some 100000000, near := none },
      { value := 1, lo := none, hi := some 80000000, near := none },
      { value := 2, lo := some 950000, hi := none, near := none },
      { value := 3, lo := some 24000000, hi := none, near := none } ] }

/-- Synthesized, non-toxic framework for CO2 capture: working capacity of at least 4 mol/kg between 0.1 and 2.5 bar at 298 K for every model family, pores that CO2 can enter after relaxation, framework volume kept within 5 %.
    Mirrors `ttp_arena/targets/mof_co2_v1.json` (checked by `tests/test_domains.py`). -/
def mofCo2V1 : GTarget :=
  { name := "mof-co2-v1"
    domain := "mof"
    nRaw := 3
    quantities :=
     [ { terms := [(0, 1)], const := 0, den := 1 },
      { terms := [(1, 1)], const := 0, den := 1 },
      { terms := [(2, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := some 4000000, hi := none },
      { quantity := 1, lo := some 3300000, hi := none },
      { quantity := 2, lo := some (-5000000), hi := some 5000000 } ]
    spreads := [{ quantity := 0, maxSpread := 1500000 }]
    minModels := 2
    forbidden := [4, 33, 43, 48, 61, 80, 81, 82, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [ { value := 0, lo := some 3000000, hi := none, near := none },
      { value := 1, lo := some 500000000, hi := none, near := none },
      { value := 2, lo := some 80000000, hi := none, near := none },
      { value := 3, lo := some 2000000, hi := none, near := none } ] }

/-- Oxygen-reduction cathode for PEM fuel cells: binds OH* 0.05-0.30 eV more weakly than Pt(111) with the same model (top of the ORR volcano), selective for the 4-electron path, with a stable skin and a stable alloy. ddG_OH* is re-derived in Lean from four raw slab energies and dG_O* from raw slab and molecule energies.
    Mirrors `ttp_arena/targets/orr_pt_alloy_v1.json` (checked by `tests/test_domains.py`). -/
def orrPtAlloyV1 : GTarget :=
  { name := "orr-pt-alloy-v1"
    domain := "fuel_cell"
    nRaw := 9
    quantities :=
     [ { terms := [(1, 1), (0, (-1)), (3, (-1)), (2, 1)], const := 0, den := 1 },
      { terms := [(4, 1), (0, (-1)), (5, (-1)), (6, 1)], const := 50000, den := 1 },
      { terms := [(7, 1)], const := 0, den := 1 },
      { terms := [(8, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := some 50000, hi := some 300000 },
      { quantity := 1, lo := none, hi := some 3020000 },
      { quantity := 2, lo := none, hi := some 0 },
      { quantity := 3, lo := none, hi := some 0 } ]
    spreads := [{ quantity := 0, maxSpread := 150000 }]
    minModels := 2
    forbidden := [43, 61, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [ { value := 0, lo := some 440000, hi := none, near := none },
      { value := 1, lo := some 720000, hi := none, near := none },
      { value := 2, lo := none, hi := some 400000, near := none },
      { value := 3, lo := none, hi := some 50000, near := none } ] }

/-- Lead-free ferroelectric: polar phase 2 to 60 meV/atom below its non-polar parent for every model family (re-derived in Lean from the two raw energies), point-charge polarization of at least 10 uC/cm^2, insulating, stable.
    Mirrors `ttp_arena/targets/pb_free_ferroelectric_v1.json` (checked by `tests/test_domains.py`). -/
def pbFreeFerroelectricV1 : GTarget :=
  { name := "pb-free-ferroelectric-v1"
    domain := "ferroelectric"
    nRaw := 6
    quantities :=
     [ { terms := [(1, 1000), (0, (-1000))], const := 0, den := 1 },
      { terms := [(2, 1)], const := 0, den := 1 },
      { terms := [(3, 1)], const := 0, den := 1 },
      { terms := [(4, 1)], const := 0, den := 1 },
      { terms := [(5, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := some 2000000, hi := some 60000000 },
      { quantity := 1, lo := some 10000000, hi := none },
      { quantity := 2, lo := some 1500000, hi := none },
      { quantity := 3, lo := none, hi := some 50000 },
      { quantity := 4, lo := some (-500000), hi := none } ]
    spreads := [{ quantity := 0, maxSpread := 15000000 }, { quantity := 1, maxSpread := 15000000 }]
    minModels := 2
    forbidden := [4, 43, 48, 61, 80, 81, 82, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [ { value := 0, lo := some 5000000, hi := none, near := none },
      { value := 1, lo := none, hi := some 1000, near := none },
      { value := 2, lo := some 6000000, hi := none, near := none },
      { value := 3, lo := some 2000000, hi := none, near := none } ] }

/-- Lead-free piezoelectric insulator: largest piezoelectric stress coefficient of at least 1 C/m^2 for every model family, in a point group that allows the effect, stable.
    Mirrors `ttp_arena/targets/pb_free_piezo_v1.json` (checked by `tests/test_domains.py`). -/
def pbFreePiezoV1 : GTarget :=
  { name := "pb-free-piezo-v1"
    domain := "piezoelectric"
    nRaw := 5
    quantities :=
     [ { terms := [(0, 1)], const := 0, den := 1 },
      { terms := [(1, 1)], const := 0, den := 1 },
      { terms := [(2, 1)], const := 0, den := 1 },
      { terms := [(3, 1)], const := 0, den := 1 },
      { terms := [(4, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := some 0, hi := none },
      { quantity := 1, lo := some 1000000, hi := none },
      { quantity := 2, lo := some 1500000, hi := none },
      { quantity := 3, lo := none, hi := some 50000 },
      { quantity := 4, lo := some (-500000), hi := none } ]
    spreads := [{ quantity := 0, maxSpread := 300000 }]
    minModels := 2
    forbidden := [4, 43, 48, 61, 80, 81, 82, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [ { value := 0, lo := some 10000000, hi := none, near := none },
      { value := 1, lo := none, hi := some 50000, near := none },
      { value := 2, lo := some 2000000, hi := none, near := none } ] }

/-- Thermally conducting, beryllium-free electrical insulator for power electronics: wide band gap, high intrinsic breakdown field, lattice thermal conductivity of at least 100 W/(m K) at 300 K, thermodynamically and dynamically stable. Slack thermal conductivity and the breakdown field are re-derived in Python from committed phonon quantities; Lean checks every gate for every model.
    Mirrors `ttp_arena/targets/power_insulator_v1.json` (checked by `tests/test_domains.py`). -/
def powerInsulatorV1 : GTarget :=
  { name := "power-insulator-v1"
    domain := "insulator"
    nRaw := 6
    quantities :=
     [ { terms := [(0, 1)], const := 0, den := 1 },
      { terms := [(1, 1)], const := 0, den := 1 },
      { terms := [(2, 1)], const := 0, den := 1 },
      { terms := [(3, 1)], const := 0, den := 1 },
      { terms := [(4, 1)], const := 0, den := 1 },
      { terms := [(5, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := some 3500000, hi := none },
      { quantity := 1, lo := some 2000000, hi := none },
      { quantity := 3, lo := some 300000000, hi := none },
      { quantity := 4, lo := none, hi := some 50000 },
      { quantity := 5, lo := some (-500000), hi := none } ]
    spreads := [{ quantity := 1, maxSpread := 350000 }, { quantity := 0, maxSpread := 500000 }]
    minModels := 2
    forbidden := [4, 33, 43, 48, 61, 80, 81, 82, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [ { value := 0, lo := some 100000000, hi := none, near := none },
      { value := 1, lo := some 15000000, hi := none, near := none },
      { value := 2, lo := some 13000000, hi := none, near := none },
      { value := 3, lo := none, hi := some 1000, near := none } ] }

/-- Non-toxic, stable photovoltaic absorber. The band-gap window is on the PBE scale the models are trained on (0.7-1.7 eV); PBE underestimates experimental gaps, so the lab gate uses the measured optical gap instead.
    Mirrors `ttp_arena/targets/pv_absorber_v1.json` (checked by `tests/test_domains.py`). -/
def pvAbsorberV1 : GTarget :=
  { name := "pv-absorber-v1"
    domain := "semiconductor"
    nRaw := 3
    quantities :=
     [ { terms := [(0, 1)], const := 0, den := 1 },
      { terms := [(1, 1)], const := 0, den := 1 },
      { terms := [(2, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := some 700000, hi := some 1700000 },
      { quantity := 1, lo := none, hi := some 50000 },
      { quantity := 2, lo := some (-500000), hi := none } ]
    spreads := [{ quantity := 0, maxSpread := 300000 }]
    minModels := 2
    forbidden := [43, 48, 61, 80, 81, 82, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [ { value := 0, lo := some 1000000, hi := some 1800000, near := none },
      { value := 1, lo := some 10000000, hi := none, near := none },
      { value := 2, lo := some 100000000, hi := none, near := none } ] }

/-- Non-toxic thin-film absorber with a spectroscopic limited maximum efficiency (SLME, TBmBJ scale) of at least 20 % for every model family, stable.
    Mirrors `ttp_arena/targets/pv_slme_v1.json` (checked by `tests/test_domains.py`). -/
def pvSlmeV1 : GTarget :=
  { name := "pv-slme-v1"
    domain := "photovoltaic"
    nRaw := 4
    quantities :=
     [ { terms := [(0, 1)], const := 0, den := 1 },
      { terms := [(1, 1)], const := 0, den := 1 },
      { terms := [(2, 1)], const := 0, den := 1 },
      { terms := [(3, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := some 20000000, hi := none },
      { quantity := 1, lo := some 300000, hi := some 1700000 },
      { quantity := 2, lo := none, hi := some 50000 },
      { quantity := 3, lo := some (-500000), hi := none } ]
    spreads := [{ quantity := 0, maxSpread := 8000000 }, { quantity := 1, maxSpread := 400000 }]
    minModels := 2
    forbidden := [4, 33, 43, 48, 61, 80, 81, 82, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [ { value := 0, lo := some 1000000, hi := some 1800000, near := none },
      { value := 1, lo := some 5000000, hi := none, near := none },
      { value := 2, lo := some 100000000, hi := none, near := none },
      { value := 3, lo := some 2000000, hi := none, near := none } ] }

/-- Rare-earth-free hard-magnet candidate: uniaxial crystal, saturation magnetization of at least 1 T in the ferromagnetic state for every model family, stable. Anisotropy and Curie temperature are lab gates: no interatomic potential predicts them.
    Mirrors `ttp_arena/targets/re_free_magnet_v1.json` (checked by `tests/test_domains.py`). -/
def reFreeMagnetV1 : GTarget :=
  { name := "re-free-magnet-v1"
    domain := "magnetic"
    nRaw := 4
    quantities :=
     [ { terms := [(0, 1)], const := 0, den := 1 },
      { terms := [(1, 1)], const := 0, den := 1 },
      { terms := [(2, 1)], const := 0, den := 1 },
      { terms := [(3, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := some 1000000, hi := none },
      { quantity := 1, lo := some 1000000, hi := none },
      { quantity := 2, lo := none, hi := some 50000 },
      { quantity := 3, lo := some (-500000), hi := none } ]
    spreads := [{ quantity := 0, maxSpread := 200000 }]
    minModels := 2
    forbidden := [4, 21, 39, 43, 44, 45, 46, 48, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 75, 76, 77, 78, 79, 80, 81, 82, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [ { value := 0, lo := some 800000, hi := none, near := none },
      { value := 1, lo := some 1000000, hi := none, near := none },
      { value := 2, lo := some 550000000, hi := none, near := none },
      { value := 3, lo := some 2000000, hi := none, near := none } ] }

/-- Light refractory bcc high-entropy alloy: mixing enthalpy inside the solid-solution window, ideal-entropy free energy of mixing of at most -0.05 eV/atom at 1273 K (re-derived in Lean), bcc below fcc, ductile by the Pugh criterion, density of at most 8.5 g/cm^3, for every model family.
    Mirrors `ttp_arena/targets/refractory_hea_v1.json` (checked by `tests/test_domains.py`). -/
def refractoryHeaV1 : GTarget :=
  { name := "refractory-hea-v1"
    domain := "hea"
    nRaw := 6
    quantities :=
     [ { terms := [(0, 1)], const := 0, den := 1 },
      { terms := [(0, 1), (1, (-1))], const := 0, den := 1 },
      { terms := [(2, 1), (3, (-1))], const := 0, den := 1 },
      { terms := [(4, 1)], const := 0, den := 1 },
      { terms := [(5, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := some (-155000), hi := some 52000 },
      { quantity := 1, lo := none, hi := some (-50000) },
      { quantity := 2, lo := none, hi := some 0 },
      { quantity := 3, lo := none, hi := some 8500000 },
      { quantity := 4, lo := some 0, hi := some 571000 } ]
    spreads := [{ quantity := 3, maxSpread := 400000 }, { quantity := 0, maxSpread := 50000 }]
    minModels := 2
    forbidden := [4, 27, 43, 48, 61, 75, 76, 80, 81, 82, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [ { value := 0, lo := some 98000000, hi := none, near := none },
      { value := 1, lo := none, hi := some 8500000, near := some (3, 300000) },
      { value := 2, lo := some 300000000, hi := none, near := none },
      { value := 3, lo := some 10000000, hi := none, near := none },
      { value := 4, lo := some 2000000, hi := none, near := none } ] }

/-- Conventional superconductor at near-ambient pressure with Allen-Dynes Tc >= 20 K. Phonons (omega_log) come from each uMLIP; the electron-phonon coupling lambda and mu* must come from committed electronic-structure evidence (DFPT/EPW), never from a guess.
    Mirrors `ttp_arena/targets/sc_conventional_v1.json` (checked by `tests/test_domains.py`). -/
def scConventionalV1 : GTarget :=
  { name := "sc-conventional-v1"
    domain := "superconductor"
    nRaw := 7
    quantities :=
     [ { terms := [(0, 1)], const := 0, den := 1 },
      { terms := [(1, 1)], const := 0, den := 1 },
      { terms := [(2, 1)], const := 0, den := 1 },
      { terms := [(3, 1)], const := 0, den := 1 },
      { terms := [(4, 1)], const := 0, den := 1 },
      { terms := [(5, 1)], const := 0, den := 1 },
      { terms := [(6, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := none, hi := some 50000 },
      { quantity := 1, lo := some (-500000), hi := none },
      { quantity := 3, lo := none, hi := some 1000000 },
      { quantity := 4, lo := some 10000, hi := none },
      { quantity := 5, lo := some 80000, hi := some 200000 },
      { quantity := 6, lo := some 20000000, hi := none } ]
    spreads := [{ quantity := 6, maxSpread := 10000000 }]
    minModels := 2
    forbidden := [43, 61, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [ { value := 0, lo := none, hi := none, near := some (6, 10000000) },
      { value := 0, lo := some 20000000, hi := none, near := none },
      { value := 1, lo := some 100000, hi := none, near := none },
      { value := 2, lo := some 1000000, hi := none, near := none },
      { value := 3, lo := some 10000000000, hi := none, near := none },
      { value := 4, lo := none, hi := some 1000000, near := none } ] }

/-- Phonon-side prerequisites for a conventional (electron-phonon) superconductor at near-ambient pressure: thermodynamically and dynamically stable, with a high logarithmic phonon frequency, agreed by independent models. Clearing it means: worth an electron-phonon (DFPT/EPW) calculation. It is NOT a Tc claim.
    Mirrors `ttp_arena/targets/sc_phonon_prescreen_v1.json` (checked by `tests/test_domains.py`). -/
def scPhononPrescreenV1 : GTarget :=
  { name := "sc-phonon-prescreen-v1"
    domain := "superconductor"
    nRaw := 4
    quantities :=
     [ { terms := [(0, 1)], const := 0, den := 1 },
      { terms := [(1, 1)], const := 0, den := 1 },
      { terms := [(2, 1)], const := 0, den := 1 },
      { terms := [(3, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := none, hi := some 50000 },
      { quantity := 1, lo := some (-500000), hi := none },
      { quantity := 2, lo := some 300000000, hi := none },
      { quantity := 3, lo := none, hi := some 1000000 } ]
    spreads := [{ quantity := 2, maxSpread := 100000000 }]
    minModels := 2
    forbidden := [43, 61, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [  ] }

/-- Lead-free thermoelectric: large Seebeck coefficient and power factor (600 K, 1e20 cm^-3, constant relaxation time) with a low Slack lattice thermal conductivity at 300 K, stable. zT is a lab gate because no model here predicts the carrier relaxation time.
    Mirrors `ttp_arena/targets/thermoelectric_v1.json` (checked by `tests/test_domains.py`). -/
def thermoelectricV1 : GTarget :=
  { name := "thermoelectric-v1"
    domain := "thermoelectric"
    nRaw := 5
    quantities :=
     [ { terms := [(0, 1)], const := 0, den := 1 },
      { terms := [(1, 1)], const := 0, den := 1 },
      { terms := [(2, 1)], const := 0, den := 1 },
      { terms := [(3, 1)], const := 0, den := 1 },
      { terms := [(4, 1)], const := 0, den := 1 } ]
    bounds :=
     [ { quantity := 0, lo := some 150000000, hi := none },
      { quantity := 1, lo := some 3000000, hi := none },
      { quantity := 2, lo := none, hi := some 477121 },
      { quantity := 3, lo := none, hi := some 50000 },
      { quantity := 4, lo := some (-500000), hi := none } ]
    spreads := [{ quantity := 1, maxSpread := 300000 }, { quantity := 2, maxSpread := 500000 }]
    minModels := 2
    forbidden := [4, 33, 43, 48, 61, 80, 81, 82, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94]
    labGates :=
     [ { value := 0, lo := some 1000000, hi := none, near := none },
      { value := 1, lo := some 100000000, hi := none, near := none },
      { value := 2, lo := some 2000000, hi := none, near := none } ] }

end TtpArena.Generic
