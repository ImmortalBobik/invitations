"""Draws the floral backgrounds for the ready-made templates as watercolour-style SVG
and renders them to JPG at 1800 x 2532 px.

    python tools/backgrounds.py            # all designs
    python tools/backgrounds.py boho       # one design

Needs Python 3.10+ and, for the JPGs, `pip install playwright pillow` plus Chrome or Edge.
Every plant is built from many generated parts (pleats, fibres, petals); the seeds are fixed,
so running it again gives the same pictures. The card text is drawn by the app, so every
design keeps the middle of the card (see SAFE) free of drawing.
"""
import math
import os
import random
import sys

W, H = 1200, 1688          # design units; rendered at 1.5x
SCALE = 1.5
PAPER = '#fdfcf9'
TAU = math.tau
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# Where the app draws text (design units). Nothing may be drawn inside these.
SAFE = [(165, 525, 1045, 1200), (165, 1200, 770, 1440)]


# ---------- colour and geometry helpers ----------
def hx(c):
    c = c.lstrip('#')
    return [int(c[i:i + 2], 16) for i in (0, 2, 4)]


def rgb(v):
    return '#' + ''.join(f'{max(0, min(255, round(x))):02x}' for x in v)


def mix(a, b, t):
    A, B = hx(a), hx(b)
    return rgb([A[i] + (B[i] - A[i]) * t for i in range(3)])


def shade(c, k):
    """k > 0 lightens toward white, k < 0 darkens toward a warm umber."""
    return mix(c, '#ffffff', k) if k >= 0 else mix(c, '#3a2418', -k)


def f(v):
    return f'{v:.1f}'


def rad(deg):
    return deg * math.pi / 180


def polar(cx, cy, r, a):
    return (cx + r * math.cos(a), cy + r * math.sin(a))


def path_poly(pts):
    return 'M' + ' L'.join(f'{f(x)} {f(y)}' for x, y in pts) + 'Z'


def path_smooth(pts, closed=True):
    """Catmull-Rom spline through the points, as cubic Beziers."""
    n = len(pts)
    if n < 3:
        return path_poly(pts)

    def P(i):
        return pts[i % n] if closed else pts[max(0, min(n - 1, i))]

    out = [f'M{f(pts[0][0])} {f(pts[0][1])}']
    for i in range(n if closed else n - 1):
        p0, p1, p2, p3 = P(i - 1), P(i), P(i + 1), P(i + 2)
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        out.append(f'C{f(c1[0])} {f(c1[1])} {f(c2[0])} {f(c2[1])} {f(p2[0])} {f(p2[1])}')
    return ''.join(out) + ('Z' if closed else '')


def taper(pts, w0, w1):
    """Outline of a stroke along pts whose width goes from w0 to w1."""
    n = len(pts)
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        l = math.hypot(tx, ty) or 1
        nx, ny = -ty / l, tx / l
        w = (w0 + (w1 - w0) * i / (n - 1)) / 2
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    return left + right[::-1]


class Curve:
    """Quadratic curve from p0 to p1, bowed sideways by `bow` x length, optionally wavy."""

    def __init__(self, p0, p1, bow=0.0, wave=0.0, phase=0.0):
        self.p0, self.p1 = p0, p1
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        self.L = math.hypot(dx, dy) or 1
        nx, ny = -dy / self.L, dx / self.L
        self.c = ((p0[0] + p1[0]) / 2 + nx * bow * self.L, (p0[1] + p1[1]) / 2 + ny * bow * self.L)
        self.wave, self.phase = wave, phase

    def at(self, t):
        a, b, c = self.p0, self.c, self.p1
        x = (1 - t) ** 2 * a[0] + 2 * (1 - t) * t * b[0] + t * t * c[0]
        y = (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * b[1] + t * t * c[1]
        tx = 2 * (1 - t) * (b[0] - a[0]) + 2 * t * (c[0] - b[0])
        ty = 2 * (1 - t) * (b[1] - a[1]) + 2 * t * (c[1] - b[1])
        l = math.hypot(tx, ty) or 1
        tx, ty = tx / l, ty / l
        nx, ny = -ty, tx
        if self.wave:
            w = self.wave * self.L * math.sin(t * TAU + self.phase) * t
            x, y = x + nx * w, y + ny * w
        return x, y, tx, ty, nx, ny


# ---------- document ----------
FILTERS = '''
<filter id="paper" x="0" y="0" width="100%" height="100%">
  <feTurbulence type="fractalNoise" baseFrequency="0.8" numOctaves="3" seed="5"/>
  <feColorMatrix type="matrix" values="0 0 0 0 0.55  0 0 0 0 0.5  0 0 0 0 0.45  0 0 0 0.1 -0.025"/>
</filter>
''' + ''.join(f'''
<filter id="wc{name}" x="-8%" y="-8%" width="116%" height="116%" color-interpolation-filters="sRGB">
  <feTurbulence type="fractalNoise" baseFrequency="{freq}" numOctaves="4" seed="{seed}" result="warp"/>
  <feDisplacementMap in="SourceGraphic" in2="warp" scale="{disp}" xChannelSelector="R" yChannelSelector="G" result="shape"/>
  <feMorphology in="shape" operator="erode" radius="{rim}" result="inner"/>
  <feComposite in="shape" in2="inner" operator="out" result="rim"/>
  <feColorMatrix in="rim" type="matrix" values="0.8 0 0 0 0  0 0.76 0 0 0  0 0 0.76 0 0  0 0 0 0.55 0" result="rimDark"/>
  <feColorMatrix in="shape" type="matrix" values="0.86 0 0 0 0  0 0.83 0 0 0  0 0 0.82 0 0  0 0 0 1 0" result="darker"/>
  <feColorMatrix in="shape" type="matrix" values="0.7 0 0 0 0.3  0 0.7 0 0 0.3  0 0 0.7 0 0.3  0 0 0 1 0" result="lighter"/>
  <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="1" seed="{seed + 4}" result="grain"/>
  <feColorMatrix in="grain" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1.6 -0.75" result="grainMask"/>
  <feComposite in="darker" in2="grainMask" operator="in" result="granules"/>
  <feTurbulence type="fractalNoise" baseFrequency="{freq * 0.6:.4f}" numOctaves="2" seed="{seed + 9}" result="blot"/>
  <feColorMatrix in="blot" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1.8 -0.62" result="blotMask"/>
  <feComposite in="darker" in2="blotMask" operator="in" result="blots"/>
  <feColorMatrix in="blot" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -1.8 0.62" result="bloomMask"/>
  <feComposite in="lighter" in2="bloomMask" operator="in" result="blooms"/>
  <feMerge><feMergeNode in="shape"/><feMergeNode in="blots"/><feMergeNode in="blooms"/><feMergeNode in="granules"/><feMergeNode in="rimDark"/></feMerge>
</filter>''' for name, freq, disp, rim, seed in [('L', 0.02, 7, 1.6, 3), ('M', 0.03, 4.5, 1.2, 13), ('S', 0.05, 2.5, 0.8, 23)])


class Doc:
    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.defs = []
        self.out = []
        self.n = 0
        self.blurs = {}

    def id(self, p):
        self.n += 1
        return f'{p}{self.n}'

    def radial(self, cx, cy, r, stops):
        i = self.id('r')
        s = ''.join(f'<stop offset="{o:.3f}" stop-color="{c}"/>' for o, c in stops)
        self.defs.append(f'<radialGradient id="{i}" gradientUnits="userSpaceOnUse" cx="{f(cx)}" cy="{f(cy)}" r="{f(r)}">{s}</radialGradient>')
        return f'url(#{i})'

    def linear(self, p0, p1, stops):
        i = self.id('l')
        s = ''.join(f'<stop offset="{o:.3f}" stop-color="{c}"/>' for o, c in stops)
        self.defs.append(f'<linearGradient id="{i}" gradientUnits="userSpaceOnUse" x1="{f(p0[0])}" y1="{f(p0[1])}" x2="{f(p1[0])}" y2="{f(p1[1])}">{s}</linearGradient>')
        return f'url(#{i})'

    def blur(self, std):
        key = round(std, 1)
        if key not in self.blurs:
            i = self.id('b')
            self.defs.append(f'<filter id="{i}" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="{key}"/></filter>')
            self.blurs[key] = i
        return f'url(#{self.blurs[key]})'

    def add(self, *parts):
        self.out.extend(parts)

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
                f'<defs>{FILTERS}{"".join(self.defs)}</defs>'
                f'<rect width="{W}" height="{H}" fill="{PAPER}"/><rect width="{W}" height="{H}" filter="url(#paper)"/>'
                + ''.join(self.out) + '</svg>')


