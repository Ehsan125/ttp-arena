/-
TTP Arena: machine-checkable claims about battery-material predictions.

Everything here is exact integer arithmetic (no floating point), using only Lean core.
A claim either checks or it does not, and anyone can re-run the check with `lake build`.

What Lean verifies:
  * every derived number (voltage, capacity, specific energy, volume change) follows
    exactly from the committed raw model outputs,
  * the candidate passes every gate of the target, for EVERY model (worst case),
  * the models are independent (distinct families) and agree within the allowed spread,
  * the chemistry is charge-balanced within conservative oxidation-state ranges,
  * for a lab report: the measurement confirms the committed prediction.

What Lean cannot verify: that the model outputs themselves are physically right.
That is what `ttp-arena reproduce`, DFT validation and the lab are for.

Units (all `Int`):
  counts of atoms per framework formula unit ... scaled by `scale` = 10^6
  energies per framework formula unit .......... µeV
  ion reference energy ......................... µeV per atom
  volumes per framework formula unit ........... 10^-3 Å^3
  hull energies ................................ µeV per atom
  molar masses ................................. mg/mol
  voltages in targets / lab reports ............ mV
-/

namespace TtpArena

/-- Stoichiometric counts are scaled by 10^6 so fractional compositions stay exact. -/
def scale : Int := 1000000

/-- Faraday constant: 26801.481 mAh/mol, stored as 10^-3 mAh/mol. -/
def faradayMilli : Int := 26801481

inductive El where
  | Na | K | Li | Mg | Ca | Zn | Al | Ti | V | Cr | Mn | Fe | Co | Ni | Cu | Nb | Mo | W
  | O | S | Se | F | Cl | P | Si | B | C | N | H
  deriving DecidableEq, Repr

/-- Standard atomic weights, mg/mol. Mirrors `ttp_arena/chemistry.py::MASS_MG`. -/
def El.mass : El → Int
  | .Na => 22990 | .K => 39098 | .Li => 6940 | .Mg => 24305 | .Ca => 40078 | .Zn => 65380
  | .Al => 26982 | .Ti => 47867 | .V => 50942 | .Cr => 51996 | .Mn => 54938 | .Fe => 55845
  | .Co => 58933 | .Ni => 58693 | .Cu => 63546 | .Nb => 92906 | .Mo => 95950 | .W => 183840
  | .O => 15999 | .S => 32060 | .Se => 78971 | .F => 18998 | .Cl => 35450 | .P => 30974
  | .Si => 28085 | .B => 10810 | .C => 12011 | .N => 14007 | .H => 1008

/-- Lowest allowed average oxidation state. Mirrors `ttp_arena/chemistry.py::OX_RANGE`. -/
def El.oxLo : El → Int
  | .Na => 1 | .K => 1 | .Li => 1 | .Mg => 2 | .Ca => 2 | .Zn => 2 | .Al => 3
  | .Ti => 2 | .V => 2 | .Cr => 2 | .Mn => 2 | .Fe => 2 | .Co => 2 | .Ni => 2
  | .Cu => 1 | .Nb => 3 | .Mo => 3 | .W => 4
  | .O => -2 | .S => -2 | .Se => -2 | .F => -1 | .Cl => -1 | .P => 5
  | .Si => 4 | .B => 3 | .C => -4 | .N => -3 | .H => 1

/-- Highest allowed average oxidation state. Mirrors `ttp_arena/chemistry.py::OX_RANGE`. -/
def El.oxHi : El → Int
  | .Na => 1 | .K => 1 | .Li => 1 | .Mg => 2 | .Ca => 2 | .Zn => 2 | .Al => 3
  | .Ti => 4 | .V => 5 | .Cr => 6 | .Mn => 4 | .Fe => 3 | .Co => 4 | .Ni => 4
  | .Cu => 2 | .Nb => 5 | .Mo => 6 | .W => 6
  | .O => -2 | .S => 6 | .Se => 4 | .F => -1 | .Cl => -1 | .P => 5
  | .Si => 4 | .B => 3 | .C => 4 | .N => 5 | .H => 1

/-- A composition per framework formula unit: (element, count × 10^6). -/
abbrev Comp := List (El × Int)

