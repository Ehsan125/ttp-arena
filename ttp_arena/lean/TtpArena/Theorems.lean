import TtpArena.Basic
import TtpArena.Targets

/-!
General facts about the checker, proved once for ALL claims and targets.
-/

namespace TtpArena

/-- If a claim moves any ions, the voltage denominator is positive, so every
    cross-multiplied gate in `Basic.lean` is equivalent to the rational inequality it encodes. -/
theorem vDen_pos (c : Claim) (h : 0 < c.dx) : 0 < c.vDen := by
  simp only [Claim.vDen, scale]
  omega

/-- A claim backed by fewer models than the target requires can never clear it,
    whatever numbers it reports. -/
theorem too_few_models_rejected (c : Claim) (t : Target)
    (h : c.models.length < t.minModels) : c.clears t = false := by
  have hm : decide (t.minModels ≤ c.models.length) = false := decide_eq_false (by omega)
  unfold Claim.clears Claim.independentModels
  rw [hm]
  simp

end TtpArena