# ---------- plants ----------
def palm_fan(d, cx, cy, R, a0, a1, n, base, tip, join=0.3, ragged=0.16, stem=None, filt='L', gap=0.0, op=1.0, blade=2.6):
    """Dried fan palm: pleated segments radiating from (cx, cy) between angles a0..a1 (degrees).
    `blade` > 1 keeps each segment wide for longer before it narrows to the point."""
    rng = d.rng
    A0, A1 = rad(a0), rad(a1)
    da = (A1 - A0) / n
    mid = mix(base, tip, 0.5)
    light = d.radial(cx, cy, R, [(0, shade(base, -0.1)), (join, shade(base, 0.08)), (0.72, mid), (1, tip)])
    dark = d.radial(cx, cy, R, [(0, shade(base, -0.4)), (join, shade(base, -0.26)), (0.72, shade(mid, -0.24)), (1, shade(tip, -0.18))])
    rib = shade(base, -0.5)
    g = [f'<g filter="url(#wc{filt})" opacity="{op}">']
    if stem:
        sx, sy = stem
        pts = [(cx + (sx - cx) * t + math.sin(t * math.pi) * 6, cy + (sy - cy) * t) for t in [k / 10 for k in range(11)]]
        g.append(f'<path d="{path_smooth(taper(pts, R * 0.045, R * 0.03))}" fill="{shade(base, -0.28)}"/>')
    ribs = []
    for i in range(n):
        a = A0 + da * (i + 0.5)
        L = R * (1 - ragged * rng.random()) * (0.9 + 0.1 * math.sin(math.pi * (i + 0.5) / n))
        bend = rng.uniform(-0.35, 0.35) * da
        rj = R * join * rng.uniform(0.88, 1.12)
        hw = da / 2 * (1 - gap)
        edgeL, edgeR, fold = [], [], []
        for k in range(10):
            t = k / 9
            r = rj + (L - rj) * t
            s = t ** blade
            fold.append(polar(cx, cy, r, a + bend * s))
            edgeL.append(polar(cx, cy, r, (a - hw) + (hw + bend) * s))
            edgeR.append(polar(cx, cy, r, (a + hw) - (hw - bend) * s))
        p0 = polar(cx, cy, R * 0.02, a)
        o = rng.uniform(0.86, 1)
        g.append(f'<path d="{path_poly([p0] + edgeL + fold[-2::-1])}" fill="{light}" fill-opacity="{o:.2f}"/>')
        g.append(f'<path d="{path_poly([p0] + fold + edgeR[-2::-1])}" fill="{dark}" fill-opacity="{o:.2f}"/>')
        ribs.append('M' + ' L'.join(f'{f(x)} {f(y)}' for x, y in [p0] + fold))
    g.append(f'<path d="{"".join(ribs)}" fill="none" stroke="{rib}" stroke-width="{0.5 + R * 0.003:.2f}" stroke-opacity="0.4"/>')
    g.append('</g>')
    d.add(*g)


