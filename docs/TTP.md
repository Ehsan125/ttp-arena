# Time to property (TtP): definition and measurement

For one candidate and one property, and one class of evidence X:

> **TtP_X = t(first evidence of class X that verifies the registered prediction) − t(registration)**

TTP Arena is **infrastructure to measure TtP, and potentially to reduce it**. Whether it does reduce it is an open
empirical question: it needs finished validations, inside and outside the arena, and there are none yet.

## The two timestamps

* **Registration** is the `created_utc` of the salted SHA-256 commitment that contains the prediction. Since v0.4.0 the
  commitment binds the predictions, every input structure, the exact target and the checkpoint hashes. A third party can rely
  on that time only once the hash is public (a push to GitHub or a *Pre-registration* issue).
* **Verification** is the first ledger record that meets the rule of its class:

| Metric | Verified when | Evidence class |
|---|---|---|
| **TtP-Computational** | someone who is **not a maintainer** re-runs the candidate and `ttp-arena reproduce` says `REPRODUCED` | A: computational agreement |
| **TtP-DFT** | an independently configured DFT calculation agrees; ledger record of kind `dft` with a source whose `payload.certificate` is a Lean certificate built from the DFT numbers for THIS candidate and commitment; it must re-check, clear the target and match the SHA-256 the record stored. A `confirms` flag alone is ignored (v0.5.0) | B: independent computational validation |
| **TtP-Laboratory** | a measurement passes the target's lab policy; ledger record of kind `experimental` / `lab_record` with a source whose `payload.certificate` is a Lean certificate with the lab report inside, for THIS candidate and commitment; Python re-checks it against the target's lab policy and the SHA-256 the record stored. A `confirms` flag alone is ignored (v0.5.0) | C: experimental validation |

Rules that `ttp_arena/ttp.py` enforces, with tests:

1. A maintainer's own re-run is reported as `self re-run`. It is never TtP-Computational.
2. Evidence dated before the registration is ignored.
3. Missing evidence is `open`. It is never zero and never an estimate.
4. A higher class does not fill in a lower one.

## Baseline versus arena

A fair comparison runs the same question through two workflows that end at the **same class of evidence**. Their ratio is the
acceleration factor, AF = TtP(baseline) / TtP(arena).

| Stage | Conventional workflow | TTP Arena |
|---|---|---|
| Time to candidate | not measured | measured: [TTP_REPORT.md](TTP_REPORT.md) |
| Computational validation (TtP-DFT) | not measured | not measured: no DFT has been run |
| Independent reproduction (TtP-Computational) | not measured | not measured: no outside reproduction yet |
| Experimental confirmation (TtP-Laboratory) | not measured | not measured |
| GPU energy of a screen | not measured | measured: [TTP_REPORT.md](TTP_REPORT.md) |
| Cost per *validated* candidate | not measured | undefined until a candidate is validated |

**No acceleration factor is claimed.** To measure the missing column: take a set of candidates, randomize half to a
conventional workflow and half to the arena, fix the validation protocol in advance, and log both timestamps.

```bash
ttp-arena ttp --write docs/TTP_REPORT.md
```
