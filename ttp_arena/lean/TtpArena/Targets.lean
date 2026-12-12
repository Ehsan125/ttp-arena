import TtpArena.Basic

namespace TtpArena

/-- Mirrors `ttp_arena/targets/na_cathode_v1.json` (checked by `tests/test_lean_sync.py`).
    Earth-abundant sodium-ion cathode: 2.8–4.3 V, ≥ 350 Wh/kg, ≤ 8 % volume change,
    ≤ 50 meV/atom above the hull, ≥ 2 independent model families agreeing within 0.25 V,
    no cobalt or lithium. -/
def naCathodeV1 : Target :=
  { name := "na-cathode-v1"
    vMinMilli := 2800
    vMaxMilli := 4300
    eMinWhKg := 350
    dVolMaxPermille := 80
    eHullMaxMicro := 50000
    spreadMaxMilli := 250
    minModels := 2
    forbidden := [.Co, .Li] }

end TtpArena
