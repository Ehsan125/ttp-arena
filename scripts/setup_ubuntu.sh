#!/usr/bin/env bash
# One-time setup on Ubuntu 24.04 + NVIDIA RTX 4090.
# Prerequisites (run yourself once, they need sudo):
#   sudo apt update && sudo apt install -y python3-venv python3-dev build-essential git
#   nvidia-smi        # must print your 4090; if not, install the driver: sudo ubuntu-drivers install
#
# Creates one virtualenv per model family, because mace / orb / sevenn / fairchem pin
# different versions of torch and e3nn. The pipeline exchanges only CSV files between them.
#
# LAYER_ON=.venv-sevenn bash scripts/setup_ubuntu.sh chgnet mattersim
#   builds the new family venvs ON TOP of an existing one (site.addsitedir), so torch and the
#   NVIDIA/CUDA wheels are reused instead of downloaded again; only the model package is added.
set -euo pipefail
cd "$(dirname "$0")/.."

FAMILIES="${*:-mace orb sevenn chgnet mattersim}"   # also: uma (gated on Hugging Face)

for fam in $FAMILIES; do
  echo "=== creating .venv-$fam ==="
  if [ -n "${LAYER_ON:-}" ]; then
    base="$(cd "$LAYER_ON" && pwd)"
    "$base/bin/python" -m venv ".venv-$fam"
    sp="$(".venv-$fam/bin/python" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"
    bsp="$("$base/bin/python" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"
    echo "import site; site.addsitedir('$bsp')" > "$sp/_ttp_base_venv.pth"
    ".venv-$fam/bin/python" -c "import torch" || { echo "torch not importable through $LAYER_ON"; exit 1; }
    case "$fam" in
      chgnet)    ".venv-$fam/bin/pip" install -q --no-deps "chgnet>=0.4" cython nvidia-ml-py3 ;;
      mattersim) ".venv-$fam/bin/pip" install -q --no-deps mattersim loguru torch-runstats ;;
      *)         ".venv-$fam/bin/pip" install -q "$fam" ;;
    esac
    ".venv-$fam/bin/pip" install -q --no-deps -e .
  else
    python3 -m venv ".venv-$fam"
    ".venv-$fam/bin/pip" install -q -U pip wheel
    # On Linux x86_64 the default PyPI torch wheel already ships CUDA runtimes.
    ".venv-$fam/bin/pip" install -q -e ".[$fam,gpu,dev]"
  fi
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
