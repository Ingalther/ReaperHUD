#!/usr/bin/env bash
# (Don't Fear) The Reaper HUD - Linux updater (public release).
set -euo pipefail

BRANCH="${BRANCH:-main}"
REPO_URL="https://github.com/Ingalther/ReaperHUD.git"

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [[ ! -d ".git" && ! -f "tools/build.py" ]]; then
  echo "  Run the update.sh that sits next to the \"tools\" folder."
  exit 1
fi

echo ""
echo "  (Don't Fear) The Reaper HUD - Linux updater"
echo "  Make sure TF2 is closed before continuing."
if [[ -t 0 ]]; then
  read -r -p "  Press Enter to continue (or Ctrl+C to cancel)... " _
fi

for cmd in git python3; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "  Missing required tool: $cmd"
    exit 1
  fi
done

PY="python3"
VENV_PY="$SCRIPT_DIR/tools/.venv/bin/python"
if ! "$PY" -c "import PIL, numpy" >/dev/null 2>&1; then
  if [[ -x "$VENV_PY" ]] && "$VENV_PY" -c "import PIL, numpy" >/dev/null 2>&1; then
    PY="$VENV_PY"
  else
    echo "  Setting up local tools/.venv for Pillow and numpy..."
    python3 -m venv "$SCRIPT_DIR/tools/.venv"
    "$VENV_PY" -m pip install --quiet --disable-pip-version-check pillow numpy
    PY="$VENV_PY"
  fi
fi

echo ""
echo "  [1/3] Pulling the latest changes from GitHub ($BRANCH)..."
if [[ ! -d ".git" ]]; then
  git init -q
  git remote add origin "$REPO_URL"
  git fetch origin "$BRANCH"
  git checkout -f -B "$BRANCH" "origin/$BRANCH"
else
  # download first: with no connection the HUD in place stays as it is (set -e stops here). Then local changes to the
  # HUD's own files are undone; files of the player's own in its folders are not git's and stay (the build keeps them)
  git fetch origin "$BRANCH"
  git checkout -- resource scripts materials info.vdf 2>/dev/null || true
  git reset -q --hard "origin/$BRANCH"
fi

chmod +x "$SCRIPT_DIR/update.sh" 2>/dev/null || true

echo ""
echo "  [2/3] Building the HUD and installing it into TF2..."
"$PY" tools/build.py --install

find "$SCRIPT_DIR" -maxdepth 2 -name "*.sound.cache" -delete 2>/dev/null || true

echo ""
echo "  [3/3] Checking the install..."
"$PY" tools/doctor.py

echo ""
echo "  Done! You can start TF2."
