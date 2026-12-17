# Reproduce a registered run (for people who are not us)

**Nobody outside the project has done this yet.** A maintainer's re-run is recorded as `independent: false` and does not count. If you
run the steps below, you would be the first.

You need Python 3.11+, about 10 GB of disk and preferably an NVIDIA GPU. **You do not need a Materials Project key:** every input
structure is in the repository.

```bash
git clone https://github.com/Ehsan125/ttp-arena && cd ttp-arena && git checkout v0.4.0
python3 -m venv venv && venv/bin/pip install "ttp-arena[mace]==0.4.0"       # or orb, sevenn, chgnet, mattersim
```

**1. Was it tampered with?** (no GPU) Compare the commitment's time in the git history, then check that the files match:

```bash
venv/bin/ttp-arena verify results/screen/*.csv results/screen/{inputs.json.gz,target.json,checkpoints.json} --reveal evidence/reveals/battery.json
venv/bin/ttp-arena ledger verify
```

**2. Are the numbers real?** Pick a candidate in `results/<domain>/screen/committee.csv` (battery: `results/screen/`):

```bash
venv/bin/ttp-arena reproduce --model mace:medium-mpa-0 --candidate "<candidate_id>" --against results/screen/mace-medium-mpa-0.csv
venv/bin/ttp-arena reproduce --domain hea --model mace:medium-mpa-0 --candidate "<candidate_id>" --against results/hea/screen/mace-medium-mpa-0.csv
```

Nothing is read from a cache. The verdict is `REPRODUCED` or `NOT_REPRODUCED`, with the tolerance of every quantity. Compare your
checkpoint's SHA-256 with `checkpoints.json` next to the CSVs.

**3. Are the proofs valid?** `venv/bin/ttp-arena benchmark verify` (needs [Lean](https://lean-lang.org)) rebuilds every benchmark certificate.

**4. Tell us, whichever way it goes.** Open a *Reproduction report* issue with the JSON output, your GPU, OS and package versions. It is
recorded in the evidence ledger under your GitHub name, and it is what stops the clock of TtP-Computational.

## Different hardware

Float32 models differ slightly between GPUs, drivers and CPU. The tolerances allow for that: 0.05 V and 1 % volume for batteries, and
`tolerances` in each domain module elsewhere. If you exceed them, report it: it is a finding.
