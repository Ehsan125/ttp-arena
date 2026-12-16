/-!
# Benchmark scores, checked by the kernel

A leaderboard number is a claim too. For every registered benchmark (`ttp_arena/benchmarks/`)
and every model, `ttp-arena benchmark certify` writes the hash-locked reference values and the
model's predictions as integers (natural unit × 10^6) and states the exact sum of absolute
errors. The kernel re-computes the sum, so the mean absolute error printed on the leaderboard,
`sumAbs / n`, is a theorem rather than an assertion.

Large reference sets are split into shards of at most a few thousand rows; each shard proves its
own exact sum (`shard_sum`) and one summary module adds the shards up (`total_sum`) and bounds
the MAE (`mae_le`, `mae_gt`): the certified MAE in micro-units is the smallest integer bound.
-/

namespace TtpArena.Bench

/-- Sum of |prediction − reference| over two aligned lists (extra elements are ignored). -/
def absErrSum : List Int → List Int → Nat
  | r :: rs, p :: ps => (p - r).natAbs + absErrSum rs ps
  | _, _ => 0

/-- One shard of a benchmark evaluation: aligned reference and prediction lists. -/
structure Shard where
  refs  : List Int
  preds : List Int

def Shard.valid (s : Shard) : Bool := s.refs.length == s.preds.length && s.refs.length > 0

def Shard.sum (s : Shard) : Nat := absErrSum s.refs s.preds

/-- A certified score: `total` is the sum of absolute errors over `n` rows; the MAE is at most
    `bound` (micro-units) exactly when `total ≤ bound · n`. -/
structure Score where
  benchmark : String
  refHash   : String   -- SHA-256 of the locked reference (benchmarks/LOCK.json)
  model     : String
  family    : Nat
  n         : Nat
  total     : Nat

def Score.maeAtMost (s : Score) (bound : Nat) : Bool := s.n > 0 && s.total ≤ bound * s.n

/-- The certified MAE bound is tight: `bound` holds and `bound − 1` does not. -/
def Score.maeIs (s : Score) (bound : Nat) : Bool :=
  s.maeAtMost bound && (bound == 0 || !s.maeAtMost (bound - 1))

theorem absErrSum_nil_left (ps : List Int) : absErrSum [] ps = 0 := by
  cases ps <;> rfl

theorem maeAtMost_mono (s : Score) (a b : Nat) (h : a ≤ b) (ha : s.maeAtMost a = true) :
    s.maeAtMost b = true := by
  unfold Score.maeAtMost at *
  simp only [Bool.and_eq_true, decide_eq_true_eq] at *
  exact ⟨ha.1, Nat.le_trans ha.2 (Nat.mul_le_mul_right _ h)⟩

end TtpArena.Bench
