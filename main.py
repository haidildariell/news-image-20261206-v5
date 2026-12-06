# THE WORLD IN ONE DAY - one-image front page for Sunday 6 December 2026.
# Pure standard library: own PNG writer, own TTF rasterizer, procedural art.
import base64
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from font_data import FONT_BOLD_B64, FONT_REG_B64

W = 1024
H = 1024

NAVY = (16, 32, 64)
NAVY2 = (24, 48, 92)
CREAM = (246, 240, 224)
PAPER = (250, 246, 235)
RED = (178, 34, 44)
GOLD = (206, 158, 44)
INK = (24, 24, 28)
GREY = (96, 96, 104)
LGREY = (214, 208, 192)
GREEN = (30, 128, 66)
AMBER = (196, 128, 16)
SKY = (120, 168, 208)
SEA = (38, 84, 128)
SAND = (222, 198, 148)

CANVAS = bytearray(W * H * 3)


def px(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        CANVAS[i] = c[0]
        CANVAS[i + 1] = c[1]
        CANVAS[i + 2] = c[2]


def rect(x, y, w, h, c):
    for yy in range(y, y + h):
        if 0 <= yy < H:
            base = (yy * W) * 3
            for xx in range(x, x + w):
                if 0 <= xx < W:
                    i = base + xx * 3
                    CANVAS[i] = c[0]
                    CANVAS[i + 1] = c[1]
                    CANVAS[i + 2] = c[2]


def hline(x, y, w, c, t=1):
    rect(x, y, w, t, c)


def vline(x, y, h, c, t=1):
    rect(x, y, t, h, c)


def line(x0, y0, x1, y1, c, t=1):
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    while True:
        rect(x0 - t // 2, y0 - t // 2, t, t, c)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def disc(cx, cy, r, c):
    for yy in range(cy - r, cy + r + 1):
        d = yy - cy
        span = int((r * r - d * d) ** 0.5)
        rect(cx - span, yy, span * 2 + 1, 1, c)


def ring(cx, cy, r, c, t=2):
    for yy in range(cy - r - t, cy + r + t + 1):
        for xx in range(cx - r - t, cx + r + t + 1):
            d2 = (xx - cx) ** 2 + (yy - cy) ** 2
            if (r - t) ** 2 <= d2 <= (r + t) ** 2:
                px(xx, yy, c)


def poly(points, c):
    ys = [p[1] for p in points]
    y0, y1 = max(0, min(ys)), min(H - 1, max(ys))
    n = len(points)
    for yy in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            xa, ya = points[i]
            xb, yb = points[(i + 1) % n]
            if (ya <= yy < yb) or (yb <= yy < ya):
                xs.append(xa + (yy - ya) * (xb - xa) / (yb - ya))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            rect(int(xs[i]), yy, int(xs[i + 1]) - int(xs[i]) + 1, 1, c)


def save_png(path):
    raw = bytearray()
    for yy in range(H):
        raw.append(0)
        raw += CANVAS[yy * W * 3:(yy + 1) * W * 3]

    def chunk(tag, data):
        out = struct.pack('>I', len(data)) + tag + data
        return out + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b'\x89PNG\r\n\x1a\n'
    png += chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
    png += chunk(b'IDAT', zlib.compress(bytes(raw), 6))
    png += chunk(b'IEND', b'')
    with open(path, 'wb') as fh:
        fh.write(png)
    return len(png)


# ---------------- TTF parsing and glyph rasterization ----------------

def _u16(b, o):
    return (b[o] << 8) | b[o + 1]


def _i16(b, o):
    v = _u16(b, o)
    return v - 65536 if v >= 32768 else v


def _u32(b, o):
    return (b[o] << 24) | (b[o + 1] << 16) | (b[o + 2] << 8) | b[o + 3]


class Face:
    def __init__(self, data):
        self.d = data
        self.tables = {}
        n = _u16(data, 4)
        for i in range(n):
            off = 12 + i * 16
            tag = data[off:off + 4].decode('latin1')
            self.tables[tag] = (_u32(data, off + 8), _u32(data, off + 12))
        ho, _ = self.tables['head']
        self.upm = _u16(data, ho + 18)
        self.locfmt = _i16(data, ho + 50)
        mo, _ = self.tables['maxp']
        self.nglyphs = _u16(data, mo + 4)
        eo, _ = self.tables['hhea']
        self.nhmtx = _u16(data, eo + 34)
        self.asc = _i16(data, eo + 4)
        self.desc = _i16(data, eo + 6)
        self.cmap = self._read_cmap()
        self.loca = self._read_loca()
        self.adv = self._read_adv()

    def _read_cmap(self):
        co, _ = self.tables['cmap']
        n = _u16(self.d, co + 2)
        fmt4 = None
        for i in range(n):
            plat = _u16(self.d, co + 4 + i * 8)
            enc = _u16(self.d, co + 6 + i * 8)
            off = _u32(self.d, co + 8 + i * 8)
            if _u16(self.d, co + off) == 4 and plat in (3, 0):
                fmt4 = co + off
                if plat == 3:
                    break
        d = self.d
        o = fmt4
        segx2 = _u16(d, o + 6)
        nseg = segx2 // 2
        endo = o + 14
        starto = endo + segx2 + 2
        deltao = starto + segx2
        rangeo = deltao + segx2
        mapping = {}
        for s in range(nseg):
            endc = _u16(d, endo + s * 2)
            startc = _u16(d, starto + s * 2)
            delta = _i16(d, deltao + s * 2)
            roff = _u16(d, rangeo + s * 2)
            for cp in range(startc, min(endc, 0xFFFE) + 1):
                if roff == 0:
                    gid = (cp + delta) & 0xFFFF
                else:
                    go = rangeo + s * 2 + roff + (cp - startc) * 2
                    gid = _u16(d, go)
                    if gid:
                        gid = (gid + delta) & 0xFFFF
                if gid:
                    mapping[cp] = gid
        return mapping

    def _read_loca(self):
        lo, _ = self.tables['loca']
        out = []
        if self.locfmt == 0:
            for i in range(self.nglyphs + 1):
                out.append(_u16(self.d, lo + i * 2) * 2)
        else:
            for i in range(self.nglyphs + 1):
                out.append(_u32(self.d, lo + i * 4))
        return out

    def _read_adv(self):
        ho, _ = self.tables['hmtx']
        out = []
        last = 0
        for i in range(self.nglyphs):
            if i < self.nhmtx:
                last = _u16(self.d, ho + i * 4)
            out.append(last)
        return out

    def outline(self, gid):
        go, _ = self.tables['glyf']
        start = go + self.loca[gid]
        end = go + self.loca[gid + 1]
        if start >= end:
            return []
        d = self.d
        ncon = _i16(d, start)
        if ncon < 0:
            return self._composite(start)
        ends = []
        p = start + 10
        for i in range(ncon):
            ends.append(_u16(d, p + i * 2))
        p += ncon * 2
        ilen = _u16(d, p)
        p += 2 + ilen
        total = ends[-1] + 1 if ends else 0
        flags = []
        while len(flags) < total:
            f = d[p]
            p += 1
            flags.append(f)
            if f & 8:
                rep = d[p]
                p += 1
                flags.extend([f] * rep)
        xs = []
        x = 0
        for f in flags:
            if f & 2:
                v = d[p]
                p += 1
                x += v if (f & 16) else -v
            elif not (f & 16):
                x += _i16(d, p)
                p += 2
            xs.append(x)
        ys = []
        y = 0
        for f in flags:
            if f & 4:
                v = d[p]
                p += 1
                y += v if (f & 32) else -v
            elif not (f & 32):
                y += _i16(d, p)
                p += 2
            ys.append(y)
        contours = []
        prev = 0
        for e in ends:
            pts = [(xs[i], ys[i], bool(flags[i] & 1)) for i in range(prev, e + 1)]
            contours.append(pts)
            prev = e + 1
        return contours

    def _composite(self, start):
        d = self.d
        p = start + 10
        contours = []
        while True:
            fl = _u16(d, p)
            gid = _u16(d, p + 2)
            p += 4
            if fl & 1:
                dx = _i16(d, p)
                dy = _i16(d, p + 2)
                p += 4
            else:
                dx = _i16(d, p)
                dy = _i16(d, p + 1) if False else 0
                p += 2
            if fl & 8:
                p += 2
            elif fl & 64:
                p += 4
            elif fl & 128:
                p += 8
            for con in self.outline(gid):
                contours.append([(x + dx, y + dy, on) for (x, y, on) in con])
            if not (fl & 32):
                break
        return contours


def _flatten(contours, scale, ox, oy):
    polys = []
    for pts in contours:
        if not pts:
            continue
        seq = []
        n = len(pts)
        start = None
        cur = None
        i = 0
        first = pts[0]
        if first[2]:
            start = (first[0], first[1])
            cur = start
            i = 1
        elif n > 1 and pts[-1][2]:
            start = (pts[-1][0], pts[-1][1])
            cur = start
        else:
            start = ((first[0] + pts[-1][0]) / 2.0, (first[1] + pts[-1][1]) / 2.0)
            cur = start
        seq.append((ox + start[0] * scale, oy - start[1] * scale))
        guard = 0
        while guard < n + 2:
            guard += 1
            p = pts[i % n]
            nxt = pts[(i + 1) % n]
            if p[2]:
                seq.append((ox + p[0] * scale, oy - p[1] * scale))
                cur = (p[0], p[1])
                i += 1
                if i >= n:
                    break
            else:
                endp = nxt if nxt[2] else ((p[0] + nxt[0]) / 2.0, (p[1] + nxt[1]) / 2.0)
                for s in range(1, 7):
                    t = s / 6.0
                    bx = (1 - t) ** 2 * cur[0] + 2 * (1 - t) * t * p[0] + t * t * endp[0]
                    by = (1 - t) ** 2 * cur[1] + 2 * (1 - t) * t * p[1] + t * t * endp[1]
                    seq.append((ox + bx * scale, oy - by * scale))
                cur = endp
                i += 1
                if nxt[2]:
                    i += 1
                if i >= n + (0 if nxt[2] else 1):
                    break
        if len(seq) > 2:
            polys.append(seq)
    return polys


_GLYPH_CACHE = {}


def glyph_bitmap(face, cp, size):
    key = (id(face), cp, size)
    hit = _GLYPH_CACHE.get(key)
    if hit is not None:
        return hit
    gid = face.cmap.get(cp, 0)
    scale = size / face.upm
    adv = face.adv[gid] * scale if gid else size * 0.5
    if gid == 0 or cp == 32:
        out = (max(1, int(adv + 0.5)), 0, 0, 0, None)
        _GLYPH_CACHE[key] = out
        return out
    ss = 2
    big = size * ss
    bscale = big / face.upm
    contours = face.outline(gid)
    polys = _flatten(contours, bscale, 2, face.asc * bscale + 2)
    gh = int((face.asc - face.desc) * bscale) + 4
    gw = int(adv * ss) + 4
    cov = bytearray(gw * gh)
    for seq in polys:
        ys = [q[1] for q in seq]
        ylo = max(0, int(min(ys)))
        yhi = min(gh - 1, int(max(ys)) + 1)
        m = len(seq)
        for yy in range(ylo, yhi + 1):
            cen = yy + 0.5
            nodes = []
            for i in range(m):
                xa, ya = seq[i]
                xb, yb = seq[(i + 1) % m]
                if (ya <= cen < yb) or (yb <= cen < ya):
                    nodes.append((xa + (cen - ya) * (xb - xa) / (yb - ya), 1 if yb > ya else -1))
            nodes.sort()
            wind = 0
            for j in range(len(nodes) - 1):
                wind += nodes[j][1]
                if wind != 0:
                    xa = int(nodes[j][0])
                    xb = int(nodes[j + 1][0])
                    for xx in range(max(0, xa), min(gw, xb + 1)):
                        cov[yy * gw + xx] = 255
    small_w = max(1, gw // ss)
    small_h = max(1, gh // ss)
    small = bytearray(small_w * small_h)
    for yy in range(small_h):
        for xx in range(small_w):
            tot = 0
            for dy in range(ss):
                for dx in range(ss):
                    tot += cov[(yy * ss + dy) * gw + xx * ss + dx]
            small[yy * small_w + xx] = tot // (ss * ss)
    out = (int(adv + 0.5), small_w, small_h, int(face.asc * scale) + 1, bytes(small))
    _GLYPH_CACHE[key] = out
    return out


FACES = {}


def get_face(bold):
    if bold not in FACES:
        raw = FONT_BOLD_B64 if bold else FONT_REG_B64
        FACES[bold] = Face(base64.b64decode(raw))
    return FACES[bold]


def text_w(s, size, bold=False):
    face = get_face(bold)
    scale = size / face.upm
    tot = 0
    for ch in s:
        gid = face.cmap.get(ord(ch), 0)
        tot += face.adv[gid] * scale if gid else size * 0.5
    return int(tot + 0.5)


def draw_text(x, y, s, size, color, bold=False):
    face = get_face(bold)
    cx = x
    for ch in s:
        adv, gw, gh, ascpx, bmp = glyph_bitmap(face, ord(ch), size)
        if bmp is not None:
            top = y - ascpx
            for yy in range(gh):
                py = top + yy
                if 0 <= py < H:
                    row = bmp[yy * gw:(yy + 1) * gw]
                    base = (py * W) * 3
                    for xx in range(gw):
                        a = row[xx]
                        if a:
                            px_ = cx + xx
                            if 0 <= px_ < W:
                                i = base + px_ * 3
                                if a == 255:
                                    CANVAS[i] = color[0]
                                    CANVAS[i + 1] = color[1]
                                    CANVAS[i + 2] = color[2]
                                else:
                                    ia = 255 - a
                                    CANVAS[i] = (color[0] * a + CANVAS[i] * ia) // 255
                                    CANVAS[i + 1] = (color[1] * a + CANVAS[i + 1] * ia) // 255
                                    CANVAS[i + 2] = (color[2] * a + CANVAS[i + 2] * ia) // 255
        cx += adv
    return cx


def wrap(s, size, maxw, bold=False):
    words = s.split()
    lines = []
    cur = ''
    for w_ in words:
        trial = (cur + ' ' + w_).strip()
        if text_w(trial, size, bold) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


# ---------------- story data (verified from web, 5-6 Dec 2026) ----------------
# status: C = CONFIRMED, R = REPORTED
CARDS = [
    (1, 'TANKERS ABLAZE IN HORMUZ', 'IRGC says 5 oil tankers caught fire in the strait', 'R', 'hormuz'),
    (2, 'TANKER HIT OFF FUJAIRAH', 'Desh Viraat struck by projectile, UKMTO confirms', 'C', 'ship'),
    (3, 'KYIV STRUCK IN DAYLIGHT', 'Russian strikes kill 15 in two days; embassies hit', 'C', 'blast'),
    (4, 'FORT HOOD GUNMAN EXECUTED', 'Firing squad: first US military execution since 1961', 'C', 'gavel'),
    (5, 'GAMBIA COUNTS ITS VOTES', 'Barrow leads partial count with 49.04 percent', 'R', 'ballot'),
    (6, 'MINE ATTACK IN BALOCHISTAN', '5 dead at Reko Diq copper-gold mine, hostages held', 'R', 'mine'),
    (7, 'TUNNEL FIRE IN FUJIAN', 'At least 17 dead in highway tunnel blaze', 'R', 'tunnel'),
    (8, 'F1 FINALE IN ABU DHABI', 'Antonelli champion on 427; Hadjar takes pole', 'R', 'f1'),
    (9, 'SYRIA AWAITS ISRAELI DEAL', 'Al-Sharaa reaffirms 1974 accord, wants withdrawal', 'C', 'flag'),
    (10, 'BEIRUT ROADS BLOCKED', 'Hezbollah backers block roads for a fifth day', 'C', 'barrier'),
    (11, 'MI6 WARNS ON AI RISKS', 'Spy chief flags AI in information warfare', 'C', 'shield'),
    (12, 'GAIA MAPS 2 BILLION STARS', 'Landmark star atlas released to astronomers', 'R', 'stars'),
]

ALSO = [
    (13, 'F-16 down near Hormuz, pilot safe', 'R'),
    (14, 'Partisans claim Crimea base sabotage', 'R'),
    (15, 'CIA: Putin unlikely to talk before spring', 'C'),
    (16, 'Gambia: 1,146,474 registered voters', 'C'),
    (17, 'Machado convoy pelted in Venezuela', 'R'),
    (18, 'Saudi downs 2 drones bound for Riyadh', 'R'),
    (19, 'Houthis claim Saudi Red Sea port hit', 'R'),
    (20, 'Four foreign ministers meet in Doha', 'C'),
    (21, 'Israel: Eisenkot faces coalition deadline', 'R'),
    (22, 'IDF says two Hamas men killed in Gaza', 'R'),
    (23, 'Iran FM hints at nuclear doctrine shift', 'R'),
    (24, 'Iran signals openness to US talks', 'R'),
    (25, 'AI labs flag encryption flaws; NSA warns', 'C'),
    (26, 'Nvidia delays filing amid CEO probe', 'R'),
    (27, 'White House names new press secretary', 'R'),
    (28, 'Weak November US jobs report', 'R'),
    (29, 'Cyberattack fells Greek tax website', 'R'),
    (30, 'France to cut tourist visas for Russians', 'R'),
    (31, 'Qatar gas expansion hit by shipping woes', 'R'),
    (32, 'UK weighs smart-glasses ban in Parliament', 'R'),
    (33, 'Storm lashes California, streets underwater', 'R'),
]

TIMELINE = [
    ('03:00', 'GAMBIA COUNT'),
    ('04:50', 'HASAN WITNESS'),
    ('05:15', 'KIM IN BEIJING'),
    ('05:25', 'CRIMEA CLAIM'),
    ('05:30', 'RIYADH DRONES'),
    ('06:00', 'DOHA TALKS'),
    ('13:00', 'F1 RACE START'),
]

NUMBERS = [
    ('5', 'tankers ablaze'),
    ('15', 'dead in Kyiv'),
    ('65', 'yrs since last US mil. execution'),
    ('18.87%', 'of Gambia vote in'),
    ('2 BN', 'stars in Gaia map'),
    ('456', 'Red Bull = McLaren pts'),
]

WHY = [
    'Hormuz carries a fifth of world oil: burning tankers push crude, freight and insurance up everywhere.',
    'Kyiv strikes on embassies widen the war: Europe now debates calling them war crimes.',
    'Gambia and Abu Dhabi close the year: one presidency counted by marbles, one F1 crown already sealed.',
]

PINS = [
    (1, 560, 178), (2, 590, 196), (3, 478, 120), (4, 130, 148),
    (5, 415, 205), (6, 545, 165), (7, 700, 150), (8, 575, 205),
    (9, 505, 160), (10, 512, 168), (11, 452, 110), (12, 480, 90),
]


def chip(x, y, status):
    c = GREEN if status == 'C' else AMBER
    label = 'CONFIRMED' if status == 'C' else 'REPORTED'
    w_ = text_w(label, 9, True) + 12
    rect(x, y, w_, 14, c)
    draw_text(x + 6, y + 11, label, 9, (255, 255, 255), True)
    return w_


def num_badge(x, y, n, r=11):
    disc(x + r, y + r, r, RED)
    s = str(n)
    draw_text(x + r - text_w(s, 12, True) // 2, y + r + 4, s, 12, (255, 255, 255), True)


def icon_ship(x, y, s, flame=True):
    poly([(x, y + 18 * s // 24), (x + 34 * s // 24, y + 18 * s // 24),
          (x + 29 * s // 24, y + 24 * s // 24), (x + 5 * s // 24, y + 24 * s // 24)], INK)
    rect(x + 8 * s // 24, y + 10 * s // 24, 16 * s // 24, 8 * s // 24, GREY)
    rect(x + 22 * s // 24, y + 4 * s // 24, 4 * s // 24, 8 * s // 24, INK)
    if flame:
        poly([(x + 12 * s // 24, y - 6 * s // 24), (x + 17 * s // 24, y + 6 * s // 24),
              (x + 7 * s // 24, y + 6 * s // 24)], RED)
        poly([(x + 12 * s // 24, y - 1 * s // 24), (x + 15 * s // 24, y + 6 * s // 24),
              (x + 9 * s // 24, y + 6 * s // 24)], GOLD)


def icon_generic(x, y, kind):
    s = 24
    if kind == 'ship':
        icon_ship(x, y + 2, s, flame=False)
        disc(x + 30, y + 4, 3, RED)
    elif kind == 'blast':
        for dx, dy in ((12, 2), (20, 8), (22, 16), (16, 22), (8, 22), (2, 16), (2, 8), (6, 2)):
            line(x + 12, y + 12, x + dx, y + dy, GOLD, 2)
        disc(x + 12, y + 12, 4, RED)
    elif kind == 'gavel':
        rect(x + 4, y + 16, 18, 3, INK)
        line(x + 6, y + 6, x + 16, y + 14, GOLD, 3)
        rect(x + 14, y + 2, 7, 5, INK)
    elif kind == 'ballot':
        rect(x + 4, y + 8, 18, 12, NAVY)
        rect(x + 8, y + 2, 10, 8, CREAM)
        vline(x + 8, y + 8, 12, GOLD, 2)
        disc(x + 13, y + 6, 2, RED)
    elif kind == 'mine':
        line(x + 4, y + 20, x + 20, y + 6, INK, 3)
        rect(x + 16, y + 2, 6, 6, GOLD)
        poly([(x + 2, y + 22), (x + 22, y + 22), (x + 12, y + 14)], GREY)
    elif kind == 'tunnel':
        poly([(x + 2, y + 22), (x + 2, y + 10), (x + 12, y + 2), (x + 22, y + 10), (x + 22, y + 22)], GREY)
        poly([(x + 7, y + 22), (x + 7, y + 12), (x + 12, y + 7), (x + 17, y + 12), (x + 17, y + 22)], RED)
        disc(x + 12, y + 17, 2, GOLD)
    elif kind == 'f1':
        rect(x + 2, y + 12, 20, 5, RED)
        rect(x + 8, y + 7, 7, 5, INK)
        disc(x + 6, y + 19, 3, INK)
        disc(x + 18, y + 19, 3, INK)
        rect(x + 20, y + 5, 2, 8, INK)
    elif kind == 'flag':
        vline(x + 5, y + 2, 20, INK, 2)
        poly([(x + 7, y + 3), (x + 21, y + 6), (x + 7, y + 11)], GREEN)
        poly([(x + 7, y + 11), (x + 21, y + 14), (x + 7, y + 19)], INK)
    elif kind == 'barrier':
        rect(x + 2, y + 10, 20, 6, RED)
        rect(x + 2, y + 10, 5, 6, CREAM)
        rect(x + 12, y + 10, 5, 6, CREAM)
        rect(x + 5, y + 16, 3, 6, INK)
        rect(x + 16, y + 16, 3, 6, INK)
    elif kind == 'shield':
        poly([(x + 12, y + 2), (x + 21, y + 5), (x + 21, y + 12), (x + 12, y + 22), (x + 3, y + 12), (x + 3, y + 5)], NAVY)
        disc(x + 12, y + 11, 4, GOLD)
    elif kind == 'stars':
        for dx, dy, r in ((5, 5, 2), (14, 3, 2), (20, 9, 2), (9, 13, 2), (17, 17, 2), (4, 19, 1)):
            disc(x + dx, y + dy, r, GOLD)
        ring(x + 17, y + 17, 4, SKY, 1)
    else:
        disc(x + 12, y + 12, 8, NAVY)


def draw_hero_art(x, y, w, h):
    rect(x, y, w, h, SEA)
    for i in range(9):
        yy = y + 12 + i * 18
        hline(x + 8 + (i % 3) * 22, yy, 60, SKY, 2)
        hline(x + w - 90 - (i % 2) * 18, yy + 6, 52, SKY, 2)
    disc(x + w - 46, y + 30, 15, GOLD)
    # distant tanker silhouette
    icon_ship(x + w - 150, y + 44, 24, flame=False)
    # main tanker, large
    bx, by = x + 56, y + h - 62
    poly([(bx, by + 34), (bx + 240, by + 34), (bx + 218, by + 52), (bx + 22, by + 52)], INK)
    rect(bx + 26, by + 16, 168, 18, (60, 60, 66))
    rect(bx + 196, by + 2, 20, 32, GREY)
    rect(bx + 60, by + 22, 26, 8, RED)
    rect(bx + 100, by + 22, 26, 8, GOLD)
    rect(bx + 140, by + 22, 26, 8, GREEN)
    for fx in (bx + 44, bx + 96, bx + 150):
        poly([(fx, by - 26), (fx + 13, by + 16), (fx - 9, by + 16)], RED)
        poly([(fx + 2, by - 10), (fx + 10, by + 16), (fx - 3, by + 16)], GOLD)
        disc(fx + 2, by + 18, 3, (70, 70, 70))
    for i in range(6):
        hline(x + 16 + i * 30, y + h - 14, 20, SKY, 2)
        hline(x + w - 130 + i * 18, y + h - 20, 14, SKY, 2)


def draw_map(x, y, w, h):
    rect(x, y, w, h, (30, 58, 44))
    land = SAND
    poly([(x + 18, y + 38), (x + 78, y + 26), (x + 92, y + 52), (x + 62, y + 78), (x + 30, y + 74)], land)
    poly([(x + 66, y + 84), (x + 92, y + 82), (x + 98, y + 118), (x + 78, y + 148), (x + 66, y + 116)], land)
    poly([(x + 128, y + 30), (x + 240, y + 22), (x + 262, y + 48), (x + 210, y + 66), (x + 150, y + 58), (x + 126, y + 48)], land)
    poly([(x + 196, y + 70), (x + 238, y + 76), (x + 230, y + 112), (x + 200, y + 104)], land)
    poly([(x + 252, y + 96), (x + 300, y + 100), (x + 306, y + 140), (x + 262, y + 142)], land)
    poly([(x + 316, y + 130), (x + 356, y + 134), (x + 350, y + 162), (x + 318, y + 156)], land)
    poly([(x + 120, y + 120), (x + 168, y + 116), (x + 176, y + 140), (x + 128, y + 146)], land)
    for n, px_, py_ in PINS:
        pass
    for n, gx, gy in ((1, 0.66, 0.40), (2, 0.71, 0.56), (3, 0.33, 0.20), (4, 0.08, 0.32),
                      (5, 0.24, 0.60), (6, 0.60, 0.28), (7, 0.86, 0.30), (8, 0.68, 0.70),
                      (9, 0.45, 0.34), (10, 0.51, 0.50), (11, 0.28, 0.12), (12, 0.55, 0.10)):
        cx = x + int(gx * w)
        cy = y + int(gy * h)
        disc(cx, cy, 10, RED)
        ring(cx, cy, 10, CREAM, 2)
        s = str(n)
        draw_text(cx - text_w(s, 11, True) // 2, cy + 4, s, 11, (255, 255, 255), True)
    draw_text(x + 10, y + h - 8, 'WHERE THE 12 TOP STORIES SIT', 10, CREAM, True)


def card_frame(x, y, w, h, n, title, sub, status, kind):
    rect(x, y, w, h, PAPER)
    vline(x, y, h, NAVY, 2)
    vline(x + w - 2, y, h, NAVY, 2)
    hline(x, y, w, NAVY, 2)
    hline(x, y + h - 2, w, NAVY, 2)
    num_badge(x + 6, y + 6, n)
    icon_generic(x + w - 34, y + 8, kind)
    ty = y + 10
    for ln in wrap(title, 12, w - 78, True):
        draw_text(x + 34, ty + 11, ln, 12, INK, True)
        ty += 15
    for ln in wrap(sub, 10, w - 14)[:3]:
        draw_text(x + 8, ty + 12, ln, 10, GREY)
        ty += 13
    chip(x + 8, y + h - 20, status)


def render():
    rect(0, 0, W, H, CREAM)
    # masthead
    rect(0, 0, W, 96, NAVY)
    rect(0, 96, W, 6, RED)
    draw_text(24, 62, 'THE WORLD IN ONE DAY', 52, CREAM, True)
    draw_text(W - 24 - text_w('GLOBAL FRONT PAGE', 13, True), 40, 'GLOBAL FRONT PAGE', 13, GOLD, True)
    draw_text(W - 24 - text_w('ONE IMAGE - 33 STORIES', 13, True), 62, 'ONE IMAGE - 33 STORIES', 13, CREAM, True)
    draw_text(W - 24 - text_w('EST. 2026', 13, True), 84, 'EST. 2026', 13, SKY, True)
    # date bar
    rect(0, 102, W, 34, PAPER)
    hline(0, 134, W, NAVY, 2)
    draw_text(24, 128, 'SUNDAY 6 DECEMBER 2026', 24, NAVY, True)
    draw_text(430, 126, 'All times UTC - Compiled from wire and web reports', 12, GREY)
    draw_text(W - 24 - text_w('VOL. 1 - NO. 341', 12, True), 126, 'VOL. 1 - NO. 341', 12, RED, True)
    # hero + map row
    hx, hy, hw, hh = 16, 146, 600, 196
    rect(hx, hy, hw, hh, PAPER)
    vline(hx, hy, hh, NAVY, 2)
    vline(hx + hw - 2, hy, hh, NAVY, 2)
    hline(hx, hy, hw, NAVY, 2)
    hline(hx, hy + hh - 2, hw, NAVY, 2)
    draw_hero_art(hx + 8, hy + 8, hw - 16, 104)
    num_badge(hx + 12, hy + 118, 1)
    draw_text(hx + 42, hy + 136, 'TANKERS ABLAZE IN THE STRAIT OF HORMUZ', 17, INK, True)
    draw_text(hx + 14, hy + 158, 'IRGC says five oil tankers caught fire after explosions in the strait; a sixth ship was hit off Fujairah.', 11, GREY)
    draw_text(hx + 14, hy + 174, 'Washington has rejected similar claims before; oil markets brace for a fifth of world supply at risk.', 11, GREY)
    chip(hx + 14, hy + hh - 22, 'R')
    draw_text(hx + 130, hy + hh - 10, 'LEAD STORY - GULF SHIPPING', 10, RED, True)
    mx = 628
    rect(mx, hy, W - mx - 16, hh, PAPER)
    vline(mx, hy, hh, NAVY, 2)
    vline(W - 18, hy, hh, NAVY, 2)
    hline(mx, hy, W - mx - 16, NAVY, 2)
    hline(mx, hy + hh - 2, W - mx - 16, NAVY, 2)
    draw_map(mx + 6, hy + 6, W - mx - 28, hh - 12)
    # cards 2..12 grid: 11 cards, rows of 4 / 4 / 3
    grid = CARDS[1:]
    gx, gy = 16, 352
    cw, chh = 244, 100
    positions = []
    for i in range(4):
        positions.append((gx + i * (cw + 5), gy))
    for i in range(4):
        positions.append((gx + i * (cw + 5), gy + chh + 6))
    for i in range(3):
        positions.append((gx + i * (cw + 5), gy + 2 * (chh + 6)))
    for (n, title, sub, st, kind), (cx, cy) in zip(grid, positions):
        card_frame(cx, cy, cw, chh, n, title, sub, st, kind)
    # also-on strip 13..33
    ay = gy + 3 * (chh + 6) + 4
    rect(16, ay, W - 32, 118, NAVY2)
    draw_text(26, ay + 20, 'ALSO ON THE FRONT PAGE', 14, GOLD, True)
    draw_text(300, ay + 20, 'STORIES 13-33', 11, CREAM, True)
    colw = (W - 52) // 3
    for idx, (n, title, st) in enumerate(ALSO):
        col = idx // 7
        row = idx % 7
        x = 26 + col * colw
        y = ay + 34 + row * 12
        c = GREEN if st == 'C' else AMBER
        disc(x + 3, y - 3, 3, c)
        draw_text(x + 10, y, '%d. %s' % (n, title), 9, CREAM)
    # why it matters
    wy = ay + 118
    rect(16, wy, W - 32, 56, PAPER)
    hline(16, wy, W - 32, RED, 3)
    draw_text(26, wy + 18, 'WHY IT MATTERS', 13, RED, True)
    for i, t in enumerate(WHY):
        draw_text(26, wy + 34 + i * 11, '- ' + t, 9, INK)
    # timeline strip
    tyy = wy + 64
    rect(16, tyy, W - 32, 42, NAVY)
    draw_text(26, tyy + 17, 'TIMELINE UTC', 11, GOLD, True)
    tx = 150
    for tm, label in TIMELINE:
        draw_text(tx, tyy + 17, tm, 11, CREAM, True)
        for ln_i, ln in enumerate(wrap(label, 8, 96)):
            draw_text(tx, tyy + 30 + ln_i * 10, ln, 8, SKY)
        tx += 122
    # day in numbers + date check + legend
    by = tyy + 48
    rect(16, by, 640, H - by - 12, PAPER)
    hline(16, by, 640, NAVY, 2)
    draw_text(26, by + 20, 'DAY IN NUMBERS', 13, NAVY, True)
    for i, (num, label) in enumerate(NUMBERS):
        x = 26 + (i % 3) * 208
        y = by + 30 + (i // 3) * 40
        draw_text(x, y + 22, num, 22, RED, True)
        lab_x = x + max(78, text_w(num, 22, True) + 8)
        for ln_i, ln in enumerate(wrap(label, 9, 116)):
            draw_text(lab_x, y + 10 + ln_i * 11, ln, 9, GREY)
    lx = 668
    rect(lx, by, W - lx - 16, H - by - 12, PAPER)
    hline(lx, by, W - lx - 16, NAVY, 2)
    draw_text(lx + 10, by + 20, 'DATE CHECK', 13, NAVY, True)
    draw_text(lx + 10, by + 36, '6 Dec 2026 = SUNDAY - OK', 11, INK, True)
    draw_text(lx + 10, by + 52, 'LEGEND', 13, NAVY, True)
    chip(lx + 10, by + 60, 'C')
    chip(lx + 130, by + 60, 'R')
    draw_text(lx + 10, by + 88, 'Red badge = story number.', 9, GREY)
    draw_text(lx + 10, by + 100, 'Pins on map match badges.', 9, GREY)
    try:
        return save_png('/output/entry.png')
    except Exception:
        here = os.path.dirname(os.path.abspath(__file__))
        return save_png(os.path.join(here, 'entry.png'))


def main():
    size = render()
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        with open('/output/entry.png', 'rb') as fh:
            data = fh.read()
        with open(os.path.join(here, 'entry.png'), 'wb') as fh:
            fh.write(data)
    except Exception:
        pass
    print('entry.png bytes:', size)


if __name__ == '__main__':
    main()
