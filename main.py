"""A hopeless alarm clock versus one deeply asleep orange cat.

Pure standard library: the picture is rasterised by hand into a pixel
buffer and encoded as a PNG with zlib.  No text or numerals anywhere.
"""

import math
import os
import struct
import zlib

W = H = 1024

INK = (38, 34, 64)
WALL_TOP = (24, 74, 104)
WALL_BOT = (54, 138, 150)
FLOOR = (146, 92, 58)
FLOOR_DARK = (118, 70, 44)
SKY = (255, 183, 92)
SUN = (255, 226, 120)
CURTAIN = (214, 64, 92)
BED_WOOD = (104, 62, 88)
MATTRESS = (250, 240, 214)
BLANKET = (104, 84, 196)
BLANKET_DARK = (82, 62, 168)
PILLOW = (255, 250, 236)
CAT = (244, 141, 44)
CAT_DARK = (204, 102, 28)
CAT_CREAM = (255, 224, 178)
CAT_PINK = (244, 138, 150)
CLOCK_RED = (226, 54, 62)
CLOCK_DARK = (176, 34, 48)
FACE = (255, 246, 220)
GOLD = (250, 190, 58)
GOLD_DARK = (214, 148, 32)
TEAL = (36, 178, 170)
WHITE = (255, 255, 255)
SWEAT = (126, 214, 250)


class Canvas:
    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)

    def set(self, x, y, colour):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(colour)

    def blend(self, x, y, colour, alpha):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            inv = 1.0 - alpha
            self.px[i] = int(self.px[i] * inv + colour[0] * alpha)
            self.px[i + 1] = int(self.px[i + 1] * inv + colour[1] * alpha)
            self.px[i + 2] = int(self.px[i + 2] * inv + colour[2] * alpha)

    def rect(self, x0, y0, x1, y1, colour):
        x0, x1 = max(0, int(x0)), min(self.w - 1, int(x1))
        y0, y1 = max(0, int(y0)), min(self.h - 1, int(y1))
        row = bytes(colour) * (x1 - x0 + 1)
        for y in range(y0, y1 + 1):
            i = (y * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def ellipse(self, cx, cy, rx, ry, colour, rot=0.0):
        cos_r, sin_r = math.cos(rot), math.sin(rot)
        reach = int(max(rx, ry)) + 2
        for y in range(int(cy) - reach, int(cy) + reach + 1):
            for x in range(int(cx) - reach, int(cx) + reach + 1):
                dx, dy = x - cx, y - cy
                u = dx * cos_r + dy * sin_r
                v = -dx * sin_r + dy * cos_r
                if (u / rx) ** 2 + (v / ry) ** 2 <= 1.0:
                    self.set(x, y, colour)

    def outlined_ellipse(self, cx, cy, rx, ry, colour, rot=0.0, edge=9):
        self.ellipse(cx, cy, rx + edge, ry + edge, INK, rot)
        self.ellipse(cx, cy, rx, ry, colour, rot)

    def circle(self, cx, cy, r, colour):
        self.ellipse(cx, cy, r, r, colour)

    def polygon(self, points, colour):
        ys = [p[1] for p in points]
        for y in range(max(0, int(min(ys))), min(self.h - 1, int(max(ys)) + 1)):
            nodes = []
            for i in range(len(points)):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % len(points)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.rect(nodes[i], y, nodes[i + 1], y, colour)

    def outlined_polygon(self, points, colour, edge=9):
        cx = sum(p[0] for p in points) / len(points)
        cy = sum(p[1] for p in points) / len(points)
        grown = []
        for x, y in points:
            dx, dy = x - cx, y - cy
            d = max(1.0, math.hypot(dx, dy))
            grown.append((x + dx / d * edge, y + dy / d * edge))
        self.polygon(grown, INK)
        self.polygon(points, colour)

    def line(self, x1, y1, x2, y2, width, colour):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, colour)

    def polyline(self, points, width, colour):
        for a, b in zip(points, points[1:]):
            self.line(a[0], a[1], b[0], b[1], width, colour)

    def arc(self, cx, cy, r, start, end, width, colour):
        steps = max(8, int(abs(end - start) * r / 3))
        for i in range(steps + 1):
            a = start + (end - start) * i / steps
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a), width / 2, colour)

    def rounded_rect(self, x0, y0, x1, y1, r, colour):
        self.rect(x0 + r, y0, x1 - r, y1, colour)
        self.rect(x0, y0 + r, x1, y1 - r, colour)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, colour)

    def outlined_rounded_rect(self, x0, y0, x1, y1, r, colour, edge=9):
        self.rounded_rect(x0 - edge, y0 - edge, x1 + edge, y1 + edge, r + edge, INK)
        self.rounded_rect(x0, y0, x1, y1, r, colour)

    def save_png(self, path):
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw += self.px[y * stride:(y + 1) * stride]

        def chunk(kind, data):
            body = kind + data
            return (struct.pack(">I", len(data)) + body
                    + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
               + chunk(b"IEND", b""))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(png)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw_room(c):
    for y in range(780):
        c.rect(0, y, W - 1, y, lerp(WALL_TOP, WALL_BOT, y / 780))
    c.rect(0, 780, W - 1, H - 1, FLOOR)
    for i, y in enumerate(range(812, 1024, 42)):
        c.rect(0, y, W - 1, y + 5, FLOOR_DARK)
    for x in range(60, 1024, 170):
        c.line(x, 782, x - 46, 1023, 5, FLOOR_DARK)
    # Rug the whole drama plays out on.
    c.outlined_ellipse(512, 928, 470, 78, (232, 96, 110), edge=8)
    c.ellipse(512, 928, 392, 56, (248, 150, 128))
    c.ellipse(512, 928, 300, 38, (252, 196, 150))


