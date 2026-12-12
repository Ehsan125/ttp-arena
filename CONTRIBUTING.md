# Contributing to TTP Arena

Thank you for helping. Every contribution is a pull request (PR), and every PR is checked
automatically. Results must come with the files needed to check them.

## How a contribution flows

1. **Fork** the repository on GitHub (the *Fork* button), then clone your fork:
   ```bash
   git clone https://github.com/<you>/ttp-arena && cd ttp-arena
   git checkout -b my-change
   pip install -e ".[dev]"
   pytest -q                       # must pass before you open a PR
   ```
2. Make your change, then commit and push to **your fork**:
   ```bash
   git add -A && git commit -m "bench: SevenNet 7net-mf-ompa on full Na set"
   git push -u origin my-change
   ```
3. Open a PR against `main` and fill in the template.
4. **CI runs**: unit tests on Python 3.11 to 3.13, the submission checker, and the Lean build. If this is
   your first contribution, a maintainer must click *Approve and run* before CI starts. This is normal.
5. A maintainer reviews the PR, may ask for changes, and merges it. Every commit you push to the
   same branch updates the PR automatically.

## What you can contribute

### 1. Score a model (`results/bench/`)

```bash
ttp-arena bench --model <family:variant>          # full set; or --limit N --seed 0 for a shared subset
```

Commit `results/bench/<tag>.csv` and its `.json`. CI re-scores the CSV with `ttp-arena score`, so the
metrics in your PR description must match. Include your GPU and the wall time from the `.json`.

### 2. Submit a claim (`submissions/`)

Follow [docs/VERIFY.md](docs/VERIFY.md). In short:

* Run `ttp-arena commit`, then post only the hash in a *Pre-registration* issue.
* Later, open a PR that adds `submissions/<date>_<you>_<name>/`.

Never edit committed files. The hash check fails if you do.

### 3. Reproduce someone's claim

Run `ttp-arena reproduce ...` and paste the JSON output into the claim's issue. You don't need a PR.

### 4. Add a model

Add a branch to `load_calculator()` in `ttp_arena/calculators.py`, an extra in `pyproject.toml`, and
a family id in `ttp_arena/chemistry.py::MODEL_FAMILY_ID`, mirrored in the doc comment in
`ttp_arena/lean/TtpArena/Basic.lean`. State which DFT data the model was trained on.

### 5. Add experimental reference values (`data/experimental_reference.csv`)

One row per material. Every field is required except `notes`:

| column | meaning |
|---|---|
| `mp_id_discharge` | the MP id of the **same polymorph** that was measured (olivine ≠ maricite) |
| `mp_id_charge` | the MP id of the charged end member, if known |
| `exp_avg_voltage_V` | the average discharge voltage vs Na/Na⁺ over the reported reversible range |
| `voltage_basis` | for example, "C/10 discharge, 2.0-4.0 V, cycle 2" |
| `doi` | the source paper |
| `quote_anchor` | the page, figure or table, and a short phrase locating the number |
| `curator`, `date_added` | you |

Don't copy numbers from review tables without checking the primary source.

### 6. Validate with DFT or in the lab

Open an issue with the *DFT validation* or *Lab result* template. Report the result even if it fails.

### 7. Lean

You can contribute general theorems about the checker (`ttp_arena/lean/TtpArena/Theorems.lean`),
for example monotonicity of the gates or soundness of the cross-multiplication. Changes to
`Basic.lean` or `Targets.lean` change the **rules**. They need an issue first and a maintainer's
approval, and `tests/test_lean.py` must still pass.

### 8. A new target

Copy `ttp_arena/targets/na_cathode_v1.json` to a new version or chemistry, add the matching
`def` to `Targets.lean`, and extend `tests/test_lean.py`. Released targets are never edited.

## Ground rules

* Never edit a published commitment or a released target.
* Report failures. A leaderboard that only shows wins is a press release.
* Keep PRs small and focused: one model, one submission, or one fix.
* This project is limited to energy-storage materials. Proposals that move toward toxic or
  energetic compounds will be closed.
* Be kind. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

By contributing, you agree that your contribution is licensed under the MIT license.