/-- Molar mass × 10^6, in mg/mol (i.e. g/mol × 10^9). -/
def massOf : Comp → Int
  | [] => 0
  | (e, n) :: rest => n * e.mass + massOf rest

def oxLoOf : Comp → Int
  | [] => 0
  | (e, n) :: rest => n * e.oxLo + oxLoOf rest

def oxHiOf : Comp → Int
  | [] => 0
  | (e, n) :: rest => n * e.oxHi + oxHiOf rest

def hasElem (x : El) : Comp → Bool
  | [] => false
  | (e, _) :: rest => (e == x) || hasElem x rest

def countsNonneg : Comp → Bool
  | [] => true
  | (_, n) :: rest => decide (0 ≤ n) && countsNonneg rest

/-- Average oxidation states inside the allowed ranges can sum to zero.
    For continuous ranges this is exact: feasible ↔ Σ n·lo ≤ 0 ≤ Σ n·hi. -/
def chargeBalanceFeasible (c : Comp) : Bool :=
  decide (oxLoOf c ≤ 0) && decide (0 ≤ oxHiOf c)

def allDistinct : List Nat → Bool
  | [] => true
  | x :: xs => !(xs.contains x) && allDistinct xs

/-- Raw output of ONE model for ONE candidate. -/
structure ModelResult where
  /-- 1 mace, 2 orb, 3 sevenn, 4 mattersim, 5 uma, 6 chgnet (see `chemistry.py::MODEL_FAMILY_ID`). -/
  family : Nat
  name   : String
  /-- µeV per framework formula unit, discharged (ion-rich) state. -/
  eDis   : Int
  /-- µeV per framework formula unit, charged (ion-poor) state. -/
  eChg   : Int
  /-- µeV per atom of the metallic ion reference, from the SAME model. -/
  muIon  : Int
  /-- 10^-3 Å^3 per framework formula unit. -/
  volDis : Int
  volChg : Int
  /-- µeV/atom above the model's own convex hull, discharged state (declared by the run). -/
  eHull  : Int

/-- A pre-registered hypothesis: "this material clears the target". -/
structure Claim where
  candidate  : String
  /-- SHA-256 of the public commitment that contains these numbers. -/
  commitment : String
  ion        : El
  /-- Host framework per formula unit, WITHOUT the working ion, counts × 10^6. -/
  framework  : Comp
  /-- Working ions per framework formula unit (× 10^6), discharged and charged. -/
  xDis       : Int
  xChg       : Int
  models     : List ModelResult

/-- Pass/fail thresholds. Mirrors `ttp_arena/targets/*.json`. -/
structure Target where
  name            : String
  vMinMilli       : Int
  vMaxMilli       : Int
  eMinWhKg        : Int
  dVolMaxPermille : Int
  eHullMaxMicro   : Int
  spreadMaxMilli  : Int
  minModels       : Nat
  forbidden       : List El

namespace Claim

def dx (c : Claim) : Int := c.xDis - c.xChg
def compDis (c : Claim) : Comp := (c.ion, c.xDis) :: c.framework
def compChg (c : Claim) : Comp := (c.ion, c.xChg) :: c.framework

/-- Average voltage of model `m` is `vNum c m / vDen c` volts:
    V = -[E_dis - E_chg - Δx·μ] / Δx. -/
def vNum (c : Claim) (m : ModelResult) : Int := c.dx * m.muIon - scale * (m.eDis - m.eChg)
def vDen (c : Claim) : Int := scale * c.dx

/-- Theoretical gravimetric capacity is `capNum c / capDen c` mAh/g. -/
def capNum (c : Claim) : Int := c.dx * faradayMilli
def capDen (c : Claim) : Int := massOf c.compDis

/-- vMin ≤ V ≤ vMax, cross-multiplied (vDen > 0 is checked separately). -/
def windowOK (t : Target) (c : Claim) (m : ModelResult) : Bool :=
  decide (t.vMinMilli * c.vDen ≤ 1000 * c.vNum m) && decide (1000 * c.vNum m ≤ t.vMaxMilli * c.vDen)

/-- V × capacity ≥ eMin (Wh/kg). -/
def energyOK (t : Target) (c : Claim) (m : ModelResult) : Bool :=
  decide (t.eMinWhKg * c.vDen * c.capDen ≤ c.vNum m * c.capNum)

