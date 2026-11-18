"""Draws the things added to the room, flat on the back wall, and photographs them as two transparent layers:

  objects.png   shelf, swag, plants (lit later, in layers.py, by the room's own light and by the added lamps)
  emit.png      the glowing tubes only: the THIS DOT LABS sign (drawn by eye from the thisdot.co header) and the wall light bar

Everything is drawn in "wall space" (2400 x 1200) and later warped onto the picture with the camera's perspective, which was
measured from the door frame: the camera looks down, so upright lines lean towards a point far below the picture.

  python3 design.py          writes design.html, objects.png, emit.png, geometry.json
"""
import json, math, os, random
import numpy as np, cv2

WS_W, WS_H = 2400, 1200          # wall-space canvas
CX, VP, Y0 = 960.0, 4800.0, 300.0  # picture centre line, height of the vanishing point of uprights, row where scale is 1

def homography():
    """wall space -> picture"""
    src = np.float32([[0, 0], [WS_W, 0], [WS_W, WS_H], [0, WS_H]])
    half = WS_W / 2
    top, bot = half * (VP - 0) / (VP - Y0), half * (VP - WS_H) / (VP - Y0)
    dst = np.float32([[CX - top, 0], [CX + top, 0], [CX + bot, WS_H], [CX - bot, WS_H]])
    return cv2.getPerspectiveTransform(src, dst)

Hm = homography(); Hinv = np.linalg.inv(Hm)

def wall(x, y):
    """picture point -> wall-space point"""
    p = Hinv @ np.array([x, y, 1.0]); return float(p[0] / p[2]), float(p[1] / p[2])

def scale_at(y):
    return (VP - y) / (VP - Y0)

# ------------------------------------------------------------------ the sign: single-stroke letters, like bent glass tube
CAP = 84
LET = {
    'T': (60, 'M0,0 H60 M30,0 V84'),
    'H': (60, 'M0,0 V84 M60,0 V84 M0,42 H60'),
    'I': (0, 'M0,0 V84'),
    'S': (52, 'M52,15 C52,3 40,0 26,0 C10,0 0,8 0,21 C0,36 14,40 26,42 C40,44 52,49 52,63 C52,77 40,84 26,84 C12,84 0,80 0,68'),
    'D': (62, 'M0,0 V84 H22 C48,84 62,66 62,42 C62,18 48,0 22,0 H0'),
}
SMALL = {  # cap height 30
    'L': (18, 'M0,0 V30 H18'),
    'A': (24, 'M0,30 L12,0 L24,30 M5,19 H19'),
    'B': (20, 'M0,0 V30 H12 C22,30 22,15 12,15 H0 M12,15 C20,15 20,0 12,0 H0'),
    'S': (19, 'M19,5.5 C19,1 14.5,0 9.5,0 C3.6,0 0,3 0,7.5 C0,13 5,14.3 9.5,15 C14.5,15.7 19,17.5 19,22.5 C19,27.5 14.5,30 9.5,30 C4.4,30 0,28.6 0,24.3'),
}
COOL, CORAL = '#cfe6ff', '#ff5a4f'

def sign(cx, cy, k):
    """Sign centred on wall-space (cx, cy), scale k. Letters cool white; the O of DOT is the coral dot with its two arcs; LABS small."""
    gap, word = 34, 66
    parts, x = [], 0.0
    def put(ch):
        nonlocal x
        w, d = LET[ch]; parts.append('<path d="%s" transform="translate(%.1f,0)" stroke="%s"/>' % (d, x, COOL)); x += w + gap
    for ch in 'THIS': put(ch)
    x += word - gap
    put('D')
    dot_x = x + 32
    parts.append('<circle cx="%.1f" cy="42" r="13" fill="%s" stroke="none"/>' % (dot_x, CORAL))
    for a0, a1 in ((-52, 52), (128, 232)):
        r = 31; p0 = (dot_x + r * math.cos(math.radians(a0)), 42 + r * math.sin(math.radians(a0))); p1 = (dot_x + r * math.cos(math.radians(a1)), 42 + r * math.sin(math.radians(a1)))
        parts.append('<path d="M%.1f,%.1f A%d,%d 0 0 1 %.1f,%.1f" stroke="%s"/>' % (p0[0], p0[1], r, r, p1[0], p1[1], CORAL))
    x += 64 + gap
    put('T'); total = x - gap
    # LABS under the right-hand word, wide spaced
    lx, ly, lg = total - 196, 118, 26; small = []
    for ch in 'LABS':
        w, d = SMALL[ch]; small.append('<path d="%s" transform="translate(%.1f,%.1f)" stroke="%s"/>' % (d, lx, ly, CORAL)); lx += w + lg
    g = ('<g class="emit" transform="translate(%.1f,%.1f) scale(%.4f) translate(%.1f,%.1f)" fill="none" stroke-linecap="round" stroke-linejoin="round">'
         '<g stroke-width="7.5">%s</g><g stroke-width="5">%s</g></g>') % (cx, cy, k, -total / 2, -75, ''.join(parts), ''.join(small))
    return g

