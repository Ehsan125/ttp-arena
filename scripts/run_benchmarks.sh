#!/usr/bin/env bash
# Every registered benchmark x every installed model family, then a Lean certificate for every score.
# Safe to re-run: relaxations, phonons and features are cached.
#
#   BENCHMARKS="kappa-300k-exp-v1" bash scripts/run_benchmarks.sh
set -uo pipefail
cd "$(dirname "$0")/.."
TTP=".venv-mace/bin/ttp-arena"
BENCHMARKS="${BENCHMARKS:-$("$TTP" benchmark list 2>/dev/null | awk '{print $1}')}"
FAMILIES="${FAMILIES:-mace:medium-mpa-0 orb:orb_v3_conservative_inf_mpa sevenn:7net-mf-ompa/mpa chgnet:0.3.0 mattersim:MatterSim-v1.0.0-5M.pth}"
for b in $BENCHMARKS; do
  for spec in $FAMILIES; do
    fam="${spec%%:*}"; [ -d ".venv-$fam" ] || continue
    echo "=== $b  $spec"
    if ".venv-$fam/bin/ttp-arena" benchmark run "$b" --model "$spec" > ".cache/logs/bench_${b}_${fam}.log" 2>&1; then
      "$TTP" benchmark certify "$b" --model "$spec" --no-build | grep -E '"n"|certified_mae' | tr -d '\n'; echo
    else
      echo "[FAIL] $b $spec (see .cache/logs/bench_${b}_${fam}.log)"
    fi
  done
done
"$TTP" benchmark verify | grep -E '"certificates"|lean_build_ok'   # kernel-checks every committed certificate
"$TTP" benchmark check
