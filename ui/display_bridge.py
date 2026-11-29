#!/usr/bin/env python3
# Cardputer screen renderer for pwnagotchi.
#
# Based on main/tools/display_bridge.py from JdaieLin/cardputer-pwnagotchi
# (MIT License, commit e528a20). Changes in this copy:
#   - THEME / font-size settings at the top, so the look is easy to change
#   - font paths can be overridden with PWNAGOTCHI_FONT / PWNAGOTCHI_FACE_FONT,
#     with Windows fallbacks so ui/preview.py runs on a PC
#   - mirror mode: show pwnagotchi's own (Fancygotchi-themed) frame instead
#
# Install on the device with scripts/install-ui.sh; preview on a PC with ui/preview.py.
import json
import os
import select
import struct
import sys
import time

from collections import deque

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

FB_DEV = os.environ.get("PWNAGOTCHI_FBDEV", os.environ.get("APPLAUNCH_LINUX_FBDEV_DEVICE", "/dev/fb0"))
WIDTH = int(os.environ.get("PWNAGOTCHI_FB_WIDTH", "320"))
HEIGHT = int(os.environ.get("PWNAGOTCHI_FB_HEIGHT", "170"))

TEXT_FONT_CANDIDATES = [
    "/usr/share/APPLaunch/share/pwnagotchi/fonts/NotoSansSC-Bold.ttf",
    "/usr/share/APPLaunch/share/pwnagotchi/fonts/NotoSansSC-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/pwnagotchi/NotoSansSC-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    # PC preview fallbacks (not present on the device)
    "C:/Windows/Fonts/consola.ttf",
    "C:/Windows/Fonts/ARIALUNI.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
]

FACE_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    # PC preview fallbacks: wide Unicode coverage for the kaomoji
    "C:/Windows/Fonts/ARIALUNI.ttf",
    "C:/Windows/Fonts/seguisym.ttf",
]

# ---- Look & feel: edit these ------------------------------------------------
# Colours are (R, G, B, A). The panel is RGB565, so subtle shades get rounded.
THEME = {
    "background": (0, 0, 0, 255),
    "text": (255, 255, 255, 255),      # top bar, labels, bottom bar
    "face": (255, 255, 255, 255),
    "speech": (255, 255, 255, 255),
    "lines": (255, 255, 255, 255),     # the two divider lines
}
FONT_SIZES = {"top": 13, "body": 14, "face": 26, "bottom": 13}

# Mirror mode: show pwnagotchi's own screen image (themed by Fancygotchi, if you
# use it) instead of the layout below. pwnagotchi saves every frame to
# MIRROR_FRAME. Turn it on with MIRROR_PWNAGOTCHI = True, or without
# reinstalling: sudo touch /etc/pwnagotchi/cardputer-mirror (rm it to turn off).
# The layout below still shows whenever the frame is older than MIRROR_MAX_AGE_S,
# for example while pwnagotchi itself is stopped.
MIRROR_PWNAGOTCHI = False
MIRROR_FLAG_FILE = "/etc/pwnagotchi/cardputer-mirror"
MIRROR_FRAME = os.environ.get("PWNAGOTCHI_MIRROR_FRAME", "/var/tmp/pwnagotchi/pwnagotchi.png")
MIRROR_MAX_AGE_S = 20
# Crop away background a theme leaves unused (themes made for smaller screens)
# and scale the rest up to fill the panel.
MIRROR_AUTOCROP = True
# -----------------------------------------------------------------------------


def find_font(candidates):
    for path in candidates:
        if os.path.exists(path):
            return path
    raise RuntimeError("font not found")