def draw_window(c):
    # Dawn outside: the day has clearly started without the cat.
    c.outlined_rounded_rect(64, 62, 372, 392, 26, SKY, edge=10)
    c.circle(150, 322, 58, SUN)
    c.ellipse(286, 150, 74, 30, (255, 214, 150))
    c.ellipse(150, 118, 62, 24, (255, 214, 150))
    c.rect(208, 62, 226, 392, INK)
    c.rect(64, 216, 372, 234, INK)
    # Curtains tied back, already defeated.
    c.outlined_polygon([(64, 62), (150, 62), (112, 392), (64, 392)], CURTAIN, 8)
    c.outlined_polygon([(372, 62), (286, 62), (326, 392), (372, 392)], CURTAIN, 8)
    c.line(48, 52, 388, 52, 14, GOLD_DARK)
    c.circle(44, 52, 16, GOLD)
    c.circle(392, 52, 16, GOLD)


def draw_bed(c):
    c.outlined_rounded_rect(560, 300, 986, 700, 42, BED_WOOD, edge=10)
    for x in range(620, 960, 84):
        c.line(x, 340, x, 660, 16, (128, 80, 108))
    c.outlined_rounded_rect(452, 640, 990, 806, 34, MATTRESS, edge=10)
    c.outlined_rounded_rect(452, 712, 990, 880, 34, BLANKET, edge=10)
    for x in range(520, 970, 92):
        c.arc(x, 760, 40, 0.15, math.pi - 0.15, 10, BLANKET_DARK)
    c.outlined_rounded_rect(478, 540, 760, 690, 56, PILLOW, edge=10)
    c.ellipse(618, 618, 104, 44, (244, 232, 204))


