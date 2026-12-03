#!/usr/bin/env python3
"""make.fun news-image entry - Thursday 3 December 2026.

Draws a dense newspaper front page (1024x1024 PNG) entirely in code:
embedded 5x7 bitmap font, vector-ish scene drawing, equirectangular world
map with numbered pins. Standard library only, no network, deterministic:
two runs produce byte-identical output (only IHDR/IDAT/IEND chunks, no
timestamps, no randomness).

All facts come from NEWS.md in the parent directory of this repo.
"""
import hashlib
import os
import struct
import sys
import zlib

W = 1024
H = 1024
MAX_BYTES = 1048576

# ---------------------------------------------------------------- font ----
# 5x7 bitmap font. Each glyph is 7 rows of 5 characters ('#' = on).
FONT = {
    'A': ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    'E': ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'K': ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'Q': ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'R': ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    'X': ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    'Y': ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    'Z': ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    'a': ("00000", "00000", "01110", "00001", "01111", "10001", "01111"),
    'b': ("10000", "10000", "11110", "10001", "10001", "10001", "11110"),
    'c': ("00000", "00000", "01110", "10001", "10000", "10001", "01110"),
    'd': ("00001", "00001", "01111", "10001", "10001", "10001", "01111"),
    'e': ("00000", "00000", "01110", "10001", "11111", "10000", "01110"),
    'f': ("00110", "01000", "01000", "11110", "01000", "01000", "01000"),
    'g': ("00000", "01111", "10001", "10001", "01111", "00001", "01110"),
    'h': ("10000", "10000", "11110", "10001", "10001", "10001", "10001"),
    'i': ("00100", "00000", "01100", "00100", "00100", "00100", "01110"),
    'j': ("00010", "00000", "00110", "00010", "00010", "10010", "01100"),
    'k': ("10000", "10000", "10010", "10100", "11000", "10100", "10010"),
    'l': ("01100", "00100", "00100", "00100", "00100", "00100", "01110"),
    'm': ("00000", "00000", "11010", "10101", "10101", "10101", "10101"),
    'n': ("00000", "00000", "11110", "10001", "10001", "10001", "10001"),
    'o': ("00000", "00000", "01110", "10001", "10001", "10001", "01110"),
    'p': ("00000", "11110", "10001", "10001", "11110", "10000", "10000"),
    'q': ("00000", "00000", "01111", "10001", "10001", "01111", "00001"),
    'r': ("00000", "00000", "10110", "11001", "10000", "10000", "10000"),
    's': ("00000", "00000", "01111", "10000", "01110", "00001", "11110"),
    't': ("01000", "01000", "11100", "01000", "01000", "01000", "00110"),
    'u': ("00000", "00000", "10001", "10001", "10001", "10011", "01101"),
    'v': ("00000", "00000", "10001", "10001", "10001", "01010", "00100"),
    'w': ("00000", "00000", "10001", "10101", "10101", "10101", "01010"),
    'x': ("00000", "00000", "10001", "01010", "00100", "01010", "10001"),
    'y': ("00000", "00000", "10001", "10001", "01111", "00001", "01110"),
    'z': ("00000", "00000", "11111", "00010", "00100", "01000", "11111"),
    '0': ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    '1': ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    '2': ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    '3': ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    '4': ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    '5': ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    '6': ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    '7': ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    '8': ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    '9': ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    ' ': ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    '.': ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ',': ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ':': ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ';': ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    '!': ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    '?': ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    '-': ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '"': ("01010", "01010", "01010", "00000", "00000", "00000", "00000"),
    '(': ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ')': ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    '/': ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    '%': ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    '$': ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    '+': ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    '=': ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    '&': ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    '*': ("00000", "10101", "01110", "11111", "01110", "10101", "00000"),
    '~': ("00000", "00000", "01001", "10110", "00000", "00000", "00000"),
    '|': ("00100", "00100", "00100", "00100", "00100", "00100", "00100"),
    '<': ("00010", "00100", "01000", "10000", "01000", "00100", "00010"),
    '>': ("01000", "00100", "00010", "00001", "00010", "00100", "01000"),
    '#': ("01010", "01010", "11111", "01010", "11111", "01010", "01010"),
    '@': ("01110", "10001", "10111", "10101", "10110", "10000", "01110"),
    '_': ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    '[': ("01110", "01000", "01000", "01000", "01000", "01000", "01110"),
    ']': ("01110", "00010", "00010", "00010", "00010", "00010", "01110"),
    '\\': ("10000", "01000", "01000", "00100", "00010", "00010", "00001"),
    '{': ("00110", "01000", "01000", "11100", "01000", "01000", "00110"),
    '}': ("01100", "00010", "00010", "00111", "00010", "00010", "01100"),
    '^': ("00100", "01010", "10001", "00000", "00000", "00000", "00000"),
    '`': ("01000", "00100", "00010", "00000", "00000", "00000", "00000"),
}
GLYPH_W = 5
GLYPH_H = 7
CHAR_W = 6  # glyph + 1px spacing, before scale


def text_width(text, scale):
    return len(text) * CHAR_W * scale - scale


def wrap(text, max_width, scale, max_lines):
    """Greedy word wrap. Raises on overflow (word too wide / too many lines)."""
    words = text.split(' ')
    lines = []
    cur = ''
    for w in words:
        cand = w if not cur else cur + ' ' + w
        if text_width(cand, scale) <= max_width:
            cur = cand
        else:
            if text_width(w, scale) > max_width:
                raise ValueError('word too wide: %r' % w)
            if not cur:
                raise ValueError('word too wide: %r' % w)
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        raise ValueError('wrap overflow (%d lines > %d): %r'
                         % (len(lines), max_lines, text))
    return lines


# ---------------------------------------------------------------- colours --
PAPER = (245, 240, 230)
PANEL = (255, 253, 246)
INK = (26, 26, 26)
RED = (176, 32, 32)
BLUE = (31, 78, 121)
SEA = (191, 217, 232)
LAND = (216, 205, 180)
LAND2 = (200, 186, 158)
SKY = (205, 225, 238)
GOLD = (212, 160, 32)
GREEN = (46, 125, 50)
GRAY = (120, 120, 120)
DARKGRAY = (80, 80, 80)
LIGHTGRAY = (210, 205, 190)
ORANGE = (224, 122, 26)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)


