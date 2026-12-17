#!/usr/bin/env bash
# The complete recorded run of v0.4.0: sodium cathodes and the eight new domains, five model families each.
#
#   * a NEW cache, so wall times and GPU energy are real (downloads, datasets and head features are linked, not computed);
#   * one job on the GPU at a time;
#   * per domain: bench -> screen -> committee -> commitment -> Lean certificates -> work orders -> self re-run.
#
#   DOMAINS="hea mof" CONTRIBUTOR=me bash scripts/v040_run.sh
set -uo pipefail
cd "$(dirname "$0")/.."
DOMAINS="${DOMAINS:-battery hea mof two_d ferroelectric magnetic piezoelectric photovoltaic thermoelectric}"
CONTRIBUTOR="${CONTRIBUTOR:-$(git config user.name || echo anonymous)}"
C="${CACHE:-.cache/v040}"
mkdir -p "$C" .cache/logs
for f in .cache/mp_*.json .cache/pool_*.json .cache/openalex_counts.json .cache/*.json.gz .cache/chemsys .cache/features .cache/external; do
  [ -e "$f" ] && [ ! -e "$C/$(basename "$f")" ] && ln -s "$PWD/$f" "$C/$(basename "$f")"
done
for d in $DOMAINS; do
  echo "=== $d $(date -u +%FT%TZ)"
  .venv-mace/bin/ttp-arena run --domain "$d" --cache "$C" --contributor "$CONTRIBUTOR" > ".cache/logs/run_$d.log" 2>&1 && echo "ok $d" || echo "FAIL $d (see .cache/logs/run_$d.log)"
  grep -E '^\[(ok|FAIL)\]' ".cache/logs/run_$d.log"
done
echo "=== done $(date -u +%FT%TZ)"
