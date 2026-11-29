#!/usr/bin/env bash
# Start the Cardputer-Zero pwnagotchi stack.
#   bettercap (engine) + pwngrid-stub (silences mesh) + pwnagotchi (brain)
# Takes over wlan1 for monitor mode. wlan0 / internet is untouched.
# Only run against networks you own or are authorized to test.
#
# Usage:
#   ./pwnagotchi-start.sh            AUTO mode (active: deauths to grab handshakes)
#   ./pwnagotchi-start.sh --manual   MANUAL mode (passive, no deauth, foreground)
set -e

CONFIG=/etc/pwnagotchi/config.toml
WHITELIST=/etc/pwnagotchi/conf.d/whitelist-local.toml

# Refuse to start on a broken config. Fancygotchi and the webcfg page rewrite the whole
# file, and a failed write leaves it empty: pwnagotchi then falls back to defaults (wrong
# interface, hostname reset to "pwnagotchi") and AUTO crash-loops.
if ! sudo /opt/pwnagotchi/bin/python - "$CONFIG" <<'EOF'
import sys, toml
try:
    main = toml.load(sys.argv[1]).get("main", {})
except Exception as e:
    sys.exit(f"{sys.argv[1]} does not parse: {e}")
missing = [k for k in ("name", "iface") if not main.get(k)]
if missing:
    sys.exit(f"{sys.argv[1]} is missing main.{', main.'.join(missing)} (empty or damaged?)")
EOF
then
  echo "Not starting. Restore a good copy, for example:" >&2
  # newest non-empty backups first (empty ones are what a failed write leaves behind)
  for f in $(ls -t /etc/pwnagotchi/config.toml.* 2>/dev/null); do
    [[ -s "$f" ]] && echo "  sudo cp $f $CONFIG"
  done | head -3 >&2
  exit 1
fi
sudo cp "$CONFIG" "$CONFIG.last-good"

if [[ "${1:-}" != "--manual" ]]; then
  # AUTO deauths and associates with anything NOT on the whitelist: show what is covered.
  count=$(sudo /opt/pwnagotchi/bin/python -c "import toml; print(len(toml.load('$WHITELIST')['main']['whitelist']))" 2>/dev/null || echo 0)
  echo "Whitelist: $count entries ($WHITELIST). Networks not on it can be deauthed in AUTO."
  if [[ "$count" -lt 2 ]]; then
    echo "Whitelist is empty or nearly empty - run ./scripts/whitelist-nearby.sh first," >&2
    echo "or use --manual. Not starting AUTO." >&2
    exit 1
  fi
fi

if [[ "${1:-}" == "--manual" ]]; then
  sudo systemctl start bettercap pwngrid-stub
  echo "bettercap up. Starting pwnagotchi in MANUAL (passive) mode."
  echo "Press Ctrl+C to quit, then run ./pwnagotchi-stop.sh to free wlan1."
  sudo pwnagotchi --manual
else
  sudo systemctl start bettercap pwngrid-stub pwnagotchi
  echo "pwnagotchi running in AUTO mode on wlan1."
  echo "Open the pwnagotchi app on the Cardputer screen to watch it."
  echo "Web UI: http://$(hostname):8088  (login pwnagotchi / pwnagotchi)"
  echo "Stop with: ./pwnagotchi-stop.sh"
fi
