#!/usr/bin/env python3
"""Sunday 6 December 2026 front page, drawn with the standard library only.

The page is rendered on a 3x supersampled canvas with a small hand-drawn
stroke typeface defined below, then box-downsampled to 1024x1024 and
written as a PNG using zlib/struct. No network, no fonts, deterministic.
"""
import math
import os
import struct
import zlib

SS = 3                 # supersampling factor
W = H = 1024
CW, CH = W * SS, H * SS

PAPER = (247, 243, 233)
INK = (26, 24, 22)
SOFT = (52, 49, 45)
RED = (165, 32, 38)
NAVY = (24, 52, 92)
TEAL = (18, 105, 105)
GOLD = (196, 138, 32)
CREAM_LINE = (205, 196, 178)

buf = bytearray(bytes(PAPER) * (CW * CH))


def _px(x, y, color):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        buf[i:i + 3] = bytes(color)


def rect(x, y, w, h, color):
    x0, y0 = int(x * SS), int(y * SS)
    x1, y1 = int((x + w) * SS), int((y + h) * SS)
    row = bytes(color) * max(0, x1 - x0)
    for yy in range(max(0, y0), min(CH, y1)):
        i = (yy * CW + max(0, x0)) * 3
        buf[i:i + len(row)] = row


def circle(cx, cy, r, color):
    cx, cy, r = cx * SS, cy * SS, r * SS
    for yy in range(int(cy - r), int(cy + r) + 1):
        dy = yy - cy
        span = (r * r - dy * dy) ** 0.5 if abs(dy) <= r else 0
        for xx in range(int(cx - span), int(cx + span) + 1):
            _px(xx, yy, color)


def ring(cx, cy, r, width, color):
    cx, cy, r, width = cx * SS, cy * SS, r * SS, width * SS
    for yy in range(int(cy - r - width), int(cy + r + width) + 1):
        for xx in range(int(cx - r - width), int(cx + r + width) + 1):
            d = ((xx - cx) ** 2 + (yy - cy) ** 2) ** 0.5
            if abs(d - r) <= width / 2:
                _px(xx, yy, color)


def poly(points, color):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for a, b in zip(nodes[::2], nodes[1::2]):
            for xx in range(int(a), int(b) + 1):
                _px(xx, yy, color)


def line(x1, y1, x2, y2, width, color):
    x1, y1, x2, y2 = x1 * SS, y1 * SS, x2 * SS, y2 * SS
    hw = width * SS / 2
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for yy in range(int(min(y1, y2) - hw - 1), int(max(y1, y2) + hw + 2)):
        for xx in range(int(min(x1, x2) - hw - 1), int(max(x1, x2) + hw + 2)):
            t = max(0.0, min(1.0, ((xx - x1) * dx + (yy - y1) * dy) / length2))
            px, py = x1 + t * dx, y1 + t * dy
            if (xx - px) ** 2 + (yy - py) ** 2 <= hw * hw:
                _px(xx, yy, color)


def gradient(x, y, w, h, top, bottom):
    for row in range(int(h)):
        t = row / max(1, h - 1)
        color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        rect(x, y + row, w, 1, color)