FONT_PATH = os.environ.get("PWNAGOTCHI_FONT") or find_font(TEXT_FONT_CANDIDATES)
FACE_FONT_PATH = os.environ.get("PWNAGOTCHI_FACE_FONT") or next(
    (p for p in FACE_FONT_CANDIDATES if os.path.exists(p)), FONT_PATH
)
TOP_FONT = ImageFont.truetype(FONT_PATH, FONT_SIZES["top"])
BODY_FONT = ImageFont.truetype(FONT_PATH, FONT_SIZES["body"])
FACE_FONT = ImageFont.truetype(FACE_FONT_PATH, FONT_SIZES["face"])
BOTTOM_FONT = ImageFont.truetype(FONT_PATH, FONT_SIZES["bottom"])
LAST_FRAME_KEY = None
_EXTENT_HISTORY = deque(maxlen=10)  # recent (right, bottom) extents, see load_mirror_frame

def img_to_rgb565(img):
    data = bytearray()
    pixels = img.load()
    for y in range(img.height):
        for x in range(img.width):
            r, g, b, a = pixels[x, y]
            if a < 128:
                r, g, b = 0, 0, 0
            rgb565 = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
            data.extend(struct.pack("<H", rgb565))
    return bytes(data)


# Mood name -> face text. Mood names come from pwnagotchi_bridge.py (MOOD_VARIANTS).
FACES = {
    "awake": "(◕‿‿◕)",
    "idle": "(◕‿‿◕)",
    "looking_r": "( ⚆_⚆)",
    "looking_l": "(☉_☉ )",
    "looking_r_happy": "( ◕‿◕)",
    "looking_l_happy": "(◕‿◕ )",
    "sleep": "(⇀‿‿↼)",
    "sleep2": "(≖‿‿≖)",
    "bored": "(-__-)",
    "bored2": "(—__—)",
    "intense": "(°▃▃°)",
    "intense2": "(°ロ°)",
    "busy": "(°▃▃°)",
    "cool": "(⌐■_■)",
    "cool2": "(단__단)",
    "listening-scanning": "(⌐■_■)",
    "happy": "(•‿‿•)",
    "happy-handshake": "(•‿‿•)",
    "happy2": "(^‿‿^)",
    "happy3": "(^◡◡^)",
    "grateful": "(^‿‿^)",
    "excited": "(ᵔ◡◡ᵔ)",
    "motivated": "(☼‿‿☼)",
    "motivated2": "(★‿★)",
    "motivated3": "(•̀ᴗ•́)",
    "demotivated": "(≖__≖)",
    "demotivated2": "(￣ヘ￣)",
    "demotivated3": "(¬､¬)",
    "smart": "(✜‿‿✜)",
    "friend": "(♥‿‿♥)",
    "friend2": "(♡‿‿♡)",
    "friend3": "(♥‿♥ )",
    "friend4": "(♥ω♥ )",
    "lonely": "(ب__ب)",
    "lonely2": "(｡•́︿•̀｡)",
    "lonely3": "(︶︹︺)",
    "sad": "(╥☁╥ )",
    "sad2": "(╥﹏╥)",
    "sad3": "(ಥ﹏ಥ)",
    "angry": "(-_-')",
    "angry2": "(⇀__⇀)",
    "angry3": "(`___´)",
    "broken": "(☓‿‿☓)",
    "error": "(☓‿‿☓)",
    "debug": "(#__#)",
    "upload": "(1__0)",
    "upload1": "(1__1)",
    "upload2": "(0__1)",
}
DEFAULT_FACE = "(◕‿‿◕)"


def face_for_mood(mood):
    return FACES.get(mood, DEFAULT_FACE)


def mode_label(mode):
    return "MANU" if mode == "manual" else "AUTO"


def uptime_label(uptime_s):
    hours = uptime_s // 3600
    minutes = (uptime_s % 3600) // 60
    seconds = uptime_s % 60
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def channel_label(channel):
    if isinstance(channel, int):
        return f"CH {channel:02d}"
    return f"CH {channel}"


def aps_label(ap_count, client_count):
    return f"APS {ap_count} ({client_count:02d})"


def pwned_label(count, last_session=""):
    label = f"PWND {count}"
    if last_session:
        label += f" [{last_session}]"
    return label


