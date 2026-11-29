#!/usr/bin/env bash
# Stop every pwnagotchi instance and the stack, and return wlan1 to NetworkManager
# (for RaspyJack etc.). Covers:
#   pwnagotchi          - AUTO service (pwnagotchi-start.sh)
#   pwnagotchi-manual   - background manual run (systemd-run --unit=pwnagotchi-manual ...)
#   pwnagotchi-prime    - Fancygotchi's first load in install-fancygotchi.sh
#   foreground runs     - "pwnagotchi-start.sh --manual" / "sudo pwnagotchi --manual"
sudo systemctl stop pwnagotchi pwnagotchi-manual pwnagotchi-prime bettercap pwngrid-stub 2>/dev/null || true

# Leftover processes: the AUTO service runs /opt/pwnagotchi/bin/pwnagotchi, manual runs
# show up as ".../python3 /usr/local/bin/pwnagotchi --manual".
pattern='/opt/pwnagotchi/bin/pwnagotchi|/usr/local/bin/pwnagotchi'
sudo pkill -f "$pattern" 2>/dev/null || true
for _ in 1 2 3 4 5; do
  pgrep -f "$pattern" >/dev/null || break
  sleep 1
done
if pgrep -f "$pattern" >/dev/null; then
  sudo pkill -9 -f "$pattern" 2>/dev/null || true
  sleep 1
fi
sudo systemctl reset-failed pwnagotchi-manual pwnagotchi-prime 2>/dev/null || true

if pgrep -af "$pattern"; then
  echo "WARNING: pwnagotchi still running (above)." >&2
else
  echo "Stopped: no pwnagotchi running."
fi
echo "wlan1 state:"
nmcli -t -f DEVICE,STATE dev | grep "^wlan1:"
