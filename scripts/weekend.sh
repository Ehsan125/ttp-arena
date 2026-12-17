#!/usr/bin/env bash
# The whole weekend experiment, end to end. Safe to re-run: every relaxation is cached in .cache/.
#
#   Saturday:  first light (demo), then calibrate 2-3 models against Materials Project DFT
#   Sunday:    screen substituted cathodes with each model, take the committee, commit, publish
#
# Rough wall-clock on one RTX 4090 (varies with structure sizes; your first numbers ARE a result):
#   demo ~minutes | bench (all electrodes) a few hours per model | screen a few hours per model
set -euo pipefail
cd "$(dirname "$0")/.."

: "${MP_API_KEY:?export MP_API_KEY first (free key at https://next-gen.materialsproject.org/api)}"

MODELS=(
  "mace:mace:medium-mpa-0"
  "orb:orb:orb_v3_conservative_inf_mpa"
  "sevenn:sevenn:7net-mf-ompa/mpa"
)
BENCH_LIMIT="${BENCH_LIMIT:-}"          # e.g. BENCH_LIMIT=150 for a quick pass; empty = every electrode
MAX_TEMPLATES="${MAX_TEMPLATES:-60}"

run() { local fam=$1; shift; ".venv-$fam/bin/ttp-arena" "$@"; }

for entry in "${MODELS[@]}"; do
  fam="${entry%%:*}"; spec="${entry#*:}"
  [ -d ".venv-$fam" ] || { echo "skip $spec (.venv-$fam missing)"; continue; }
  echo "=================== $spec ==================="
  run "$fam" demo   --model "$spec"
  run "$fam" bench  --model "$spec" ${BENCH_LIMIT:+--limit "$BENCH_LIMIT"}
  run "$fam" screen --model "$spec" --max-templates "$MAX_TEMPLATES"
done

# Multi-model agreement: only what distinct model families agree on survives.
TTP=".venv-mace/bin/ttp-arena"; [ -x "$TTP" ] || TTP="$(ls .venv-*/bin/ttp-arena | head -n1)"
SCREENS=(results/screen/*-*.csv)
"$TTP" committee "${SCREENS[@]}" --out results/screen/committee.csv

# Pre-register before anyone (including you) runs DFT or a lab test on the hits.
# The per-model screens are committed too: they hold the raw energies the Lean certificate is built from.
"$TTP" commit results/screen/committee.csv "${SCREENS[@]}"

# Lean certificates for every candidate that clears the target (needs Lean; skipped otherwise).
mapfile -t HITS < <(python3 - <<'PY'
import csv
for r in csv.DictReader(open("results/screen/committee.csv")):
    if r["passes_target"] == "True" and r["is_control"] == "False":
        print(r["candidate_id"])
PY
)
if [ "${#HITS[@]}" -gt 0 ]; then
  SHA="$(ls -t commitments/*.json | head -n1 | xargs python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])')"
  args=(); for h in "${HITS[@]}"; do args+=(--candidate "$h"); done
  "$TTP" certify "${SCREENS[@]}" "${args[@]}" --commitment "$SHA" --lean-dir lean-claims || true
fi

# Everything a stranger needs to re-run it.
"$TTP" pack --results results --zip "ttp_arena_bundle_$(date -u +%Y%m%d).zip"

echo
echo "Now: open a 'Pre-registration' issue on GitHub with ONLY the sha256 from commitments/*.json."
echo "Reveal later with a pull request that adds submissions/<date>_<you>_<name>/ (see docs/VERIFY.md)."
