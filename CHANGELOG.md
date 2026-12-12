# Changelog

## 0.1.0

First public release.

* `demo`, `bench`, `screen`, `committee`: multi-model screening of sodium-ion cathodes with
  MACE, Orb, SevenNet, MatterSim and UMA.
* `commit` / `verify`: salted SHA-256 pre-registration.
* `certify` / `check` / `check-submission`: Lean 4 certificates for every claim, re-checked by an
  independent Python implementation. Lab reports are certified with `LabReport.confirms`.
* `reproduce`: independent re-run of a single candidate.
* `pack`: reproducibility bundle with a SHA-256 manifest and GPU energy log.
* Target `na_cathode_v1`.