def wrap_text(text, font, max_width):
    if not text:
        return [""]
    lines = []
    current = ""
    for ch in text:
        test = current + ch
        bbox = font.getbbox(test)
        width = bbox[2] - bbox[0]
        if width <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = ch
    if current:
        lines.append(current)
    return lines or [text]


def mirror_enabled():
    return MIRROR_PWNAGOTCHI or os.path.exists(MIRROR_FLAG_FILE)


def mirror_frame_mtime():
    """mtime of pwnagotchi's latest frame if mirror mode is on and the frame is fresh."""
    if not mirror_enabled():
        return None
    try:
        mtime = os.stat(MIRROR_FRAME).st_mtime
    except OSError:
        return None
    if time.time() - mtime > MIRROR_MAX_AGE_S:
        return None
    return mtime


def theme_content_extent(frame):
    """(right, bottom) of what the theme actually draws.

    Many Fancygotchi themes are laid out for a smaller screen (250x122, 296x128, 240x240)
    and leave the rest of the 320x170 canvas as flat background. Themes are anchored
    top-left, so the drawn area is (0, 0, right, bottom). The bottom-right corner pixel
    gives the unused background colour.

    Plugin text (gps, wigle, memtemp) can land outside a small theme, so the extent comes
    from rows/columns that are at least 25% drawn, and is only trusted when what lies
    outside it is almost all background. Otherwise the full frame is kept.
    """
    rgb = frame.convert("RGB")
    w, h = rgb.size
    bg = Image.new("RGB", rgb.size, rgb.getpixel((w - 1, h - 1)))
    mask = ImageChops.difference(rgb, bg).convert("L").point(lambda v: 1 if v > 24 else 0)
    data = list(mask.getdata())
    rows = [sum(data[y * w:(y + 1) * w]) for y in range(h)]
    cols = [sum(data[x::w]) for x in range(w)]
    bottom = max([y + 1 for y in range(h) if rows[y] >= 0.25 * w] or [h])
    right = max([x + 1 for x in range(w) if cols[x] >= 0.25 * h] or [w])
    outside_area = w * h - right * bottom
    if outside_area <= 0:
        return w, h
    outside_drawn = sum(rows[bottom:]) + sum(sum(data[y * w + right:(y + 1) * w]) for y in range(bottom))
    if outside_drawn / outside_area > 0.03:
        return w, h
    return right, bottom


