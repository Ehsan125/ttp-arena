# Governance and incentives

Layer 8 of the Industrial Intelligence Stack: who is responsible, who pays, and under what conditions.
Most rules here are enforced by code and CI, not by trust. `ttp-arena governance` checks them.

## Roles

| Role | Responsibility |
|---|---|
| **Maintainers** ([MAINTAINERS.md](MAINTAINERS.md)) | review and merge PRs, cut releases, keep CI and the Lean checker sound |
| **Domain stewards** | own a domain plugin: its purpose, task taxonomy, reference data and targets |
| **Submitters** | pre-register and reveal claims under `submissions/` |
| **Verifiers** | reproduce claims, run DFT, re-implement the checker, red-team models |
| **Laboratories** | synthesize and measure; report with raw data and a DOI or public notebook |

Nobody, including maintainers, can grade their own homework: maturity criteria for L4 and L5 only
count contributions from people outside `MAINTAINERS.md`.

## Rules enforced by code

1. **Targets are immutable once released.** `ttp_arena/targets/LOCK.json` pins the hash of every
   released target. Changing a threshold means publishing `…-v2`; CI fails if `…-v1` changes.
2. **Outcomes are defined before results.** A target that promises a lab outcome carries its lab
   policy from the first commit.
3. **Independence.** Every target requires at least two model *families*; Lean proves that one
   family, however many variants, never clears a target (`Generic.same_family_rejected`).
4. **Pre-registration.** Predictions are hash-committed before validation (`ttp-arena commit`).
5. **Append-only evidence.** The ledger is a hash chain; editing history breaks `ttp-arena ledger verify`.
6. **Evidence tiers.** A model prediction (tier 0) is never presented as a discovery. Tiers 2–4
   (independent DFT, experiment, independent lab replication) need a source.
7. **Negative results are published.** A certificate states `… = false` just as precisely as `… = true`.

## Incentives: outcome bounties

Funders pay for verified outcomes, not effort. A bounty is a public issue labelled `bounty` that names:

* a **target** (for example `her-saa-v1`) and the **Lean predicate** that settles it
  (`claim.clears herSaaV1 = true` for a computational milestone, `lab.confirms claim herSaaV1 = true`
  for an experimental one),
* the amount, the deadline and the payer.

It is paid when a pull request adds a certificate for which `lake build` succeeds in CI and the
maintainers have checked the pre-registration date and the lab source. Because the criterion is a
kernel-checked proposition fixed in advance, there is nothing to negotiate afterwards.

## Data and licences

Code is MIT. Evidence (results, submissions, ledger records) is contributed under CC-BY 4.0 unless
stated otherwise in the PR. Experimental data must link to its primary source. Never commit
licensed inputs (for example VASP POTCARs; work orders contain `POTCAR.spec` only) or private data.

## Changing these rules

Open an issue first. Rule changes need a maintainer approval and a CHANGELOG entry, and they never
apply retroactively to claims that were already pre-registered.
