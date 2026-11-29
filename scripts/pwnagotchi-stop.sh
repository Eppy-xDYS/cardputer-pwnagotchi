#!/usr/bin/env bash
# Stop the pwnagotchi stack and return wlan1 to NetworkManager (for RaspyJack etc.)
# pwnagotchi-manual = background manual run (systemd-run --unit=pwnagotchi-manual ...)
sudo systemctl stop pwnagotchi pwnagotchi-manual bettercap pwngrid-stub 2>/dev/null || true
# also catch a foreground (manual-mode) pwnagotchi, if any
sudo pkill -f "/opt/pwnagotchi/bin/pwnagotchi" 2>/dev/null || true
sudo pkill -f "/usr/local/bin/pwnagotchi" 2>/dev/null || true
sleep 2
echo "Stopped. wlan1 state:"
nmcli -t -f DEVICE,STATE dev | grep "^wlan1:"
