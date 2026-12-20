#!/usr/bin/env python3
"""Wordless cartoon: a proud guard dog lifts a raccoon to raid the cookie jar.
Pure stdlib rasterizer, rendered at 2x and box-downsampled to 1024x1024."""
import math, os, struct, zlib

S = 2            # supersample factor
W = 1024 * S
px = bytearray(W * W * 3)

def C(hexs):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))

INK   = C("#3a2a20")
WALL  = C("#b7ddd2"); WALL2 = C("#a3cfc2")
FLOOR1= C("#f2d7ae"); FLOOR2 = C("#d98a5f")
NIGHT = C("#27406e"); MOON = C("#ffe9a3")
CAB   = C("#2e7d74"); CABD = C("#25665e"); TOP = C("#fff4e0")
DOG   = C("#eda94f"); DOGD = C("#c97e2e"); CREAM = C("#fff0d2")
EAR   = C("#8a5527"); NOSE = C("#40302a"); TONGUE = C("#f28ba8")
RAC   = C("#9aa3ad"); RACD = C("#5d6672"); MASK = C("#39424e")
COOKIE= C("#c98a4b"); CHOC = C("#5b3a22"); GLASS = C("#cfeef2")
RED   = C("#e2574c"); PINK = C("#f7a8b8"); GOLD = C("#ffd34d")
WHITE = C("#ffffff"); SACK = C("#b07a45"); SACKD = C("#8a5c30")
GREEN = C("#7fbf5a"); PURPLE = C("#8e6cc8"); BLUE = C("#4a7fc9")

def _row(y, x0, x1, col, alpha=255):
    if y < 0 or y >= W: return
    x0 = max(0, x0); x1 = min(W - 1, x1)
    if x1 < x0: return
    i = (y * W + x0) * 3
    if alpha == 255:
        px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)
    else:
        a = alpha / 255.0; ia = 1 - a
        r, g, b = col
        for x in range(x0, x1 + 1):
            j = (y * W + x) * 3
            px[j]   = int(px[j] * ia + r * a)
            px[j+1] = int(px[j+1] * ia + g * a)
            px[j+2] = int(px[j+2] * ia + b * a)

def rect(x, y, w, h, col, alpha=255):
    for yy in range(int(y*S), int((y+h)*S)):
        _row(yy, int(x*S), int((x+w)*S)-1, col, alpha)

def ellipse(cx, cy, rx, ry, col, rot=0.0, alpha=255):
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.sqrt((rx*cr)**2 + (ry*sr)**2) + 2
    exty = math.sqrt((rx*sr)**2 + (ry*cr)**2) + 2
    for yy in range(int((cy-exty)*S), int((cy+exty)*S)+1):
        dy = yy / S - cy
        # solve quadratic for x span
        # ((dx*cr+dy*sr)/rx)^2 + ((-dx*sr+dy*cr)/ry)^2 = 1
        A = (cr/rx)**2 + (sr/ry)**2
        B = 2*dy*(cr*sr/rx**2 - sr*cr/ry**2)
        Cc = (dy*sr/rx)**2 + (dy*cr/ry)**2 - 1
        disc = B*B - 4*A*Cc
        if disc < 0: continue
        sq = math.sqrt(disc)
        x0 = cx + (-B - sq) / (2*A); x1 = cx + (-B + sq) / (2*A)
        _row(yy, int(x0*S), int(x1*S), col, alpha)

def circ(cx, cy, r, col, alpha=255):
    ellipse(cx, cy, r, r, col, alpha=alpha)

def oellipse(cx, cy, rx, ry, col, ow=5, rot=0.0, ink=INK):
    ellipse(cx, cy, rx+ow, ry+ow, ink, rot)
    ellipse(cx, cy, rx, ry, col, rot)

def ocirc(cx, cy, r, col, ow=5, ink=INK):
    oellipse(cx, cy, r, r, col, ow, ink=ink)

def poly(pts, col, alpha=255):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)*S), int(max(ys)*S)+1):
        y = yy / S; xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]; x2, y2 = pts[(i+1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs)-1, 2):
            _row(yy, int(xs[i]*S), int(xs[i+1]*S), col, alpha)

