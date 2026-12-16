import TtpArena.Basic

/-
Generic claims: one small language that every non-battery domain (superconductors,
semiconductors, catalysts, and any domain a contributor adds) uses to state a checkable claim.

Everything is exact integer arithmetic using only Lean core, like `Basic.lean`.

  * Each model commits RAW outputs (natural unit × 10^6).
  * A target defines QUANTITIES as integer linear forms of the raw outputs,
      q = (Σ cᵢ · rawᵢ + const) / den,   den > 0,
    so derived numbers (for example ΔG_H* from slab and molecule energies) are re-derived
    by the kernel instead of being trusted.
  * BOUNDS must hold for EVERY model (worst case); SPREADS require all models to agree;
    independence counts distinct model FAMILIES; forbidden elements are atomic numbers.
  * A LAB POLICY says when a measurement confirms the committed prediction.

The Python mirror is `ttp_arena/generic.py::evaluate_generic`; tests keep them in sync.
What Lean cannot check: that the model outputs are physically right. That is what
`ttp-arena reproduce`, independent DFT and labs (the evidence ledger) are for.
-/

namespace TtpArena.Generic

/-- q = (Σ coeff · raw[index] + const) / den. -/
structure Linear where
  terms : List (Nat × Int)
  const : Int
  den   : Int

def Linear.num (l : Linear) (raw : List Int) : Int :=
  l.terms.foldr (fun t acc => t.2 * raw.getD t.1 0 + acc) l.const

/-- lo ≤ quantity ≤ hi for every model; `none` means unbounded on that side. -/
structure Bound where
  quantity : Nat
  lo       : Option Int
  hi       : Option Int

/-- Every pair of models agrees on a quantity within `maxSpread`. -/
structure Spread where
  quantity  : Nat
  maxSpread : Int

/-- A lab gate on one measured value: absolute bounds, and optionally "within `tol` of the
    band of committed model predictions for quantity `near.1`". -/
structure LabGate where
  value : Nat
  lo    : Option Int
  hi    : Option Int
  near  : Option (Nat × Int)

structure GTarget where
  name       : String
  domain     : String
  nRaw       : Nat
  quantities : List Linear
  bounds     : List Bound
  spreads    : List Spread
  minModels  : Nat
  forbidden  : List Nat
  labGates   : List LabGate

/-- Raw outputs of ONE model for ONE candidate. -/
structure GModel where
  /-- Model family id (see `chemistry.py::MODEL_FAMILY_ID`). -/
  family : Nat
  name   : String
  raw    : List Int

/-- A pre-registered hypothesis: "this candidate clears the target". -/
structure GClaim where
  candidate  : String
  /-- SHA-256 of the public commitment that contains these numbers. -/
  commitment : String
  domain     : String
  /-- Atomic numbers of the elements in the candidate. -/
  elements   : List Nat
  models     : List GModel

def loOK (lo : Option Int) (num den : Int) : Bool :=
  match lo with
  | none => true
  | some l => decide (l * den ≤ num)

def hiOK (hi : Option Int) (num den : Int) : Bool :=
  match hi with
  | none => true
  | some h => decide (num ≤ h * den)

def qNum (t : GTarget) (q : Nat) (m : GModel) : Int :=
  match t.quantities.get? q with
  | none => 0
  | some l => l.num m.raw

def qDen (t : GTarget) (q : Nat) : Int :=
  match t.quantities.get? q with
  | none => 0
  | some l => l.den

def allDistinct : List Nat → Bool
  | [] => true
  | x :: xs => !(xs.contains x) && allDistinct xs

namespace GClaim

def complete (t : GTarget) (c : GClaim) : Bool :=
  c.models.all fun m => decide (m.raw.length = t.nRaw)

def independent (t : GTarget) (c : GClaim) : Bool :=
  decide (t.minModels ≤ c.models.length) && allDistinct (c.models.map (·.family))

def noForbidden (t : GTarget) (c : GClaim) : Bool :=
  !(t.forbidden.any fun z => c.elements.contains z)

def boundOK (t : GTarget) (b : Bound) (m : GModel) : Bool :=
  decide (0 < qDen t b.quantity) &&
  loOK b.lo (qNum t b.quantity m) (qDen t b.quantity) &&
  hiOK b.hi (qNum t b.quantity m) (qDen t b.quantity)

def spreadOK (t : GTarget) (c : GClaim) (s : Spread) : Bool :=
  decide (0 < qDen t s.quantity) &&
  c.models.all fun a => c.models.all fun b =>
    decide (qNum t s.quantity a - qNum t s.quantity b ≤ s.maxSpread * qDen t s.quantity)

/-- The whole target as one Boolean: complete evidence, distinct model families, no forbidden
    elements, agreement, and every bound for EVERY model. -/
def clears (c : GClaim) (t : GTarget) : Bool :=
  complete t c && independent t c && noForbidden t c &&
  t.spreads.all (spreadOK t c) &&
  c.models.all (fun m => t.bounds.all (fun b => boundOK t b m))

end GClaim

/-- A measurement reported by a lab. Values are in the order of the target's lab policy. -/
structure GLab where
  candidate : String
  /-- DOI, preprint, or public lab-notebook URL with the raw data. -/
  source    : String
  phasePure : Bool
  values    : List Int

def labGateOK (t : GTarget) (c : GClaim) (r : GLab) (g : LabGate) : Bool :=
  decide (g.value < r.values.length) &&
  loOK g.lo (r.values.getD g.value 0) 1 &&
  hiOK g.hi (r.values.getD g.value 0) 1 &&
  (match g.near with
   | none => true
   | some (q, tol) =>
     decide (0 < qDen t q) &&
     c.models.any (fun a => decide (qNum t q a ≤ (r.values.getD g.value 0 + tol) * qDen t q)) &&
     c.models.any (fun b => decide ((r.values.getD g.value 0 - tol) * qDen t q ≤ qNum t q b)))

/-- The committed prediction is confirmed: phase-pure sample and every lab gate holds. -/
def GLab.confirms (r : GLab) (c : GClaim) (t : GTarget) : Bool :=
  r.phasePure && decide (0 < t.labGates.length) && t.labGates.all (labGateOK t c r)

end TtpArena.Generic