def spear(d, p0, p1, width, base, tip, bow=0.05, lines=None, density=60, filt='M', wave=0.0, op=1.0, slant=0.07):
    """Long pointed leaf; with `lines` it gets the fine parallel stripes of a dried palm spear."""
    rng = d.rng
    C = Curve(p0, p1, bow, wave)

    def w(t):
        return width / 2 * (math.sin(math.pi * min(max(t, 0), 1)) ** 0.7) * (1.15 - 0.3 * t)

    left, right, midl = [], [], []
    for k in range(41):
        t = k / 40
        x, y, tx, ty, nx, ny = C.at(t)
        left.append((x + nx * w(t), y + ny * w(t)))
        right.append((x - nx * w(t), y - ny * w(t)))
        midl.append((x, y))
    grad = d.linear(p0, p1, [(0, shade(base, -0.12)), (0.5, base), (1, tip)])
    g = [f'<g filter="url(#wc{filt})" opacity="{op}">', f'<path d="{path_smooth(left + right[::-1])}" fill="{grad}"/>']
    if lines:
        strokes = []
        for side in (1, -1):
            for j in range(density):
                t = 0.03 + 0.9 * j / density + rng.uniform(-0.003, 0.003)
                t2 = min(0.995, t + slant)
                x, y, *_ = C.at(t)
                x2, y2, tx2, ty2, nx2, ny2 = C.at(t2)
                ww = w(t2) * 0.97
                ex, ey = x2 + nx2 * side * ww, y2 + ny2 * side * ww
                qx, qy = (x + ex) / 2 - tx2 * ww * 0.15, (y + ey) / 2 - ty2 * ww * 0.15
                strokes.append(f'M{f(x)} {f(y)}Q{f(qx)} {f(qy)} {f(ex)} {f(ey)}')
        g.append(f'<path d="{"".join(strokes)}" fill="none" stroke="{lines}" stroke-width="0.75" stroke-opacity="0.55" stroke-linecap="round"/>')
    g.append(f'<path d="{path_smooth(midl, False)}" fill="none" stroke="{shade(base, -0.35)}" stroke-width="1.1" stroke-opacity="0.5"/>')
    g.append('</g>')
    d.add(*g)


def pampas(d, p0, p1, width, cols, n=1400, bow=0.08, stalk=0.25, stalk_col='#c3aa86', haze=0.42, wave=0.0, op=1.0):
    """Pampas plume from p0 (base) to p1 (tip): soft blurred body plus fine, wavy fibres
    that start inside the plume (not on the stem), so it reads as fluff rather than a feather."""
    rng = d.rng
    C = Curve(p0, p1, bow, wave, rng.uniform(0, TAU))
    a_, b_ = 0.35, 0.6
    tm = a_ / (a_ + b_)
    norm = tm ** a_ * (1 - tm) ** b_

    def env(t):
        t = min(max(t, 1e-3), 1 - 1e-3)
        return width * t ** a_ * (1 - t) ** b_ / norm

    g = [f'<g opacity="{op}">']
    if stalk:
        pts = [C.at(-stalk + (stalk + 0.3) * k / 12)[:2] for k in range(13)]
        g.append(f'<path d="{path_smooth(taper(pts, 3.2, 1.6))}" fill="{stalk_col}" filter="url(#wcS)"/>')
    if haze:
        for scale_, op_, col in [(0.8, haze * 0.7, cols[0]), (0.45, haze, shade(cols[1], -0.08))]:
            L, Rr = [], []
            for k in range(31):
                t = k / 30
                x, y, tx, ty, nx, ny = C.at(t)
                e = env(t) * scale_
                L.append((x + nx * e, y + ny * e))
                Rr.append((x - nx * e, y - ny * e))
            g.append(f'<path d="{path_smooth(L + Rr[::-1])}" fill="{col}" opacity="{op_:.2f}" filter="{d.blur(width * 0.16)}"/>')
    g.append('<g fill="none" stroke-linecap="round">')
    for k in range(n):
        t = rng.random() ** 0.8
        x, y, tx, ty, nx, ny = C.at(t)
        side = 1 if rng.random() < 0.5 else -1
        e = env(t)
        start = e * rng.uniform(-0.15, 0.45) * side
        x, y = x + nx * start, y + ny * start
        lat = e * rng.uniform(0.15, 0.85)
        phi = rad(rng.uniform(10, 62))
        along = min(lat / math.tan(phi), width * 1.4)
        ex, ey = x + tx * along + nx * side * lat, y + ty * along + ny * side * lat
        wob = rng.uniform(-0.3, 0.3) * lat
        q1x, q1y = x + tx * along * 0.3 + nx * (side * lat * 0.45 + wob), y + ty * along * 0.3 + ny * (side * lat * 0.45 + wob)
        q2x, q2y = x + tx * along * 0.7 + nx * (side * lat * 0.85 - wob), y + ty * along * 0.7 + ny * (side * lat * 0.85 - wob)
        c = rng.choice(cols)
        if abs(start) + lat < e * 0.5:
            c = shade(c, -0.14)
        elif rng.random() < 0.2:
            c = shade(c, 0.3)
        g.append(f'<path d="M{f(x)} {f(y)}C{f(q1x)} {f(q1y)} {f(q2x)} {f(q2y)} {f(ex)} {f(ey)}" stroke="{c}" '
                 f'stroke-width="{rng.uniform(0.45, 1.15):.2f}" stroke-opacity="{rng.uniform(0.22, 0.62):.2f}"/>')
    g.append('</g></g>')
    d.add(*g)


