#!/usr/bin/env bash
# Install the Fancygotchi theme manager (https://github.com/V0r-T3x/fancygotchi) as a
# custom pwnagotchi plugin and turn on Cardputer mirror mode. Run on the Cardputer.
#
# Usage:
#   ./scripts/install-fancygotchi.sh            clone/update Fancygotchi, install it, mirror on
#   ./scripts/install-fancygotchi.sh --off      mirror off (Cardputer shows the built-in layout)
#
# Needs: [main.plugins.Fancygotchi] from this repo's etc/pwnagotchi/config.toml in
# /etc/pwnagotchi/config.toml, and ui/display_bridge.py installed with
# scripts/install-ui.sh. Installs etc/pwnagotchi/conf.d/cardputer-screen.toml (display and
# plugin positions). Then restart pwnagotchi and reopen the app.
#
# Note: on first load Fancygotchi patches pwnagotchi's own files in /opt/pwnagotchi
# (that is how it themes the screen). Reinstalling pwnagotchi undoes that.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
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

# --- Fixes for this manual (non-image) pwnagotchi install ---------------------
PWNY_ROOT="$(echo /opt/pwnagotchi/lib/python3*/site-packages/pwnagotchi)"
FANCY_TAG="# Pwned by V0rT3x"   # Fancygotchi's "already patched" marker

# 1. Replace pwnagotchi's dummydisplay with patches/pwnagotchi/ui/hw/dummydisplay.py:
#    the original calls font.getsize() (removed in Pillow 10 -> crash at start) and has a
#    portrait-only layout that piles everything on the left of a 320x170 screen.
DUMMY="$PWNY_ROOT/ui/hw/dummydisplay.py"
if ! cmp -s "$REPO_DIR/patches/pwnagotchi/ui/hw/dummydisplay.py" "$DUMMY"; then
  sudo cp -n "$DUMMY" "$DUMMY.orig"
  sudo install -m 0644 "$REPO_DIR/patches/pwnagotchi/ui/hw/dummydisplay.py" "$DUMMY"
  echo "Installed patched $DUMMY (original kept as .orig)"
fi

# 2. Fancygotchi patches /usr/bin/pwnagotchi-launcher (only on the official image) and fails
#    to load without it. A placeholder that already carries its marker is left alone.
LAUNCHER=/usr/bin/pwnagotchi-launcher
if [[ ! -e "$LAUNCHER" ]]; then
  printf '%s\n' "# Placeholder so the Fancygotchi plugin can load on this manual install (nothing runs this file)." \
    "$FANCY_TAG" | sudo tee "$LAUNCHER" >/dev/null
  echo "Created placeholder $LAUNCHER"
fi

# 3. On its first load Fancygotchi patches pwnagotchi's view.py/state.py and then runs
#    "systemctl restart pwnagotchi.service" - which would start AUTO mode (deauth). Do that
#    first load here in passive manual mode, with the AUTO service masked so it can't start.
patched() { [[ "$(tail -n 1 "$PWNY_ROOT/ui/view.py")" == "$FANCY_TAG" && "$(tail -n 1 "$PWNY_ROOT/ui/state.py")" == "$FANCY_TAG" ]]; }
if ! patched; then
  echo "First Fancygotchi load: patching pwnagotchi in a passive manual run (AUTO service masked)..."
  bettercap_was_active=$(systemctl is-active bettercap || true)
  sudo systemctl stop pwnagotchi pwnagotchi-manual 2>/dev/null || true
  sudo systemctl mask --runtime pwnagotchi.service >/dev/null
  trap 'sudo systemctl stop pwnagotchi-prime 2>/dev/null || true; sudo systemctl unmask --runtime pwnagotchi.service >/dev/null' EXIT
  sudo systemctl start bettercap pwngrid-stub
  sudo systemd-run --quiet --collect --unit=pwnagotchi-prime /usr/local/bin/pwnagotchi --manual
  for _ in $(seq 1 60); do patched && break; sleep 3; done
  sudo systemctl stop pwnagotchi-prime 2>/dev/null || true
  sudo systemctl unmask --runtime pwnagotchi.service >/dev/null
  trap - EXIT
  if [[ "$bettercap_was_active" != "active" ]]; then sudo systemctl stop bettercap pwngrid-stub; fi
  if patched; then
    echo "pwnagotchi patched by Fancygotchi."
  else
    echo "WARNING: Fancygotchi did not patch pwnagotchi. Check: journalctl -u pwnagotchi-prime" >&2
  fi
