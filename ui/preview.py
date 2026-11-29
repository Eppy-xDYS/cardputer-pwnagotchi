#!/usr/bin/env python3
"""Render the Cardputer screen on a PC, without the device.

    python ui/preview.py                 # every mood -> ui/preview/*.png + sheet.png
    python ui/preview.py happy sad       # just these moods
    python ui/preview.py --scale 4       # bigger PNGs (default 3x)
    python ui/preview.py --text "Hello!" # custom speech text
    python ui/preview.py --mirror frame.png  # mirror mode: show a pwnagotchi/Fancygotchi frame

Frames go through the same RGB565 conversion the panel uses, so colours look
like they will on the device. Fonts differ on Windows (the device uses
DejaVuSansMono / NotoSansSC), so expect small spacing differences; set
PWNAGOTCHI_FONT / PWNAGOTCHI_FACE_FONT to a .ttf to match exactly.
Needs Pillow: pip install pillow
"""
import argparse
import pathlib
import struct
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import display_bridge as db  # noqa: E402

SAMPLE_STATE = {
    "page": "HOME",
    "selected_action": 0,
    "bridge_connected": True,
    "action_pending": False,
    "action_message": "",
    "name": "Pwnagotchi",
    "mood": "awake",
    "mode": "auto",
    "service_state": "active",
    "bettercap_state": "online",
    "channel": 6,
    "handshake_count": 12,
    "ap_count": 23,
    "client_count": 4,
    "battery_pct": 87,
    "uptime_s": 4521,
    "last_session": "HomeNet",
    "status_text": "Looking around (8s)",
    "last_error": "",
}


def as_panel(img):
    """Round-trip through RGB565 like the real framebuffer write."""
    raw = db.img_to_rgb565(img)
    out = Image.new("RGB", img.size)
    px = out.load()
    for i, (v,) in enumerate(struct.iter_unpack("<H", raw)):
        r, g, b = (v >> 11) & 0x1F, (v >> 5) & 0x3F, v & 0x1F
        px[i % img.width, i // img.width] = (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)
    return out


def render(mood, text, scale):
    db.LAST_FRAME_KEY = None  # renderer skips unchanged frames; always draw here
    state = dict(SAMPLE_STATE, mood=mood, status_text=text)
    img = as_panel(db.render_frame(state))
    return img.resize((img.width * scale, img.height * scale), Image.NEAREST)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("moods", nargs="*", help="mood names (default: all in FACES)")
    ap.add_argument("--scale", type=int, default=3)
    ap.add_argument("--text", default=SAMPLE_STATE["status_text"])
    ap.add_argument("--out", default=str(HERE / "preview"))
    ap.add_argument("--mirror", metavar="PNG", help="preview mirror mode with this frame image")
    args = ap.parse_args()

    if args.mirror:
        db.MIRROR_PWNAGOTCHI = True
        db.MIRROR_FRAME = args.mirror
        db.MIRROR_MAX_AGE_S = float("inf")  # any file age counts as fresh
        args.moods = args.moods or ["mirror"]

    moods = args.moods or list(db.FACES)
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    print(f"fonts: text={db.FONT_PATH} face={db.FACE_FONT_PATH}")

    frames = []
    for mood in moods:
        img = render(mood, args.text, args.scale)
        img.save(out / f"{mood}.png")
        frames.append((mood, img))

    # contact sheet: all frames in a grid with labels
    cols = 4 if len(frames) > 3 else len(frames)
    w, h = frames[0][1].size
    label_font = ImageFont.load_default(size=8 * args.scale)
    label_h = 10 * args.scale
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (w + 8) + 8, rows * (h + label_h + 8) + 8), (40, 40, 48))
    draw = ImageDraw.Draw(sheet)
    for i, (mood, img) in enumerate(frames):
        x = 8 + (i % cols) * (w + 8)
        y = 8 + (i // cols) * (h + label_h + 8)
        draw.text((x, y), mood, font=label_font, fill=(220, 220, 230))
        sheet.paste(img, (x, y + label_h))
    sheet.save(out / "sheet.png")
    print(f"wrote {len(frames)} frames + sheet.png to {out}")


if __name__ == "__main__":
    main()