def rose(d, cx, cy, R, pal, rot=0, squash=1.0, filt='M'):
    """Cupped garden rose seen from the front and a little above: a skirt of outer petals,
    a back wall, a dark cup with ruffled inner petals, and front petals with rolled lips."""
    rng = d.rng
    deep, mid, light, edge = pal
    line = shade(mid, -0.38)
    g = [f'<g transform="translate({f(cx)} {f(cy)}) rotate({f(rot)}) scale(1 {squash:.3f})">', f'<g filter="url(#wc{filt})">']

    def ring(n, ox, oy, r1, r0, a_from, a_to, grad, shadow):
        span = a_to - a_from
        off = rng.uniform(-0.25, 0.25)
        for j in range(n):
            a = a_from + span * (j + 0.5 + off) / n
            hw = span / n / 2 * rng.uniform(1.25, 1.5)
            rr = r1 * rng.uniform(0.9, 1.04)
            P = lambda r, ang: polar(ox, oy, r, ang)
            pts = [P(r0, a - hw * 0.45), P(rr * 0.78, a - hw * 0.98), P(rr * 0.97, a - hw * 0.6), P(rr, a - hw * 0.2),
                   P(rr * 0.95, a + rng.uniform(-0.06, 0.06)), P(rr, a + hw * 0.2), P(rr * 0.97, a + hw * 0.6),
                   P(rr * 0.78, a + hw * 0.98), P(r0, a + hw * 0.45)]
            dp = path_smooth(pts)
            if shadow:
                g.append(f'<path d="{dp}" fill="{deep}" opacity="0.3" transform="translate(0 {f(R * 0.03)}) scale(1.05)" filter="{d.blur(R * 0.04)}"/>')
            g.append(f'<path d="{dp}" fill="{grad}"/>')
            g.append(f'<path d="{dp}" fill="none" stroke="{line}" stroke-width="{0.4 + R * 0.007:.2f}" stroke-opacity="0.3"/>')
            c1, c2, c3 = P(r0 * 1.6, a), P(rr * 0.5, a + hw * 0.15), P(rr * 0.82, a + rng.uniform(-0.1, 0.1) * hw)
            g.append(f'<path d="M{f(c1[0])} {f(c1[1])}Q{f(c2[0])} {f(c2[1])} {f(c3[0])} {f(c3[1])}" fill="none" stroke="{line}" stroke-width="0.8" stroke-opacity="0.22"/>')

    def smile(x0, y0, a, sag, n=12):
        return [(x0 - a + 2 * a * i / n, y0 + 4 * sag * (i / n) * (1 - i / n)) for i in range(n + 1)]

    ring(7, 0, 0, R, 0.15 * R, 0, TAU, d.radial(0, -0.1 * R, R * 1.02, [(0, deep), (0.3, shade(mid, -0.18)), (0.62, mid), (0.86, light), (1, edge)]), False)
    ring(5, 0, -0.16 * R, 0.72 * R, 0.1 * R, rad(-175), rad(-5), d.radial(0, -0.16 * R, 0.74 * R, [(0, deep), (0.42, shade(mid, -0.2)), (0.8, light), (1, edge)]), True)
    cup = d.radial(0, -0.14 * R, 0.44 * R, [(0, shade(deep, -0.2)), (0.6, deep), (1, shade(mid, -0.2))])
    g.append(f'<ellipse cx="0" cy="{f(-0.14 * R)}" rx="{f(0.44 * R)}" ry="{f(0.29 * R)}" fill="{cup}"/>')
    # ruffled inner petals, back to front: uneven, tilted, filling most of the cup
    for k in range(5):
        u = k / 4
        y0 = (-0.34 + 0.25 * u + rng.uniform(-0.025, 0.025)) * R
        a = (0.14 + 0.2 * u) * R * rng.uniform(0.85, 1.15)
        sag = (0.09 + 0.06 * u) * R * rng.uniform(0.85, 1.15)
        x0 = rng.uniform(-0.12, 0.12) * R
        skew = rng.uniform(-0.5, 0.5)
        low = [(x, y + skew * (x - x0) / a * sag * 0.7) for x, y in smile(x0, y0, a, sag)]
        high = [(x, y + skew * (x - x0) / a * sag * 0.7) for x, y in smile(x0, y0, a * 0.8, sag * 0.12)]
        grad = d.linear((0, y0), (0, y0 + sag), [(0, shade(mid, -0.15)), (0.7, light), (1, edge)])
        g.append(f'<g transform="rotate({f(rng.uniform(-16, 16))} {f(x0)} {f(y0)})">')
        g.append(f'<path d="{path_smooth(low, False)}" fill="none" stroke="{shade(deep, -0.2)}" stroke-width="{f(R * 0.06)}" stroke-opacity="0.4" '
                 f'transform="translate(0 {f(R * 0.04)})" filter="{d.blur(R * 0.025)}"/>')
        g.append(f'<path d="{path_smooth(low + high[::-1])}" fill="{grad}"/>')
        g.append(f'<path d="{path_smooth(low, False)}" fill="none" stroke="{edge}" stroke-width="{f(R * 0.016)}" stroke-opacity="0.75"/></g>')
    # front petals with rolled lips, overlapping from the sides
    fronts = [(-0.2, -0.05, 0.4, 0.55, -14), (0.21, -0.02, 0.42, 0.58, 13), (rng.uniform(-0.05, 0.05), 0.12, 0.6, 0.72, rng.uniform(-6, 6))]
    for x0, y0, a, bottom, tilt in fronts:
        x0, y0, a, bottom = x0 * R, y0 * R, a * R * rng.uniform(0.93, 1.07), bottom * R
        sag = 0.12 * R
        top = smile(x0, y0, a, sag)
        under = [(x0 + a * math.cos(th), y0 + bottom * math.sin(th)) for th in [math.pi * i / 12 for i in range(1, 12)]]
        grad = d.linear((0, y0), (0, y0 + bottom), [(0, edge), (0.14, light), (0.55, mid), (1, light)])
        g.append(f'<g transform="rotate({f(tilt)} {f(x0)} {f(y0)})">')
        g.append(f'<path d="{path_smooth(top, False)}" fill="none" stroke="{deep}" stroke-width="{f(R * 0.06)}" stroke-opacity="0.3" '
                 f'transform="translate(0 {f(-R * 0.03)})" filter="{d.blur(R * 0.03)}"/>')
        g.append(f'<path d="{path_smooth(top + under)}" fill="{grad}"/>')
        g.append(f'<path d="{path_smooth(top, False)}" fill="none" stroke="{shade(mid, -0.25)}" stroke-width="{f(R * 0.05)}" stroke-opacity="0.22" '
                 f'transform="translate(0 {f(R * 0.045)})" filter="{d.blur(R * 0.022)}"/>')
        g.append(f'<path d="{path_smooth(top, False)}" fill="none" stroke="{edge}" stroke-width="{f(R * 0.024)}" stroke-opacity="0.9"/>')
        g.append(f'<path d="{path_smooth(top + under)}" fill="none" stroke="{line}" stroke-width="{0.4 + R * 0.007:.2f}" stroke-opacity="0.3"/></g>')
    g.append('</g></g>')
    d.add(*g)


