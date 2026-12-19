# How to make, check and verify a claim

Anyone can verify a claim in this arena. No one has to take your word for anything, including the
maintainers. This page covers both sides: **submitting** a claim and **checking** someone else's.

## The ladder

| Level | Name | Evidence | Who checks it |
|---|---|---|---|
| 0 | Sealed | a SHA-256 posted in a *Pre-registration* issue | GitHub's timestamp |
| 1 | Revealed | the files and salt reproduce the hash | CI, or you: `ttp-arena verify` |
| 2 | Certified | the numbers clear every gate of the target | the Lean kernel (`lake build`) and an independent Python re-check |
| 3 | Reproduced | someone else re-ran the candidate and matched it within tolerance | `ttp-arena reproduce`, reported in the issue |
| 4 | DFT-validated | independent DFT agrees on voltage and stability | inputs and outputs attached to the issue |
| 5 | Lab-confirmed | synthesized, phase-pure, cycled, inside the committed band | a `lab_confirms` theorem in Lean |

Only level 5 counts as a discovery. Levels 0 to 4 measure how much the claim deserves a lab's time.

---

## Part A: submit a claim

### 1. Predict

```bash
ttp-arena screen --model mace:medium-mpa-0          # in .venv-mace
ttp-arena screen --model orb:orb_v3_conservative_inf_mpa   # in .venv-orb
ttp-arena committee results/screen/*-*.csv
```

### 2. Seal (pre-register) BEFORE anyone validates

```bash
ttp-arena commit results/screen/committee.csv results/screen/*-*.csv \
    results/screen/inputs.json.gz results/screen/target.json results/screen/checkpoints.json
```

Since v0.4.0 a commitment also binds **every input structure** (`inputs.json.gz`), the exact target and the SHA-256 of each model
checkpoint. `ttp-arena run` writes and commits all of them for you, and refuses to commit if two model families did not screen
the byte-identical input file.

This command writes two files:

* `commitments/<time>_<hash>.json` is **public**.
* `commitments/private/<...>.reveal.json` holds the salt. It is **secret**, and git ignores it.

Open a new issue with the **Pre-registration** template and paste **only the sha256**. GitHub's
timestamp on that issue is your proof of priority. Nobody can recover your numbers from the hash,
because they are salted.

### 3. Validate, or let others validate

Run DFT, ask a lab, or just wait. Any edit you make to the committed files changes the hash.

### 4. Reveal with a pull request

Fork the repository and add one folder:

```
submissions/2026-12-20_<your-github-user>_<short-name>/
    submission.json
    commitment.json        # copied from commitments/<time>_<hash>.json
    reveal.json            # copied from commitments/private/<...>.reveal.json
    committee.csv          # the exact committed files, unedited
    mace-medium-mpa-0.csv
    orb-orb_v3_conservative_inf_mpa.csv
    inputs.json.gz         # the exact input structures, so others can reproduce
    target.json  checkpoints.json
    lab/                   # optional: lab reports
```

`submission.json`:

```json
{
  "title": "Fe-substituted NASICON from MACE + Orb",
  "author_github": "your-github-user",
  "target": "na_cathode_v1",
  "commitment_sha256": "9f2c...full hash...",
  "commitment_url": "https://github.com/Ehsan125/ttp-arena/issues/42",
  "candidates": ["mp-12345:Mn->Fe"],
  "lab_reports": {}
}
```

CI then checks your folder:

1. It verifies the hash against your files and salt.
2. It rebuilds every number from the raw model outputs: energies per formula unit, the sodium
   reference energy, and volumes.
3. It judges each candidate with the Python rules and writes a Lean certificate.
4. It runs `lake build`, so the Lean kernel checks every certificate again.

The verdict appears as a table in the PR's checks. A candidate that does **not** clear the target
still gets a certificate, with a theorem stating `= false`. Negative results are welcome.

To check your folder locally before you open the PR:

```bash
ttp-arena check-submission submissions/2026-12-20_you_name --lean-dir build/lean
cd build/lean && lake build        # needs Lean, see below
```

### 5. Lab report (level 5)

Add `lab/<candidate>.json`:

```json
{
  "source": "https://doi.org/10.xxxx/xxxxx",
  "phase_pure": true,
  "avg_voltage_V": 2.95,
  "capacity_mAh_g": 140.0,
  "cycles": 20
}
```

Then add the file to `lab_reports` in `submission.json`, for example
`{"mp-12345:Mn->Fe": "lab/mp-12345.json"}`. The certificate gains a theorem
`lab.confirms claim labPolicyV1 = true` if both of these hold:

* the measured voltage lies within 0.15 V of the band of committed model predictions;
* the capacity reaches at least 60 % of the theoretical value over at least 10 cycles, phase-pure.

The `source` must point to raw data: a paper, a preprint, or a public lab notebook.

---

## Part B: check someone else's claim

You need no GPU for steps 1 to 3.

