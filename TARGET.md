# Target: `na-cathode-v1`

*Written before any results. Thresholds change only by adding a new version, never by editing this one.*

**Purpose.** Find sodium-ion cathode materials made of earth-abundant elements that could store
grid electricity more cheaply than lithium chemistries.

**The outcome that ultimately counts.** A *lab-confirmed* material. It is synthesized and confirmed
as a single phase by XRD, then cycled in a coin cell for at least 10 cycles. Its measured average
voltage must fall inside the band of committed model predictions ± 0.15 V. Its reversible capacity
must reach at least 60 % of the theoretical value. In Lean this is `LabReport.confirms` with `labPolicyV1`.

## Model-level gates

Every gate must pass, and every per-model gate must pass for **every** model (worst case). The
thresholds are defined in [`ttp_arena/targets/na_cathode_v1.json`](ttp_arena/targets/na_cathode_v1.json)
and mirrored in [`ttp_arena/lean/TtpArena/Targets.lean`](ttp_arena/lean/TtpArena/Targets.lean).
A unit test fails if the two ever differ.

| Gate | Threshold | Why |
|---|---|---|
| Average voltage | 2.8 to 4.3 V vs Na/Na⁺, for every model | useful energy, inside a common electrolyte window |
| Theoretical specific energy | ≥ 350 Wh/kg (cathode), for the most pessimistic model | competitive with LFP-class cathodes |
| Volume change, charged vs discharged | ≤ 8 %, for every model | cycle life |
| Energy above the model's own convex hull (sodiated) | ≤ 50 meV/atom, for every model | plausibly synthesizable |
| Charge balance (both states) | oxidation states inside conservative ranges can sum to zero | screens out unphysical redox (for example Fe⁴⁺ or Cu³⁺) |
| Distinct models | ≥ 2 architecturally distinct model **families** | one model's blind spot is not a discovery |
| Agreement | every pair of models within 0.25 V | if the models disagree, the answer is "don't know" |
| Forbidden elements | Co, Li | cost, supply risk, and the point of the exercise |

## Anti-gaming rules

1. Predictions are hash-committed (`ttp-arena commit`) and the hash is posted publicly before any
   DFT or lab validation runs.
2. Every screen carries control rows (known Materials Project electrodes), so its calibration is always visible.
3. Prior-art counts are published next to every candidate. A "new" material with 40 papers is not new.
4. Thresholds change only by versioning the target (`na-cathode-v2`). Version 1 is never edited.
5. Negative results are published too. If committed candidates fail at DFT or in the lab, that
   failure goes on the leaderboard.