def orchid(d, cx, cy, R, rot=0, lip='#d9978a', filt='S'):
    """White orchid-like flower with soft grey-pink shading so it reads on white paper."""
    rng = d.rng
    g = [f'<g transform="translate({f(cx)} {f(cy)}) rotate({f(rot)})" filter="url(#wc{filt})">']
    shadow = '#eadfd8'
    for ang, lf, wf in [(-90, 1.0, 0.36), (150, 0.95, 0.34), (30, 0.95, 0.34), (-18, 0.92, 0.8), (198, 0.92, 0.8)]:
        a = rad(ang + rng.uniform(-6, 6))
        L = R * lf
        side_a, side_b = [], []
        for k in range(13):
            t = k / 12
            wd = L * wf / 2 * math.sin(math.pi * t) ** 0.65
            x, y = math.cos(a) * L * t, math.sin(a) * L * t
            nx, ny = -math.sin(a), math.cos(a)
            side_a.append((x + nx * wd, y + ny * wd))
            side_b.append((x - nx * wd, y - ny * wd))
        grad = d.radial(0, 0, L, [(0, '#f1e3dc'), (0.45, '#fbf6f2'), (1, '#fffefc')])
        g.append(f'<path d="{path_smooth(side_a + side_b[::-1])}" fill="{grad}" stroke="{shadow}" stroke-width="1.6"/>')
    lp = [polar(0, 0, R * r, rad(a)) for r, a in [(0.1, -70), (0.34, -30), (0.42, 20), (0.3, 70), (0.42, 160), (0.34, 210), (0.1, 250)]]
    g.append(f'<path d="{path_smooth(lp)}" fill="{lip}" opacity="0.85"/>')
    g.append(f'<ellipse cx="0" cy="{f(-R * 0.06)}" rx="{f(R * 0.07)}" ry="{f(R * 0.1)}" fill="#fffaf5" stroke="{shadow}" stroke-width="1"/>')
    for _ in range(6):
        x, y = rng.uniform(-R * 0.16, R * 0.16), rng.uniform(R * 0.05, R * 0.28)
        g.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(R * 0.018)}" fill="{shade(lip, -0.35)}" opacity="0.7"/>')
    g.append('</g>')
    d.add(*g)


