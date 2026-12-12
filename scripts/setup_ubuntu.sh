#!/usr/bin/env bash
# One-time setup on Ubuntu 24.04 + NVIDIA RTX 4090.
# Prerequisites (run yourself once, they need sudo):
#   sudo apt update && sudo apt install -y python3-venv python3-dev build-essential git
#   nvidia-smi        # must print your 4090; if not, install the driver: sudo ubuntu-drivers install
#
# Creates one virtualenv per model family, because mace / orb / sevenn / fairchem pin
# different versions of torch and e3nn. The pipeline exchanges only CSV files between them.
set -euo pipefail
cd "$(dirname "$0")/.."

FAMILIES="${*:-mace orb sevenn}"   # add: mattersim uma

for fam in $FAMILIES; do
  echo "=== creating .venv-$fam ==="
  python3 -m venv ".venv-$fam"
  ".venv-$fam/bin/pip" install -q -U pip wheel
  # On Linux x86_64 the default PyPI torch wheel already ships CUDA 12 runtimes.
  ".venv-$fam/bin/pip" install -q -e ".[$fam,gpu,dev]"
  ".venv-$fam/bin/python" - <<'PY'
import torch
print("torch", torch.__version__, "| CUDA available:", torch.cuda.is_available(),
      "|", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "NO GPU")
PY
done

echo
echo "Done. Next:"
echo "  export MP_API_KEY=...   # free: https://next-gen.materialsproject.org/api"
echo "  bash scripts/weekend.sh"