# ------------------------------------------------------------------ plants
def leaf_path(L, Wd, bend=0.0, tip=0.18):
    """A long pointed leaf from (0,0) growing up to (0,-L), widest a third of the way up."""
    b = bend * L
    return ('M0,0 C%.1f,%.1f %.1f,%.1f %.1f,%.1f C%.1f,%.1f %.1f,%.1f 0,0 Z'
            % (Wd * 0.75, -L * 0.18, Wd * 0.62 + b, -L * (1 - tip), b, -L, -Wd * 0.62 + b, -L * (1 - tip), -Wd * 0.75, -L * 0.18))

def big_plant(bx, by, k, rnd):
    """Tall floor plant with big upright leaves (bird-of-paradise type), base at wall-space (bx, by)."""
    out = []
    spec = [(-34, 0.72, 0), (26, 0.78, 0), (-16, 0.92, 1), (40, 0.62, 1), (6, 1.0, 2), (-48, 0.55, 2), (18, 0.84, 3), (-4, 0.7, 3)]
    for i, (ang, size, _) in enumerate(spec):
        stem = 190 * size + rnd.uniform(-20, 20); L = 300 * size + rnd.uniform(-15, 25); Wd = 62 * size + rnd.uniform(-4, 8)
        a = math.radians(ang); sx, sy = math.sin(a) * stem, -math.cos(a) * stem
        droop = ang * 0.35 + rnd.uniform(-6, 6)
        shade = 0.55 + 0.45 * (i / (len(spec) - 1))          # back leaves darker
        c0 = 'rgb(%d,%d,%d)' % (20 * shade + 6, 92 * shade + 12, 34 * shade + 8); c1 = 'rgb(%d,%d,%d)' % (52 * shade + 10, 150 * shade + 14, 60 * shade + 10)
        gid = 'lg%d' % i
        out.append('<linearGradient id="%s" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="%s"/><stop offset="0.5" stop-color="%s"/>'
                   '<stop offset="0.52" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient>' % (gid, c0, c1, c0, c1))
        out.append('<path d="M0,0 Q%.1f,%.1f %.1f,%.1f" stroke="rgb(34,78,36)" stroke-width="%.1f" fill="none" stroke-linecap="round"/>' % (sx * 0.25, sy * 0.6, sx, sy, 7 * size + 2))
        out.append('<g filter="url(#vol)" transform="translate(%.1f,%.1f) rotate(%.1f)"><path d="%s" fill="url(#%s)"/>'
                   '<path d="M0,0 L%.1f,%.1f" stroke="rgba(190,230,170,0.35)" stroke-width="2.2" fill="none"/></g>'
                   % (sx, sy, ang + droop, leaf_path(L, Wd, bend=0.05 * (1 if ang > 0 else -1)), gid, 0.05 * L * (1 if ang > 0 else -1), -L * 0.96))
    return '<g transform="translate(%.1f,%.1f) scale(%.3f)">%s</g>' % (bx, by, k, ''.join(out))

def heart(sz):
    return 'M0,0 C%.1f,%.1f %.1f,%.1f 0,%.1f C%.1f,%.1f %.1f,%.1f 0,0 Z' % (sz * 0.95, -sz * 0.55, sz * 0.7, sz * 0.75, sz * 1.15, -sz * 0.7, sz * 0.75, -sz * 0.95, -sz * 0.55)