/-- max(Vd, Vc) / min(Vd, Vc) − 1 ≤ dVolMax. -/
def volumeOK (t : Target) (m : ModelResult) : Bool :=
  decide (0 < m.volDis) && decide (0 < m.volChg) &&
  decide (1000 * max m.volDis m.volChg ≤ (1000 + t.dVolMaxPermille) * min m.volDis m.volChg)

def hullOK (t : Target) (m : ModelResult) : Bool :=
  decide (m.eHull ≤ t.eHullMaxMicro)

/-- Every pair of models agrees on the voltage within `spreadMaxMilli`. -/
def spreadOK (t : Target) (c : Claim) : Bool :=
  c.models.all fun a => c.models.all fun b =>
    decide (1000 * (c.vNum a - c.vNum b) ≤ t.spreadMaxMilli * c.vDen)

def independentModels (t : Target) (c : Claim) : Bool :=
  decide (t.minModels ≤ c.models.length) && allDistinct (c.models.map (·.family))

def chemistryOK (t : Target) (c : Claim) : Bool :=
  decide (0 ≤ c.xChg) && decide (0 < c.dx) && countsNonneg c.framework &&
  decide (0 < c.capDen) &&
  chargeBalanceFeasible c.compDis && chargeBalanceFeasible c.compChg &&
  !(t.forbidden.any fun e => hasElem e c.compDis)

/-- The whole target as one Boolean: chemistry, independence, agreement, and every
    per-model gate for EVERY model. -/
def clears (c : Claim) (t : Target) : Bool :=
  chemistryOK t c && independentModels t c && spreadOK t c &&
  c.models.all (fun m => windowOK t c m && energyOK t c m && volumeOK t m && hullOK t m)

/-- Gate-by-gate view of the same logic, for `#eval` and error messages. -/
def report (c : Claim) (t : Target) : List (String × Bool) :=
  [ ("chemistry_and_charge_balance", chemistryOK t c),
    ("independent_models", independentModels t c),
    ("models_agree", spreadOK t c),
    ("voltage_window", c.models.all (windowOK t c)),
    ("specific_energy", c.models.all (energyOK t c)),
    ("volume_change", c.models.all (volumeOK t)),
    ("stability", c.models.all (hullOK t)) ]

end Claim

/-! ## Lab confirmation -/

/-- A measurement reported by a lab (or anyone with a coin cell). -/
structure LabReport where
  candidate : String
  /-- DOI, preprint, or public lab-notebook URL with the raw data. -/
  source    : String
  /-- XRD (or equivalent) confirms the predicted phase. -/
  phasePure : Bool
  /-- Measured average discharge voltage vs the metal, mV. -/
  vAvgMilli : Int
  /-- Measured reversible capacity, 10^-3 mAh/g. -/
  capMilli  : Int
  /-- Number of cycles over which the capacity was retained. -/
  cycles    : Nat

structure LabPolicy where
  /-- How far outside the band of model predictions the measurement may fall, mV. -/
  tolMilli           : Int
  /-- Minimum measured capacity as a percentage of the theoretical capacity. -/
  minCapacityPercent : Int
  minCycles          : Nat

def labPolicyV1 : LabPolicy :=
  { tolMilli := 150, minCapacityPercent := 60, minCycles := 10 }

/-- The committed prediction is confirmed: phase-pure, enough cycles, measured voltage inside
    [lowest model V − tol, highest model V + tol], and capacity ≥ the required fraction of
    the theoretical capacity. -/
def LabReport.confirms (r : LabReport) (c : Claim) (p : LabPolicy) : Bool :=
  r.phasePure && decide (p.minCycles ≤ r.cycles) &&
  c.models.any (fun a => decide (1000 * c.vNum a ≤ (r.vAvgMilli + p.tolMilli) * c.vDen)) &&
  c.models.any (fun b => decide ((r.vAvgMilli - p.tolMilli) * c.vDen ≤ 1000 * c.vNum b)) &&
  decide (1000 * p.minCapacityPercent * c.capNum ≤ 100 * r.capMilli * c.capDen)

end TtpArena