```bash
pip install ttp-arena
git clone https://github.com/Ehsan125/ttp-arena && cd ttp-arena
S=submissions/2026-12-20_someone_name

# 1. Was the hash posted BEFORE the validation they cite? GitHub's server time, refused if the hash is missing or the post was edited:
ttp-arena verify-registration <commitment_url> --sha256 <hash>   # CI: check-submission --verify-timestamps
# 2+3. Do the files match the hash, and do the numbers clear the target?
ttp-arena check-submission $S --lean-dir /tmp/lean      # hash, numbers, gates (Python)
ttp-arena check /tmp/lean/Claims/C*.lean                 # re-read each certificate (Python)
cd /tmp/lean && lake build && cd -                       # the Lean kernel checks the same claims
# 4. Are the numbers real? Re-run the candidate yourself, with no cache (GPU recommended).
ttp-arena reproduce --model mace:medium-mpa-0 --candidate "mp-12345:Mn->Fe" \
    --against $S/*.csv --structures $S/inputs.json.gz
```

Post the `reproduce` output in the claim's issue. Both `REPRODUCED` and `NOT_REPRODUCED` are useful.
Two independent `REPRODUCED` reports from different people lift the claim to level 3. A maintainer's own re-run
(`ttp-arena reproduce --domain D`) is recorded with `independent: false` and never counts.

---

## What exactly does Lean prove?

The checker lives in [`ttp_arena/lean/TtpArena/Basic.lean`](../ttp_arena/lean/TtpArena/Basic.lean).
It uses only Lean core, with no Mathlib and no floating point. For a claim, `claim.clears target = true` means:

* the average voltage `V = -(E_dis - E_chg - Δx·μ_Na) / Δx` of **every** model lies in the target window;
* `V × capacity` clears the specific-energy bar for every model. The capacity is computed from
  standard atomic masses and the Faraday constant;
* the volume change `max(V_d, V_c) / min(V_d, V_c) - 1` is within the limit for every model;
* the declared energy above the hull is within the limit for every model;
* at least `minModels` models are present, all from **distinct families**, and every pair agrees
  within the spread limit;
* both the charged and the discharged composition can be charge-balanced with conservative
  oxidation-state ranges, and no forbidden element is present.

Every comparison is cross-multiplied in integers, so no rounding can push a borderline claim over a
line. Each certificate is proved with `decide`, which means the Lean kernel itself evaluates the
claim. `#print axioms Claims.<id>.clears_target` reports **no axioms at all**. CI also rejects any
`sorry`, `native_decide` or new `axiom` in Lean code. A false claim does not compile:

```text
error: tactic 'decide' proved that the proposition ... .clears naCathodeV1 = true is false
```

`Theorems.lean` proves general facts once for all claims. For example, a claim with too few
models can never clear a target.

**What it does not prove:** that the model energies are physically correct, that the hull energy was
computed honestly, or that the material can be made. Those are levels 3 to 5. The design keeps the
trusted part small, which makes the rest straightforward to attack and check.

## Install Lean (optional)

```bash
curl https://elan.lean-lang.org/elan-init.sh -sSf | sh     # Linux / macOS; see lean-lang.org for Windows
ttp-arena lean-init my-lean && cd my-lean && lake build    # builds the checker and the example claim
```

The toolchain version is pinned in `lean-toolchain`. On first use, `lake` downloads it.

## Claims in other domains (generic certificates)

Claims in all other domains use the same ladder and the same commands with
`--domain`. Their certificates are checked by `TtpArena/Generic.lean`, which is domain-agnostic:

* each model commits **raw outputs** (for HER: slab, slab+H and H₂ energies), scaled to integers;
* the target defines **quantities** as exact integer linear forms of the raw outputs, so the Lean kernel
  re-derives, for example, ΔG_H\* = E(slab+H) − E(slab) − ½E(H₂) + 0.24 eV itself;
* every **bound** must hold for every model (worst case), **spreads** bound model disagreement, and at
  least `minModels` distinct **families** are required. Lean proves for every target that one model or
  one family never clears it (`Generic.too_few_models_rejected`, `Generic.same_family_rejected`);
* a lab report confirms a claim only if it is phase-pure and every **lab gate** holds; a gate may be
  tied to the committed band (for example, the measured Tc must lie within 10 K of the models' range).

```lean
theorem clears_target : claim.clears herSaaV1 = true := by decide
theorem lab_confirms  : lab.confirms claim herSaaV1 = true := by decide
```

A worked example is `ttp_arena/lean/Claims/GenericExample.lean`. `ttp-arena check` re-checks generic
certificates with the independent Python rules in `ttp_arena/generic.py`. Quantities the models cannot
compute (λ for superconductors) enter as committed evidence columns and are checked the same way.

## Beyond the ladder: the evidence ledger

Reproductions, DFT checks, publications and lab records are appended to `evidence/ledger.jsonl`
(`ttp-arena ledger add`). Each record is hash-chained to the previous one and carries an evidence tier,
so a prediction is not mistaken for a discovery. The tiers fall into three classes that are never merged:
**A** computational agreement, **B** independent computational validation (DFT), **C** experimental validation
([RESEARCH_QUESTIONS.md](RESEARCH_QUESTIONS.md#evidence-classes-are-never-merged)). `ttp-arena ledger verify` checks the chain and its head anchor (`evidence/ledger.head.json`, rewritten by every append); `--against <git ref>` also requires the ledger to extend its published version, which CI enforces on every push and pull request. A `publication` must state `payload.evidence`: only `experimental` counts as class C, a `computational` paper is class A.