def line(x1, y1, x2, y2, w, col, alpha=255):
    d = math.hypot(x2-x1, y2-y1); steps = max(2, int(d / 3))
    for i in range(steps+1):
        t = i / steps
        circ(x1 + (x2-x1)*t, y1 + (y2-y1)*t, w/2, col, alpha)

def oline(x1, y1, x2, y2, w, col, ow=5, ink=INK):
    line(x1, y1, x2, y2, w + ow*2, ink)
    line(x1, y1, x2, y2, w, col)

def opoly(pts, col, ow=5, ink=INK):
    poly(pts, col)
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]; x2, y2 = pts[(i+1) % n]
        line(x1, y1, x2, y2, ow*1.6, ink)

def arc(cx, cy, rx, ry, a0, a1, w, col):
    steps = 60; prev = None
    for i in range(steps+1):
        a = a0 + (a1-a0) * i / steps
        p = (cx + rx*math.cos(a), cy + ry*math.sin(a))
        if prev: line(prev[0], prev[1], p[0], p[1], w, col)
        prev = p

def rrect(x, y, w, h, r, col, alpha=255):
    rect(x+r, y, w-2*r, h, col, alpha); rect(x, y+r, w, h-2*r, col, alpha)
    for cx, cy in ((x+r,y+r),(x+w-r,y+r),(x+r,y+h-r),(x+w-r,y+h-r)):
        circ(cx, cy, r, col, alpha)

def orrect(x, y, w, h, r, col, ow=5, ink=INK):
    rrect(x-ow, y-ow, w+2*ow, h+2*ow, r+ow, ink)
    rrect(x, y, w, h, r, col)

def star(cx, cy, r, col, rot=-math.pi/2):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r*0.45
        a = rot + i * math.pi/5
        pts.append((cx + rr*math.cos(a), cy + rr*math.sin(a)))
    opoly(pts, col, 3)

def sparkle(cx, cy, r, col=GOLD):
    pts = [(cx,cy-r),(cx+r*0.22,cy-r*0.22),(cx+r,cy),(cx+r*0.22,cy+r*0.22),
           (cx,cy+r),(cx-r*0.22,cy+r*0.22),(cx-r,cy),(cx-r*0.22,cy-r*0.22)]
    poly(pts, col)

def cookie(cx, cy, r, rot=0.0):
    ocirc(cx, cy, r, COOKIE, 4)
    for dx, dy in ((-0.4,-0.3),(0.35,-0.45),(0.1,0.15),(-0.45,0.4),(0.5,0.4)):
        ca, sa = math.cos(rot), math.sin(rot)
        circ(cx + (dx*ca-dy*sa)*r, cy + (dx*sa+dy*ca)*r, r*0.14, CHOC)

def heart(cx, cy, r, col=RED):
    circ(cx-r*0.45, cy-r*0.25, r*0.55, col); circ(cx+r*0.45, cy-r*0.25, r*0.55, col)
    poly([(cx-r*0.95,cy-r*0.1),(cx+r*0.95,cy-r*0.1),(cx,cy+r*1.05)], col)

