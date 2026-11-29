import logging

import pwnagotchi.ui.fonts as fonts
from pwnagotchi.ui.hw.base import DisplayImpl

# Patched for the Cardputer (installed by scripts/install-fancygotchi.sh; original kept
# as dummydisplay.py.orig). Changes from jayofelony/pwnagotchi 2.9.5.8:
#   - font.getsize() was removed in Pillow 10; use getbbox() (the original crashes at start)
#   - landscape sizes (width > height, e.g. the Cardputer's 320x170) get the standard
#     2.13" layout scaled to fit, instead of the portrait 480x720 layout squeezed sideways.
#     Fancygotchi themes that don't position every widget fall back to these positions.


class DummyDisplay(DisplayImpl):
    def __init__(self, config):
        super(DummyDisplay, self).__init__(config, 'DummyDisplay')
        self._display = self

    def layout(self):
        width = 480 if 'width' not in self.config else self.config['width']
        height = 720 if 'height' not in self.config else self.config['height']
        if width > height:
            return self._landscape_layout(width, height)

        fonts.setup(int(height/30), int(height/40), int(height/30), int(height/6), int(height/30), int(height/35))
        self._layout['width'] = width
        self._layout['height'] = height
        self._layout['face'] = (0, int(width/12))
        self._layout['name'] = (5, int(width/25))
        self._layout['channel'] = (0, 0)
        self._layout['aps'] = (int(width/8), 0)
        self._layout['uptime'] = (width-int(width/12), 0)
        self._layout['line1'] = [0, int(height/32), width, int(height/32)]
        self._layout['line2'] = [0, height-int(height/25)-1, width, height-int(height/25)-1]
        self._layout['friend_face'] = (0, int(height/10))
        self._layout['friend_name'] = (int(width/12), int(height/10))
        self._layout['shakes'] = (0, height-int(height/25))
        self._layout['mode'] = (width-int(width/8), height - int (height/25))
        _, _, lw, lh = fonts.Small.getbbox("W")
        self._layout['status'] = {
            'pos': (int(width/48), int(height/3)),
            'font': fonts.status_font(fonts.Small),
            'max': int(width / lw)
        }
        return self._layout

    def _landscape_layout(self, width, height):
        # waveshare2in13_V4 (250x122) layout, scaled. Fonts scale with the smaller ratio
        # so text keeps its proportions; positions scale per axis.
        sx, sy = width / 250, height / 122
        sf = min(sx, sy)

        def x(v): return int(v * sx)
        def y(v): return int(v * sy)

        fonts.setup(int(10 * sf), int(9 * sf), int(10 * sf), int(35 * sf), int(25 * sf), int(9 * sf))
        self._layout['width'] = width
        self._layout['height'] = height
        self._layout['face'] = (0, y(47))  # clear of the name line
        self._layout['name'] = (x(5), y(20))
        self._layout['channel'] = (0, 0)
        self._layout['aps'] = (x(28), 0)
        self._layout['uptime'] = (x(176), 0)  # room for 'UP 00:00:00'
        self._layout['line1'] = [0, y(14), width, y(14)]
        self._layout['line2'] = [0, y(108), width, y(108)]
        self._layout['friend_face'] = (0, y(92))
        self._layout['friend_name'] = (x(40), y(94))
        self._layout['shakes'] = (0, y(109))
        self._layout['mode'] = (x(219), y(109))  # room for 'MANU'
        _, _, lw, _ = fonts.Medium.getbbox("W")
        self._layout['status'] = {
            'pos': (x(125), y(20)),
            'font': fonts.status_font(fonts.Medium),
            'max': max(10, int((width - x(125)) / max(lw, 1)))
        }
        return self._layout

    def initialize(self):
        return

    def render(self, canvas):
        return

    def clear(self):
        return
