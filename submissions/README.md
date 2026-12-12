# Submissions

One folder per revealed claim: `submissions/<YYYY-MM-DD>_<github-user>_<short-name>/`.

The layout and the steps are in [docs/VERIFY.md](../docs/VERIFY.md). A complete, valid example is in
[`examples/submission_example/`](../examples/submission_example/).

CI checks every folder on every pull request. It verifies the hash, rebuilds the numbers from the raw
model outputs, checks the target's gates, and has the Lean kernel check a certificate for each candidate.
