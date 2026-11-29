#!/usr/bin/env bash
# Install the Fancygotchi theme manager (https://github.com/V0r-T3x/fancygotchi) as a
# custom pwnagotchi plugin and turn on Cardputer mirror mode. Run on the Cardputer.
#
# Usage:
#   ./scripts/install-fancygotchi.sh            clone/update Fancygotchi, install it, mirror on
#   ./scripts/install-fancygotchi.sh --off      mirror off (Cardputer shows the built-in layout)
#
# Needs: etc/pwnagotchi/config.toml from this repo in /etc/pwnagotchi/config.toml
# ([main.plugins.Fancygotchi] + dummydisplay 320x170), and ui/display_bridge.py
# installed with scripts/install-ui.sh. Then restart pwnagotchi and reopen the app.
#
# Note: on first load Fancygotchi patches pwnagotchi's own files in /opt/pwnagotchi
# (that is how it themes the screen). Reinstalling pwnagotchi undoes that.
set -euo pipefail

FANCY_REPO="https://github.com/V0r-T3x/fancygotchi"
FANCY_DIR="${FANCY_DIR:-$HOME/fancygotchi}"
THEMES_REPO="https://github.com/V0r-T3x/Fancygotchi_themes"
THEMES_DIR="${THEMES_DIR:-$HOME/Fancygotchi_themes}"
PLUGIN_DIR="/usr/local/share/pwnagotchi/custom-plugins"
MIRROR_FLAG="/etc/pwnagotchi/cardputer-mirror"

if [[ "${1:-}" == "--off" ]]; then
  sudo rm -f "$MIRROR_FLAG"
  echo "Mirror mode off. The Cardputer shows its built-in layout again (no app restart needed)."
  exit 0
fi

if [[ -d "$FANCY_DIR/.git" ]]; then
  git -C "$FANCY_DIR" pull --ff-only
else
  git clone --depth 1 "$FANCY_REPO" "$FANCY_DIR"
fi

sudo mkdir -p "$PLUGIN_DIR"
sudo install -m 0644 "$FANCY_DIR/Fancygotchi.py" "$PLUGIN_DIR/Fancygotchi.py"
echo "Installed Fancygotchi.py -> $PLUGIN_DIR"

# Community themes (https://github.com/V0r-T3x/Fancygotchi_themes, fancygotchi_2.0/themes).
# Sparse clone: only the 2.0 themes, not the whole repo history. Fancygotchi looks for
# themes next to its plugin file, in $PLUGIN_DIR/themes/<name>.
if [[ -d "$THEMES_DIR/.git" ]]; then
  git -C "$THEMES_DIR" pull --ff-only
else
  git clone --depth 1 --filter=blob:none --sparse "$THEMES_REPO" "$THEMES_DIR"
  git -C "$THEMES_DIR" sparse-checkout set fancygotchi_2.0/themes
fi
sudo mkdir -p "$PLUGIN_DIR/themes"
for theme in "$THEMES_DIR"/fancygotchi_2.0/themes/*/; do
  name="$(basename "$theme")"
  sudo rm -rf "$PLUGIN_DIR/themes/$name"
  sudo cp -r "$theme" "$PLUGIN_DIR/themes/$name"
done
sudo find "$PLUGIN_DIR/themes" -name '*.swp' -delete
echo "Installed $(ls "$THEMES_DIR"/fancygotchi_2.0/themes | wc -l) themes -> $PLUGIN_DIR/themes"

if ! grep -q '^\[main.plugins.Fancygotchi\]' /etc/pwnagotchi/config.toml; then
  echo "WARNING: /etc/pwnagotchi/config.toml has no [main.plugins.Fancygotchi] section." >&2
  echo "Copy the Fancygotchi / [ui] / [ui.display] / [fs.memory.mounts.data] sections from" >&2
  echo "etc/pwnagotchi/config.toml in this repo first." >&2
fi

sudo touch "$MIRROR_FLAG"
echo "Mirror mode on ($MIRROR_FLAG)."
echo "Restart pwnagotchi (./scripts/pwnagotchi-stop.sh && ./scripts/pwnagotchi-start.sh)"
echo "and close/reopen the pwnagotchi app. Themes: http://$(hostname):8088/plugins/Fancygotchi/"