# Stroke typeface on a 6-wide grid: cap top y=0, x-height y=3,
# baseline y=7, descenders to y=9. Each stroke is "xy xy xy ...".
GLYPHS = {
    "A": ["07 30 67", "15 55"], "B": ["00 07", "00 30 41 42 33 03", "03 43 54 65 56 47 07"],
    "C": ["61 40 20 02 05 27 47 66"], "D": ["00 07", "00 30 51 62 65 56 37 07"],
    "E": ["60 00 07 67", "03 43"], "F": ["60 00 07", "03 43"],
    "G": ["61 40 20 02 05 27 47 67 64 44"], "H": ["00 07", "60 67", "03 63"],
    "I": ["30 37", "10 50", "17 57"], "J": ["60 65 47 17 06"],
    "K": ["00 07", "60 04", "14 67"], "L": ["00 07 67"],
    "M": ["07 00 34 60 67"], "N": ["07 00 67 60"],
    "O": ["20 40 61 66 47 27 01 06 20"], "P": ["00 07", "00 40 61 63 43 03"],
    "Q": ["20 40 61 66 47 27 01 06 20", "44 67"],
    "R": ["00 07", "00 40 61 63 43 03", "34 67"],
    "S": ["61 40 20 01 23 43 65 46 27 07"], "T": ["00 60", "30 37"],
    "U": ["00 06 27 47 66 60"], "V": ["00 37 60"],
    "W": ["00 17 34 57 60"], "X": ["00 67", "60 07"],
    "Y": ["00 34 60", "34 37"], "Z": ["00 60 07 67"],
    "a": ["63 43 24 06 27 47 67", "63 67"], "b": ["00 07", "03 43 64 66 47 07"],
    "c": ["64 43 23 04 06 27 47 66"], "d": ["60 67", "63 23 04 06 27 67"],
    "e": ["65 64 43 23 04 05 65", "04 06 27 47 66"],
    "f": ["63 41 30 37", "13 53"], "g": ["63 43 24 06 27 47 67", "63 68 49 19 09"],
    "h": ["00 07", "03 23 43 63 67"], "i": ["30 31", "33 37"],
    "j": ["60 61", "63 68 49 19"], "k": ["00 07", "63 05", "15 67"],
    "l": ["30 36 47"], "m": ["07 03", "04 33 37", "34 63 67"],
    "n": ["07 03", "03 23 43 63 67"], "o": ["23 43 64 66 47 27 04 06 23"],
    "p": ["03 09", "03 43 64 66 47 07"], "q": ["63 69", "63 23 04 06 27 67"],
    "r": ["07 03", "03 33 53 63"], "s": ["64 43 23 04 25 45 66 47 27 07"],
    "t": ["30 36 47", "13 53"], "u": ["03 06 27 47 66 63", "63 67"],
    "v": ["03 37 63"], "w": ["03 17 34 57 63"],
    "x": ["03 67", "63 07"], "y": ["03 35 63", "35 38 19"],
    "z": ["03 63 07 67"],
    "0": ["20 40 61 66 47 27 01 06 20"], "1": ["23 30 37", "17 57"],
    "2": ["01 20 40 61 63 07 67"], "3": ["01 40 61 43 34", "34 54 65 66 47 07"],
    "4": ["46 40 04 64", "46 47"], "5": ["60 00 03 43 65 46 07"],
    "6": ["61 30 06 27 47 66 64 43 03"], "7": ["00 60 37"],
    "8": ["20 40 51 43 14 06 27 47 66 65 43 23 01 20"],
    "9": ["20 40 61 63 44 24 03 01 20", "63 66 47 17"],
    ".": ["37 37"], ",": ["37 28"], "'": ["30 31"], "-": ["14 54"],
    ":": ["32 32", "36 36"], ";": ["32 32", "36 28"],
    "%": ["01 21 22 02 01", "60 07", "65 67 46 45 65"],
    "/": ["40 27"], "(": ["40 20 02 05 27 47"], ")": ["20 40 62 65 47 27"],
    "!": ["30 35", "37 37"], "?": ["01 20 40 61 63 34 35", "37 37"],
    "+": ["14 54", "32 36"], "|": ["30 37"], "&": ["61 30 01 23 47 67 45 07 63"],
}
NARROW = {"i": 0.42, "j": 0.42, "l": 0.42, "I": 0.42, ".": 0.38, ",": 0.38,
          "'": 0.34, ":": 0.38, ";": 0.38, "!": 0.38, "|": 0.34, " ": 0.52,
          "f": 0.62, "t": 0.62, "r": 0.72, "(": 0.55, ")": 0.55, "-": 0.62}
WIDE = {"m": 1.18, "w": 1.18, "M": 1.18, "W": 1.18, "%": 1.15}


def char_advance(ch, size):
    return size * 0.86 * NARROW.get(ch, WIDE.get(ch, 1.0))


def text_width(s, size, tracking=0.0):
    return sum(char_advance(c, size) + tracking for c in s) - (tracking if s else 0)


