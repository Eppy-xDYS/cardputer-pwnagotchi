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

## Customizing the screen

The Cardputer screen is drawn by one Python file, `display_bridge.py`, in the
`cardputerzero-pwnagotchi` app. It uses Pillow to draw a 320x170 image and writes it to `/dev/fb0`.
This repo keeps its own copy in `ui/display_bridge.py` (based on the MIT-licensed upstream) with the
look gathered at the top:

- `THEME`: colours for the background, text, face, speech text and divider lines
- `FONT_SIZES`: sizes for the top bar, speech text, face and bottom bar
- `FACES`: which face is shown for each mood
- `render_frame()`: the layout itself (positions of every element)

The mood name and the speech text come from the app's `pwnagotchi_bridge.py`, not from this file.

**Preview on your PC** (needs Python and `pip install pillow`):

    python ui/preview.py                 # every mood -> ui/preview/*.png and ui/preview/sheet.png
    python ui/preview.py happy sad       # just these moods
    python ui/preview.py --text "Hi!"    # different speech text

The preview uses the same RGB565 colour conversion as the panel. It uses Windows fonts, though,
so a few kaomoji glyphs show as boxes and spacing differs slightly from the device. To match the
device, point `PWNAGOTCHI_FONT` / `PWNAGOTCHI_FACE_FONT` at DejaVuSansMono.ttf.

**Install on the Cardputer** (from the repo root on the device):

    ./scripts/install-ui.sh              # backs up the original once as display_bridge.py.orig
    ./scripts/install-ui.sh --restore    # put the app's original back

Then close and reopen the pwnagotchi app. An app update replaces the file, so run the install
again afterwards.

### Fancygotchi themes (mirror mode)

[Fancygotchi](https://github.com/V0r-T3x/fancygotchi) is a theme manager plugin for pwnagotchi. It
themes pwnagotchi's *own* screen image, which the Cardputer app normally ignores. To show it:

1. pwnagotchi renders to a `dummydisplay` at 320x170 (no hardware) and saves every frame to
   `/var/tmp/pwnagotchi/pwnagotchi.png` (see `[ui.display]` in `etc/pwnagotchi/config.toml`).
2. `ui/display_bridge.py` in **mirror mode** puts that PNG on the Cardputer screen, scaled to fit.
   When pwnagotchi is stopped (no frame newer than 20 s), it falls back to the built-in layout.

Install (on the Cardputer, after `install-ui.sh`, with this repo's `[main.plugins.Fancygotchi]`
section in `/etc/pwnagotchi/config.toml`; the script installs the screen settings drop-in):

    ./scripts/install-fancygotchi.sh       # Fancygotchi + the 18 community themes, mirror on
    ./scripts/install-fancygotchi.sh --off # mirror off (built-in layout again)
    ./pwnagotchi-stop.sh && ./pwnagotchi-start.sh --manual   # passive mode is enough to test

Then reopen the pwnagotchi app and pick a theme at `http://cardputerzero:8088/plugins/Fancygotchi/`.

- Mirror mode is on while `/etc/pwnagotchi/cardputer-mirror` exists (or `MIRROR_PWNAGOTCHI = True`).
- No theme has a layout made for 320x170. Two fixes make them fit:
  - Themes that only ship per-size layouts (`pwnachu`) get a `320x170` folder copied from their
    largest layout that fits (`296x128`); without it Fancygotchi falls back to the stock look.
  - Mirror mode crops away background a theme leaves unused (themes made for 250x122 or 240x240
    screens) and scales the drawn area up to fill the panel (`MIRROR_AUTOCROP`).
- Screen settings live in `etc/pwnagotchi/conf.d/cardputer-screen.toml` (installed to
  `/etc/pwnagotchi/conf.d/`): the 320x170 dummydisplay, `ui.fps`, zram off, and positions for
  plugin text (gps lat/long/alt, the WiGLE stats line, memtemp, which it also turns on).
  pwnagotchi applies conf.d on top of `config.toml` at every start. That matters because
  Fancygotchi rewrites all of `config.toml` from memory whenever you pick a theme, which can undo
  edits made there. Themes that position plugin widgets themselves override these positions.
- memtemp runs in vertical mode (`memtemp_mem` / `_cpu` / `_temp`), the widget names most themes
  have slots for. Themes with their own stats panels (`cyber`, `vaultboy`, `Ai-Blu`, `Ai-PnK`,
  `harvester`) get small fixes from `themes/overrides/<theme>.toml`, which the install script merges
  into the installed theme (`scripts/apply-theme-overrides.py`). They hide gps / WiGLE text that
  would otherwise land on the theme's panels. To tweak a theme, add or edit its override file and
  rerun the install.
- Switching themes live in the web page can leave pieces of the previous theme (for example its
  background) on screen. If a theme looks wrong, restart pwnagotchi and it loads cleanly.
- Fancygotchi patches pwnagotchi's own files in `/opt/pwnagotchi` when it first loads; reinstalling
  pwnagotchi undoes that. It also rewrites `config.toml` if `ui.fps` is 0 or the zram data mount is
  under 50M, which is why this repo's config sets both.
- `install-fancygotchi.sh` also fixes three things this manual install needs. Rerun it after
  reinstalling pwnagotchi:
  - pwnagotchi's `dummydisplay.py` calls `font.getsize()`, which Pillow 10 removed, so pwnagotchi
    crashes at start. Its layout is also made for a tall 480x720 screen. The script installs
    `patches/pwnagotchi/ui/hw/dummydisplay.py` (getbbox fix + a landscape layout scaled from the
    standard 2.13" screen) and keeps `dummydisplay.py.orig`.
  - Fancygotchi refuses to load without `/usr/bin/pwnagotchi-launcher` (it only exists on the
    official image). The script creates a placeholder that nothing runs.
  - After its first patch, Fancygotchi runs `systemctl restart pwnagotchi.service`, which would
    start **AUTO** mode. The script does that first load itself in passive manual mode, with the
    AUTO service masked, so the restart cannot start it.
- To run manual mode in the background instead of in the terminal:
  `sudo systemd-run --unit=pwnagotchi-manual /usr/local/bin/pwnagotchi --manual`
  (`./pwnagotchi-stop.sh` stops it too).
- Preview a frame on your PC: copy `/var/tmp/pwnagotchi/pwnagotchi.png` off the device and run
  `python ui/preview.py --mirror pwnagotchi.png`.

## Whitelisting nearby networks

    ./scripts/whitelist-nearby.sh       # on the Cardputer, then restart pwnagotchi

Collects every network around the device (a `wlan0` scan, bettercap's current list, and every
network pwnagotchi has logged) and writes names and BSSIDs to
`/etc/pwnagotchi/conf.d/whitelist-local.toml`. pwnagotchi never deauths or associates with
whitelisted networks, even in AUTO mode. The list stays on the device and is git-ignored, because
it describes the networks near you. Networks that appear after you run it are **not** whitelisted,
so rerun it when you are somewhere new, and use MANUAL mode when in doubt.

## Troubleshooting

- **Screen shows sleeping / 0 everything**: the services are not running. Run `./pwnagotchi-start.sh`.
- **wlan1 stuck after a crash**: `sudo systemctl stop bettercap` restores it, or
  `sudo ip link set wlan1 down; sudo iw dev wlan1 set type managed; sudo ip link set wlan1 up; sudo nmcli dev set wlan1 managed yes`.
- **Logs**: `journalctl -u pwnagotchi -f` and `journalctl -u bettercap -f`.