def pothos(px, py, k, rnd):
    """Small trailing plant in a pale pot standing at wall-space (px, py) = middle of the pot's base; vines hang over the shelf's left end."""
    out = ['<path d="M-24,-40 L24,-40 L19,0 L-19,0 Z" fill="#d9d2c4"/><rect x="-26" y="-46" width="52" height="8" rx="2" fill="#ece6da"/>']
    greens = ['#3f8a45', '#4f9c4d', '#2f7238', '#5aa653']
    for i in range(13):                                                        # the mound above the pot
        a = rnd.uniform(-1.25, 1.25); r = rnd.uniform(8, 44); x, y = math.sin(a) * r * 1.15, -48 - math.cos(a) * r * 0.9
        out.append('<path d="%s" transform="translate(%.1f,%.1f) rotate(%.0f)" fill="%s"/>' % (heart(rnd.uniform(11, 17)), x, y, math.degrees(a) + 180 + rnd.uniform(-25, 25), rnd.choice(greens)))
    for vx, length, sway in ((-30, 205, -16), (-44, 150, -26), (-16, 110, 6)):      # vines
        pts = [(vx + sway * (t / length) ** 1.3 + 4 * math.sin(t / 23.0), -30 + t) for t in range(0, int(length), 6)]
        out.append('<polyline points="%s" fill="none" stroke="#3a6b34" stroke-width="2.4"/>' % ' '.join('%.1f,%.1f' % p for p in pts))
        for j in range(3, len(pts), 4):
            x, y = pts[j]; side = 1 if (j // 4) % 2 else -1
            out.append('<path d="%s" transform="translate(%.1f,%.1f) rotate(%.0f)" fill="%s"/>' % (heart(rnd.uniform(10, 15)), x + side * 3, y - 2, side * rnd.uniform(18, 50), rnd.choice(greens)))
    return '<g transform="translate(%.1f,%.1f) scale(%.3f)">%s</g>' % (px, py, k, ''.join(out))

# ------------------------------------------------------------------ shelf and swag
def shelf(x0, x1, y, k, rnd):
    """Floating shelf from wall-space x0 to x1, top edge at y. Returns svg. Item positions are fractions of the shelf's length."""
    Lw = x1 - x0; o = []
    o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="url(#shadow)"/>' % (x0 - 12, y + 16 * k, Lw + 24, 46 * k))      # shadow under the shelf
    o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#b98d62"/>' % (x0 + 3, y - 6 * k, Lw - 6, 6 * k + 1))            # sliver of the top face
    o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="2" fill="#8a6442"/>' % (x0, y, Lw, 17 * k))                         # front edge
    def at(f): return x0 + f * Lw
    g = lambda inner, f: '<g filter="url(#vol)" transform="translate(%.1f,%.1f) scale(%.3f)">%s</g>' % (at(f), y - 5 * k, k, inner)
    # books
    bx, books = 0.0, []
    for wdt, hgt, col, band in ((20, 96, '#b9534a', '#e6d2c4'), (26, 108, '#34507f', '#cfd8e6'), (17, 88, '#ddd5c3', '#b0553f'), (23, 101, '#2f7d77', '#cfe5e1'), (19, 92, '#c79a45', '#f0e4c4')):
        books.append('<g filter="url(#vol)"><rect x="%.1f" y="%.1f" width="%d" height="%d" rx="1.5" fill="%s"/><rect x="%.1f" y="%.1f" width="%d" height="7" fill="%s"/></g>' % (bx, -hgt, wdt, hgt, col, bx, -hgt + 14, wdt, band)); bx += wdt + 1.5
    books.append('<g filter="url(#vol)" transform="translate(%.1f,0) rotate(-17)"><rect x="0" y="-98" width="21" height="98" rx="1.5" fill="#6f518f"/><rect x="0" y="-84" width="21" height="7" fill="#ddd3ea"/></g>' % (bx + 30))
    o.append('<g transform="translate(%.1f,%.1f) scale(%.3f)">%s</g>' % (at(0.215), y - 5 * k, k, ''.join(books)))
    # mug with the dot
    o.append(g('<path d="M30,-38 C52,-38 52,-12 30,-12" fill="none" stroke="#e85a50" stroke-width="7"/><rect x="-22" y="-50" width="52" height="50" rx="6" fill="#e85a50"/>'
               '<rect x="-22" y="-50" width="52" height="7" rx="3" fill="#f58a80"/><circle cx="4" cy="-23" r="9" fill="#fff5ee"/>', 0.585))
    # rubber duck
    o.append(g('<ellipse cx="0" cy="-17" rx="27" ry="17" fill="#f6c93c"/><path d="M-20,-22 Q-36,-34 -30,-14 Z" fill="#f0b92c"/><circle cx="15" cy="-39" r="14.5" fill="#f8d24a"/>'
               '<path d="M27,-40 L41,-36 L27,-31 Z" fill="#ef7d2e"/><circle cx="19" cy="-43" r="2.2" fill="#2a2018"/>', 0.725))
    # small framed print of the dot mark, leaning on the wall
    r = 13
    arcs = ''.join('<path d="M%.1f,%.1f A%d,%d 0 0 1 %.1f,%.1f" stroke="#e85a50" stroke-width="3.2" fill="none" stroke-linecap="round"/>'
                   % (r * math.cos(math.radians(a0)), -46 + r * math.sin(math.radians(a0)), r, r, r * math.cos(math.radians(a1)), -46 + r * math.sin(math.radians(a1))) for a0, a1 in ((-52, 52), (128, 232)))
    o.append(g('<rect x="-33" y="-92" width="66" height="92" rx="2" fill="#2b2b33"/><rect x="-27" y="-86" width="54" height="80" fill="#f3efe6"/><circle cx="0" cy="-46" r="5.5" fill="#e85a50"/>%s' % arcs, 0.895))
    o.append(pothos(at(0.085), y - 5 * k, k, rnd))
    return ''.join(o)

def tube_lamp(x, y_top, y_bot, k):
    """Wall-mounted light bar: a thin glowing upright. Teal at the top fading to violet."""
    return ('<g class="emit"><rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="url(#tube)"/></g>'
            % (x - 5 * k, y_top, 10 * k, y_bot - y_top, 5 * k))

def build():
    rnd = random.Random(7); body = []
    # --- left wall: sign above, shelf below (positions given in picture coordinates, converted to wall space)
    sx, sy = wall(478, 180); body.append(sign(sx, sy, 0.78 / scale_at(180)))
    a, b = wall(252, 452), wall(694, 452); ks = 1 / scale_at(452)
    body.append('<g class="obj" filter="url(#cast)">%s</g>' % shelf(a[0], b[0], a[1], ks, rnd))
    px, py = wall(118, 905); body.append('<g class="obj">%s</g>' % big_plant(px, py, 1.12 / scale_at(600), rnd))
    # --- right wall: tube lamp between the door frame and the edge of the picture
    t0, t1 = wall(1640, 150), wall(1640, 700)
    body.append(tube_lamp((t0[0] + t1[0]) / 2, t0[1], t1[1], 1 / scale_at(430)))
    defs = ('<defs><linearGradient id="shadow" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="rgba(0,0,0,0.55)"/><stop offset="1" stop-color="rgba(0,0,0,0)"/></linearGradient>'
            '<filter id="vol" x="-20%%" y="-20%%" width="140%%" height="140%%" color-interpolation-filters="sRGB"><feGaussianBlur in="SourceAlpha" stdDeviation="3.2" result="h"/>'
            '<feDiffuseLighting in="h" surfaceScale="7" diffuseConstant="1.25" lighting-color="#ffffff" result="d"><feDistantLight azimuth="295" elevation="52"/></feDiffuseLighting>'
            '<feComposite in="d" in2="SourceGraphic" operator="arithmetic" k1="1" k2="0" k3="0" k4="0" result="lit"/><feComposite in="lit" in2="SourceAlpha" operator="in"/></filter>'
            '<filter id="cast" x="-10%%" y="-20%%" width="120%%" height="150%%"><feGaussianBlur in="SourceAlpha" stdDeviation="7" result="b"/><feOffset in="b" dx="-13" dy="9" result="o"/>'
            '<feComponentTransfer in="o" result="sh"><feFuncA type="linear" slope="0.5"/></feComponentTransfer><feMerge><feMergeNode in="sh"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
            '<linearGradient id="tube" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#35f0e0"/><stop offset="0.55" stop-color="#4f8dff"/><stop offset="1" stop-color="#b85cff"/></linearGradient></defs>')
    html = ('<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:transparent}svg{display:block}'
            'body.objects .emit{display:none}body.emit .obj{display:none}</style></head><body>'
            '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">%s%s</svg></body></html>' % (WS_W, WS_H, WS_W, WS_H, defs, ''.join(body)))
    open('design.html', 'w').write(html)
    json.dump({'H': Hm.tolist(), 'ws': [WS_W, WS_H]}, open('geometry.json', 'w'))

def shoot():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch(); pg = br.new_page(viewport={'width': WS_W, 'height': WS_H}, device_scale_factor=1)
        pg.goto('file://' + os.path.abspath('design.html'))
        for layer in ('objects', 'emit'):
            pg.evaluate("l => { document.body.className = l }", layer)
            pg.screenshot(path=layer + '.png', omit_background=True)
        br.close()

if __name__ == '__main__':
    build(); shoot(); print('wrote design.html, objects.png, emit.png, geometry.json')
