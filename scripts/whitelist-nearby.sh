#!/usr/bin/env bash
# Whitelist every WiFi network around the Cardputer, so pwnagotchi never deauths or
# associates with them. Run on the Cardputer; rerun when new networks appear.
#
# Collects names and BSSIDs from: a fresh wlan0 scan (nmcli), bettercap's current AP list
# (if bettercap is running), and every network pwnagotchi has logged. Writes
# /etc/pwnagotchi/conf.d/whitelist-local.toml (pwnagotchi applies conf.d at every start),
# then restart pwnagotchi to load it.
#
# The list is local to the device on purpose: it describes the networks near you, so it
# never goes in this repo. It only ever adds: entries already on the list are kept.
# Networks that show up after you run this are NOT whitelisted.
set -euo pipefail

OUT=/etc/pwnagotchi/conf.d/whitelist-local.toml
sudo mkdir -p /etc/pwnagotchi/conf.d

sudo /opt/pwnagotchi/bin/python - "$OUT" <<'EOF'
import base64, datetime, glob, json, re, subprocess, sys, urllib.request
import toml

out = sys.argv[1]
aps = {}  # bssid -> name ("" if hidden)

# 1. fresh scan on the normal WiFi interface
scan = subprocess.run(["nmcli", "-t", "-f", "BSSID,SSID", "dev", "wifi", "list", "--rescan", "yes"],
                      capture_output=True, text=True).stdout
for line in scan.splitlines():
    bssid, _, ssid = line.replace("\\:", "\0").partition(":")
    if bssid:
        aps[bssid.replace("\0", ":").lower()] = ssid.replace("\0", ":")

# 2. bettercap's current view (monitor interface), if it is running
try:
    req = urllib.request.Request("http://127.0.0.1:8081/api/session/wifi")
    req.add_header("Authorization", "Basic " + base64.b64encode(b"pwnagotchi:pwnagotchi").decode())
    for ap in json.load(urllib.request.urlopen(req, timeout=10)).get("aps", []):
        aps.setdefault(ap["mac"].lower(), ap.get("hostname") or "")
except Exception:
    pass

# 3. everything pwnagotchi has logged (the script itself arrives on stdin, so read files)
pat = re.compile(r"(?:association frame to|from) (\S.*?) \(([0-9a-f]{2}(?::[0-9a-f]{2}){5})\b")
for log in glob.glob("/etc/pwnagotchi/log/pwnagotchi*.log"):
    with open(log, errors="replace") as f:
        for line in f:
            for name, mac in pat.findall(line):
                aps.setdefault(mac.lower(), "" if name == "<hidden>" else name.strip())

# 4. keep everything already on the list: this only ever adds (a scan somewhere quiet, or
#    rotated logs, must not shrink an existing whitelist)
kept = []
try:
    kept = toml.load(out)["main"]["whitelist"]
except Exception:
    pass
for entry in kept:
    if re.fullmatch(r"[0-9a-fA-F]{2}(:[0-9a-fA-F]{2}){5}", entry):
        aps.setdefault(entry.lower(), "")
names = sorted({n for n in aps.values() if n and n != "<hidden>"}
               | {e for e in kept if not re.fullmatch(r"[0-9a-fA-F]{2}(:[0-9a-fA-F]{2}){5}", e)})
entries = names + sorted(aps)
header = ("# Local whitelist: networks seen around this Cardputer (%s), made by\n"
          "# scripts/whitelist-nearby.sh. pwnagotchi never deauths or associates with these.\n"
          "# Device-only - do not commit. New networks that appear later are NOT on it.\n"
          % datetime.date.today())
with open(out, "w") as f:
    f.write(header + toml.dumps({"main": {"whitelist": entries}}))
print(f"Whitelisted {len(aps)} access points ({len(names)} names) -> {out}")
for n in names:
    print("  " + n)
EOF
echo "Restart pwnagotchi to load it: ./pwnagotchi-stop.sh && ./pwnagotchi-start.sh --manual"