def draw_text(s, x, y, size, color=INK, weight=1.6, tracking=0.0, align="left"):
    """y is the cap-top. weight is stroke width in output pixels."""
    if align == "center":
        x -= text_width(s, size, tracking) / 2
    elif align == "right":
        x -= text_width(s, size, tracking)
    scale = size / 7.0
    cursor = x
    for ch in s:
        adv = char_advance(ch, size)
        if ch != " ":
            # centre narrow glyphs in their advance; wide glyphs stretch
            gx = cursor + (adv - 6 * scale * 0.86) / 2
            sx = scale * 0.86 * WIDE.get(ch, 1.0)
            for stroke in GLYPHS.get(ch, []):
                pts = [(gx + int(p[0]) * sx, y + int(p[1]) * scale)
                       for p in stroke.split()]
                if len(pts) == 1:
                    circle(pts[0][0], pts[0][1], weight / 2, color)
                for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                    line(x1, y1, x2, y2, weight, color)
        cursor += adv + tracking
    return cursor


def wrap(s, size, max_width, tracking=0.0):
    lines, current = [], ""
    for word in s.split():
        trial = (current + " " + word).strip()
        if current and text_width(trial, size, tracking) > max_width:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def draw_wrapped(s, x, y, size, max_width, color=INK, weight=1.5,
                 leading=1.32, tracking=0.0):
    for i, ln in enumerate(wrap(s, size, max_width, tracking)):
        draw_text(ln, x, y + i * size * leading, size, color, weight, tracking)
    return y + len(wrap(s, size, max_width, tracking)) * size * leading



def clip_frame(x, y, w, h):
    line(x, y, x + w, y, 1.4, INK)
    line(x, y + h, x + w, y + h, 1.4, INK)
    line(x, y, x, y + h, 1.4, INK)
    line(x + w, y, x + w, y + h, 1.4, INK)


def scene_lead(x, y, w, h):
    """Dawn over a Texas army base gate, flag flying."""
    gradient(x, y, w, h, (246, 205, 150), (238, 160, 105))
    circle(x + w * 0.80, y + h * 0.30, h * 0.17, (250, 226, 160))
    poly([(x, y + h), (x, y + h * 0.72), (x + w * 0.42, y + h * 0.62),
          (x + w * 0.72, y + h * 0.72), (x + w, y + h * 0.66), (x + w, y + h)],
         (122, 96, 70))
    rect(x, y + h * 0.86, w, h * 0.14, (84, 66, 50))
    # gatehouse and arch
    rect(x + w * 0.08, y + h * 0.52, w * 0.20, h * 0.36, (232, 222, 200))
    poly([(x + w * 0.05, y + h * 0.52), (x + w * 0.18, y + h * 0.40),
          (x + w * 0.31, y + h * 0.52)], (96, 58, 44))
    rect(x + w * 0.15, y + h * 0.64, w * 0.06, h * 0.24, (52, 44, 40))
    rect(x + w * 0.34, y + h * 0.58, w * 0.05, h * 0.30, (70, 60, 52))
    rect(x + w * 0.58, y + h * 0.58, w * 0.05, h * 0.30, (70, 60, 52))
    rect(x + w * 0.32, y + h * 0.52, w * 0.33, h * 0.07, (70, 60, 52))
    # flag pole with a simplified Stars and Stripes
    fx = x + w * 0.485
    line(fx, y + h * 0.88, fx, y + h * 0.10, 3.2, (40, 38, 36))
    fw, fh = w * 0.30, h * 0.24
    for i in range(7):
        rect(fx, y + h * 0.10 + fh * i / 7, fw, fh / 7 + 0.6,
             RED if i % 2 == 0 else (250, 248, 240))
    rect(fx, y + h * 0.10, fw * 0.42, fh * 4 / 7, NAVY)
    for r in range(3):
        for c in range(4):
            circle(fx + fw * (0.07 + c * 0.10), y + h * 0.10 + fh * (0.10 + r * 0.16),
                   1.7, (250, 248, 240))
    clip_frame(x, y, w, h)


