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
    echo "  Missing required tool: $cmd. Install it with your system's package manager, then run ./update.sh again."
    exit 1
  fi
done
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))'; then
  echo "  This needs Python 3.8 or newer; this system has $(python3 --version 2>&1)."
  exit 1
fi

# TF2 has the HUD's files open and reads them only when it starts: nothing changes while it runs
RUNNING=0
python3 tools/doctor.py --running 2>/dev/null || RUNNING=$?
if [[ "$RUNNING" == 3 ]]; then
  exit 1
fi

# TF2 on Linux can leave out a folder in tf/custom with capital letters in its name (GitHub's ZIP has them): the folder
# takes the HUD's own name. Nothing in it changes.
FOLDER="$(basename -- "$SCRIPT_DIR")"
CUSTOM="$(dirname -- "$SCRIPT_DIR")"
SMALL="$(printf '%s' "$FOLDER" | LC_ALL=C tr 'A-Z' 'a-z')"
if [[ "$(basename -- "$CUSTOM")" == "custom" && "$FOLDER" != "$SMALL" ]]; then
  NEW="$CUSTOM/reaper-hud"
  if [[ -e "$NEW" || -L "$NEW" ]]; then NEW="$CUSTOM/$SMALL"; fi
  if [[ ! -e "$NEW" && ! -L "$NEW" ]] && mv -- "$SCRIPT_DIR" "$NEW"; then
    echo "  TF2 on Linux needs the folder's name in small letters: $FOLDER is now $(basename -- "$NEW")."
    SCRIPT_DIR="$NEW"
    cd "$SCRIPT_DIR"
  else
    echo "  !! TF2 on Linux needs the folder's name in small letters. Rename $FOLDER by hand."
  fi
fi

# The system's own Pillow and numpy will do, except a Pillow older than 9 (Debian 11, Ubuntu 20.04): it cannot draw the HUD's
# pictures. Without them the HUD has its own in tools/.venv, made anew when the system's Python has changed since.
usable() { "$1" -c 'import sys, numpy, PIL; from PIL import _imagingft; sys.exit(int(PIL.__version__.split(".")[0]) < 9)' >/dev/null 2>&1; }
PY="python3"
VENV_PY="$SCRIPT_DIR/tools/.venv/bin/python"
if ! usable "$PY"; then
  if usable "$VENV_PY"; then
    PY="$VENV_PY"
  else
    echo "  Setting up local tools/.venv for Pillow and numpy..."
    if ! python3 -m venv --clear "$SCRIPT_DIR/tools/.venv"; then
      echo ""
      echo "  Python could not set it up; the lines above say why. On Debian, Ubuntu and Mint it needs one more package:"
      echo "    sudo apt install python3-venv"
      echo "  Then run ./update.sh again. (Your system's own packages for Pillow and numpy do as well.)"
      exit 1
    fi
    if ! "$VENV_PY" -m pip install --quiet --disable-pip-version-check pillow numpy; then
      echo ""
      echo "  Pillow and numpy could not be installed; the lines above say why. Most often there is no internet"
      echo "  connection. Then run ./update.sh again. (Your system's own packages for them do as well.)"
      exit 1
    fi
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
