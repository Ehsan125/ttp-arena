# Maintainer guide

Current maintainers: [@Ehsan125](https://github.com/Ehsan125). Contributions from maintainers never count
towards the L4/L5 maturity criteria that require independent people (see GOVERNANCE.md).

This guide covers how the repository is set up and how to review, approve and merge pull requests (PRs)
from forks. It also covers how to release to PyPI.

## One-time repository setup

Do this once, on github.com, after the first push.

1. **Protect `main`.** Go to *Settings → Rules → Rulesets → New branch ruleset*. Target the default
   branch and enable:
   * *Restrict deletions* and *Block force pushes*
   * *Require a pull request before merging*, with 1 required approval and *Require review from Code Owners*
   * *Require status checks to pass*. Add `tests (3.12)`, `submissions-and-lean` and `bench-scores`
     after CI has run once, so the names show up.
   * Add yourself to the bypass list only if you accept merging your own PRs without review.
2. **Fork PRs.** Go to *Settings → Actions → General → Fork pull request workflows from outside
   collaborators* and choose *Require approval for first-time contributors*. Leave *Workflow
   permissions* at **Read repository contents**.
3. **Social preview.** Go to *Settings → General → Social preview* and upload `assets/social-preview.png`.
4. **Discussions and topics.** Turn on *Discussions*. On the main page, use *About → gear* to add the
   topics `materials-discovery`, `battery`, `sodium-ion`, `machine-learning`, `lean4`,
   `reproducibility` and `open-science`.
5. **PyPI publishing (no tokens).** On pypi.org, go to *Your account → Publishing → Add a new pending
   publisher* and enter:
   * PyPI project name: `ttp-arena`
   * Owner: your GitHub user. Repository: `ttp-arena`
   * Workflow: `release.yml`. Environment: `pypi`

   Then, on GitHub, go to *Settings → Environments → New environment → `pypi`* and add yourself
   under *Required reviewers*. Every upload to PyPI now needs your click.

## Reviewing a PR

### On the website

1. Open *Pull requests* and click the PR.
2. If it's from a first-time contributor, click **Approve and run workflows**. Before you click,
   look at *Files changed* and make sure it doesn't modify `.github/`.
3. Wait for the checks. Open **Checks → submissions-and-lean → Summary** to see the verdict table.
4. Read **Files changed**. Comment on a line with the `+` button.
5. Click **Review changes**, then choose one:
   * **Approve**, if it is ready;
   * **Request changes**, saying exactly what to fix. The contributor pushes to the same branch and
     the PR updates;
   * **Comment**, for questions.
6. Click **Squash and merge**, then **Confirm**. Delete the branch if GitHub offers.

### From the terminal, with the [GitHub CLI](https://cli.github.com)

```bash
gh pr list                                   # open PRs
gh pr view 12 --web                          # read it in the browser
gh pr diff 12                                # the change
gh pr checks 12                              # CI status
gh pr review 12 --approve -b "Thanks, verified."
gh pr review 12 --request-changes -b "Please add the .json next to the CSV."
gh pr merge 12 --squash --delete-branch
```

To try a PR locally, run `gh pr checkout 12`. **Read the diff before you run anything from a fork.**

## What to check, by type of PR

| PR touches | Check |
|---|---|
| `results/bench/` | The `bench-scores` job's numbers match the PR description. The `.json` includes GPU, versions and wall time. |
| `submissions/` | The state is `REVEALED` and the Lean build is green. Open `commitment_url` and confirm the issue was created **before** the validation the PR cites, and that the hash in it matches. The CSVs are listed in `commitment.json`. |
| `data/experimental_reference.csv` | Open the DOI and find the number at `quote_anchor`. Check that it is the same polymorph as `mp_id_discharge`. |
| `ttp_arena/calculators.py`, a new model | The extra installs cleanly, the training data is stated, and the family id is added in both Python and Lean. |
| `ttp_arena/lean/TtpArena/*`, `ttp_arena/targets/*` | **These change the rules.** They need an issue first. Released targets are never edited, only versioned (`ttp-arena governance` fails otherwise). After adding a generic target run `python -m ttp_arena.generic` and `ttp-arena governance --lock-new`. `tests/test_lean.py` and `tests/test_domains.py` must pass. |
| `evidence/ledger.jsonl` | Append-only. Only new lines at the end; `ttp-arena ledger verify` must pass. Open every `source` link. |
| `ttp_arena/domains/*`, a new domain | Purpose, task taxonomy, reference data with sources, a target with a lab policy, ≥ 2 model families. Run `ttp-arena stack --domain D`. |
| `.github/workflows/*` | Highest risk. Read every line. Never add `pull_request_target`, and never give fork PRs secrets or write permissions. |

## Labels

Use `claim`, `reproduction`, `dft`, `lab`, `bench`, `model`, `data`, `lean` and `good first issue`.
When a claim moves up the ladder in [docs/VERIFY.md](docs/VERIFY.md), add a label `level-N` to its
issue and update the leaderboard table in the README.

## Releasing a new version to PyPI

1. Bump `version` in `pyproject.toml` and `__version__` in `ttp_arena/__init__.py`, then update `CHANGELOG.md`.
2. Commit, then go to *Releases → Draft a new release → tag `v0.1.1`* (the tag must match the version) and click *Publish*.
3. The `release` workflow builds and waits for you. Open *Actions → release → Review deployments →
   pypi → Approve*. The package appears on PyPI a minute later.