def coral(d, x, y, ang, length, width, depth, col, filt='M', wav=0.6, op=1.0):
    """Dried coral fern: fleshy wavy fingers that fork once or twice, lighter toward the tips."""
    parts = []

    def branch(x, y, ang, length, width, depth, col):
        rng = d.rng
        steps = 18
        pts = []
        a = rad(ang)
        px, py = x, y
        st = length / steps
        curv = rng.uniform(-0.03, 0.03)
        ph = rng.uniform(0, TAU)
        for i in range(steps + 1):
            pts.append((px, py))
            a += curv + wav * math.sin(ph + i * 0.8) * 0.1
            px += math.cos(a) * st
            py += math.sin(a) * st
        outline = taper(pts, width, width * 0.25)
        grad = d.linear(pts[0], pts[-1], [(0, shade(col, -0.12)), (0.6, col), (1, shade(col, 0.22))])
        parts.append(f'<path d="{path_smooth(outline)}" fill="{grad}"/>')
        parts.append(f'<path d="{path_smooth(pts, False)}" fill="none" stroke="{shade(col, -0.3)}" stroke-width="{f(width * 0.12)}" stroke-opacity="0.3"/>')
        if depth > 0:
            for k in range(rng.randint(1, 2)):
                i = rng.randint(steps // 3, steps - 4)
                ax = math.atan2(pts[i + 1][1] - pts[i][1], pts[i + 1][0] - pts[i][0])
                side = 1 if (k + rng.randint(0, 1)) % 2 == 0 else -1
                na = ax + side * rng.uniform(0.35, 0.7)
                branch(pts[i][0], pts[i][1], math.degrees(na), length * rng.uniform(0.38, 0.55) * (1 - i / steps * 0.3),
                       width * 0.68, depth - 1, shade(col, 0.06))

    branch(x, y, ang, length, width, depth, col)
    d.add(f'<g filter="url(#wc{filt})" opacity="{op}">', *parts, '</g>')


def leaf_path(x, y, ang, l, w):
    ca, sa = math.cos(ang), math.sin(ang)
    tx, ty = x + ca * l, y + sa * l
    mx, my = x + ca * l * 0.45, y + sa * l * 0.45
    nx, ny = -sa, ca
    return (f'M{f(x)} {f(y)}Q{f(mx + nx * w * 1.3)} {f(my + ny * w * 1.3)} {f(tx)} {f(ty)}'
            f'Q{f(mx - nx * w * 1.3)} {f(my - ny * w * 1.3)} {f(x)} {f(y)}Z'), (tx, ty)


def sprig(d, p0, p1, n, leaf_len, leaf_w, cols, bow=0.1, stem_col='#a99a76', angle=38, filt='S', op=1.0):
    """Stem with alternating narrow leaves (dried ruscus / willow)."""
    rng = d.rng
    C = Curve(p0, p1, bow)
    pts = [C.at(k / 14)[:2] for k in range(15)]
    g = [f'<g filter="url(#wc{filt})" opacity="{op}">', f'<path d="{path_smooth(taper(pts, 2.6, 0.9))}" fill="{stem_col}"/>']
    for k in range(n):
        t = 0.1 + 0.88 * k / max(1, n - 1)
        side = 1 if k % 2 else -1
        x, y, tx, ty, nx, ny = C.at(t)
        a = math.atan2(ty, tx) + side * rad(angle + rng.uniform(-10, 10))
        l = leaf_len * (1 - 0.35 * t) * rng.uniform(0.85, 1.1)
        dp, tip = leaf_path(x, y, a, l, leaf_w * (1 - 0.3 * t))
        c = rng.choice(cols)
        g.append(f'<path d="{dp}" fill="{d.linear((x, y), tip, [(0, shade(c, -0.15)), (1, shade(c, 0.12))])}"/>')
        g.append(f'<path d="M{f(x)} {f(y)}L{f(tip[0])} {f(tip[1])}" stroke="{shade(c, -0.4)}" stroke-width="0.7" stroke-opacity="0.45"/>')
    x, y, tx, ty, *_ = C.at(1)
    dp, tip = leaf_path(x, y, math.atan2(ty, tx), leaf_len * 0.6, leaf_w * 0.7)
    g.append(f'<path d="{dp}" fill="{cols[0]}"/>')
    g.append('</g>')
    d.add(*g)


def eucalyptus(d, p0, p1, pairs, r, cols, bow=0.12, stem_col='#9a8f78', filt='S', op=1.0):
    """Silver-dollar eucalyptus: round leaves in pairs, shrinking toward the tip."""
    rng = d.rng
    C = Curve(p0, p1, bow)
    pts = [C.at(k / 14)[:2] for k in range(15)]
    g = [f'<g filter="url(#wc{filt})" opacity="{op}">', f'<path d="{path_smooth(taper(pts, 2.8, 1.0))}" fill="{stem_col}"/>']
    for k in range(pairs):
        t = 0.06 + 0.92 * k / max(1, pairs - 1)
        x, y, tx, ty, nx, ny = C.at(t)
        rr = r * (1 - 0.45 * t) * rng.uniform(0.85, 1.12)
        for side in (1, -1):
            # leaves flop toward the tip and overlap the stem a little, each at its own angle
            lean = rng.uniform(0.1, 0.55)
            dist = rr * rng.uniform(0.62, 0.85)
            ox = x + nx * side * dist + tx * rr * lean
            oy = y + ny * side * dist + ty * rr * lean
            c = rng.choice(cols)
            grad = d.radial(ox - rr * 0.35, oy - rr * 0.3, rr * 1.6, [(0, shade(c, 0.25)), (0.55, c), (1, shade(c, -0.22))])
            rot = math.degrees(math.atan2(ny * side, nx * side)) + rng.uniform(-30, 30)
            g.append(f'<ellipse cx="{f(ox)}" cy="{f(oy)}" rx="{f(rr)}" ry="{f(rr * rng.uniform(0.72, 0.9))}" transform="rotate({f(rot)} {f(ox)} {f(oy)})" '
                     f'fill="{grad}" stroke="{shade(c, -0.3)}" stroke-width="0.8" stroke-opacity="0.35"/>')
            g.append(f'<path d="M{f(x)} {f(y)}Q{f((x + ox) / 2 + tx * rr * 0.2)} {f((y + oy) / 2 + ty * rr * 0.2)} {f(ox + (ox - x) * 0.55)} {f(oy + (oy - y) * 0.55)}" '
                     f'fill="none" stroke="{shade(c, -0.35)}" stroke-width="0.7" stroke-opacity="0.35"/>')
    g.append('</g>')
    d.add(*g)


def bunny(d, base, ang, stem_len, head_len, head_w, col='#efe6d3', line='#cdbb98'):
    """Bunny-tail grass: thin stem with a fuzzy oval head."""
    rng = d.rng
    a = rad(ang)
    ca, sa = math.cos(a), math.sin(a)
    hx_, hy_ = base[0] + ca * (stem_len + head_len / 2), base[1] + sa * (stem_len + head_len / 2)
    sx, sy = base[0] + ca * stem_len, base[1] + sa * stem_len
    g = [f'<path d="M{f(base[0])} {f(base[1])}Q{f((base[0] + sx) / 2 + sa * 6)} {f((base[1] + sy) / 2 - ca * 6)} {f(sx)} {f(sy)}" '
         f'fill="none" stroke="#bda57e" stroke-width="1.5"/>',
         f'<ellipse cx="{f(hx_)}" cy="{f(hy_)}" rx="{f(head_len / 2)}" ry="{f(head_w / 2)}" transform="rotate({f(ang)} {f(hx_)} {f(hy_)})" fill="{col}" opacity="0.9"/>']
    strokes = []
    for _ in range(80):
        th = rng.uniform(0, TAU)
        u = rng.uniform(0.2, 0.9)
        px, py = math.cos(th) * head_len / 2 * u, math.sin(th) * head_w / 2 * u
        qx, qy = math.cos(th) * (head_len / 2 + 3), math.sin(th) * (head_w / 2 + 3)
        def tr(x, y):
            return hx_ + x * ca - y * sa, hy_ + x * sa + y * ca
        (x1, y1), (x2, y2) = tr(px, py), tr(qx, qy)
        strokes.append(f'M{f(x1)} {f(y1)}L{f(x2)} {f(y2)}')
    g.append(f'<path d="{"".join(strokes)}" stroke="{line}" stroke-width="0.6" stroke-opacity="0.55" fill="none"/>')
    d.add('<g filter="url(#wcS)">', *g, '</g>')


# ---------- palettes ----------
TERRACOTTA = ('#8a3a25', '#cc7651', '#eeac88', '#f9dcc8')
BLUSH = ('#b0605f', '#e4a19b', '#f4cbc4', '#fde9e4')
CREAMROSE = ('#c49a72', '#ecd8bf', '#f8eee2', '#fffaf3')
PINK_PAMPAS = ['#e4b8a6', '#d6a28f', '#eecbbd', '#dca995']
BEIGE_PAMPAS = ['#d3bf9b', '#c4aa80', '#e2d2b5', '#bba077']
SAGE = '#9aa67c'
SAGE_DARK = '#73804f'
CREAM = '#eee3c9'
TAN = '#d8bf98'
DUSTY = '#cf9f92'
CORAL = '#df977d'
EUCA = ['#a9b7a2', '#94a690', '#bcc6b3']


# ---------- designs ----------
def boho(d):
    """Close to the original card: bouquet in the top-left corner, another in the bottom-right."""
    # top-left, back to front
    pampas(d, (470, 175), (1000, 95), 92, PINK_PAMPAS, n=1800, bow=-0.06)
    pampas(d, (400, 110), (860, -25), 70, PINK_PAMPAS, n=1200, bow=-0.05, stalk=0.15)
    pampas(d, (95, 470), (45, 960), 74, PINK_PAMPAS, n=1600, bow=0.08)
    spear(d, (330, 215), (760, 95), 118, DUSTY, '#e6c3b8', bow=-0.06, lines=shade(DUSTY, -0.25), density=85)
    for p1, wdt in [((640, 20), 44), ((585, 150), 40), ((520, -10), 38), ((470, 235), 34)]:
        spear(d, (270, 190), p1, wdt, CREAM, '#f4ecdb', bow=-0.04, lines=shade(CREAM, -0.18), density=30, filt='S')
    palm_fan(d, 55, 330, 235, 48, 112, 12, SAGE_DARK, SAGE, join=0.25, stem=(-20, 360))
    palm_fan(d, 105, 185, 300, 8, 128, 16, '#e0d0ae', '#f3ead6', join=0.3, stem=(30, 140))
    for i, (bx, by, a) in enumerate([(250, 160, -30), (280, 175, -12), (230, 150, -48)]):
        bunny(d, (bx, by), a, 70 + i * 15, 46, 20)
    orchid(d, 345, 95, 72, rot=8)
    orchid(d, 305, 190, 56, rot=-20)
    orchid(d, 430, 35, 50, rot=30)
    rose(d, 128, 92, 112, TERRACOTTA, rot=10, squash=0.9)
    rose(d, -5, 175, 62, TERRACOTTA, rot=-20, squash=0.85)

    # bottom-right
    spear(d, (1215, 1700), (1150, 1320), 175, TAN, '#ead9bd', bow=0.04, lines=shade(TAN, -0.22), density=70)
    pampas(d, (930, 1600), (440, 1545), 68, BEIGE_PAMPAS, n=1600, bow=0.05)
    pampas(d, (980, 1580), (850, 1330), 62, BEIGE_PAMPAS, n=1200, bow=-0.08)
    for ang, ln in [(-118, 330), (-98, 360), (-80, 340), (-62, 300), (-140, 230)]:
        coral(d, 1060, 1640, ang + d.rng.uniform(-4, 4), ln, 20, 1, CORAL, wav=1.0)
    palm_fan(d, 705, 1705, 235, -172, -96, 13, SAGE_DARK, SAGE, join=0.25)
    pampas(d, (760, 1675), (480, 1690), 40, PINK_PAMPAS, n=600, bow=0.05, stalk=0.1)
    rose(d, 1012, 1628, 88, BLUSH, rot=-15, squash=0.9)
    rose(d, 1140, 1585, 78, BLUSH, rot=25, squash=0.88)
    rose(d, 905, 1690, 58, BLUSH, rot=5, squash=0.85)


def mirror(d):
    """Top-right and bottom-left bouquets; blush roses and dried leaves."""
    pampas(d, (760, 170), (200, 80), 90, PINK_PAMPAS, n=900, bow=0.06)
    pampas(d, (1110, 470), (1150, 960), 70, BEIGE_PAMPAS, n=750, bow=-0.06)
    spear(d, (880, 220), (470, 120), 110, TAN, '#efe1c8', bow=0.06, lines=shade(TAN, -0.25), density=80)
    sprig(d, (980, 200), (640, 330), 12, 70, 13, [SAGE, '#b5bd95', '#8f9a6c'], bow=0.08)
    palm_fan(d, 1150, 320, 240, 68, 135, 15, SAGE_DARK, SAGE, join=0.25, stem=(1220, 360))
    palm_fan(d, 1090, 175, 300, 52, 172, 24, '#ead5c3', '#f6e9dd', join=0.28, stem=(1170, 140))
    for i, (bx, by, a) in enumerate([(940, 165, -150), (915, 180, -168), (965, 150, -132)]):
        bunny(d, (bx, by), a, 70 + i * 15, 46, 20)
    orchid(d, 860, 95, 70, rot=-8)
    rose(d, 1065, 90, 110, BLUSH, rot=-10, squash=0.9)
    rose(d, 1195, 185, 64, TERRACOTTA, rot=20, squash=0.85)
    rose(d, 930, 40, 58, BLUSH, rot=40, squash=0.85)

    pampas(d, (300, 1610), (790, 1560), 64, PINK_PAMPAS, n=800, bow=-0.05)
    pampas(d, (80, 1560), (60, 1100), 66, BEIGE_PAMPAS, n=700, bow=0.06)
    spear(d, (-15, 1700), (60, 1330), 160, DUSTY, '#ead0c6', bow=-0.05, lines=shade(DUSTY, -0.25), density=70)
    for ang, ln in [(-86, 250), (-98, 330), (-112, 290), (-70, 165), (-55, 140)]:
        coral(d, 140, 1672, ang + d.rng.uniform(-3, 3), ln, 18, 1, CORAL, wav=1.0)
    palm_fan(d, 480, 1705, 230, -84, -8, 16, SAGE_DARK, SAGE, join=0.25)
    sprig(d, (330, 1690), (600, 1500), 10, 60, 12, [TAN, '#e3cfa9', '#c9ad80'], bow=-0.1)
    rose(d, 175, 1625, 92, TERRACOTTA, rot=15, squash=0.9)
    rose(d, 55, 1590, 74, BLUSH, rot=-25, squash=0.88)
    rose(d, 305, 1690, 56, BLUSH, rot=5, squash=0.85)


def garland(d):
    """A full garland across the top and a small spray at the bottom centre."""
    pampas(d, (520, 150), (-40, 220), 84, PINK_PAMPAS, n=850, bow=-0.05)
    pampas(d, (680, 150), (1240, 220), 84, PINK_PAMPAS, n=850, bow=0.05)
    spear(d, (560, 170), (240, 330), 92, DUSTY, '#ead0c6', bow=0.05, lines=shade(DUSTY, -0.25), density=70)
    spear(d, (640, 170), (960, 330), 92, TAN, '#efe1c8', bow=-0.05, lines=shade(TAN, -0.25), density=70)
    palm_fan(d, 470, 130, 230, 100, 210, 17, SAGE_DARK, SAGE, join=0.25)
    palm_fan(d, 730, 130, 230, -30, 80, 17, SAGE_DARK, SAGE, join=0.25)
    palm_fan(d, 600, 70, 290, 10, 170, 26, '#e4d6b8', '#f3ead6', join=0.26)
    sprig(d, (520, 90), (150, 40), 12, 64, 12, [TAN, '#e3cfa9', '#c9ad80'], bow=0.06)
    sprig(d, (680, 90), (1050, 40), 12, 64, 12, [TAN, '#e3cfa9', '#c9ad80'], bow=-0.06)
    for bx, by, a in [(520, 160, 160), (680, 160, 20), (540, 175, 140), (660, 175, 40)]:
        bunny(d, (bx, by), a, 60, 42, 18)
    orchid(d, 470, 120, 62, rot=-15)
    orchid(d, 735, 120, 62, rot=15)
    rose(d, 600, 105, 116, TERRACOTTA, rot=0, squash=0.9)
    rose(d, 470, 40, 70, BLUSH, rot=-20, squash=0.85)
    rose(d, 735, 40, 70, BLUSH, rot=20, squash=0.85)

    pampas(d, (560, 1625), (230, 1560), 52, BEIGE_PAMPAS, n=550, bow=0.06, stalk=0.1)
    pampas(d, (640, 1625), (970, 1560), 52, BEIGE_PAMPAS, n=550, bow=-0.06, stalk=0.1)
    sprig(d, (590, 1640), (360, 1610), 9, 44, 9, [SAGE, '#b5bd95'], bow=0.08)
    sprig(d, (610, 1640), (840, 1610), 9, 44, 9, [SAGE, '#b5bd95'], bow=-0.08)
    rose(d, 600, 1630, 56, BLUSH, rot=0, squash=0.88)
    orchid(d, 530, 1655, 36, rot=-30)
    orchid(d, 672, 1655, 36, rot=30)


def eucalyptus_design(d):
    """Cooler variant: eucalyptus, cream roses and sage, corners like the original."""
    pampas(d, (470, 170), (990, 95), 86, BEIGE_PAMPAS, n=850, bow=-0.06)
    pampas(d, (90, 470), (45, 940), 70, BEIGE_PAMPAS, n=750, bow=0.08)
    eucalyptus(d, (230, 170), (720, 250), 8, 38, EUCA, bow=-0.08)
    eucalyptus(d, (200, 220), (400, 450), 6, 32, EUCA, bow=0.1)
    eucalyptus(d, (120, 250), (40, 640), 7, 32, EUCA, bow=-0.08)
    palm_fan(d, 110, 170, 280, 5, 120, 22, SAGE_DARK, '#b9c29d', join=0.27, stem=(30, 130))
    sprig(d, (300, 120), (640, 30), 11, 60, 11, [SAGE, '#b5bd95'], bow=-0.05)
    orchid(d, 330, 95, 66, rot=10)
    rose(d, 130, 90, 112, CREAMROSE, rot=10, squash=0.9)
    rose(d, 260, 50, 62, BLUSH, rot=30, squash=0.85)
    rose(d, 0, 200, 60, CREAMROSE, rot=-20, squash=0.85)

    pampas(d, (930, 1600), (450, 1545), 64, BEIGE_PAMPAS, n=800, bow=0.05)
    eucalyptus(d, (1100, 1650), (930, 1270), 8, 36, EUCA, bow=0.1)
    eucalyptus(d, (1060, 1640), (720, 1520), 7, 32, EUCA, bow=-0.08)
    palm_fan(d, 1190, 1700, 260, -175, -88, 20, SAGE_DARK, '#b9c29d', join=0.26)
    sprig(d, (1000, 1690), (1180, 1300), 11, 56, 11, [TAN, '#e3cfa9'], bow=0.06)
    rose(d, 1030, 1625, 92, CREAMROSE, rot=-15, squash=0.9)
    rose(d, 1150, 1570, 70, BLUSH, rot=25, squash=0.88)
    orchid(d, 900, 1650, 50, rot=-30)


DESIGNS = {
    'boho': (boho, 11),
    'mirror': (mirror, 22),
    'garland': (garland, 33),
    'eucalyptus': (eucalyptus_design, 44),
}


def build(name):
    fn, seed = DESIGNS[name]
    d = Doc(seed)
    fn(d)
    return d.svg()


def main():
    names = sys.argv[1:] or list(DESIGNS)
    out_dir = os.path.join(HERE, 'out')
    os.makedirs(out_dir, exist_ok=True)
    svgs = []
    for name in names:
        path = os.path.join(out_dir, f'{name}.svg')
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(build(name))
        svgs.append((name, path))
        print('svg', path, os.path.getsize(path) // 1024, 'KB')
    render(svgs)
    make_thumbs()


def make_thumbs():
    """Small previews for the design picker in the catalogue (every background in templates/)."""
    from PIL import Image

    src = os.path.join(ROOT, 'templates')
    dst = os.path.join(src, 'thumbs')
    os.makedirs(dst, exist_ok=True)
    for name in sorted(os.listdir(src)):
        if name.endswith('.jpg'):
            im = Image.open(os.path.join(src, name)).convert('RGB')
            im.resize((240, round(240 * im.height / im.width)), Image.LANCZOS).save(os.path.join(dst, name), quality=86, optimize=True)


def render(svgs):
    from io import BytesIO
    from pathlib import Path

    from PIL import Image
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = None
        for channel in ('chrome', 'msedge', None):
            try:
                browser = p.chromium.launch(channel=channel) if channel else p.chromium.launch()
                break
            except Exception:
                continue
        page = browser.new_page(viewport={'width': W, 'height': H}, device_scale_factor=SCALE)
        for name, path in svgs:
            page.goto(Path(path).as_uri())
            page.wait_for_timeout(300)
            png = page.screenshot(type='png')
            im = Image.open(BytesIO(png)).convert('RGB')
            out = os.path.join(ROOT, 'templates', f'{name}.jpg')
            im.save(out, quality=92, optimize=True, progressive=True)
            print('jpg', out, im.size, os.path.getsize(out) // 1024, 'KB', '| text area:', check_safe(im))
        browser.close()


def check_safe(im):
    """Share of pixels inside the text area that the app would count as drawing (same test as render.js)."""
    px = im.load()
    paper = hx(PAPER)
    worst = 0.0
    for x0, y0, x1, y1 in SAFE:
        ink = total = 0
        for y in range(int(y0 * SCALE), int(y1 * SCALE), 3):
            for x in range(int(x0 * SCALE), int(x1 * SCALE), 3):
                r, g, b = px[x, y]
                total += 1
                ink += (r - paper[0]) ** 2 + (g - paper[1]) ** 2 + (b - paper[2]) ** 2 > 34 ** 2
        worst = max(worst, ink / total)
    return 'clear' if worst == 0 else f'{worst:.3%} drawn - move something'


if __name__ == '__main__':
    main()