# ---------------- scene ----------------
def draw():
    # wall with soft stripes
    rect(0, 0, 1024, 1024, WALL)
    for x in range(0, 1024, 128):
        rect(x, 0, 60, 790, WALL2)
    # floor checker, perspective rows
    rect(0, 790, 1024, 234, FLOOR1)
    rows = [(790, 838), (838, 892), (892, 956), (956, 1024)]
    for ri, (y0, y1) in enumerate(rows):
        wcell = 128 + ri*22
        for ci in range(-1, 10):
            if (ci + ri) % 2 == 0:
                x = ci*wcell - ri*40
                poly([(x,y0),(x+wcell,y0),(x+wcell+26,y1),(x+26,y1)], FLOOR2)
    line(0, 790, 1024, 790, 7, INK)

    # window with moon (night heist)
    orrect(56, 56, 252, 308, 18, NIGHT, 7)
    circ(238, 140, 42, MOON); circ(222, 128, 36, NIGHT)
    for sx, sy, sr in ((110,110,7),(150,190,6),(95,260,6),(262,250,7),(200,300,5),(130,320,5)):
        sparkle(sx, sy, sr, WHITE)
    line(182, 56, 182, 364, 10, INK); line(56, 210, 308, 210, 10, INK)
    # curtains
    opoly([(56,56),(128,56),(104,240),(72,330),(56,330)], RED, 5)
    opoly([(308,56),(236,56),(260,240),(292,330),(308,330)], RED, 5)
    for i in range(3):
        arc(84+i*16, 120, 10, 90, -1.2, 1.2, 5, C("#b83a32"))
        arc(282-i*16, 120, 10, 90, 1.9, 4.3, 5, C("#b83a32"))

    # wall clock near midnight (hands only, no numerals) + one pan
    ocirc(478, 118, 58, WHITE, 7)
    for a in range(12):
        ang = a * math.pi / 6
        circ(478 + 44*math.cos(ang), 118 + 44*math.sin(ang), 4, INK)
    line(478, 118, 478, 78, 9, INK); line(478, 118, 502, 102, 9, INK)
    circ(478, 118, 8, RED)
    line(900, 70, 900, 100, 7, INK)
    ocirc(900, 142, 42, RED, 6); circ(900, 142, 27, C("#e8e2d4")); circ(890, 132, 8, WHITE)

    # ---- counter (right) ----
    # cabinet body
    orrect(566, 506, 458, 356, 10, CAB, 7)
    for dx in (596, 756):
        orrect(dx, 540, 132, 132, 12, CABD, 5)
        orrect(dx, 700, 132, 132, 12, CABD, 5)
        circ(dx+112, 606, 9, GOLD); circ(dx+112, 766, 9, GOLD)
    orrect(912, 540, 92, 292, 12, CABD, 5)
    circ(932, 686, 9, GOLD)
    # counter top
    orrect(540, 462, 484, 52, 14, TOP, 7)
    rect(540, 500, 484, 8, C("#e8d5b5"))

    # donut stack + striped snack bag on counter (kept clear of the actors)
    for dy, col in ((446, PINK), (420, BLUE)):
        oellipse(592, dy, 42, 20, C("#e8b06a"), 5)
        oellipse(592, dy-6, 40, 17, col, 0)
        oellipse(592, dy-6, 13, 7, TOP, 3)
    opoly([(946,462),(1006,462),(998,352),(954,352)], PURPLE, 5)
    for i in range(3):
        line(958+i*16, 360, 962+i*16, 454, 8, GOLD)

    # ---- cookie jar (the prize) ----
    # cookies inside first
    cookie(838, 428, 34, 0.4); cookie(902, 436, 36, 1.2); cookie(870, 388, 34, 2.0)
    cookie(824, 372, 28, 0.9); cookie(916, 380, 28, 0.2)
    # glass body overlay
    rrect(796, 300, 156, 164, 26, GLASS, alpha=105)
    # outline jar
    arc(874, 326, 78, 26, math.pi, 2*math.pi, 9, INK)
    line(796, 326, 796, 438, 9, INK); line(952, 326, 952, 438, 9, INK)
    arc(874, 438, 78, 26, 0, math.pi, 9, INK)
    oellipse(874, 300, 82, 24, GLASS, 6)
    oellipse(874, 300, 60, 15, C("#9fd4dc"), 4)
    line(822, 340, 822, 420, 12, WHITE, alpha=150)
    # lid flipped open, hanging off the jar rim; cookie escaping
    oellipse(788, 282, 46, 16, RED, 5, rot=0.7)
    circ(772, 268, 11, GOLD)
    cookie(972, 440, 26, 0.7)

    # ---- dog tail (behind body), wagging ----
    arc(196, 760, 120, 130, 2.6, 4.4, 46, INK)
    arc(196, 760, 120, 130, 2.6, 4.4, 34, DOG)
    for a in (2.9, 3.4, 3.9):
        pass
    arc(176, 712, 132, 152, 2.9, 3.9, 8, INK)
    arc(146, 738, 132, 152, 3.0, 3.8, 8, INK)

    # ---- dog body: sitting up, chest out with pride ----
    oellipse(368, 682, 196, 218, DOG, 8)
    oellipse(392, 716, 128, 162, CREAM, 0)
    # hind legs / big feet
    oellipse(232, 884, 104, 52, DOG, 7, rot=0.25)
    oellipse(520, 888, 104, 52, DOG, 7, rot=-0.2)
    for fx in (196, 238, 486, 528):
        arc(fx, 884, 20, 30, -1.4, 1.4, 6, INK)
    ocirc(214, 862, 26, PINK, 4); ocirc(516, 866, 26, PINK, 4)
    # spots
    ellipse(262, 640, 52, 74, DOGD, rot=0.4)
    ellipse(508, 780, 40, 56, DOGD, rot=-0.3)

    # raised front legs: dog proudly boosts the raccoon, paws under its feet
    oline(486, 606, 636, 500, 64, DOG, 7)
    oline(452, 664, 700, 528, 60, DOG, 7)
    # big cream paws cupped as a platform, clearly above the counter top
    oellipse(652, 486, 66, 36, CREAM, 6, rot=-0.1)
    oellipse(724, 496, 62, 34, CREAM, 6, rot=0.1)
    for tx in (620, 652, 684, 700, 730, 758):
        arc(tx, 480, 13, 18, -1.5, 1.5, 5, INK)

    # ---- dog head: huge, dopey, proud ----
    # ears behind head
    oellipse(196, 392, 62, 138, EAR, 7, rot=0.35)
    oellipse(536, 386, 62, 138, EAR, 7, rot=-0.35)
    ellipse(202, 400, 34, 96, C("#a06a35"), rot=0.35)
    ellipse(530, 394, 34, 96, C("#a06a35"), rot=-0.35)
    oellipse(366, 372, 196, 178, DOG, 8)
    ellipse(262, 300, 62, 52, DOGD, rot=-0.4)   # head spot
    # muzzle
    oellipse(392, 452, 118, 82, CREAM, 6)
    # open grin + tongue
    oellipse(400, 486, 74, 46, C("#7a3b2e"), 5)
    oellipse(414, 516, 40, 34, TONGUE, 5, rot=0.15)
    line(414, 492, 418, 536, 6, C("#d96a8c"))
    # teeth
    opoly([(352,452),(386,452),(380,482),(358,482)], WHITE, 3)
    opoly([(428,452),(458,452),(452,480),(434,480)], WHITE, 3)
    # nose
    oellipse(392, 418, 46, 34, NOSE, 5)
    ellipse(376, 406, 16, 10, WHITE, rot=-0.4)
    # eyes: looking up-right at raccoon, delighted
    oellipse(292, 344, 40, 48, WHITE, 6)
    oellipse(452, 344, 40, 48, WHITE, 6)
    circ(308, 326, 19, INK); circ(468, 326, 19, INK)
    circ(315, 318, 7, WHITE); circ(475, 318, 7, WHITE)
    # raised brows
    arc(292, 300, 44, 30, math.pi*1.15, math.pi*1.85, 11, INK)
    arc(452, 300, 44, 30, math.pi*1.15, math.pi*1.85, 11, INK)
    # blush
    ellipse(238, 430, 34, 20, PINK, alpha=170)
    ellipse(516, 430, 34, 20, PINK, alpha=170)
    # guard cap, tilted, star badge (no words)
    arc(362, 252, 118, 66, math.pi, 2*math.pi, 74, INK)
    arc(362, 252, 118, 66, math.pi, 2*math.pi, 60, BLUE)
    opoly([(238,252),(470,214),(492,268),(262,306)], BLUE, 6)
    opoly([(452,222),(586,252),(580,286),(470,268)], C("#2f5b96"), 6)
    star(356, 256, 26, GOLD)
    # collar + star tag
    arc(372, 536, 132, 62, 0.25, math.pi-0.25, 34, INK)
    arc(372, 536, 132, 62, 0.25, math.pi-0.25, 24, RED)
    star(372, 612, 30, GOLD)

    # ---- raccoon standing on dog's paws, raiding jar ----
    # striped tail curling behind
    arc(612, 330, 92, 110, 1.9, 4.6, 52, INK)
    arc(612, 330, 92, 110, 1.9, 4.6, 40, RAC)
    for a in (2.4, 3.0, 3.6, 4.2):
        tx = 612 + 92*math.cos(a); ty = 330 + 110*math.sin(a)
        circ(tx, ty, 21, RACD)
    # legs on paws
    oline(656, 414, 652, 466, 34, RAC, 6)
    oline(706, 414, 712, 466, 34, RAC, 6)
    oellipse(648, 472, 30, 17, RACD, 5)
    oellipse(716, 472, 30, 17, RACD, 5)
    # body
    oellipse(682, 348, 82, 96, RAC, 7, rot=-0.12)
    oellipse(692, 374, 50, 64, C("#e6eaee"), 0, rot=-0.12)
    # left arm dangling an overflowing sack low, clear of the dog's face
    oline(624, 336, 566, 470, 36, RAC, 6)
    ocirc(562, 478, 24, RACD, 5)
    # sack
    opoly([(512,508),(606,508),(626,606),(590,668),(528,668),(492,606)], SACK, 7)
    oellipse(559, 510, 50, 19, SACKD, 5)
    cookie(526, 492, 29, 0.3); cookie(578, 486, 30, 1.4); cookie(552, 464, 27, 2.2)
    arc(559, 592, 32, 38, 0.3, math.pi-0.3, 7, SACKD)
    # right arm reaching into jar holding a cookie
    oline(740, 318, 842, 292, 36, RAC, 6)
    cookie(862, 282, 34, 0.8)
    ocirc(838, 294, 23, RACD, 5)
    for fx, fy in ((852,272),(866,262),(880,272)):
        circ(fx, fy, 9, RACD)
    # head with mask
    # ears
    opoly([(624,196),(640,128),(692,168)], RAC, 6)
    opoly([(726,160),(776,116),(788,188)], RAC, 6)
    opoly([(640,182),(650,146),(678,168)], PINK, 3)
    opoly([(740,158),(766,134),(772,172)], PINK, 3)
    oellipse(706, 226, 92, 82, RAC, 7)
    oellipse(712, 262, 56, 42, C("#e6eaee"), 0)
    # mask band
    ellipse(706, 218, 94, 40, MASK, rot=-0.06)
    # eyes in mask, sly + pleased, looking at jar
    oellipse(668, 214, 22, 26, WHITE, 4)
    oellipse(742, 210, 22, 26, WHITE, 4)
    circ(678, 208, 11, INK); circ(752, 204, 11, INK)
    circ(682, 203, 4, WHITE); circ(756, 199, 4, WHITE)
    # delighted raised brows
    arc(668, 192, 30, 20, math.pi*1.1, math.pi*1.9, 10, INK)
    arc(742, 188, 30, 20, math.pi*1.1, math.pi*1.9, 10, INK)
    # nose + smug grin with tooth
    oellipse(714, 252, 20, 14, NOSE, 4)
    arc(714, 262, 40, 26, 0.15, math.pi-0.5, 8, INK)
    opoly([(730,278),(752,272),(746,296),(734,294)], WHITE, 3)
    ellipse(640, 262, 22, 13, PINK, alpha=170)
    ellipse(784, 254, 22, 13, PINK, alpha=170)

    # ---- accents: sparkles, hearts, crumbs, motion ----
    for sx, sy, sr in ((792,238,26),(958,238,22),(884,196,18),(596,196,20),(540,300,16)):
        sparkle(sx, sy, sr)
    heart(150, 520, 26); heart(556, 150, 20, PINK)
    for cx, cy, cr in ((700,452,7),(762,448,6),(648,456,6)):
        circ(cx, cy, cr, COOKIE)
    # paw prints on floor leading away
    for hx, hy in ((120,930),(210,962),(880,940),(950,976)):
        ellipse(hx, hy, 20, 15, C("#c97e4e"))
        for dx in (-20, 0, 20):
            circ(hx+dx, hy-22, 8, C("#c97e4e"))
    # dog proud sparkle near cap
    sparkle(520, 180, 24); sparkle(196, 196, 18)

def save(path):
    # box downsample 2x -> 1024
    out = bytearray(1024*1024*3)
    for y in range(1024):
        r0 = (2*y)*W*3; r1 = (2*y+1)*W*3; o = y*1024*3
        for x in range(1024):
            i0 = r0 + 6*x; i1 = r1 + 6*x; j = o + 3*x
            out[j]   = (px[i0]+px[i0+3]+px[i1]+px[i1+3]) >> 2
            out[j+1] = (px[i0+1]+px[i0+4]+px[i1+1]+px[i1+4]) >> 2
            out[j+2] = (px[i0+2]+px[i0+5]+px[i1+2]+px[i1+5]) >> 2
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        raw += out[y*1024*3:(y+1)*1024*3]
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag+data) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

if __name__ == "__main__":
    draw()
    n = save("/output/entry.png")
    print("wrote /output/entry.png", n, "bytes")
