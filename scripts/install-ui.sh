#!/usr/bin/env bash
# Install this repo's screen renderer (ui/display_bridge.py) over the one shipped
# by the cardputerzero-pwnagotchi app. Run on the Cardputer from the repo root.
#
# Usage:
#   ./scripts/install-ui.sh             install ui/display_bridge.py (keeps a .orig backup)
#   ./scripts/install-ui.sh --restore   put the app's original renderer back
#
# An app update replaces the file, so run this again after updating the app.
# Then close and reopen the pwnagotchi app to load the new renderer.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$REPO_DIR/ui/display_bridge.py"

TARGET="$(find /usr/share/APPLaunch -name display_bridge.py -path '*pwnagotchi*' 2>/dev/null | head -n 1)"
if [[ -z "$TARGET" ]]; then
  echo "Could not find the app's display_bridge.py under /usr/share/APPLaunch." >&2
  echo "Is the cardputerzero-pwnagotchi app installed?" >&2
  exit 1
fi
BACKUP="$TARGET.orig"

if [[ "${1:-}" == "--restore" ]]; then
  if [[ ! -f "$BACKUP" ]]; then
    echo "No backup at $BACKUP - nothing to restore." >&2
    exit 1
  fi
  sudo cp "$BACKUP" "$TARGET"
  echo "Restored original renderer to $TARGET"
  exit 0
fi

# Refuse to install a file that does not even parse - a broken renderer means a blank screen.
python3 -m py_compile "$SRC"

# Back up the app's own copy once; don't overwrite the backup with ours on reruns.
if [[ ! -f "$BACKUP" ]]; then
  sudo cp "$TARGET" "$BACKUP"
  echo "Backed up original to $BACKUP"
fi

sudo install -m 0644 "$SRC" "$TARGET"
echo "Installed $SRC -> $TARGET"
echo "Close and reopen the pwnagotchi app to see the change."
