#!/usr/bin/env bash
# After scripts/v040_run.sh: certify every score, red-team every family, reveal, run the studies, regenerate the reports.
set -uo pipefail
cd "$(dirname "$0")/.."
TTP=.venv-mace/bin/ttp-arena
CONTRIBUTOR="${CONTRIBUTOR:-$(git config user.name || echo anonymous)}"
NEW="${NEW:-hea-density-exp-v1 hea-youngs-exp-v1 hmof-co2-v1 jarvis-2d-gap-v1 jarvis-magnetization-v1 jarvis-piezo-v1 jarvis-powerfactor-v1 jarvis-seebeck-v1 jarvis-slme-v1 matbench-jdft2d-v1 smidt-double-well-v1 smidt-polarization-v1 na-voltage-exp-v1}"
BENCHMARKS="$NEW" bash scripts/run_benchmarks.sh
for spec in mace:medium-mpa-0 orb:orb_v3_conservative_inf_mpa sevenn:7net-mf-ompa/mpa chgnet:0.3.0 mattersim:MatterSim-v1.0.0-5M.pth; do
  fam="${spec%%:*}"
  ".venv-$fam/bin/ttp-arena" redteam --model "$spec" --ledger --contributor "$CONTRIBUTOR" > ".cache/logs/redteam_$fam.log" 2>&1 && echo "redteam ok $fam" || echo "redteam FAILED PROBES $fam"
done
# reveal: the salts of this run's commitments become public (the hashes were pushed first)
mkdir -p evidence/reveals
for r in $(find results -name run.json -path '*screen*'); do
  d=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['domain'])" "$r")
  h=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['commitment'][:12])" "$r")
  cp commitments/$d/private/*_"$h".reveal.json "evidence/reveals/$d.json"
  s=$(dirname "$r")
  $TTP verify $(python3 -c "import json,sys; print(' '.join(sys.argv[2]+'/'+f for f in json.load(open(sys.argv[1]))['committed_files']))" "$r" "$s") --reveal "evidence/reveals/$d.json" | sed "s/^/$d: /"
done
for s in correlation committee sensitivity overlap; do $TTP study $s --write > ".cache/logs/study_$s.log" 2>&1 && echo "study ok $s" || echo "study FAIL $s"; done
h=$(python3 -c "import json; print(json.load(open('results/screen/run.json'))['commitment'][:12])")
$TTP study tamper --commitment commitments/battery/*_"$h".json --reveal evidence/reveals/battery.json --write > .cache/logs/study_tamper.log 2>&1 && echo "study ok tamper" || echo "study FAIL tamper"
$TTP ttp --write docs/TTP_REPORT.md > /dev/null
$TTP leaderboard --write docs/LEADERBOARD.md > /dev/null
$TTP stack --write docs/STACK.md > /dev/null
$TTP maturity --write docs/MATURITY.md > /dev/null
$TTP ledger verify
$TTP governance | head -8
