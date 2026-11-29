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