def draw_cat(c):
    # Tail first: it curls round the front like a do-not-disturb rope.
    tail = [(884, 690), (930, 760), (852, 828), (700, 842), (586, 812)]
    c.polyline(tail, 74, INK)
    c.polyline(tail, 56, CAT)
    for x, y in ((910, 742), (848, 810), (724, 838)):
        c.line(x - 18, y - 24, x + 14, y + 22, 15, CAT_DARK)
    # Enormous curled body.
    c.outlined_ellipse(724, 596, 272, 196, CAT, rot=-0.10, edge=11)
    c.ellipse(736, 660, 196, 116, CAT_CREAM, rot=-0.08)
    for x, y, r in ((806, 452, 0.5), (884, 500, 0.7), (922, 580, 0.9)):
        c.line(x, y, x + 44 * math.cos(r), y + 62, 20, CAT_DARK)
    # Hind paw flopped over the blanket edge, utterly relaxed.
    c.outlined_ellipse(872, 756, 92, 52, CAT, rot=0.35, edge=9)
    for dx in (-34, 0, 34):
        c.line(902 + dx, 736, 916 + dx, 776, 8, CAT_DARK)
    # Head sunk into the pillow, facing the clock it is ignoring.
    c.outlined_polygon([(486, 402), (540, 300), (592, 396)], CAT, 10)
    c.polygon([(512, 386), (540, 332), (566, 384)], CAT_PINK)
    c.outlined_polygon([(620, 384), (706, 306), (716, 424)], CAT, 10)
    c.polygon([(648, 382), (692, 340), (698, 404)], CAT_PINK)
    c.outlined_ellipse(596, 496, 158, 138, CAT, rot=0.06, edge=11)
    c.ellipse(548, 552, 96, 66, CAT_CREAM, rot=0.05)
    for x in (548, 600, 652):
        c.line(x, 382, x + 6, 424, 15, CAT_DARK)
    # Blissfully shut eyes, tiny smile, one fang of contentment.
    c.arc(512, 478, 34, 0.25, math.pi - 0.25, 13, INK)
    c.arc(648, 472, 34, 0.25, math.pi - 0.25, 13, INK)
    c.outlined_polygon([(562, 524), (602, 524), (582, 548)], CAT_PINK, 6)
    c.arc(556, 548, 28, 0.2, 1.75, 10, INK)
    c.arc(610, 548, 28, 1.4, 2.95, 10, INK)
    c.polygon([(590, 574), (606, 574), (598, 598)], WHITE)
    for dy in (-18, 4, 26):
        c.line(486, 528 + dy, 392, 512 + dy * 2, 7, INK)
        c.line(690, 522 + dy, 772, 500 + dy * 2, 7, INK)
    c.ellipse(486, 540, 30, 18, (250, 170, 140))
    c.ellipse(690, 532, 30, 18, (250, 170, 140))
    # The cat came prepared: a sleep mask shoved up on its forehead and a
    # fat earplug in the ear nearest the noise.  Neither was needed.
    c.line(462, 436, 730, 408, 16, (84, 52, 140))
    c.outlined_ellipse(548, 412, 56, 34, (122, 82, 196), rot=-0.06, edge=8)
    c.outlined_ellipse(652, 406, 56, 34, (122, 82, 196), rot=-0.06, edge=8)
    c.ellipse(548, 412, 34, 19, (150, 112, 224), rot=-0.06)
    c.ellipse(652, 406, 34, 19, (150, 112, 224), rot=-0.06)
    c.circle(600, 408, 12, GOLD)
    c.outlined_ellipse(502, 452, 26, 20, TEAL, rot=0.5, edge=7)
    c.circle(494, 446, 9, (160, 240, 232))
    # Front paw tucked under the chin.
    c.outlined_ellipse(560, 650, 104, 48, CAT, rot=-0.18, edge=9)
    for dx in (-46, -12, 22):
        c.line(516 + dx, 632, 510 + dx, 668, 8, CAT_DARK)
    # Slow sleep bubbles drifting up, growing as the snore deepens.
    for x, y, r in ((452, 372, 16), (420, 316, 24), (398, 246, 34)):
        c.circle(x, y, r + 6, INK)
        c.circle(x, y, r, (196, 232, 248))
        c.circle(x - r // 3, y - r // 3, max(4, r // 4), WHITE)


def draw_clock(c):
    cx, cy = 238, 636
    # Ringing arcs and flying sweat: maximum effort, zero effect.
    for r in (182, 222):
        c.arc(cx, cy - 30, r, -2.85, -2.15, 14, GOLD)
        c.arc(cx, cy - 30, r, -1.0, -0.35, 14, GOLD)
    for x, y in ((74, 452), (392, 438), (52, 566)):
        c.polygon([(x, y - 28), (x + 18, y + 14), (x - 18, y + 14)], SWEAT)
        c.circle(x, y + 12, 18, SWEAT)
    # Legs mid-jump, feet kicked out, one shoe already lost to the cause.
    c.line(cx - 66, cy + 126, cx - 122, cy + 216, 30, INK)
    c.line(cx + 66, cy + 126, cx + 132, cy + 198, 30, INK)
    c.outlined_ellipse(cx - 146, cy + 228, 56, 25, CLOCK_DARK, rot=-0.25, edge=8)
    c.outlined_ellipse(cx + 156, cy + 208, 56, 25, CLOCK_DARK, rot=0.3, edge=8)
    # Bells hammering, the right one dented from earlier attempts.
    c.line(cx - 86, cy - 110, cx - 128, cy - 164, 24, INK)
    c.line(cx + 86, cy - 110, cx + 128, cy - 164, 24, INK)
    c.outlined_ellipse(cx - 140, cy - 176, 66, 42, GOLD, rot=-0.65, edge=9)
    c.outlined_ellipse(cx + 140, cy - 176, 66, 42, GOLD, rot=0.65, edge=9)
    c.ellipse(cx + 152, cy - 192, 26, 14, GOLD_DARK, rot=0.65)
    c.circle(cx, cy - 166, 24, GOLD_DARK)
    c.line(cx, cy - 144, cx, cy - 184, 16, INK)
    # A spring has popped clean out of its head and is still bouncing.
    spring = [(cx - 8, cy - 192), (cx + 22, cy - 214), (cx - 18, cy - 234),
              (cx + 18, cy - 254)]
    c.polyline(spring, 11, INK)
    c.circle(cx + 20, cy - 262, 13, CLOCK_RED)
    # Body and face.
    c.outlined_ellipse(cx, cy, 158, 158, CLOCK_RED, edge=11)
    c.outlined_ellipse(cx, cy, 128, 128, FACE, edge=8)
    for i in range(12):
        a = i * math.pi / 6
        r1 = 104 if i % 3 == 0 else 112
        c.line(cx + r1 * math.cos(a), cy + r1 * math.sin(a),
               cx + 120 * math.cos(a), cy + 120 * math.sin(a), 9, INK)
    # Squeezed-shut straining eyes high on the dial, brows knotted.
    c.polyline([(cx - 86, cy - 84), (cx - 48, cy - 62), (cx - 86, cy - 40)], 15, INK)
    c.polyline([(cx + 86, cy - 84), (cx + 48, cy - 62), (cx + 86, cy - 40)], 15, INK)
    c.line(cx - 92, cy - 104, cx - 44, cy - 88, 13, INK)
    c.line(cx + 92, cy - 104, cx + 44, cy - 88, 13, INK)
    # Hands drooping like a moustache: it is far, far too late already.
    c.line(cx, cy - 6, cx - 82, cy + 44, 16, INK)
    c.line(cx, cy - 6, cx + 92, cy + 34, 16, INK)
    c.circle(cx, cy - 6, 15, CLOCK_RED)
    # Wide shouting mouth under the hands.
    c.outlined_ellipse(cx, cy + 82, 42, 32, (120, 30, 52), edge=8)
    c.ellipse(cx, cy + 97, 26, 15, CAT_PINK)
    c.ellipse(cx - 108, cy + 52, 24, 15, (250, 170, 140))
    c.ellipse(cx + 108, cy + 52, 24, 15, (250, 170, 140))
    # Left arm banging a cymbal it can barely lift any more.
    c.line(cx - 132, cy + 36, cx - 172, cy - 26, 28, INK)
    c.outlined_ellipse(cx - 178, cy - 58, 50, 50, GOLD, edge=9)
    c.circle(cx - 178, cy - 58, 17, GOLD_DARK)
    c.arc(cx - 178, cy - 58, 72, -2.5, -1.1, 11, GOLD)
    # Right arm shouting through a megaphone aimed at the plugged ear.
    c.line(cx + 132, cy + 30, cx + 196, cy - 6, 28, INK)
    c.outlined_polygon([(cx + 188, cy - 30), (cx + 292, cy - 84),
                        (cx + 292, cy + 36), (cx + 188, cy + 16)], TEAL, 9)
    c.outlined_ellipse(cx + 292, cy - 24, 23, 62, (24, 140, 136), edge=8)
    for r in (44, 76):
        c.arc(cx + 300, cy - 24, r, -0.7, 0.7, 12, GOLD)


def draw_escalation(c):
    """Everything else it has tried, in one desperate extra pair of arms."""
    # A third arm dangles a fish over the cat's nose on a fishing rod.
    # Bribery has been attempted.  The nose does not even twitch.
    c.polyline([(330, 548), (378, 496), (414, 452)], 24, INK)
    c.line(392, 476, 464, 352, 11, (146, 92, 58))
    c.line(392, 476, 464, 352, 5, GOLD_DARK)
    c.line(464, 352, 464, 404, 5, INK)
    c.outlined_polygon([(464, 436), (516, 406), (516, 466)], (70, 130, 200), 7)
    c.outlined_ellipse(430, 436, 56, 33, (110, 196, 232), rot=-0.08, edge=8)
    c.polygon([(408, 415), (438, 436), (408, 457)], (70, 130, 200))
    c.circle(397, 427, 8, INK)
    c.arc(434, 436, 21, -1.1, 1.1, 7, (70, 130, 200))
    for r in (24, 42):
        c.arc(500, 448, r, -0.5, 0.8, 8, (160, 240, 232))
    # A fourth arm mists the cat with a spray bottle, to no effect at all.
    c.polyline([(352, 716), (414, 752), (458, 742)], 26, INK)
    c.outlined_polygon([(458, 742), (514, 742), (524, 830), (448, 830)],
                       (122, 82, 196), 8)
    c.circle(486, 788, 24, (196, 232, 248))
    c.polygon([(486, 770), (500, 796), (472, 796)], SWEAT)
    c.rect(474, 712, 498, 744, INK)
    c.outlined_polygon([(474, 712), (546, 692), (552, 718), (498, 726)], GOLD, 7)
    c.line(498, 726, 524, 752, 10, GOLD_DARK)
    for x, y, r in ((578, 682, 8), (606, 706, 11), (584, 734, 9),
                    (620, 748, 12), (600, 664, 7), (640, 712, 8)):
        c.circle(x, y, r, SWEAT)
    # The graveyard of earlier ideas along the floor: a beaten drum, an
    # emptied bucket in its own puddle, and a coffee cup drained dry.
    c.ellipse(452, 936, 118, 26, (110, 196, 232))
    c.outlined_polygon([(392, 884), (478, 884), (462, 952), (408, 952)],
                       (70, 130, 200), 8)
    c.arc(435, 884, 44, math.pi, 2 * math.pi, 10, INK)
    # A drum with a snapped stick beside it: percussion has also failed.
    c.outlined_rounded_rect(96, 892, 252, 964, 20, CLOCK_RED, edge=8)
    c.outlined_ellipse(174, 892, 78, 24, FACE, edge=8)
    for x in (124, 174, 224):
        c.line(x, 916, x, 946, 9, GOLD)
    c.line(70, 976, 168, 946, 13, (196, 150, 96))
    c.circle(176, 944, 15, FACE)
    c.line(196, 982, 262, 962, 13, (196, 150, 96))
    c.circle(270, 960, 15, FACE)
    c.outlined_polygon([(312, 918), (356, 918), (348, 962), (320, 962)], WHITE, 7)
    c.arc(362, 940, 20, -1.2, 1.2, 9, INK)
    c.ellipse(334, 972, 52, 11, (110, 66, 40))


def main():
    c = Canvas(W, H)
    draw_room(c)
    draw_window(c)
    draw_bed(c)
    draw_cat(c)
    draw_clock(c)
    draw_escalation(c)
    out = "/output/entry.png"
    if not os.access("/output", os.W_OK):
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")
    c.save_png(out)


if __name__ == "__main__":
    main()