def scene_mine(x, y, w, h):
    gradient(x, y, w, h, (214, 226, 232), (240, 228, 196))
    circle(x + w * 0.86, y + h * 0.26, h * 0.16, (246, 204, 110))
    poly([(x, y + h), (x, y + h * 0.55), (x + w * 0.30, y + h * 0.22),
          (x + w * 0.52, y + h * 0.55), (x + w * 0.74, y + h * 0.30),
          (x + w, y + h * 0.62), (x + w, y + h)], (139, 116, 92))
    poly([(x + w * 0.30, y + h * 0.22), (x + w * 0.38, y + h * 0.36),
          (x + w * 0.24, y + h * 0.38)], (238, 234, 224))
    rect(x, y + h * 0.82, w, h * 0.18, (104, 84, 62))
    # headframe
    hx = x + w * 0.46
    line(hx - w * 0.10, y + h * 0.86, hx, y + h * 0.26, 4.0, (48, 44, 42))
    line(hx + w * 0.10, y + h * 0.86, hx, y + h * 0.26, 4.0, (48, 44, 42))
    line(hx - w * 0.06, y + h * 0.60, hx + w * 0.06, y + h * 0.60, 3.0, (48, 44, 42))
    ring(hx, y + h * 0.26, h * 0.09, 3.0, (48, 44, 42))
    # camp tents
    for tx in (0.10, 0.62, 0.80):
        poly([(x + w * tx, y + h * 0.86), (x + w * (tx + 0.07), y + h * 0.70),
              (x + w * (tx + 0.14), y + h * 0.86)], (226, 218, 196))
        poly([(x + w * (tx + 0.055), y + h * 0.86), (x + w * (tx + 0.07), y + h * 0.76),
              (x + w * (tx + 0.085), y + h * 0.86)], (70, 62, 54))
    clip_frame(x, y, w, h)


def scene_tunnel(x, y, w, h):
    gradient(x, y, w, h, (52, 58, 72), (96, 92, 96))
    poly([(x, y + h), (x, y + h * 0.30), (x + w * 0.22, y + h * 0.08),
          (x + w * 0.78, y + h * 0.08), (x + w, y + h * 0.30), (x + w, y + h)],
         (88, 96, 84))
    # tunnel mouth
    poly([(x + w * 0.26, y + h), (x + w * 0.26, y + h * 0.46),
          (x + w * 0.36, y + h * 0.16), (x + w * 0.64, y + h * 0.16),
          (x + w * 0.74, y + h * 0.46), (x + w * 0.74, y + h)], (24, 24, 28))
    # smoke and glow inside
    for sx, sy, sr in ((0.44, 0.42, 0.10), (0.54, 0.36, 0.12), (0.62, 0.46, 0.09)):
        circle(x + w * sx, y + h * sy, h * sr, (150, 148, 150))
    poly([(x + w * 0.45, y + h * 0.94), (x + w * 0.52, y + h * 0.50),
          (x + w * 0.59, y + h * 0.94)], (232, 116, 36))
    poly([(x + w * 0.49, y + h * 0.94), (x + w * 0.525, y + h * 0.68),
          (x + w * 0.555, y + h * 0.94)], (250, 196, 80))
    # truck silhouette and road markings
    rect(x + w * 0.34, y + h * 0.74, w * 0.13, h * 0.14, (36, 38, 44))
    rect(x + w * 0.47, y + h * 0.79, w * 0.06, h * 0.09, (36, 38, 44))
    for mx in (0.06, 0.18, 0.78, 0.90):
        rect(x + w * mx, y + h * 0.93, w * 0.07, 2.4, (240, 232, 200))
    clip_frame(x, y, w, h)