# ---------------------------------------------------------------- canvas --
class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)
        for i in range(0, len(self.buf), 3):
            self.buf[i] = bg[0]
            self.buf[i + 1] = bg[1]
            self.buf[i + 2] = bg[2]
        self.clip = None  # (x0, y0, x1, y1) exclusive
        self.clip_violations = 0
        self.text_boxes = []  # (x, y, w, h, label)

    def set_clip(self, rect):
        self.clip = rect

    def clear_clip(self):
        self.clip = None

    def _inside(self, x, y):
        if not (0 <= x < self.w and 0 <= y < self.h):
            return False
        if self.clip is not None:
            x0, y0, x1, y1 = self.clip
            if not (x0 <= x < x1 and y0 <= y < y1):
                self.clip_violations += 1
                return False
        return True

    def px(self, x, y, c):
        if self._inside(x, y):
            i = (y * self.w + x) * 3
            self.buf[i] = c[0]
            self.buf[i + 1] = c[1]
            self.buf[i + 2] = c[2]

    def rect(self, x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.px(xx, yy, c)

    def rect_outline(self, x, y, w, h, c, t=1):
        self.rect(x, y, w, t, c)
        self.rect(x, y + h - t, w, t, c)
        self.rect(x, y, t, h, c)
        self.rect(x + w - t, y, t, h, c)

    def line(self, x0, y0, x1, y1, c):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        while True:
            self.px(x, y, c)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def circle(self, cx, cy, r, c, fill=True):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d2 = (xx - cx) ** 2 + (yy - cy) ** 2
                if fill:
                    if d2 <= r * r:
                        self.px(xx, yy, c)
                else:
                    if r * r - 2 * r <= d2 <= r * r:
                        self.px(xx, yy, c)

    def poly(self, pts, c):
        # filled polygon via scanline
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(min(ys), max(ys) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    t = (y - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                for x in range(int(xs[k]), int(xs[k + 1]) + 1):
                    self.px(x, y, c)

    def text(self, x, y, s, scale, c, label=''):
        """Draw text at top-left (x, y). Registers the text box."""
        for ci, ch in enumerate(s):
            glyph = FONT[ch]  # KeyError if missing -> glyph coverage check
            ox = x + ci * CHAR_W * scale
            for row in range(GLYPH_H):
                bits = glyph[row]
                for col in range(GLYPH_W):
                    if bits[col] == '1':
                        self.rect(ox + col * scale, y + row * scale,
                                  scale, scale, c)
        w = text_width(s, scale)
        h = GLYPH_H * scale
        self.text_boxes.append((x, y, w, h, label or s[:24]))
        return w

    def text_centered(self, x0, x1, y, s, scale, c, label=''):
        w = text_width(s, scale)
        return self.text((x0 + x1 - w) // 2, y, s, scale, c, label or s[:24])


# -------------------------------------------------------------------- png --
def _chunk(typ, data):
    out = struct.pack('>I', len(data)) + typ + data
    out += struct.pack('>I', zlib.crc32(typ + data) & 0xFFFFFFFF)
    return out


def write_png(cv, path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter None
        raw += cv.buf[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)
    ihdr = struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)
    png = (b'\x89PNG\r\n\x1a\n'
           + _chunk(b'IHDR', ihdr)
           + _chunk(b'IDAT', comp)
           + _chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)
    return png

# ------------------------------------------------------------------- data --
# Every fact below comes from NEWS.md (verified 3 Dec 2026). Nothing invented.
# REPORTED items are labelled REPORTED in the image.

# (number, kicker, headline, body, pin city, lon, lat)
PANELS = [
    (1, "HORMUZ",
     "Tanker hits mine and explodes in the Strait of Hormuz",
     "REPORTED: Iran's Revolutionary Guard Navy says an oil tanker exploded and caught fire after hitting a sea mine while leaving the Strait of Hormuz by what the IRGC calls the unauthorised southern route, covertly under US military aircraft protection. Sources: IRGC via Reuters, Just Security.",
     "Strait of Hormuz", 56.5, 26.5),
    (2, "KYIV",
     "Russian strike hits Kyiv mall; 4 killed",
     "Four killed as a strike hits a shopping centre roof in Obolon; 25 died across Ukraine the day before. Germany summons Russia's ambassador.",
     "Kyiv", 30.5, 50.4),
    (3, "BITCOIN",
     "Bitcoin rout: down 14% in a day",
     "Bitcoin falls about 14% to around $52,000, its lowest since 2024, after warnings AI advances threaten encryption.",
     "New York", -74.0, 40.7),
    (4, "NVIDIA",
     "Huang testifies to Senate",
     "Nvidia chief Jensen Huang testifies on chip exports to China; he acknowledged Nvidia chips were diverted into China.",
     "Washington", -77.0, 38.9),
    (5, "ISRAEL",
     "Eisenkot back on track to govern",
     "PM-elect Gadi Eisenkot is back on track to form a government after all six lawmakers of Bennett's faction break ranks to negotiate directly.",
     "Jerusalem", 35.2, 31.8),
    (6, "EUROPE",
     "Denmark, France sign nuclear pact",
     "Denmark's PM meets President Macron in Paris to sign a nuclear-deterrence cooperation declaration, citing Russian sabotage and cyberattacks.",
     "Paris", 2.35, 48.85),
    (7, "NOBEL",
     "Nobel committee head removed",
     "Nobel Peace Prize committee head Jorgen Watne Frydnes is removed by Norway's Labour party, the first head in 125 years out without a renewed term.",
     "Oslo", 10.75, 59.9),
    (8, "NEPAL",
     "4,000 flood missing declared dead",
     "Nepal's disaster chief says nearly 4,000 people first reported missing after August's floods are now confirmed dead, lifting the toll to 5,366.",
     "Kathmandu", 85.3, 27.7),
    (9, "CLIMATE",
     "El Nino strongest since records began",
     "WMO confirms this El Nino is the strongest since records began in the 1950s. November averaged 2.05C above pre-industrial, first month past 2C.",
     "Geneva", 6.1, 46.2),
    (10, "SANCTIONS",
     "US cuts Pakistani bank off over Iran",
     "The US Treasury moves to cut United Bank Limited's UAE branches from US correspondent banking, accusing UBL of helping Iran evade sanctions.",
     "Dubai", 55.3, 25.2),
    (11, "RIYADH",
     "Missile debris hits Riyadh tower",
     "The Saudi-led coalition says debris from an intercepted Houthi missile struck an office tower in Riyadh, injuring four people.",
     "Riyadh", 46.7, 24.6),
    (12, "SPAIN",
     "PP and Vox open coalition talks",
     "Spain's PP and Vox open talks to form a government. PP holds 134 seats, Vox 52 - 186 of 350, above the 176 bar.",
     "Madrid", -3.7, 40.4),
    (13, "VATICAN",
     "Church rebuked over abuse survivors",
     "The Vatican's child protection commission criticises the Church's help for abuse survivors; victims often feel manipulated by bishops.",
     "Vatican City", 12.45, 41.9),
]

# 23 ALSO one-liners (each must fit exactly one line in its column).
ALSO = [
    "Zelenskyy appeals for air defences; 60 Patriot interceptors await US approval.",
    "Russia says it struck two cargo vessels carrying weapons for Ukraine off Odesa.",
    "A Russian strike on Kharkiv injures nine people.",
    "Anand: Western support for Ukraine must continue, 'fatigue is not an option'.",
    "US Army review: Mar 1 Kuwait drone attack killed six; radars failed to detect it.",
    "Trump: Syria eligible for US military assistance; Nov 20 determination out.",
    "Trump says the Iran war is 'going well' and denies planning to sack Hegseth.",
    "Judge approves $35M Epstein estate settlement for victims of his advisers.",
    "Ohio: over 2,500 ballots never counted, flipping a state race; recount ordered.",
    "California sues Kalshi, calling it an 'illegal sports gambling platform'.",
    "REPORTED: Ukraine says it hit Taneco refinery in Tatarstan, 1,000+ km from front.",
    "Papua independence violence in Indonesia kills at least 38, Amnesty says.",
    "UN chief warns of famine risk in Horn of Africa, seeks $2.8 billion in aid.",
    "A small plane crashes into a home south-east of Dallas; two dead.",
    "Canada takes its export-permit system offline after an AI-driven cyberattack.",
    "Google launches Gemini 4 Live, promising real-time AI three times faster.",
    "Salesforce shares fall about 9% after earnings; its outlook disappoints.",
    "Hershey agrees to buy protein-bar maker Built Brands for $2.8 billion in cash.",
    "Spotify Wrapped names Bad Bunny the most-streamed artist for a record fifth time.",
    "US jobless claims fall to the lowest since 1969.",
    "Russian Channel One correspondent Akinchenko detained in Washington (Dec 2).",
    "Poland plans an army of 500,000 and to intercept missiles over Ukraine.",
    "The US Supreme Court appears divided over state assault-weapons bans.",
]

# 12 DATE CHECK items - NOT 3 December news (each <= 2 lines).
DATECHECK = [
    "Spain: PP wins snap election; PP+Vox majority - 29 Nov",
    "Two tankers hit mines in Strait of Hormuz, catch fire - 29 Nov",
    "Pakistan announces troops to Saudi Arabia - 29 Nov",
    "Russia claims 1,017 Ukrainian drones downed - 29 Nov",
    "Israel unity talks between Netanyahu and Eisenkot collapse - 29 Nov",
    "Switzerland votes 54.3% to ease arms exports - 29 Nov",
    "El Nino floods swamp Peru and Ecuador; Piura 143mm in 24h - 29 Nov",
    "Bangladesh: machetes and arson in Gopalganj - 29 Nov",
    "US Thanksgiving storms: 63 million under weather alerts - 29 Nov",
    "Bitcoin hovers near $60,000 - 29 Nov",
    "Gaza: two killed despite ceasefire - 29 Nov",
    "Duterte goes on trial at the ICC in The Hague - 30 Nov",
]

NUMBERS_ROW1 = ("BITCOIN ~$52,000  -14% IN 24H   |   GOLD ~$3,750   |   "
                 "WTI $84.95  -2.3%   |   10-YR TREASURY 5.03%")
NUMBERS_ROW2 = ("NEPAL FLOOD TOLL 5,366   |   SPAIN: PP 134  VOX 52  "
                 "186 OF 350   |   SALESFORCE -9%  STRATEGY -17%   |   "
                 "UN HORN APPEAL $2.8B")
SOURCES_LINE = ("SOURCES: Reuters - AP - AFP - BBC News - Al Jazeera - "
                "Bloomberg - CNBC - The Hill - Le Temps - Straits Times - "
                "Just Security - All stories verified 3 December 2026.")

# Badge offsets (dx, dy) from the true pin point, to avoid badge collisions.
PIN_OFFSETS = {
    1: (14, -10),    # Hormuz
    2: (-6, -10),    # Kyiv
    3: (-16, -8),    # New York
    4: (-4, 14),     # Washington
    5: (-14, 10),    # Jerusalem
    6: (-16, -12),   # Paris
    7: (8, -6),      # Oslo
    8: (10, -10),    # Kathmandu
    9: (12, 12),     # Geneva
    10: (-2, 14),    # Dubai
    11: (-16, -2),   # Riyadh
    12: (-14, 10),   # Madrid
    13: (14, 8),     # Vatican City
}

# ------------------------------------------------------------------ scenes --
# Each scene draws inside rect (x, y, w, h) with the canvas clipped to it.
# Generic/abstract figures only: no real people's faces, no brand logos.

def _sky_sea(cv, x, y, w, h, sky_h=None):
    sky_h = sky_h if sky_h is not None else h * 2 // 3
    cv.rect(x, y, w, sky_h, SKY)
    cv.rect(x, y + sky_h, w, h - sky_h, SEA)


def scene_hormuz(cv, x, y, w, h):
    sea_y = y + h * 55 // 100
    cv.rect(x, y, w, sea_y - y, SKY)
    cv.rect(x, sea_y, w, y + h - sea_y, SEA)
    # sun
    cv.circle(x + w - 18, y + 12, 8, GOLD)
    # waves
    for wy in (sea_y + 10, sea_y + 26):
        for wx in range(x + 6, x + w - 6, 16):
            cv.line(wx, wy, wx + 8, wy - 3, BLUE)
    # tanker: hull, bow, deck containers, superstructure
    hw = w * 48 // 100
    hx = x + w * 20 // 100
    cv.rect(hx, sea_y - 8, hw, 16, (60, 60, 66))
    cv.poly([(hx, sea_y - 8), (hx, sea_y + 8), (hx - 14, sea_y)], (60, 60, 66))
    for i, c in enumerate((BLUE, RED, GREEN)):
        cv.rect(hx + 12 + i * 36, sea_y - 20, 30, 12, c)
    cv.rect(hx + hw - 34, sea_y - 22, 30, 14, WHITE)
    cv.rect(hx + hw - 28, sea_y - 30, 8, 8, RED)
    # explosion above the mid-deck
    ex, ey = hx + hw // 2, sea_y - 36
    for dx, dy in ((-20, -8), (-17, 8), (-6, -20), (6, -20), (20, -6),
                   (20, 10), (8, 16), (-8, 16), (0, -22), (-22, 0), (22, 0)):
        cv.line(ex, ey, ex + dx, ey + dy, ORANGE)
    cv.circle(ex, ey, 10, GOLD)
    cv.circle(ex, ey, 6, ORANGE)
    cv.circle(ex + 20, ey - 10, 6, GRAY)
    # mine in the water
    mx, my = x + w * 8 // 100, sea_y + 18
    cv.circle(mx, my, 6, BLACK)
    for dx, dy in ((-8, 0), (8, 0), (0, -8), (0, 8), (-6, -6), (6, -6)):
        cv.line(mx, my, mx + dx, my + dy, BLACK)


def scene_kyiv(cv, x, y, w, h):
    cv.rect(x, y, w, h, (228, 224, 210))
    # shopping centre building
    bx, by, bw, bh = x + 12, y + 18, w - 24, 22
    cv.rect(bx, by, bw, bh, (150, 148, 140))
    cv.rect(bx, by, bw, 5, DARKGRAY)  # roof
    # roof crack (zigzag)
    cv.line(bx + bw // 3, by, bx + bw // 3 + 6, by + 8, BLACK)
    cv.line(bx + bw // 3 + 6, by + 8, bx + bw // 3 + 2, by + 16, BLACK)
    # windows, one row
    for c in range(6):
        wx = bx + 8 + c * ((bw - 16) // 6)
        cv.rect(wx, by + 10, (bw - 16) // 6 - 4, 7, SKY)
    # smoke rising (kept inside the scene rect)
    cv.circle(bx + bw // 3 + 4, by - 4, 5, GRAY)
    cv.circle(bx + bw // 3 + 10, by - 9, 6, GRAY)
    cv.circle(bx + bw // 3 + 16, by - 11, 5, GRAY)
    # ground line + small abstract figures (no faces)
    cv.rect(x, y + h - 10, w, 10, (90, 88, 80))
    for fx in (x + 20, x + 34, x + w - 30):
        cv.circle(fx, y + h - 16, 3, BLUE)


def scene_bitcoin(cv, x, y, w, h):
    cv.rect(x, y, w, h, (24, 28, 40))
    # falling chart
    pts = [(x + 8, y + 10), (x + w // 4, y + 14), (x + w // 2, y + 26),
           (x + 3 * w // 4, y + 34), (x + w - 8, y + h - 12)]
    for a, b in zip(pts, pts[1:]):
        cv.line(a[0], a[1], b[0], b[1], RED)
        cv.line(a[0], a[1] + 1, b[0], b[1] + 1, RED)
    # arrow head at the end
    cv.line(pts[-1][0], pts[-1][1], pts[-1][0] - 8, pts[-1][1] - 2, RED)
    cv.line(pts[-1][0], pts[-1][1], pts[-1][0] - 2, pts[-1][1] - 8, RED)
    # gold coin with B
    cx, cy, r = x + w // 2, y + h // 2 + 4, 16
    cv.circle(cx, cy, r, GOLD)
    cv.circle(cx, cy, r - 3, (232, 190, 60), fill=False)
    cv.text(cx - 6, cy - 7, "B", 2, (120, 80, 0), label='coin-B')
    # small red tag
    cv.rect(x + 6, y + h - 14, 34, 10, RED)
    cv.text(x + 8, y + h - 13, "-14%", 1, WHITE, label='btc-tag')


def scene_nvidia(cv, x, y, w, h):
    _sky_sea(cv, x, y, w, h, sky_h=h)
    cv.rect(x, y, w, h, (226, 228, 224))
    # senate dome building
    bx, by = x + w // 2, y + h - 12
    cv.rect(bx - 34, by - 18, 68, 18, WHITE)
    for cx in range(bx - 28, bx + 30, 12):
        cv.rect(cx, by - 18, 4, 18, GRAY)
    # dome
    for r in range(16, 0, -1):
        cv.line(bx - r, by - 18 - int((16 * 16 - r * r) ** 0.5) // 2,
                bx + r, by - 18 - int((16 * 16 - r * r) ** 0.5) // 2, GRAY)
    cv.rect(bx - 2, by - 34, 4, 6, GRAY)
    # chip at lower right
    chx, chy = x + w - 34, y + h - 26
    cv.rect(chx, chy, 20, 20, GREEN)
    cv.rect(chx + 5, chy + 5, 10, 10, (20, 90, 30))
    for i in range(3):
        cv.line(chx + 4 + i * 6, chy - 3, chx + 4 + i * 6, chy, GOLD)
        cv.line(chx + 4 + i * 6, chy + 20, chx + 4 + i * 6, chy + 23, GOLD)


def scene_israel(cv, x, y, w, h):
    cv.rect(x, y, w, h, (238, 236, 228))
    # two faction blocks
    cv.rect(x + 10, y + 8, 34, 20, BLUE)
    cv.rect(x + w - 44, y + 8, 34, 20, (120, 120, 130))
    cv.text(x + 12, y + 12, "6", 2, WHITE, label='six')
    # arrows converging down to a centre circle
    cv.line(x + 27, y + 30, x + w // 2, y + h - 16, BLUE)
    cv.line(x + w - 27, y + 30, x + w // 2, y + h - 16, DARKGRAY)
    cv.circle(x + w // 2, y + h - 16, 10, GOLD)
    cv.circle(x + w // 2, y + h - 16, 6, WHITE)
    cv.text(x + 8, y + h - 10, "COALITION", 1, INK, label='coalition')


def scene_europe(cv, x, y, w, h):
    cv.rect(x, y, w, h, (238, 236, 228))
    # Danish flag (red, white cross) left
    fx, fy, fw, fh = x + 10, y + 10, 56, 30
    cv.rect(fx, fy, fw, fh, (200, 30, 40))
    cv.rect(fx, fy + fh // 2 - 3, fw, 6, WHITE)
    cv.rect(fx + fw // 3, fy, 6, fh, WHITE)
    # French flag (blue/white/red) right
    gx = x + w - 66
    cv.rect(gx, fy, 18, fh, BLUE)
    cv.rect(gx + 18, fy, 20, fh, WHITE)
    cv.rect(gx + 38, fy, 18, fh, RED)
    # shield between / below
    sx, sy = x + w // 2, y + h - 18
    cv.poly([(sx - 16, sy - 14), (sx + 16, sy - 14), (sx + 14, sy + 2),
             (sx, sy + 12), (sx - 14, sy + 2)], (31, 78, 121))
    cv.circle(sx, sy - 4, 4, GOLD)


def scene_nobel(cv, x, y, w, h):
    cv.rect(x, y, w, h, (240, 236, 222))
    # ribbon
    cv.poly([(x + w // 2 - 16, y + 6), (x + w // 2 - 6, y + 6),
             (x + w // 2 - 2, y + 26), (x + w // 2 - 12, y + 26)], RED)
    cv.poly([(x + w // 2 + 16, y + 6), (x + w // 2 + 6, y + 6),
             (x + w // 2 + 2, y + 26), (x + w // 2 + 12, y + 26)], BLUE)
    # medal
    cx, cy, r = x + w // 2, y + h - 18, 15
    cv.circle(cx, cy, r, GOLD)
    cv.circle(cx, cy, r - 3, (232, 190, 60), fill=False)
    cv.text(cx - 9, cy - 7, "125", 1, (120, 80, 0), label='medal-125')


def scene_nepal(cv, x, y, w, h):
    _sky_sea(cv, x, y, w, h, sky_h=h // 2)
    cv.rect(x, y, w, h // 2, SKY)
    # mountains
    cv.poly([(x, y + h // 2), (x + w // 4, y + 6), (x + w // 2, y + h // 2)],
            (120, 130, 140))
    cv.poly([(x + w // 3, y + h // 2), (x + 2 * w // 3, y + 2),
             (x + w, y + h // 2)], (100, 112, 124))
    # snow caps
    cv.poly([(x + w // 4 - 8, y + 14), (x + w // 4, y + 6),
             (x + w // 4 + 8, y + 14)], WHITE)
    # flood water bottom half
    cv.rect(x, y + h // 2, w, h // 2, (40, 90, 140))
    for wy in range(y + h // 2 + 6, y + h - 2, 8):
        for wx in range(x + 4, x + w - 4, 16):
            cv.line(wx, wy, wx + 8, wy - 3, (140, 190, 230))
    # small houses half-submerged
    for hx in (x + 14, x + w // 2 - 8, x + w - 34):
        cv.rect(hx, y + h - 22, 20, 12, (180, 150, 110))
        cv.poly([(hx - 2, y + h - 22), (hx + 10, y + h - 30),
                 (hx + 22, y + h - 22)], RED)


def scene_climate(cv, x, y, w, h):
    cv.rect(x, y, w, h, (250, 244, 222))
    # sun
    sx, sy = x + 22, y + 16
    cv.circle(sx, sy, 9, GOLD)
    for dx, dy in ((-14, 0), (14, 0), (0, -14), (0, 14), (-10, -10),
                   (10, -10), (-10, 10), (10, 10)):
        cv.line(sx, sy, sx + dx, sy + dy, GOLD)
    # thermometer
    tx = x + w - 24
    cv.rect(tx, y + 8, 8, h - 26, WHITE)
    cv.rect_outline(tx, y + 8, 8, h - 26, INK)
    cv.rect(tx + 1, y + h - 22, 6, 8, RED)
    cv.circle(tx + 4, y + h - 12, 6, RED)
    # rising arrow
    cv.line(x + 10, y + h - 12, x + w // 2, y + h // 2, RED)
    cv.line(x + w // 2, y + h // 2, x + w - 12, y + 12, RED)
    cv.line(x + w - 12, y + 12, x + w - 22, y + 14, RED)
    cv.line(x + w - 12, y + 12, x + w - 14, y + 22, RED)
    cv.text(x + 8, y + 4, "2.05C", 1, RED, label='temp')


def scene_sanctions(cv, x, y, w, h):
    cv.rect(x, y, w, h, (238, 236, 228))
    # bank building
    bx, by = x + 14, y + h - 12
    cv.poly([(bx, by - 24), (bx + 26, by - 34), (bx + 52, by - 24)], GRAY)
    cv.rect(bx, by - 24, 52, 24, (200, 196, 184))
    for cx in range(bx + 6, bx + 48, 12):
        cv.rect(cx, by - 22, 5, 22, WHITE)
    # chain links, one cut
    lx, ly = x + w - 52, y + 10
    cv.circle(lx, ly + 8, 8, INK, fill=False)
    cv.circle(lx + 14, ly + 8, 8, INK, fill=False)
    cv.line(lx + 2, ly + 2, lx + 12, ly + 14, RED)
    cv.line(lx + 12, ly + 2, lx + 2, ly + 14, RED)
    cv.text(x + w - 40, y + h - 16, "$", 2, GREEN, label='dollar')


def scene_riyadh(cv, x, y, w, h):
    _sky_sea(cv, x, y, w, h, sky_h=h)
    cv.rect(x, y, w, h, (230, 228, 220))
    # office tower
    tx, tw = x + w // 2 - 16, 32
    cv.rect(tx, y + 8, tw, h - 18, (90, 100, 115))
    for r in range(3):
        for c in range(3):
            cv.rect(tx + 5 + c * 9, y + 14 + r * 9, 6, 5, (200, 220, 235))
    # impact burst on the tower
    ix, iy = tx + tw - 2, y + 18
    for dx, dy in ((-8, -4), (-8, 4), (8, -4), (8, 4), (0, -8), (0, 8)):
        cv.line(ix, iy, ix + dx, iy + dy, ORANGE)
    cv.circle(ix, iy, 4, GOLD)
    # falling debris dots with motion lines
    for dx, dy in ((tx - 14, y + 30), (tx + tw + 8, y + 34),
                   (tx - 8, y + 40), (tx + tw + 16, y + 44)):
        cv.circle(dx, dy, 2, DARKGRAY)
        cv.line(dx, dy - 6, dx, dy - 2, GRAY)
    cv.rect(x, y + h - 10, w, 10, (90, 88, 80))


def scene_spain(cv, x, y, w, h):
    cv.rect(x, y, w, h, (240, 236, 226))
    # bar chart: PP 134 (tall), Vox 52 (short), majority line at 176
    base = y + h - 14
    max_h = h - 26
    pp_h = int(max_h * 134 / 176)
    vx_h = int(max_h * 52 / 176)
    cv.rect(x + 18, base - pp_h, 30, pp_h, RED)
    cv.rect(x + 58, base - vx_h, 30, vx_h, GREEN)
    # 176 majority dashed line
    for lx in range(x + 8, x + w - 8, 8):
        cv.line(lx, base - max_h, lx + 4, base - max_h, BLUE)
    cv.text(x + 20, base - pp_h - 9, "134", 1, RED, label='pp134')
    cv.text(x + 60, base - vx_h - 9, "52", 1, GREEN, label='vox52')
    cv.text(x + 110, base - max_h - 9, "176", 1, BLUE, label='maj176')
    cv.rect(x + 8, base, w - 16, 2, INK)
    cv.text(x + w - 52, y + 4, "350", 1, INK, label='seats350')


def scene_vatican(cv, x, y, w, h):
    cv.rect(x, y, w, h, (240, 236, 224))
    # dome + cross
    cx = x + w // 2
    base = y + h - 12
    cv.rect(cx - 30, base - 20, 60, 20, (210, 200, 180))
    for r in range(20, 0, -1):
        yy = base - 20 - int((20 * 20 - r * r) ** 0.5) // 2
        cv.line(cx - r, yy, cx + r, yy, (180, 168, 140))
    cv.line(cx, base - 34, cx, base - 29, GOLD)
    cv.line(cx - 5, base - 32, cx + 5, base - 32, GOLD)
    # document with red mark
    dx, dy = x + w - 34, y + 8
    cv.rect(dx, dy, 24, 30, WHITE)
    cv.rect_outline(dx, dy, 24, 30, INK)
    for i in range(3):
        cv.line(dx + 4, dy + 6 + i * 6, dx + 20, dy + 6 + i * 6, GRAY)
    cv.text(dx + 8, dy + 22, "!", 1, RED, label='doc-bang')


SCENES = [scene_hormuz, scene_kyiv, scene_bitcoin, scene_nvidia, scene_israel,
          scene_europe, scene_nobel, scene_nepal, scene_climate,
          scene_sanctions, scene_riyadh, scene_spain, scene_vatican]

# -------------------------------------------------------------------- map --
# Rough continent outlines in (lon, lat). Equirectangular projection.
CONTINENTS = [
    [(-168, 66), (-140, 70), (-125, 71), (-110, 68), (-95, 69), (-85, 66),
     (-80, 73), (-75, 62), (-65, 60), (-55, 52), (-60, 46), (-70, 42),
     (-75, 35), (-80, 32), (-81, 26), (-84, 30), (-90, 29), (-97, 26),
     (-105, 22), (-110, 24), (-105, 20), (-95, 16), (-90, 14), (-85, 11),
     (-80, 9), (-83, 9), (-90, 14), (-97, 16), (-105, 20), (-110, 23),
     (-115, 28), (-120, 34), (-125, 40), (-125, 49), (-130, 55),
     (-140, 60), (-155, 58), (-165, 60)],
    [(-80, 9), (-75, 11), (-70, 12), (-62, 10), (-55, 6), (-50, 0),
     (-45, -3), (-35, -8), (-40, -15), (-48, -25), (-55, -35), (-65, -41),
     (-70, -50), (-70, -55), (-75, -50), (-73, -40), (-72, -30),
     (-70, -18), (-75, -15), (-80, -5), (-80, 2)],
    [(-10, 36), (-9, 43), (-2, 44), (-1, 46), (-4, 48), (0, 50), (2, 51),
     (5, 53), (8, 55), (10, 57), (8, 58), (12, 56), (18, 56), (21, 55),
     (24, 58), (21, 60), (18, 62), (12, 62), (5, 60), (5, 58), (10, 59),
     (18, 60), (24, 62), (28, 65), (30, 70), (25, 71), (18, 69),
     (12, 66), (5, 62), (0, 58), (-5, 55), (-10, 54), (-10, 50),
     (-8, 43)],
    [(-17, 15), (-15, 27), (-10, 31), (-5, 35), (0, 36), (10, 37),
     (11, 34), (20, 32), (30, 31), (32, 31), (35, 28), (37, 22),
     (40, 15), (43, 12), (48, 11), (51, 10), (44, 5), (41, 0), (40, -5),
     (38, -12), (35, -18), (32, -26), (28, -33), (20, -35), (17, -32),
     (14, -25), (12, -18), (13, -12), (12, -5), (9, -1), (9, 4),
     (-8, 4), (-13, 8), (-17, 12)],
    [(30, 70), (40, 68), (50, 69), (60, 69), (70, 72), (80, 73), (90, 75),
     (100, 77), (110, 76), (120, 73), (130, 72), (140, 72), (150, 70),
     (160, 69), (170, 66), (178, 65), (170, 60), (162, 56), (158, 52),
     (150, 59), (142, 55), (140, 50), (135, 45), (130, 42), (127, 40),
     (122, 38), (120, 32), (122, 28), (118, 25), (110, 20), (108, 12),
     (105, 9), (100, 7), (98, 10), (95, 16), (92, 21), (88, 22), (85, 19),
     (80, 13), (77, 8), (75, 12), (72, 20), (68, 23), (66, 25), (62, 25),
     (58, 26), (56, 27), (52, 28), (50, 30), (48, 30), (44, 29),
     (42, 15), (39, 21), (35, 28), (33, 31), (30, 36), (27, 37),
     (26, 38), (23, 36), (26, 40), (28, 45), (30, 50), (35, 55),
     (40, 60), (35, 65)],
    [(113, -22), (114, -30), (115, -35), (120, -34), (124, -33),
     (129, -32), (132, -32), (135, -35), (138, -35), (140, -38),
     (145, -38), (150, -37), (153, -32), (153, -27), (150, -22),
     (146, -19), (142, -15), (142, -11), (137, -12), (135, -15),
     (132, -12), (130, -13), (126, -14), (122, -17), (118, -20)],
    [(-45, 60), (-40, 64), (-32, 68), (-25, 70), (-20, 74), (-30, 76),
     (-45, 76), (-55, 74), (-58, 70), (-55, 64), (-50, 60)],
]

MAP_RECT = (10, 652, 1014, 766)  # x0, y0, x1, y1
MAP_LAT_TOP = 78
MAP_LAT_BOT = -58


def lonlat_to_xy(lon, lat):
    x0, y0, x1, y1 = MAP_RECT
    x = x0 + int((lon + 180) / 360 * (x1 - x0))
    y = y0 + int((MAP_LAT_TOP - lat) / (MAP_LAT_TOP - MAP_LAT_BOT) * (y1 - y0))
    return x, y


def draw_map(cv):
    x0, y0, x1, y1 = MAP_RECT
    cv.set_clip(MAP_RECT)
    cv.rect(x0, y0, x1 - x0, y1 - y0, SEA)
    # graticule
    for lon in range(-180, 180, 30):
        gx, _ = lonlat_to_xy(lon, 0)
        cv.line(gx, y0, gx, y1 - 1, (170, 190, 205))
    for lat in (60, 30, 0, -30):
        _, gy = lonlat_to_xy(0, lat)
        cv.line(x0, gy, x1 - 1, gy, (170, 190, 205))
    # continents
    for poly in CONTINENTS:
        cv.poly([lonlat_to_xy(lon, lat) for lon, lat in poly], LAND)
    cv.clear_clip()
    cv.rect_outline(x0, y0, x1 - x0, y1 - y0, INK)
    # pins
    badge_boxes = []
    for (num, _k, _h, _b, _city, lon, lat) in PANELS:
        px, py = lonlat_to_xy(lon, lat)
        dx, dy = PIN_OFFSETS[num]
        bx, by = px + dx, py + dy
        cv.line(px, py, bx, by, RED)
        cv.circle(px, py, 3, RED)
        cv.circle(bx, by, 8, RED)
        cv.circle(bx, by, 8, WHITE, fill=False)
        label = str(num)
        tw = text_width(label, 1)
        cv.text(bx - tw // 2, by - 3, label, 1, WHITE,
                label='pin-%d' % num)
        badge_boxes.append((bx - 8, by - 8, 16, 16, 'badge-%d' % num))
    return badge_boxes


# ------------------------------------------------------------------ layout --
def draw_panel(cv, panel, x, y, w, h, lead=False):
    num, kicker, headline, body, _city, _lon, _lat = panel
    cv.rect(x, y, w, h, PANEL)
    cv.rect_outline(x, y, w, h, INK)
    if lead:
        sx, sy, sw, sh = x + 4, y + 4, 420, h - 8
        cv.set_clip((sx, sy, sx + sw, sy + sh))
        SCENES[num - 1](cv, sx, sy, sw, sh)
        cv.clear_clip()
        cv.rect_outline(sx, sy, sw, sh, INK)
        tx = x + 432
        tw = w - 436
        cv.text(tx, y + 8, '%d - %s' % (num, kicker), 1, RED,
                label='kicker-%d' % num)
        hlines = wrap(headline, tw, 2, 2)
        for i, ln in enumerate(hlines):
            cv.text(tx, y + 20 + i * 16, ln, 2, INK,
                    label='headline-%d' % num)
        blines = wrap(body, tw, 1, 4)
        by = y + 20 + len(hlines) * 16 + 6
        for i, ln in enumerate(blines):
            cv.text(tx, by + i * 8, ln, 1, INK, label='body-%d' % num)
    else:
        sx, sy, sw, sh = x + 4, y + 4, w - 8, 48
        cv.set_clip((sx, sy, sx + sw, sy + sh))
        SCENES[num - 1](cv, sx, sy, sw, sh)
        cv.clear_clip()
        cv.rect_outline(sx, sy, sw, sh, INK)
        cv.text(x + 4, y + 54, '%d - %s' % (num, kicker), 1, RED,
                label='kicker-%d' % num)
        hlines = wrap(headline, w - 8, 2, 2)
        for i, ln in enumerate(hlines):
            cv.text(x + 4, y + 64 + i * 16, ln, 2, INK,
                    label='headline-%d' % num)
        blines = wrap(body, w - 8, 1, 4)
        by = y + 64 + len(hlines) * 16 + 2
        for i, ln in enumerate(blines):
            cv.text(x + 4, by + i * 8, ln, 1, INK, label='body-%d' % num)


def build():
    cv = Canvas(W, H, PAPER)
    # masthead
    cv.text_centered(0, W, 8, 'THE WORLD IN ONE DAY', 4, INK,
                     label='masthead')
    cv.text_centered(0, W, 40, 'Thursday 3 December 2026', 2, RED,
                     label='date')
    cv.rect(10, 56, W - 20, 2, INK)
    # numbers strip
    cv.text(10, 62, NUMBERS_ROW1, 1, INK, label='numbers1')
    cv.text(10, 76, NUMBERS_ROW2, 1, INK, label='numbers2')
    cv.rect(10, 92, W - 20, 1, INK)
    # panels: lead + 4 cols x 3 rows
    draw_panel(cv, PANELS[0], 10, 102, W - 20, 114, lead=True)
    for i, panel in enumerate(PANELS[1:]):
        col, row = i % 4, i // 4
        draw_panel(cv, panel, 10 + col * 253, 222 + row * 140, 245, 132)
    # map
    cv.text(10, 638, 'THE WORLD TODAY - 13 STORIES, 13 PINS', 1, INK,
            label='map-header')
    badges = draw_map(cv)
    # ALSO
    cv.text(10, 772, 'ALSO TODAY', 2, RED, label='also-header')
    for i, line in enumerate(ALSO[:12]):
        lines = wrap(line, 490, 1, 1)
        cv.text(10, 790 + i * 8, lines[0], 1, INK, label='also-%d' % (i + 1))
    for i, line in enumerate(ALSO[12:]):
        lines = wrap(line, 490, 1, 1)
        cv.text(524, 790 + i * 8, lines[0], 1, INK,
                label='also-%d' % (i + 13))
    # DATE CHECK
    cv.text(10, 892, 'DATE CHECK - NOT 3 DECEMBER NEWS', 2, RED,
            label='dc-header')
    for i, item in enumerate(DATECHECK[:6]):
        lines = wrap(item, 490, 1, 2)
        for j, ln in enumerate(lines):
            cv.text(10, 910 + i * 16 + j * 8, ln, 1, INK,
                    label='dc-%d' % (i + 1))
    for i, item in enumerate(DATECHECK[6:]):
        lines = wrap(item, 490, 1, 2)
        for j, ln in enumerate(lines):
            cv.text(524, 910 + i * 16 + j * 8, ln, 1, INK,
                    label='dc-%d' % (i + 7))
    # sources
    cv.text(10, 1010, SOURCES_LINE, 1, INK, label='sources')
    return cv, badges


# -------------------------------------------------------------- self-checks --
SCENE_TEXTS = ['B', '-14%', '6', 'COALITION', '125', '2.05C', '$', '134',
               '52', '176', '350', '!']


def _all_strings():
    out = ['THE WORLD IN ONE DAY', 'Thursday 3 December 2026',
           NUMBERS_ROW1, NUMBERS_ROW2, SOURCES_LINE,
           'THE WORLD TODAY - 13 STORIES, 13 PINS', 'ALSO TODAY',
           'DATE CHECK - NOT 3 DECEMBER NEWS']
    for num, kicker, headline, body, _c, _lo, _la in PANELS:
        out += ['%d - %s' % (num, kicker), headline, body]
    out += ALSO + DATECHECK + SCENE_TEXTS
    out += [str(i) for i in range(1, 14)]
    return out


def check_no_overlap(boxes, name):
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if (a[0] < b[0] + b[2] and b[0] < a[0] + a[2]
                    and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]):
                raise AssertionError('%s overlap: %r vs %r' % (name, a, b))


def validate_png(path):
    data = open(path, 'rb').read()
    assert data[:8] == b'\x89PNG\r\n\x1a\n', 'bad PNG signature'
    pos = 8
    types = []
    while pos < len(data):
        ln = struct.unpack('>I', data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        crc = struct.unpack('>I', data[pos + 8 + ln:pos + 12 + ln])[0]
        assert zlib.crc32(typ + chunk) & 0xFFFFFFFF == crc, \
            'bad CRC in %s' % typ
        types.append(typ)
        if typ == b'IHDR':
            w, h, bd, ct = struct.unpack('>IIBB', chunk[:10])
            assert (w, h) == (W, H), 'IHDR size %dx%d' % (w, h)
            assert bd == 8 and ct == 2, 'IHDR depth/type'
        pos += 12 + ln
        if typ == b'IEND':
            break
    assert pos == len(data), 'trailing bytes after IEND'
    assert types == [b'IHDR', b'IDAT', b'IEND'], 'unexpected chunks %r' % types
    assert len(data) < MAX_BYTES, 'PNG too big: %d bytes' % len(data)
    return len(data)


def main():
    outdir = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')
    os.makedirs(outdir, exist_ok=True)
    results = []

    # 1. counts
    assert len(PANELS) == 13, 'panels %d' % len(PANELS)
    assert len(ALSO) == 23, 'also %d' % len(ALSO)
    assert len(DATECHECK) == 12, 'datecheck %d' % len(DATECHECK)
    assert len(SCENES) == 13, 'scenes %d' % len(SCENES)
    assert len(PIN_OFFSETS) == 13, 'pin offsets %d' % len(PIN_OFFSETS)
    results.append('counts: 13 panels, 23 ALSO, 13 pins, 12 DATE CHECK, '
                   '13 scenes - PASS')

    # 2. glyph coverage: every char in every rendered string exists in FONT
    missing = set()
    for s in _all_strings():
        for ch in s:
            if ch not in FONT:
                missing.add(ch)
    assert not missing, 'missing glyphs: %r' % sorted(missing)
    for glyph in FONT.values():
        assert len(glyph) == 7 and all(len(r) == 5 for r in glyph)
    results.append('glyph coverage: %d strings, all chars in FONT - PASS'
                   % len(_all_strings()))

    # 3-4. build (wrap() raises on overflow) + overlap checks
    cv, badges = build()
    check_no_overlap(cv.text_boxes, 'text')
    results.append('text fit: headlines <=2 lines, bodies <=4, ALSO 1 line, '
                   'DATE CHECK <=2 - PASS (wrap enforced)')
    results.append('text overlap: %d text boxes, pairwise clear - PASS'
                   % len(cv.text_boxes))
    check_no_overlap(badges, 'pin badges')
    results.append('pin badges: 13 boxes, pairwise clear - PASS')
    assert cv.clip_violations == 0, \
        'scene clip violations: %d' % cv.clip_violations
    results.append('scene containment: 0 clip violations - PASS')

    # 5. PNG validity
    path = os.path.join(outdir, 'entry.png')
    write_png(cv, path)
    size = validate_png(path)
    results.append('PNG valid: sig, CRCs, IHDR 1024x1024, no trailing '
                   'bytes, %d bytes < 1 MiB - PASS' % size)
    digest = hashlib.sha256(open(path, 'rb').read()).hexdigest()
    results.append('sha256: %s' % digest)

    for r in results:
        print('CHECK ' + r)
    print('WROTE %s (%d bytes)' % (path, size))


if __name__ == '__main__':
    main()