fi
# ------------------------------------------------------------------------------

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

# Themes that only ship per-size layouts (config/<W>x<H>/, e.g. pwnachu) have none for the
# Cardputer's 320x170, and Fancygotchi then falls back to the stock look. Give each one a
# 320x170 folder copied from the layout that fills the most of the screen once mirror mode
# scales it to fit (only layouts at least 240 wide; smaller ones get blocky when scaled).
# Folders made here carry a .cardputer-from marker so a rerun can replace them.
for cfg in "$PLUGIN_DIR"/themes/*/config; do
  if [[ -d "$cfg/320x170" && ! -f "$cfg/320x170/.cardputer-from" ]]; then continue; fi  # theme's own
  compgen -G "$cfg/*.toml" >/dev/null && continue   # has a size-independent layout
  best=""; best_fill=0
  for d in "$cfg"/*x*/; do
    s="$(basename "$d")"; w="${s%%x*}"; h="${s##*x}"
    [[ "$s" == "320x170" || ! "$w" =~ ^[0-9]+$ || ! "$h" =~ ^[0-9]+$ ]] && continue
    (( w >= 240 )) || continue
    # area covered on the 320x170 panel after scaling to fit (x1000 to stay in integers)
    if (( 320 * h <= 170 * w )); then fill=$(( 320 * 320 * h * 1000 / w )); else fill=$(( 170 * 170 * w * 1000 / h )); fi
    if (( fill > best_fill )); then best="$s"; best_fill=$fill; fi
  done
  [[ -n "$best" ]] || continue
  if [[ "$(cat "$cfg/320x170/.cardputer-from" 2>/dev/null)" != "$best" ]]; then
    sudo rm -rf "$cfg/320x170"
    sudo cp -r "$cfg/$best" "$cfg/320x170"
    echo "$best" | sudo tee "$cfg/320x170/.cardputer-from" >/dev/null
    echo "$(basename "$(dirname "$cfg")"): 320x170 layout from $best"
  fi
done
echo "Installed $(ls "$THEMES_DIR"/fancygotchi_2.0/themes | wc -l) themes -> $PLUGIN_DIR/themes"

# Per-theme fixes for the 320x170 screen (themes/overrides/<theme>.toml in this repo): move
# or hide plugin text (gps, wigle) that would land on a theme's own panels.
sudo /opt/pwnagotchi/bin/python "$REPO_DIR/scripts/apply-theme-overrides.py"   "$REPO_DIR/themes/overrides" "$PLUGIN_DIR/themes"

# Screen settings as a conf.d drop-in: pwnagotchi applies it on top of config.toml at every
# start, so Fancygotchi / webcfg rewriting config.toml can't undo it.
sudo mkdir -p /etc/pwnagotchi/conf.d
sudo install -m 0644 "$REPO_DIR/etc/pwnagotchi/conf.d/cardputer-screen.toml" /etc/pwnagotchi/conf.d/cardputer-screen.toml
echo "Installed /etc/pwnagotchi/conf.d/cardputer-screen.toml"

if ! grep -q '^\[main.plugins.Fancygotchi\]' /etc/pwnagotchi/config.toml; then
  echo "WARNING: /etc/pwnagotchi/config.toml has no [main.plugins.Fancygotchi] section." >&2
  echo "Copy it from etc/pwnagotchi/config.toml in this repo (enabled = true)." >&2
fi

sudo touch "$MIRROR_FLAG"
echo "Mirror mode on ($MIRROR_FLAG)."
echo "Restart pwnagotchi (./scripts/pwnagotchi-stop.sh && ./scripts/pwnagotchi-start.sh)"
echo "and close/reopen the pwnagotchi app. Themes: http://$(hostname):8088/plugins/Fancygotchi/"