def scene_ballot(x, y, w, h):
    gradient(x, y, w, h, (198, 226, 236), (244, 238, 214))
    circle(x + w * 0.14, y + h * 0.24, h * 0.15, (246, 204, 110))
    rect(x, y + h * 0.80, w, h * 0.20, (96, 128, 84))
    # flag-colour stripes on a pole
    px = x + w * 0.80
    line(px, y + h * 0.84, px, y + h * 0.12, 3.0, (48, 46, 44))
    for i, col in enumerate([(196, 40, 48), (36, 64, 140), (240, 240, 232), (44, 128, 70)]):
        rect(px, y + h * (0.12 + i * 0.075), w * 0.16, h * 0.075, col)
    # marble drum
    dx, dy, dw, dh = x + w * 0.32, y + h * 0.26, w * 0.32, h * 0.60
    rect(dx, dy, dw, dh, (222, 226, 228))
    rect(dx, dy, dw, h * 0.09, (70, 92, 110))
    circle(dx + dw / 2, dy + h * 0.045, h * 0.035, (24, 24, 26))
    for i, col in enumerate([RED, NAVY, TEAL, GOLD]):
        circle(dx + dw * (0.22 + (i % 2) * 0.5), dy + dh * (0.38 + (i // 2) * 0.34),
               h * 0.075, col)
    line(dx, dy + dh, dx + dw, dy + dh, 3.0, (70, 92, 110))
    # a marble dropping in, with motion ticks
    circle(dx + dw / 2, y + h * 0.18, h * 0.07, RED)
    for tx in (-0.05, 0.0, 0.05):
        line(dx + dw / 2 + w * tx, y + h * 0.05, dx + dw / 2 + w * tx, y + h * 0.10,
             2.2, SOFT)
    clip_frame(x, y, w, h)


def scene_signal(x, y, w, h):
    gradient(x, y, w, h, (30, 44, 74), (74, 96, 128))
    for sx, sy in ((0.10, 0.18), (0.24, 0.34), (0.88, 0.16), (0.76, 0.30), (0.62, 0.12)):
        circle(x + w * sx, y + h * sy, 1.8, (240, 240, 230))
    # Doha-style towers
    for tx, th, tw in ((0.08, 0.52, 0.09), (0.22, 0.68, 0.10), (0.72, 0.60, 0.10),
                       (0.86, 0.44, 0.08)):
        rect(x + w * tx, y + h * (0.88 - th), w * tw, h * th, (18, 28, 48))
        for wy in range(4):
            for wx in range(2):
                rect(x + w * (tx + 0.018 + wx * 0.04), y + h * (0.94 - th + wy * 0.12),
                     w * 0.016, h * 0.045, (246, 214, 130))
    rect(x, y + h * 0.88, w, h * 0.12, (14, 22, 38))
    # watching eye with broadcast arcs
    ex, ey = x + w * 0.50, y + h * 0.42
    poly([(ex - w * 0.15, ey), (ex - w * 0.06, ey - h * 0.17),
          (ex + w * 0.06, ey - h * 0.17), (ex + w * 0.15, ey),
          (ex + w * 0.06, ey + h * 0.17), (ex - w * 0.06, ey + h * 0.17)],
         (244, 242, 234))
    circle(ex, ey, h * 0.11, NAVY)
    circle(ex, ey, h * 0.05, (16, 18, 22))
    for r in (0.24, 0.34):
        for a in range(-50, 55, 5):
            t = math.radians(a)
            circle(ex + w * r * 0.62 * math.sin(t), ey - h * r * math.cos(t),
                   1.9, (246, 214, 130))
    clip_frame(x, y, w, h)



STORIES = [
    dict(kicker="PAKISTAN", scene=scene_mine,
         headline="Eight killed in attack on Pakistan mine",
         body="Separatist gunmen stormed Barrick's Reko Diq mine in Balochistan "
              "on Friday night. Eight hostages and a soldier died; all seven "
              "attackers were killed and work suspended.",
         source="Al Jazeera - 6 December 2026"),
    dict(kicker="CHINA", scene=scene_tunnel,
         headline="Tunnel fire in Fujian kills 26",
         body="Five people were held after a truck fire in the Jikeng tunnel "
              "trapped vehicles late on Friday. Authorities said 26 people died "
              "and 10 were injured; the blaze was put out on Saturday morning.",
         source="CGTN - 6 December 2026"),
    dict(kicker="THE GAMBIA", scene=scene_ballot,
         headline="Barrow leads early Gambia count",
         body="With 18.87% reported by 03:00 GMT Sunday, President Adama Barrow "
              "had 49.04%, ahead of Ousainou Darboe on 29.81%. Official "
              "results were awaited.",
         source="The Alkamba Times - 6 December 2026"),
    dict(kicker="BRITAIN AND RUSSIA", scene=scene_signal,
         headline="MI6 chief warns of AI-boosted lies",
         body="Metreweli told the Doha Forum Saturday that Russia is "
              "growing AI-amplified disinformation in Europe, and suffered "
              "1.6 million casualties in Ukraine.",
         source="Reuters - 6 December 2026"),
]


def card(x, y, w, h, story):
    story["scene"](x, y, w, 64)
    draw_text(story["kicker"], x + 2, y + 72, 12.5, RED, 1.9, tracking=1.6)
    hy = draw_wrapped(story["headline"], x + 2, y + 90, 22, w - 4, INK, 2.6,
                      leading=1.2)
    by = draw_wrapped(story["body"], x + 2, hy + 5, 14.8, w - 4, SOFT, 1.75,
                      leading=1.34)
    draw_text(story["source"], x + 2, y + h - 17, 13, NAVY, 1.9)
    line(x, y + h - 26, x + w, y + h - 26, 1.0, CREAM_LINE)
    return by


def compose():
    margin = 36
    right = W - margin
    # masthead
    draw_text("WORLD NEWS | AS REPORTED SUNDAY MORNING (UTC)", W / 2, 18, 12,
              SOFT, 1.7, tracking=2.2, align="center")
    draw_text("THE SUNDAY WORLD", W / 2, 38, 48, INK, 5.0, tracking=3.0,
              align="center")
    draw_text("Sunday, 6 December 2026", margin, 96, 15, INK, 1.9)
    draw_text("One page, one day", right, 96, 15, SOFT, 1.7, align="right")
    line(margin, 118, right, 118, 3.4, INK)
    line(margin, 124, right, 124, 1.2, INK)

    # lead story
    ly = 132
    draw_text("LEAD STORY | UNITED STATES", margin, ly, 13, RED, 2.0, tracking=1.8)
    hy = draw_wrapped("Fort Hood gunman executed",
                      margin, ly + 18, 38, 575, INK, 4.4, leading=1.16)
    body = ("Former Army Maj. Nidal Hasan was executed by firing squad on "
            "Saturday, 5 December, at the Texas base where he killed 13 people "
            "in 2009. It was the first U.S. military execution since 1961 and "
            "the first by firing squad since 1945.")
    by = draw_wrapped(body, margin, hy + 8, 16, 570, SOFT, 1.85, leading=1.34)
    draw_text("Associated Press - 6 December 2026", margin, by + 5, 14, NAVY, 2.0)
    scene_lead(628, ly + 14, 360, 188)
    draw_text("Dawn at Fort Hood, Texas.", 628, ly + 210, 12.5, SOFT, 1.5)
    line(margin, 382, right, 382, 1.6, INK)

    # four smaller stories, 2 x 2
    col_w = (right - margin - 24) / 2
    for i, story in enumerate(STORIES):
        cx = margin + (i % 2) * (col_w + 24)
        cy = 394 + (i // 2) * 278
        card(cx, cy, col_w, 266, story)
    line(margin + col_w + 12, 394, margin + col_w + 12, 394 + 266, 1.0, CREAM_LINE)
    line(margin + col_w + 12, 672, margin + col_w + 12, 672 + 266, 1.0, CREAM_LINE)

    draw_text("Every story names its source and date. Saturday events are labelled as such.",
              W / 2, 958, 12.5, SOFT, 1.6, align="center")
    line(margin, 990, right, 990, 1.2, INK)


def write_png(path):
    # box-downsample the supersampled buffer
    raw = bytearray()
    for oy in range(H):
        raw.append(0)
        for ox in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((oy * SS + dy) * CW + ox * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]; g += buf[i + 1]; b += buf[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    compose()
    out_dir = os.environ.get("OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
