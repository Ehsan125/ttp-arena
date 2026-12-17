#!/usr/bin/env bash
# Every domain, end to end, on one GPU. Safe to re-run: relaxations, phonons and features are cached.
#
#   For each domain: bench and screen with every installed model family (one venv each), then the
#   committee, a pre-registration commitment, Lean certificates and work orders (`ttp-arena run`).
#   Finally: red-team every model and regenerate the stack, maturity and leaderboard reports.
#
#   QUICK=1 bash scripts/all_domains.sh      # small candidate sets, for a first pass
set -euo pipefail
cd "$(dirname "$0")/.."

DOMAINS="${DOMAINS:-capacitor fuel_cell insulator superconductor semiconductor catalyst battery hea mof two_d ferroelectric magnetic piezoelectric photovoltaic thermoelectric}"
CONTRIBUTOR="${CONTRIBUTOR:-$(git config user.name || echo anonymous)}"
TTP=".venv-mace/bin/ttp-arena"; [ -x "$TTP" ] || TTP="$(ls .venv-*/bin/ttp-arena | head -n1)"

"$TTP" doctor || true
bash scripts/train_heads.sh   # property heads for every family (cached; only missing heads are trained)
for d in $DOMAINS; do
  echo "=================== $d ==================="
  "$TTP" run --domain "$d" --contributor "$CONTRIBUTOR" ${QUICK:+--quick}
done

for entry in "mace:mace:medium-mpa-0" "orb:orb:orb_v3_conservative_inf_mpa" "sevenn:sevenn:7net-mf-ompa/mpa" \
             "chgnet:chgnet:0.3.0" "mattersim:mattersim:MatterSim-v1.0.0-5M.pth"; do
  fam="${entry%%:*}"; spec="${entry#*:}"
  [ -d ".venv-$fam" ] && ".venv-$fam/bin/ttp-arena" redteam --model "$spec" --ledger --contributor "$CONTRIBUTOR"
done

"$TTP" leaderboard --write docs/LEADERBOARD.md
"$TTP" stack --write docs/STACK.md
"$TTP" maturity --write docs/MATURITY.md
"$TTP" ledger verify
