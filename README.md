# Cardputer-Zero Pwnagotchi (manual install, Raspberry Pi OS Trixie)

Running [jayofelony/pwnagotchi](https://github.com/jayofelony/pwnagotchi) on an
**M5 Cardputer-Zero** (Raspberry Pi Compute Module 0, Debian 13 / Trixie, Python 3.13)
**without flashing the pwnagotchi image**, driving the built-in Cardputer screen via the
`cardputerzero-pwnagotchi` app, and capturing on an external **MediaTek MT7610U** USB
adapter (`wlan1`). The internal WiFi (`wlan0`) stays on your normal network.

## How it fits together

| Piece | Role | Where |
|-------|------|-------|
| `cardputerzero-pwnagotchi` (app store deb) | **Screen** - draws the face, reads bettercap API + handshakes | `/usr/share/APPLaunch/.../pwnagotchi_bridge.py` |
| pwnagotchi 2.9.5.8 (venv) | **Brain** - drives recon/deauth/handshake capture | `/opt/pwnagotchi` |
| bettercap 2.33.0 (apt) | **Engine** - monitor mode + REST API on `wlan1` | `/usr/bin/bettercap` |
| pwngrid 1.11.6 | identity keypair generator | `/usr/bin/pwngrid` |
| pwngrid-stub | tiny localhost API so pwnagotchi mesh POSTs succeed (no radio) | `/usr/local/bin/pwngrid-stub.py` |

The Cardputer app does **not** need pwnagotchi core - it reads bettercap directly. pwnagotchi
core is what actually makes it hunt (recon + deauth). All three share bettercap on `127.0.0.1:8081`.

## Why these choices

- **Debian 13 / Python 3.13 is newer than pwnagotchi supports** (it targets Bookworm / 3.11).
  Installed into a venv (`--system-site-packages`); this release dropped the heavy AI deps
  (numpy/torch) so it builds cleanly on 3.13.
- **Auto-update is disabled** - it would try to reflash this unsupported OS.
- **Mesh advertising is disabled** (`personality.advertise = false`) - no presence broadcast.
- **Services are manual-start (not enabled at boot)** so they do not hog `wlan1` from other
  tools (RaspyJack, Bjorn, etc.). `wlan1` is only taken while running and is restored to
  NetworkManager on stop.

## Usage

    ./pwnagotchi-start.sh            # AUTO (active: deauths to capture handshakes)
    ./pwnagotchi-start.sh --manual   # MANUAL (passive, no deauth, foreground)
    ./pwnagotchi-stop.sh             # stop everything, hand wlan1 back to NetworkManager

Then open the **pwnagotchi** app on the Cardputer. Web UI while running:
`http://cardputerzero:8088` (login `pwnagotchi` / `pwnagotchi`).

Only run against networks you own or are authorized to test. AUTO mode actively deauthenticates
nearby devices.

## Key files

    /etc/pwnagotchi/config.toml          your overrides (wlan1, handshakes dir, auto-update off, advertise off)
    /etc/pwnagotchi/default.toml         auto-managed release defaults - do not edit
    /usr/local/share/pwnagotchi/custom-plugins/   custom plugins (copied from plugins/ in this repo)
    /etc/systemd/system/bettercap.service
    /etc/systemd/system/pwnagotchi.service
    /etc/systemd/system/pwngrid-stub.service
    /home/pi/handshakes/                 captured *.pcap handshakes (shared with the screen app)

## Config notes

- Edit **`/etc/pwnagotchi/config.toml`** only (user overrides). Never pass `-C config.toml` to
  pwnagotchi - it treats `--config` as the managed defaults file and will overwrite it.
- bettercap creds (`pwnagotchi`/`pwnagotchi`, port 8081) match pwnagotchi core and the Cardputer app.

## Plugins

Plugins are single Python files with a `pwnagotchi.plugins.Plugin` subclass. Built-in ones ship
inside the pwnagotchi package in `/opt/pwnagotchi`; custom ones go in the folder set by
`main.custom_plugins` (`/usr/local/share/pwnagotchi/custom-plugins`). A plugin loads only when its
`[main.plugins.<name>]` table has `enabled = true`; any other keys there reach it as `self.options`.

Install the custom plugins from this repo:

    sudo mkdir -p /usr/local/share/pwnagotchi/custom-plugins
    sudo cp plugins/*.py /usr/local/share/pwnagotchi/custom-plugins/

Enable one in `/etc/pwnagotchi/config.toml`, then restart the stack:

    [main.plugins.handshake_logger]
    enabled = true

    ./pwnagotchi-stop.sh && ./pwnagotchi-start.sh
    journalctl -u pwnagotchi -f | grep handshake_logger    # check it loaded

Built-ins worth trying (just set `enabled = true`): `webcfg` (edit config in the web UI),
`logtail` (logs in the browser), `memtemp` (CPU/mem/temp on the face).

What to expect on this setup:

- **UI plugins** (`on_ui_setup` / `on_ui_update`) show only in the **web UI** (port 8088). The
  Cardputer screen app reads bettercap directly, not the pwnagotchi view, so it will not show them.
- **Grid/peer plugins** do nothing: `grid` is off, `advertise = false`, and pwngrid is a stub.
- **Upload plugins** (wpa-sec, onlinehashcrack) can work since `wlan0` keeps internet; they need
  your own API key in the config. Do not commit keys to this repo.
- **Keep off**: `auto-update` (would reflash this OS), `auto_backup`, and `fix_services` (assumes
  wlan0/mon0 and would fight over `wlan1`).

To write your own, copy `plugins/handshake_logger.py`. Common hooks: `on_loaded`, `on_ready`,
`on_epoch`, `on_handshake`, `on_wifi_update`, `on_internet_available`, `on_ui_setup`,
`on_ui_update`, and `on_webhook` (serves `http://cardputerzero:8088/plugins/<name>/`).

## Troubleshooting

- **Screen shows sleeping / 0 everything**: the services are not running. Run `./pwnagotchi-start.sh`.
- **wlan1 stuck after a crash**: `sudo systemctl stop bettercap` restores it, or
  `sudo ip link set wlan1 down; sudo iw dev wlan1 set type managed; sudo ip link set wlan1 up; sudo nmcli dev set wlan1 managed yes`.
- **Logs**: `journalctl -u pwnagotchi -f` and `journalctl -u bettercap -f`.
