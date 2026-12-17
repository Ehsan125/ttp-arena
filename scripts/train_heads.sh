#!/usr/bin/env bash
# Train every property head for every installed model family (one venv per family).
# Features are cached in .cache/features, so a re-run only trains what is missing.
#   bash scripts/train_heads.sh                       # all families
#   FAMILIES="chgnet mattersim" bash scripts/train_heads.sh
set -euo pipefail
cd "$(dirname "$0")/.."
FAMILIES="${FAMILIES:-mace orb sevenn chgnet mattersim}"
PROPS="${PROPS:-band_gap refractive_index permittivity seebeck power_factor slme magnetization piezo band_gap_2d exfoliation co2_capacity}"
declare -A SPEC=([mace]="mace:medium-mpa-0" [orb]="orb:orb_v3_conservative_inf_mpa" [sevenn]="sevenn:7net-mf-ompa/mpa"
                 [chgnet]="chgnet:0.3.0" [mattersim]="mattersim:MatterSim-v1.0.0-5M.pth")
mkdir -p .cache/logs
for fam in $FAMILIES; do
  [ -d ".venv-$fam" ] || { echo "skip $fam (no .venv-$fam)"; continue; }
  spec="${SPEC[$fam]}"; tag="$(.venv-$fam/bin/python -c "from ttp_arena.calculators import model_tag; print(model_tag('$spec'))")"
  for prop in $PROPS; do
    if [ -f "ttp_arena/heads/${tag}__${prop}.pt" ]; then echo "have $tag $prop"; continue; fi
    echo "== train $spec $prop"
    ".venv-$fam/bin/ttp-arena" train-head --model "$spec" --property "$prop" > ".cache/logs/head_${tag}_${prop}.log" 2>&1 \
      && echo "ok $tag $prop" || echo "FAILED $tag $prop (see .cache/logs/head_${tag}_${prop}.log)"
  done
done
