import TtpArena.Generic

/-! Generic-domain targets. AUTO-GENERATED from `ttp_arena/targets/*.json` by
    `python -m ttp_arena.generic`; a unit test fails if this file and the JSON differ. -/

namespace TtpArena.Generic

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

end TtpArena.Generic