def load_mirror_frame():
    """pwnagotchi's frame fitted to the panel: cropped to the theme's drawn area, then scaled."""
    with Image.open(MIRROR_FRAME) as src:
        src.load()
        frame = src.convert("RGBA")
    if MIRROR_AUTOCROP:
        # Use the largest extent of the last few frames so the zoom doesn't jump
        # when text on the screen gets shorter or longer.
        _EXTENT_HISTORY.append(theme_content_extent(frame))
        right = max(r for r, _ in _EXTENT_HISTORY)
        bottom = max(b for _, b in _EXTENT_HISTORY)
        if right < frame.width * 0.92 or bottom < frame.height * 0.92:
            frame = frame.crop((0, 0, max(right, 16), max(bottom, 16)))
    if frame.size == (WIDTH, HEIGHT):
        return frame
    frame = ImageOps.contain(frame, (WIDTH, HEIGHT), Image.LANCZOS)  # scales up or down
    img = Image.new("RGBA", (WIDTH, HEIGHT), THEME["background"])
    img.paste(frame, ((WIDTH - frame.width) // 2, (HEIGHT - frame.height) // 2))
    return img


def render_frame(state):
    global LAST_FRAME_KEY
    mirror_mtime = mirror_frame_mtime()
    frame_key = json.dumps([state, mirror_mtime], sort_keys=True, ensure_ascii=False)
    if frame_key == LAST_FRAME_KEY:
        return None
    LAST_FRAME_KEY = frame_key

    if mirror_mtime is not None:
        try:
            return load_mirror_frame()
        except Exception:
            # pwnagotchi may be mid-write; try again on the next loop
            LAST_FRAME_KEY = None
            return None

    img = Image.new("RGBA", (WIDTH, HEIGHT), THEME["background"])
    draw = ImageDraw.Draw(img, "RGBA")
    white = THEME["text"]

    uptime_str = uptime_label(state['uptime_s'])
    bat_label = "BAT --" if state['battery_pct'] <= 0 else f"BAT {state['battery_pct']}"
    channel_text = channel_label(state['channel'])
    aps_text = aps_label(state['ap_count'], state.get('client_count', 0))
    up_text = f"UP {uptime_str}"
    up_bbox = TOP_FONT.getbbox(up_text)
    up_width = up_bbox[2] - up_bbox[0]
    up_x = WIDTH - 12 - up_width
    draw.text((10, 10), channel_text, font=TOP_FONT, fill=white)
    draw.text((56, 10), aps_text, font=TOP_FONT, fill=white)
    aps_bbox = TOP_FONT.getbbox(aps_text)
    aps_width = aps_bbox[2] - aps_bbox[0]
    bat_bbox = TOP_FONT.getbbox(bat_label)
    bat_width = bat_bbox[2] - bat_bbox[0]
    bat_x = min(max(56 + aps_width + 8, 136), up_x - bat_width - 8)
    if bat_x > 56 + aps_width:
        draw.text((bat_x, 10), bat_label, font=TOP_FONT, fill=white)
    draw.text((up_x, 10), up_text, font=TOP_FONT, fill=white)

    draw.line((10, 29, WIDTH - 10, 29), fill=THEME["lines"], width=1)
    draw.text((10, 33), "pwnagotchi>", font=TOP_FONT, fill=white)

    draw.text((18, 55), face_for_mood(state["mood"]), font=FACE_FONT, fill=THEME["face"])
    body_y = 50
    lines = wrap_text(state["action_message"] or state["status_text"], BODY_FONT, 128)
    for idx, line in enumerate(lines[:3]):
        draw.text((176, body_y + idx * 18), line, font=BODY_FONT, fill=THEME["speech"])

    draw.line((10, 142, WIDTH - 10, 142), fill=THEME["lines"], width=1)
    draw.text((12, 150), pwned_label(state["handshake_count"], state.get("last_session", "")), font=BOTTOM_FONT, fill=white)
    mode_bbox = BOTTOM_FONT.getbbox(mode_label(state["mode"]))
    mode_width = mode_bbox[2] - mode_bbox[0]
    draw.text((WIDTH - 12 - mode_width, 150), mode_label(state["mode"]), font=BOTTOM_FONT, fill=white)
    return img


def main():
    fb_fd = os.open(FB_DEV, os.O_RDWR)
    fb_size = WIDTH * HEIGHT * 2
    state = {
        "page": "HOME",
        "selected_action": 0,
        "bridge_connected": False,
        "action_pending": False,
        "action_message": "",
        "name": "Pwnagotchi",
        "mood": "idle",
        "mode": "auto",
        "service_state": "unknown",
        "bettercap_state": "unknown",
        "channel": 0,
        "handshake_count": 0,
        "ap_count": 0,
        "client_count": 0,
        "battery_pct": 0,
        "uptime_s": 0,
        "last_session": "",
        "status_text": "Waiting for state",
        "last_error": "",
    }

    print(json.dumps({"event": "connected"}), flush=True)
    while True:
        readable, _, _ = select.select([sys.stdin], [], [], 0.08)
        if readable:
            line = sys.stdin.readline()
            if not line:
                break
            line = line.strip()
            if not line:
                continue
            try:
                cmd = json.loads(line)
            except json.JSONDecodeError:
                continue
            if cmd.get("cmd") == "quit":
                break
            if cmd.get("cmd") == "render":
                state.update(cmd)

        frame = render_frame(state)
        if frame is not None:
            os.lseek(fb_fd, 0, os.SEEK_SET)
            os.write(fb_fd, img_to_rgb565(frame)[:fb_size])

    os.close(fb_fd)


if __name__ == "__main__":
    main()
