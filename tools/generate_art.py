#!/usr/bin/env python3
"""
Procedural pixel-art for THE OBSERVATION WING.

    python3 tools/generate_art.py            # everything
    python3 tools/generate_art.py doctor     # one subject

Outputs (native 320x240 pixel grid, palette PNGs — the game scales them
up with nearest-neighbour so they stay crisp):

    assets/monsters/<id>/{calm,alt,agit}.png
    assets/people/{manager,tmf}.png
    assets/ui/{emblem,title,breach,dawn}.png
"""

import math
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from artlib import Scene, C, gblur, shift  # noqa: E402

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def out(*parts):
    p = os.path.join(ROOT, 'assets', *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def xf(s, ox, oy, cx, cy):
    return lambda p: (ox + (p[0] - cx) * s, oy + (p[1] - cy) * s)


IDENT = (lambda p: p)


def rot(dx, dy, ang):
    a = math.radians(ang)
    return (dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a))


def fingers(m, wrist, prev, n, length, width, spread=0.28, curl=0.0):
    ang = math.atan2(wrist[1] - prev[1], wrist[0] - prev[0])
    for k in range(n):
        a = ang + (k - (n - 1) / 2) * spread
        mid = (wrist[0] + math.cos(a) * length * 0.55, wrist[1] + math.sin(a) * length * 0.55)
        a2 = a + curl
        tip = (mid[0] + math.cos(a2) * length * 0.5, mid[1] + math.sin(a2) * length * 0.5)
        m.line([wrist, mid, tip], width)


# =====================================================================
#  1. DOCTOR INSANE — ward corner
# =====================================================================
def ward_room(S):
    corner = 122
    plaster = S.noise(5, 3, seed=11)
    lw = S.mask().poly([(0, 0), (corner, 0), (corner, 168), (0, 192)]).arr()
    rw = S.mask().poly([(corner, 0), (320, 0), (320, 178), (corner, 168)]).arr()
    S.paint(lw, S.lin(C(.80, .62, .57), C(.90, .72, .66), (0, 0), (corner, 120)))
    S.paint(rw, S.lin(C(.82, .62, .58), C(.70, .51, .48), (corner, 0), (320, 80)))
    S.mul(1 + (plaster - 0.5) * 0.10)
    # water stain creeping down the right wall
    stain = np.clip((S.noise(14, 4, seed=13) - 0.58) * 4, 0, 1) * np.clip((S.yy - 10) / 120, 0, 1)
    S.paint(stain * rw, C(.62, .45, .40), 0.35)
    # corner crease + baseboards
    S.darken(S.mask().rect(corner - 1, 0, corner + 1, 168).arr(), 0.3, blur=1.5)
    S.paint(S.mask().poly([(0, 186), (corner, 163), (corner, 168), (0, 192)]).arr(), C(.60, .45, .42))
    S.paint(S.mask().poly([(corner, 163), (320, 172), (320, 178), (corner, 168)]).arr(), C(.56, .42, .40))
    # carpet
    fl = S.mask().poly([(0, 192), (corner, 168), (320, 178), (320, 240), (0, 240)]).arr()
    carpet = S.noise(1.5, 2, seed=12)
    S.paint(fl, C(.19, .18, .22)[None, None, :] * (0.75 + carpet[..., None] * 0.5))
    pat = S.mask()
    rnd = random.Random(5)
    for _ in range(260):
        x, y = rnd.uniform(-5, 325), rnd.uniform(166, 242)
        pat.line([(x, y), (x + rnd.uniform(-7, 7), y + rnd.uniform(-1.5, 1.5)),
                  (x + rnd.uniform(-8, 8), y + rnd.uniform(-1, 2.5))], 0.55)
    S.paint(pat.arr() * fl, C(.33, .32, .37), 0.55)
    # outlets
    for (x, y, w, h) in [(268, 146, 9, 13), (86, 150, 7, 11)]:
        S.paint(S.mask().rect(x, y, x + w, y + h).arr(), C(.90, .87, .82))
        for oy in (2.5, 7.5):
            S.paint(S.mask().rect(x + w * .3, y + oy, x + w * .4, y + oy + 2).arr(), C(.25, .22, .22))
            S.paint(S.mask().rect(x + w * .6, y + oy, x + w * .7, y + oy + 2).arr(), C(.25, .22, .22))
    return fl


def office_chair(S):
    back = S.mask().poly([(6, 108), (14, 98), (40, 93), (47, 100), (49, 148), (11, 158)]).arr()
    S.volume(back, C(.03, .03, .04), C(.17, .17, .19), blur=5, light=(4, -3))
    S.rim(back, C(.35, .35, .38), 1, -1, 0.6)
    seat = S.mask().poly([(4, 160), (70, 149), (82, 169), (12, 186)]).arr()
    S.volume(seat, C(.03, .03, .04), C(.19, .19, .21), blur=5, light=(3, -4))
    S.rim(seat, C(.35, .35, .38), 0, -1, 0.6)
    legs = (S.mask().rect(41, 178, 45, 206).line([(12, 216), (43, 206), (76, 214)], 2.2)
            .line([(43, 206), (34, 222)], 2.2).line([(43, 206), (58, 223)], 2.2).arr())
    S.paint(legs, C(.05, .05, .06))


def doctor_pose(frame):
    if frame == 'calm':
        return dict(torso=[(80, 174), (75, 146), (73, 122), (79, 106)], tr=[7, 8, 7, 6],
                    neck=[(81, 104), (100, 95), (122, 91), (141, 92)],
                    head=(151, 93), head_ang=12, cone_ang=32, cone_len=80,
                    armF=[(77, 110), (63, 142), (57, 178), (53, 207)],
                    armN=[(84, 110), (106, 142), (123, 178), (128, 207)],
                    legF=[(83, 176), (122, 132), (168, 197)], footF=(188, 213),
                    legN=[(86, 178), (160, 118), (238, 199)], footN=(264, 212))
    if frame == 'alt':
        return dict(torso=[(82, 174), (80, 146), (83, 122), (91, 104)], tr=[7, 8, 7, 6],
                    neck=[(92, 102), (99, 86), (111, 74), (126, 70)],
                    head=(136, 70), head_ang=-20, cone_ang=-30, cone_len=80,
                    armF=[(87, 108), (110, 122), (138, 128), (160, 134)],
                    armN=[(94, 108), (98, 140), (104, 176), (101, 208)],
                    legF=[(84, 176), (118, 182), (150, 204)], footF=(170, 216),
                    legN=[(87, 178), (150, 128), (212, 200)], footN=(238, 214))
    # agitated — lunging at the lens
    return dict(torso=[(80, 196), (77, 164), (84, 134), (100, 114)], tr=[8, 9, 8, 7],
                neck=[(102, 112), (118, 105), (134, 101), (150, 100)],
                head=(161, 100), head_ang=-4, cone_ang=6, cone_len=72,
                armF=[(96, 118), (74, 150), (62, 190), (58, 214)],
                armN=[(104, 118), (138, 128), (172, 146), (204, 164)],
                legF=[(84, 192), (118, 152), (150, 214)], footF=(168, 230),
                legN=[(88, 194), (170, 140), (250, 214)], footN=(276, 230))


def draw_doctor(S, P, T=IDENT, s=1.0, shadow=True):
    R = lambda r: r * s  # noqa: E731
    t = lambda pts: [T(p) for p in pts]  # noqa: E731
    far, near, cone, ribs, eyes, pup = (S.mask() for _ in range(6))

    far.chain(t(P['legF']), [R(4.2), R(3.0), R(2.1)])
    far.limb(T(P['legF'][-1]), T(P['footF']), R(2.0), R(0.8))
    far.chain(t(P['armF']), [R(2.8), R(2.4), R(2.0), R(1.6)])
    fingers(far, T(P['armF'][-1]), T(P['armF'][-2]), 4, R(10), R(0.9), 0.3)
    k = T(P['legF'][1]); far.circ(k[0], k[1], R(4.2))

    near.chain(t(P['torso']), [R(v) for v in P['tr']])
    near.chain(t(P['neck']), [R(3.6), R(3.1), R(2.9), R(3.0)])
    hx, hy = T(P['head'])
    near.ell_rot(hx, hy, R(10.5), R(9.5), P['head_ang'])
    near.chain(t(P['legN']), [R(5.0), R(3.4), R(2.3)])
    near.limb(T(P['legN'][-1]), T(P['footN']), R(2.2), R(0.9))
    k = T(P['legN'][1]); near.circ(k[0], k[1], R(4.8))
    near.chain(t(P['armN']), [R(3.0), R(2.6), R(2.2), R(1.8)])
    fingers(near, T(P['armN'][-1]), T(P['armN'][-2]), 4, R(11), R(1.0), 0.3)

    # neck ribbing — the wrapped, segmented look from the reference
    npts = t(P['neck'])
    for i in range(len(npts) - 1):
        (x0, y0), (x1, y1) = npts[i], npts[i + 1]
        L = math.hypot(x1 - x0, y1 - y0)
        nx, ny = -(y1 - y0) / L, (x1 - x0) / L
        for j in range(int(L / (2.6 * s)) + 1):
            u = j * 2.6 * s / L
            cx, cy = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
            ribs.line([(cx - nx * R(3.2), cy - ny * R(3.2)), (cx + nx * R(3.2), cy + ny * R(3.2))], R(0.7))

    # the cone
    a = math.radians(P['cone_ang'])
    ax, ay = math.sin(a), -math.cos(a)
    px, py = math.cos(a), math.sin(a)
    bx, by = hx + ax * R(5.5), hy + ay * R(5.5)
    hw, L = R(11.5), R(P['cone_len'])
    left, right = [], []
    for i in range(17):
        u = i / 16
        w = hw * (1 - u) ** 1.08
        bend = R(2.2) * math.sin(math.pi * u)
        cx, cy = bx + ax * L * u + px * bend, by + ay * L * u + py * bend
        left.append((cx - px * w, cy - py * w))
        right.append((cx + px * w, cy + py * w))
    cone.poly(left + right[::-1])
    seams = S.mask()
    for f in (-0.55, -0.1, 0.35):
        seams.line([(bx + px * hw * f, by + py * hw * f),
                    (bx + ax * L * .55 + px * (hw * f * .4 + R(3)), by + ay * L * .55 + py * (hw * f * .4 + R(3))),
                    left[-1]], R(0.55), caps=False)

    # leathery face mask, hollow eye holes, stitched mouth slit
    face = S.mask()
    fdx, fdy = rot(0, 1.2 * s, P['head_ang'])
    face.ell_rot(hx + fdx, hy + fdy, R(8), R(7.2), P['head_ang'])
    mouth = S.mask()
    mx, my = rot(0, 5.2 * s, P['head_ang'])
    mw = rot(3.2 * s, 0, P['head_ang'])
    mouth.line([(hx + mx - mw[0], hy + my - mw[1]), (hx + mx + mw[0], hy + my + mw[1])], R(0.7))
    for sx in (-3.9, 3.9):
        dx, dy = rot(sx * s, -0.8 * s, P['head_ang'])
        eyes.ell_rot(hx + dx, hy + dy, R(2.1), R(2.7), P['head_ang'] + (12 if sx < 0 else -12))
        pup.circ(hx + dx, hy + dy + R(0.6), R(0.75))

    fa, na, ca = far.arr(), near.arr(), cone.arr()
    body = np.maximum(np.maximum(fa, na), ca)
    if shadow:
        S.darken(shift(body, 9 * s, -4 * s), 0.38, blur=3.5)
        S.darken(S.mask().ell(T((150, 214))[0], T((150, 214))[1], R(95), R(14)).arr(), 0.35, blur=4)

    S.volume(fa, C(.025, .02, .025), C(.09, .075, .075), blur=2, light=(1, -1))
    S.volume(na, C(.035, .028, .032), C(.16, .12, .115), blur=2.2, light=(1, -1))
    S.paint(ribs.arr() * na, C(.22, .17, .16), 0.8)
    S.rim(na, C(.45, .34, .31), 1, -1, 0.6)
    S.rim(fa, C(.25, .19, .18), 1, -1, 0.5)
    S.paint(ca, S.lin(C(.025, .02, .025), C(.21, .16, .15), (bx - px * hw, by - py * hw), (bx + px * hw, by + py * hw)))
    S.paint(seams.arr() * ca, C(.28, .21, .19), 0.7)
    S.rim(ca, C(.48, .36, .33), 1, -1, 0.55)
    fm = face.arr()
    S.volume(fm, C(.09, .07, .065), C(.19, .15, .13), blur=1.5, light=(1, -1), alpha=0.9)
    S.paint(mouth.arr(), C(.02, .015, .015))
    em = eyes.arr()
    S.darken(gblur(em, 0.8), 0.6)
    S.paint(em, S.rad(C(.80, .73, .68), C(.45, .40, .37), (hx, hy), R(6)))
    S.paint(pup.arr(), C(.06, .05, .05))
    return em, body


def doctor_insane(frame):
    S = Scene(seed=101)
    ward_room(S)
    office_chair(S)
    P = doctor_pose(frame)
    if frame == 'agit':
        em, body = draw_doctor(S, P, xf(1.5, 170, 124, 150, 112), 1.5)
    else:
        em, body = draw_doctor(S, P)
    S.light([(178, 96, 340, 1.05, C(1, .97, .93))], ambient=0.25)
    if frame == 'agit':
        S.tint(C(1, .45, .4), 0.55)
        S.mul(0.8)
        S.glow(em, C(1, .9, .85), 1.6, 1.4)
        S.glow(em, C(1, .25, .15), 6, 0.8)
    S.vignette(0.6)
    S.finish(out('monsters', 'doctor_insane', frame + '.png'), ncol=44)


# =====================================================================
#  2. THE GLASS MAN — east hall, damask wallpaper
# =====================================================================
def wallpaper(S):
    S.c = S.lin(C(.68, .52, .30), C(.50, .36, .19), (0, 0), (0, 240)).copy()
    pat, hi = S.mask(), S.mask()
    TW, TH = 34, 42
    for row in range(-1, 7):
        for col in range(-1, 11):
            cx = col * TW + (TW / 2 if row % 2 else 0)
            cy = row * TH + TH / 2
            for m, o in ((pat, 0), (hi, -0.7)):
                x, y = cx + o, cy + o
                m.ell(x, y, 7.5, 9.5).ell(x, y, 6.2, 8.2, v=0)            # medallion ring
                m.poly([(x, y - 5), (x + 3, y), (x, y + 5), (x - 3, y)])   # centre diamond
                for a in (0, 90, 180, 270):
                    dx, dy = rot(0, -6.5, a)
                    m.ell_rot(x + dx * 0.0 + dx, y + dy, 1.4, 2.6, a)       # petals
                m.circ(x, y - 13.5, 1.6).circ(x, y + 13.5, 1.6)           # finials
                # ogee lattice
                m.line([(x, y - TH / 2), (x + 6, y - TH / 2 + 7), (x + TW / 2 - 3, y - 4), (x + TW / 2, y)], 0.8, caps=False)
                m.line([(x, y - TH / 2), (x - 6, y - TH / 2 + 7), (x - TW / 2 + 3, y - 4), (x - TW / 2, y)], 0.8, caps=False)
    S.paint(hi.arr(), C(.86, .70, .42), 0.55)
    S.paint(pat.arr(), C(.38, .25, .12), 0.8)
    # water damage, drips, grime
    stain = np.clip((S.noise(18, 4, seed=21) - 0.55) * 3.5, 0, 1)
    S.paint(stain, C(.30, .20, .10), 0.55)
    drips = S.mask(blur=0.4)
    rnd = random.Random(22)
    for _ in range(26):
        x = rnd.uniform(0, 320)
        y0 = rnd.uniform(0, 120)
        drips.line([(x, y0), (x + rnd.uniform(-1, 1), y0 + rnd.uniform(25, 110))], rnd.uniform(0.5, 1.4))
    S.paint(drips.arr(), C(.28, .18, .09), 0.45)
    S.mul(1 - np.clip((S.yy - 150) / 120, 0, 1) * 0.45)
    # corner: the left wall plane, darker and more worn
    lw = S.mask().poly([(0, 0), (56, 0), (56, 240), (0, 240)]).arr()
    S.darken(lw, 0.32)
    S.paint(S.mask().rect(55.5, 0, 57, 240).arr(), C(.20, .13, .07), 0.8)


def draw_hand(S, cx, cy, s, ang=0.0, curl=0.0, col=C(.07, .05, .05)):
    m = S.mask()
    R = lambda r: r * s  # noqa: E731
    P = lambda dx, dy: (cx + rot(dx * s, dy * s, ang)[0], cy + rot(dx * s, dy * s, ang)[1])  # noqa: E731
    m.ell_rot(cx, cy, R(15), R(18), ang)
    m.limb(P(1, 12), P(14, 70), R(9), R(12))
    bases = [(-10, -13), (-3.5, -16), (3.5, -16), (10, -13)]
    lens = [26, 31, 29, 23]
    spread = [-12, -4, 4, 12]
    for (bx, by), L, sp in zip(bases, lens, spread):
        a = math.radians(-90 + sp + ang)
        p = P(bx, by)
        pts, radii, r = [p], [R(3.1)], 3.1
        for frac in (0.45, 0.30, 0.25):
            p = (p[0] + math.cos(a) * L * frac * s, p[1] + math.sin(a) * L * frac * s)
            pts.append(p)
            r -= 0.45
            radii.append(R(r))
            a += math.radians(curl)
        m.chain(pts, radii)
        for q in pts[1:-1]:
            m.circ(q[0], q[1], radii[1] * 1.12)
    ta = math.radians(-150 + ang)
    t0 = P(-13, 3)
    t1 = (t0[0] + math.cos(ta) * R(10), t0[1] + math.sin(ta) * R(10))
    t2 = (t1[0] + math.cos(ta + 0.35) * R(9), t1[1] + math.sin(ta + 0.35) * R(9))
    m.chain([t0, t1, t2], [R(3.6), R(3.0), R(2.2)])
    a = m.arr()
    S.volume(a, col * 0.6, col * 2.6, blur=3, light=(-2, -2))
    S.rim(a, C(.55, .38, .20), -1, -1, 0.5)
    return a


def cracks(S, cx, cy, s, n=13, reach=(16, 46), seed=0, width=0.55):
    rnd = random.Random(seed)
    m = S.mask()
    rays = []
    for i in range(n):
        a = 2 * math.pi * i / n + rnd.uniform(-0.18, 0.18)
        L = rnd.uniform(*reach) * s
        pts = [(cx, cy)]
        for k in range(1, 6):
            r = L * k / 5
            j = rnd.uniform(-2, 2) * s
            pts.append((cx + math.cos(a) * r - math.sin(a) * j, cy + math.sin(a) * r + math.cos(a) * j))
        m.line(pts, width, caps=False)
        b = pts[2]
        ba = a + rnd.choice((-1, 1)) * rnd.uniform(0.3, 0.6)
        m.line([b, (b[0] + math.cos(ba) * L * .4, b[1] + math.sin(ba) * L * .4)], width * 0.8, caps=False)
        rays.append((a, L))
    for rr in (7, 15, 25):
        r = rr * s
        for i in range(n):
            (a0, L0), (a1, L1) = rays[i], rays[(i + 1) % n]
            if L0 > r and L1 > r and rnd.random() < 0.8:
                m.line([(cx + math.cos(a0) * r, cy + math.sin(a0) * r),
                        (cx + math.cos(a1) * r * rnd.uniform(.9, 1.1), cy + math.sin(a1) * r * rnd.uniform(.9, 1.1))],
                       width * 0.8, caps=False)
    a = m.arr()
    S.paint(a, C(.90, .93, .97), 0.95)
    S.glow(a, C(.6, .7, .8), 1.4, 0.45)
    return a


def draw_glassman(S, hx, hy, s, tilt=0.0, sway=0.0, eye_dark=1.0, seed=31):
    R = lambda r: r * s  # noqa: E731
    rnd = random.Random(seed)
    hair_back, hair_front, wisps = S.mask(), S.mask(), S.mask()
    for i in range(52):
        th = math.radians(rnd.uniform(195, 345))
        x0, y0 = hx + math.cos(th) * R(12), hy - R(6) + math.sin(th) * R(17)
        side = -1 if math.cos(th) < 0 else 1
        x3 = x0 + side * R(rnd.uniform(4, 24)) + sway * R(6)
        y3 = hy + R(rnd.uniform(25, 105))
        hair_back.bez((x0, y0), (x0 + side * R(rnd.uniform(6, 22)), y0 + R(rnd.uniform(5, 30))),
                      (x3 + R(rnd.uniform(-14, 14)), y3 - R(rnd.uniform(10, 40))), (x3, y3),
                      R(rnd.uniform(1.6, 2.6)), R(0.7))
    for i in range(5):
        x0 = hx + R(rnd.uniform(-8, 8))
        y0 = hy - R(19.5)
        hair_front.bez((x0, y0), (x0 + R(rnd.uniform(-4, 4)), y0 + R(2.5)),
                       (x0 + R(rnd.uniform(-6, 6)), y0 + R(5)),
                       (x0 + R(rnd.uniform(-8, 8)), y0 + R(rnd.uniform(6, 9))), R(1.2), R(0.5))
    for i in range(8):
        x0 = hx + R(rnd.uniform(-10, 10))
        y0 = hy - R(17)
        wisps.bez((x0, y0), (x0 + R(rnd.uniform(-15, 15)), y0 - R(rnd.uniform(10, 25))),
                  (x0 + R(rnd.uniform(-20, 20)), y0 - R(rnd.uniform(25, 45))),
                  (x0 + R(rnd.uniform(-18, 18)), y0 - R(rnd.uniform(40, 70))), R(1.0), R(0.4))
    body = S.mask()
    body.poly([(hx - R(12), hy + R(24)), (hx + R(12), hy + R(24)), (hx + R(17), hy + R(200)), (hx - R(16), hy + R(200))])
    body.limb((hx, hy + R(14)), (hx, hy + R(26)), R(2.6), R(3.4))
    body.chain([(hx - R(10), hy + R(28)), (hx - R(22), hy + R(70)), (hx - R(26), hy + R(120))], [R(2.6), R(2.2), R(1.8)])
    hb = hair_back.arr()
    S.darken(shift(np.maximum(hb, body.arr()), 6 * s, 2 * s), 0.35, blur=4)
    S.paint(wisps.arr(), C(.07, .05, .05), 0.75)
    S.paint(hb, C(.04, .03, .03))
    bm = body.arr()
    S.volume(bm, C(.025, .02, .02), C(.10, .08, .07), blur=3, light=(-1, -2))
    folds = S.mask()
    for k in range(5):
        x = hx + R(-10 + k * 5)
        folds.line([(x, hy + R(40)), (x + R(rnd.uniform(-3, 3)), hy + R(190))], R(0.6), caps=False)
    S.paint(folds.arr() * bm, C(.12, .09, .08), 0.6)
    S.rim(bm, C(.50, .36, .20), -1, -1, 0.4)
    # porcelain mask face
    face = S.mask().ell_rot(hx, hy, R(12.5), R(19.5), tilt).arr()
    S.volume(face, C(.50, .46, .42), C(.95, .92, .86), blur=4 * s, light=(-1.5 * s, -2 * s), gamma=0.9)
    P = lambda dx, dy: (hx + rot(dx * s, dy * s, tilt)[0], hy + rot(dx * s, dy * s, tilt)[1])  # noqa: E731
    sock, eye, cheek, nose, mouth, crk = (S.mask() for _ in range(6))
    for sx in (-5.4, 5.4):
        p = P(sx, -4)
        sock.ell_rot(p[0], p[1], R(4.6), R(3.2), tilt + (8 if sx < 0 else -8))
        eye.ell_rot(p[0], p[1] + R(0.3), R(3.1), R(1.9), tilt + (8 if sx < 0 else -8))
        c = P(sx * 1.2, 6)
        cheek.ell_rot(c[0], c[1], R(3.4), R(6), tilt)
    nose.line([P(0, -3), P(0.6, 4), P(0, 7)], R(1.0))
    nose.circ(*P(-1.6, 7.6), R(0.9)).circ(*P(1.6, 7.6), R(0.9))
    mouth.ell_rot(*P(0, 12.2), R(3.6), R(2.5), tilt)
    crk.line([P(4, -18), P(6, -11), P(5, -7)], R(0.5), caps=False)
    crk.line([P(-9, 6), P(-6, 10), P(-7, 15)], R(0.5), caps=False)
    S.darken(cheek.arr() * face, 0.22, blur=1.5)
    S.darken(sock.arr(), 0.45, blur=1.0)
    S.paint(eye.arr(), C(.03, .02, .02), eye_dark)
    S.darken(nose.arr(), 0.35, blur=0.4)
    S.paint(mouth.arr(), C(.06, .03, .03))
    S.paint(crk.arr() * face, C(.35, .30, .27), 0.7)
    S.paint(hair_front.arr(), C(.04, .03, .03), 0.95)
    return eye.arr()


def glass_man(frame):
    S = Scene(seed=202)
    wallpaper(S)
    if frame == 'calm':
        draw_glassman(S, 96, 74, 1.0)
        hand = draw_hand(S, 238, 136, 1.0, ang=4)
        cracks(S, 237, 140, 1.0, seed=7)
    elif frame == 'alt':
        draw_glassman(S, 104, 78, 1.0, tilt=-13, sway=1.0, seed=32)
        hand = draw_hand(S, 236, 158, 1.0, ang=-6, curl=14)
        cracks(S, 235, 162, 1.0, seed=8)
    else:
        eye = draw_glassman(S, 100, 104, 2.1, tilt=6, sway=-0.5, seed=33)
        hand = draw_hand(S, 252, 118, 1.75, ang=10)
        S.light([(150, 90, 320, 1.0, C(1, .9, .8))], ambient=0.3)
        S.tint(C(1, .5, .45), 0.4)
        cracks(S, 250, 124, 2.4, n=17, reach=(40, 150), seed=9, width=0.7)
        S.glow(eye, C(1, .1, .05), 2.5, 0.6)
        S.vignette(0.6)
        S.finish(out('monsters', 'glass_man', frame + '.png'), ncol=44)
        return
    S.light([(110, 60, 300, 1.05, C(1, .92, .80))], ambient=0.32)
    S.vignette(0.55)
    S.finish(out('monsters', 'glass_man', frame + '.png'), ncol=44)


# =====================================================================
#  3. SAD GUY — decaying decontamination bathroom
# =====================================================================
def bathroom(S):
    S.fill(C(.015, .015, .02))
    rnd = random.Random(41)
    top = []
    for x in range(0, 330, 8):
        y = 98 + rnd.uniform(-7, 7)
        if 196 < x < 292:
            y = 128 + rnd.uniform(-10, 10)
        top.append((x, y))
    wall = S.mask().poly(top + [(320, 196), (0, 196)]).arr()
    T = 11
    gx, gy = (S.xx // T).astype(int), (S.yy // T).astype(int)
    tr = np.random.default_rng(42).random((40, 40)).astype(np.float32)
    f = 0.82 + tr[gy % 40, gx % 40] * 0.26
    missing = tr[(gy * 7) % 40, (gx * 3) % 40] > 0.955
    tile = C(.56, .51, .53)[None, None, :] * f[..., None]
    grout = ((S.xx % T) < 1.1) | ((S.yy % T) < 1.1)
    tile[grout] = C(.22, .20, .21)
    tile[missing] = C(.07, .06, .06)
    S.paint(wall, tile)
    drips = S.mask(blur=0.5)
    for _ in range(34):
        x = rnd.uniform(0, 320)
        y0 = rnd.uniform(100, 150)
        drips.line([(x, y0), (x, y0 + rnd.uniform(15, 80))], rnd.uniform(0.6, 1.6))
    S.paint(drips.arr() * wall, C(.36, .22, .14), 0.5)
    S.paint(np.clip((S.noise(10, 4, seed=43) - .5) * 3, 0, 1) * wall, C(.25, .2, .18), 0.45)
    # floor (perspective tiles)
    fl = (S.yy > 196).astype(np.float32)
    dz = np.maximum(S.yy - 112, 1)
    wx, wz = (S.xx - 160) / dz * 90, 1400 / dz
    g = (np.abs(((wx / 13) % 1) - .5) > .46) | (np.abs(((wz / 13) % 1) - .5) > .44)
    ftile = C(.34, .32, .33)[None, None, :] * (0.8 + 0.3 * S.noise(4, 2, seed=44))[..., None]
    ftile[g] = C(.16, .15, .16)
    S.paint(fl, ftile)
    S.darken(S.mask().ell(150, 226, 7, 2.2).arr(), 0.8)
    # bathtub + shower
    tub = S.mask().poly([(206, 168), (304, 168), (310, 207), (200, 207)]).arr()
    S.volume(tub, C(.30, .29, .28), C(.70, .68, .64), blur=4, light=(0, -3))
    S.paint(S.mask().ell(255, 171, 44, 4).arr(), C(.10, .09, .09))
    pipe = S.mask().line([(292, 170), (292, 76), (288, 70), (272, 70)], 2.4).arr()
    S.volume(pipe, C(.12, .12, .13), C(.48, .48, .50), blur=1, light=(-1, 0))
    head = S.mask().ell(266, 74, 8, 3.6).arr()
    S.volume(head, C(.10, .10, .11), C(.45, .45, .47), blur=1.5, light=(0, -1))
    # small metal chair
    ch = (S.mask().rect(30, 176, 60, 179).rect(31, 148, 34, 200).rect(57, 178, 60, 200)
          .rect(30, 150, 34, 152).line([(32, 160), (33, 176)], 1.2).arr())
    S.paint(ch, C(.06, .06, .07))
    return wall


def draw_sadguy(S, cx, hy, s, tilt=0.0, arm=(0, 0), reach=False, open_mouth=False, tears=False):
    R = lambda r: r * s  # noqa: E731
    y0 = hy + R(34)
    L = lambda dx, dy: (cx + dx * s, y0 + dy * s)  # noqa: E731
    body = S.mask()
    torso = [(-17, 0), (-15, 8), (-14.5, 22), (-12, 40), (-8, 58), (-8.5, 64), (-12, 72), (-11, 80), (0, 84),
             (11, 80), (12, 72), (8.5, 64), (8, 58), (12, 40), (14.5, 22), (15, 8), (17, 0), (8, -3), (0, -2), (-8, -3)]
    body.poly([L(x, y) for (x, y) in torso])
    hxp, hyp = cx + rot(0, 0, 0)[0], hy
    body.limb((cx, hy + R(9)), L(0, 1), R(2.8), R(3.4))
    body.ell_rot(hxp, hyp, R(8.5), R(10.8), tilt)
    if reach:
        armsL = [L(-16, 2), L(-40, 38), L(-56, 70), L(-62, 88)]
        armsR = [L(16, 2), L(40, 38), L(56, 70), L(62, 88)]
    else:
        armsL = [L(-16, 2), L(-19 + arm[0], 50), L(-21 + arm[0] * 1.6, 100 - arm[1])]
        armsR = [L(16, 2), L(19, 50), L(21, 100)]
    for arm_pts in (armsL, armsR):
        body.chain(arm_pts, [R(3.4), R(2.6), R(2.1), R(1.9)][:len(arm_pts)])
        fingers(body, arm_pts[-1], arm_pts[-2], 4, R(15), R(1.0), 0.16)
    for sx in (-1, 1):
        body.chain([L(sx * 6, 80), L(sx * 7, 128), L(sx * 6, 170)], [R(4.6), R(3.2), R(2.2)])
        body.circ(*L(sx * 7, 128), R(3.7))
        body.ell(*L(sx * 8, 173), R(4.2), R(1.9))
    bm = body.arr()
    S.darken(shift(bm, 0, 3), 0.3, blur=3)
    S.volume(bm, C(.40, .40, .43), C(.96, .95, .92), blur=2.4 * s, light=(-1 * s, -2 * s), gamma=0.85)
    lines, hil = S.mask(), S.mask()
    for i in range(7):
        yy = 9 + i * 6.2
        w = 14.5 - i * 0.95
        for sx in (-1, 1):
            p0, p1, p2 = L(sx * 1.6, yy - 1), L(sx * w * .6, yy), L(sx * (w - 1), yy + 4)
            lines.line([p0, p1, p2], R(0.9), caps=False)
            hil.line([(p0[0], p0[1] - R(1.3)), (p1[0], p1[1] - R(1.3)), (p2[0], p2[1] - R(1.3))], R(0.6), caps=False)
    for sx in (-1, 1):
        lines.line([L(sx * 2, 1), L(sx * 8, -1.5), L(sx * 15, 0)], R(0.8), caps=False)     # collarbones
        lines.line([L(sx * 10, 68), L(sx * 11.5, 74), L(sx * 8, 79)], R(0.8), caps=False)  # hips
        lines.line([(cx + sx * R(4), hy + R(6)), L(sx * 2, 1)], R(0.8), caps=False)         # neck tendons
    lines.line([L(0, 4), L(0, 46)], R(0.8), caps=False)
    S.paint(hil.arr() * bm, C(1, 1, .98), 0.35)
    S.paint(lines.arr() * bm, C(.42, .42, .45), 0.8)
    # veins / wires trailing from the skull
    wires = S.mask()
    for sx, ex in ((-1, -22), (1, 21), (-1, -12), (1, 14)):
        wires.bez((cx + sx * R(5), hy + R(4)), (cx + sx * R(10), hy + R(14)), L(ex * .8, -6), L(ex, 18), R(0.6), R(0.4))
    S.paint(wires.arr(), C(.16, .14, .15), 0.7)
    # face
    P = lambda dx, dy: (hxp + rot(dx * s, dy * s, tilt)[0], hyp + rot(dx * s, dy * s, tilt)[1])  # noqa: E731
    eyes, feat = S.mask(), S.mask()
    for sx in (-3.3, 3.3):
        eyes.ell_rot(*P(sx, 0.2), R(2.1), R(2.7), tilt)
        if tears:
            feat.line([P(sx, 1.5), P(sx * 1.1, 6), P(sx * 1.2, 10.5)], R(0.8))
    feat.circ(*P(-0.9, 4.2), R(0.5)).circ(*P(0.9, 4.2), R(0.5))
    if open_mouth:
        feat.ell_rot(*P(0, 7.4), R(2.4), R(2.2), tilt)
    else:
        feat.line([P(-2.8, 7.6), P(-1, 6.9), P(1, 6.9), P(2.8, 7.6)], R(0.7), caps=False)
    S.darken(gblur(eyes.arr(), 1.2), 0.35)
    em = eyes.arr()
    S.paint(em, C(.02, .02, .025))
    S.paint(feat.arr(), C(.04, .04, .05), 0.9)
    return bm, em


def sad_guy(frame):
    S = Scene(seed=303)
    bathroom(S)
    if frame == 'calm':
        draw_sadguy(S, 160, 22, 1.0)
        amb, lt = 0.28, 1.1
    elif frame == 'alt':
        draw_sadguy(S, 150, 24, 1.0, tilt=19, arm=(6, 18))
        amb, lt = 0.26, 1.05
    else:
        draw_sadguy(S, 160, 52, 1.95, tilt=-6, reach=True, open_mouth=True, tears=True)
        amb, lt = 0.22, 0.95
    S.light([(160, 10, 300, lt, C(.86, .92, 1.0))], ambient=amb)
    S.beam((160, -10), (160, 240), 30, 120, C(.55, .62, .70), 0.18, blur=6)
    if frame == 'agit':
        S.tint(C(.65, 1, .8), 0.3)
    S.vignette(0.65)
    S.finish(out('monsters', 'sad_guy', frame + '.png'), ncol=40, grain=0.025)


# =====================================================================
#  4. GUILT — grainy observation field, static-filled silhouette
# =====================================================================
def guilt_shape(S, ox, oy, s, slant=0.0):
    R = lambda r: r * s  # noqa: E731
    P = lambda x, y: (ox + (x - 160) * s, oy + (y - 120) * s + (x - 160) * slant)  # noqa: E731
    from artlib import bezier
    left = bezier(P(-12, 30), P(70, 36), P(120, 66), P(130, 118), 20)
    right = bezier(P(190, 118), P(200, 66), P(250, 36), P(332, 30), 20)
    pts = [P(-12, 24), P(332, 24)] + right[::-1][:0]
    pts = [P(-12, 23)] + [P(80, 21), P(160, 20), P(240, 21)] + [P(332, 23)]
    pts += right[::-1]
    pts += [P(194, 150), P(240, 182), P(278, 230), P(300, 300), P(20, 300), P(42, 230), P(80, 182), P(126, 150)]
    pts += left[::-1]
    m = S.mask(blur=0.5)
    m.poly(pts)
    return m.arr(), P


def guilt(frame):
    S = Scene(seed=404)
    S.c = S.lin(C(.74, .74, .73), C(.46, .46, .45), (0, 0), (0, 240)).copy()
    grass = S.mask()
    rnd = random.Random(51)
    for _ in range(1500):
        x, y = rnd.uniform(0, 320), rnd.uniform(0, 245)
        h = rnd.uniform(2, 6) * (0.5 + y / 240)
        grass.line([(x, y), (x + rnd.uniform(-1.5, 1.5), y - h)], 0.6, caps=False)
    S.paint(grass.arr(), C(.30, .30, .30), 0.35)
    S.mul(0.85 + 0.3 * S.noise(20, 3, seed=52))
    if frame == 'agit':
        for k, (dx, a) in enumerate(((-34, 0.18), (38, 0.14))):
            ghost, _ = guilt_shape(S, 160 + dx, 128, 1.4)
            S.darken(ghost, a, blur=2)
    if frame == 'calm':
        sh, P = guilt_shape(S, 160, 120, 1.0)
        eyes_at, er = [(149, 72), (172, 72)], 6.0
    elif frame == 'alt':
        sh, P = guilt_shape(S, 172, 124, 1.0, slant=0.035)
        eyes_at, er = [(157, 71), (180, 71)], 6.0
    else:
        sh, P = guilt_shape(S, 160, 132, 1.38)
        eyes_at, er = [(150, 71), (171, 71)], 6.0
    stat = S.noise(1.2, 1, seed=53)
    S.paint(sh, C(.02, .02, .02)[None, None, :] + stat[..., None] * 0.13)
    edge = np.clip(sh * (1 - sh) * 4, 0, 1)
    S.paint(edge * (S.noise(1, 1, seed=54) > 0.5), C(.55, .55, .55), 0.5)
    eyes = S.mask()
    scale = 1.38 if frame == 'agit' else 1.0
    for i, (ex, ey) in enumerate(eyes_at):
        x, y = P(ex, ey)
        r = er * scale
        eyes.circ(x, y, r)
        eyes.circ(x + (r * 0.55 if i == 0 else -r * 0.55), y, r * 0.88, v=0)
    em = eyes.arr()
    S.paint(em, C(.96, .96, .95))
    S.glow(em, C(1, 1, 1), 2.5 if frame == 'agit' else 1.2, 0.9 if frame == 'agit' else 0.35)
    if frame == 'agit':
        S.mul(0.82)
        bands = np.sin(S.yy * 0.9 + S.noise(30, 1, seed=55) * 9) > 0.93
        S.add(bands.astype(np.float32) * 0.25)
    S.desaturate(1.0)
    S.vignette(0.35)
    S.finish(out('monsters', 'guilt', frame + '.png'), ncol=20, grain=0.075, dither=0.06)


# =====================================================================
#  5. THE LOCUST — ventilation shaft 9
# =====================================================================
def vent(S):
    dx, dy = np.abs(S.xx - 160), np.abs(S.yy - 112)
    ts, tt = (160 - dx) / 130, (124 - dy) / 102
    side = ts < tt
    t = np.clip(np.minimum(ts, tt), 0, 1.2)
    base = np.where(side[..., None], C(.34, .37, .31)[None, None, :], C(.40, .42, .35)[None, None, :])
    top = (S.yy < 112) & ~side
    base = np.where(top[..., None], C(.44, .46, .38)[None, None, :], base)
    streak = S.noise(3, 3, seed=61)
    S.c = base * (0.9 - 0.78 * np.clip(t, 0, 1))[..., None] * (0.85 + 0.3 * streak)[..., None]
    far = t >= 1
    S.c[far] = C(.015, .02, .01)
    seams = np.zeros_like(t)
    for tj in (0.12, 0.30, 0.48, 0.64, 0.78, 0.89):
        seams = np.maximum(seams, np.clip(1 - np.abs(t - tj) / 0.007, 0, 1))
    S.darken(seams * (t < 1), 0.6)
    S.add((np.clip(1 - np.abs(t - 0.125) / 0.004, 0, 1) * (t < 1))[..., None] * C(.12, .12, .1))
    rust = np.clip((S.noise(9, 4, seed=62) - 0.5) * 3, 0, 1) * ((S.yy > 112) & ~side)
    S.paint(rust, C(.30, .17, .08), 0.6)
    # caged emergency lamp
    S.paint(S.mask().ell(206, 30, 9, 5).arr(), C(.85, .9, .5))
    cage = S.mask().line([(197, 30), (215, 30)], 0.7).line([(206, 25), (206, 35)], 0.7).arr()
    S.paint(cage, C(.12, .12, .1))


def swarm(S, fig_mask, n, seed, spread_blur=4, base=0.03, big=8, glint=0.12):
    rng = np.random.default_rng(seed)
    dens = np.clip(gblur(fig_mask, spread_blur) * 1.2 + base, 0, 1)
    xs = rng.uniform(0, 320, n * 6)
    ys = rng.uniform(0, 240, n * 6)
    keep = rng.random(n * 6) < dens[np.clip(ys.astype(int), 0, 239), np.clip(xs.astype(int), 0, 319)]
    xs, ys = xs[keep][:n], ys[keep][:n]
    bugs, gl = S.mask(), S.mask()
    for x, y in zip(xs, ys):
        a = rng.uniform(0, 180)
        bugs.ell_rot(x, y, 1.5, 0.9, a)
        if rng.random() < glint:
            gl.ell_rot(x + 0.6, y - 0.6, 0.8, 0.4, a + 40)
    S.darken(gblur(fig_mask, spread_blur * 0.8), 0.55)
    S.paint(bugs.arr(), C(.03, .035, .015), 0.95)
    S.paint(gl.arr(), C(.62, .64, .36), 0.6)
    fg = S.mask(blur=1.6)
    for _ in range(big):
        x, y = rng.uniform(0, 320), rng.uniform(0, 240)
        if 70 < x < 250 and 50 < y < 190:
            x = x + (110 if x > 160 else -110)
        a = rng.uniform(0, 180)
        sz = rng.uniform(4, 9)
        fg.ell_rot(x, y, sz, sz * 0.45, a)
        fg.ell_rot(x + sz * .4, y - sz * .5, sz * .9, sz * .35, a - 35, v=150)
        fg.ell_rot(x - sz * .4, y - sz * .5, sz * .9, sz * .35, a + 35, v=150)
    S.paint(fg.arr(), C(.02, .025, .01), 0.9)


def locust(frame):
    S = Scene(seed=505)
    vent(S)
    fig = S.mask()
    if frame == 'agit':
        for (x, y, s) in ((160, 110, 1.2), (96, 92, 0.6), (232, 128, 0.7)):
            fig.ell(x, y - 42 * s, 9 * s, 10 * s).ell(x, y, 22 * s, 36 * s)
        f = fig.arr()
        S.light([(206, 30, 280, 1.1, C(.85, .95, .55)), (160, 112, 150, 0.5, C(.5, .6, .3))], ambient=0.55)
        swarm(S, f, 12000, 71, spread_blur=6, base=0.12, big=26)
        S.tint(C(.85, 1, .55), 0.35)
    else:
        arms_up = frame == 'alt'
        fig.circ(160, 70, 8.5)
        fig.limb((160, 80), (160, 136), 11, 9)
        if arms_up:
            fig.chain([(150, 86), (132, 66), (128, 40)], [4, 3, 2.5]).chain([(170, 86), (188, 66), (192, 40)], [4, 3, 2.5])
        else:
            fig.chain([(149, 86), (138, 112), (134, 140)], [4, 3, 2.5]).chain([(171, 86), (182, 112), (186, 140)], [4, 3, 2.5])
        fig.chain([(154, 134), (150, 164), (149, 190)], [5, 4, 3]).chain([(166, 134), (170, 164), (171, 190)], [5, 4, 3])
        f = fig.arr()
        S.light([(206, 30, 280, 1.2, C(.85, .95, .55)), (160, 112, 150, 0.5, C(.5, .6, .3))], ambient=0.62)
        swarm(S, f, 9000 if frame == 'calm' else 8000, 70 if frame == 'calm' else 72,
              spread_blur=1.2 if frame == 'calm' else 2.0, base=0.010, big=6)
    S.glow(S.mask().ell(206, 30, 9, 5).arr(), C(.8, .9, .4), 10, 0.6)
    S.vignette(0.6)
    S.finish(out('monsters', 'locust', frame + '.png'), ncol=36, grain=0.03, mono_grain=False)


# =====================================================================
#  6. THE LISTENER — sub-level 2, pitch dark
# =====================================================================
def listener(frame):
    from artlib import bezier
    S = Scene(seed=606)
    S.c = (C(.05, .05, .055)[None, None, :] * (0.6 + 0.8 * S.noise(6, 4, seed=81))[..., None]).astype(np.float32)
    S.add(S.rad(C(.07, .07, .08), C(0, 0, 0), (270, 30), 150))
    if frame == 'agit':
        hx, hy, s, tilt = 160, 118, 1.55, 0
    elif frame == 'alt':
        hx, hy, s, tilt = 162, 110, 1.22, 15
    else:
        hx, hy, s, tilt = 160, 110, 1.22, 0
    R = lambda r: r * s  # noqa: E731
    P = lambda dx, dy: (hx + rot(dx * s, dy * s, tilt)[0], hy + rot(dx * s, dy * s, tilt)[1])  # noqa: E731
    # shoulders sinking into the dark
    body = S.mask()
    body.poly([(hx - R(78), 250), (hx - R(64), hy + R(70)), (hx - R(16), hy + R(50)),
               (hx + R(16), hy + R(50)), (hx + R(64), hy + R(70)), (hx + R(78), 250)])
    body.limb((hx, hy + R(30)), (hx, hy + R(56)), R(11), R(13))
    S.volume(body.arr(), C(.01, .01, .012), C(.09, .09, .095), blur=7, light=(0, -7))
    # skull
    bright = {'calm': .62, 'alt': .66, 'agit': .86}[frame]
    head = S.mask(blur=1.6).ell_rot(hx, hy, R(30), R(41), tilt).arr()
    S.volume(head, C(.012, .012, .016), C(bright, bright, bright * 1.03), blur=11 * s, light=(0, 6 * s), gamma=1.5)
    S.darken(head * np.clip(((hy - R(18)) - S.yy) / R(30), 0, 1), 0.6)
    ears = S.mask().ell_rot(*P(-29, 2), R(4), R(8), tilt).ell_rot(*P(29, 2), R(4), R(8), tilt).arr()
    S.paint(ears * (1 - head), C(.12, .12, .13))
    socket, ring, pupil, hl, cheek, nose, nost = (S.mask() for _ in range(7))
    for sx, rr, pr, (po_x, po_y) in ((-12, 7.6, 6.0, (0.5, 0.2)), (12, 8.6, 6.9, (-0.4, 0.6))):
        socket.ell_rot(*P(sx, -6), R(13.5), R(12.5), tilt)
        ring.ell_rot(*P(sx, -6), R(rr), R(rr), tilt)
        pupil.ell_rot(*P(sx + po_x, -6 + po_y), R(pr), R(pr), tilt)
        hl.circ(*P(sx - 2.6, -9.5), R(1.0))
        cheek.ell_rot(*P(sx * 1.35, 8), R(6), R(4), tilt)
        nost.ell_rot(*P(sx * 0.27, 12), R(1.6), R(1.1), tilt)
    nose.line([P(0, -4), P(0.4, 6), P(0, 10)], R(2.2))
    S.darken(socket.arr(), 0.72, blur=4.0)
    S.add(gblur(cheek.arr(), 2) [..., None] * C(.07, .07, .07))
    S.add(gblur(nose.arr(), 0.8)[..., None] * C(.07, .07, .07))
    S.paint(nost.arr(), C(.02, .02, .02), 0.8)
    ring_col = {'calm': C(.50, .50, .50), 'alt': C(.58, .58, .58), 'agit': C(.97, .97, .97)}[frame]
    rg = ring.arr()
    S.paint(rg, ring_col)
    S.paint(pupil.arr(), C(.008, .008, .01))
    S.paint(hl.arr(), ring_col * 0.85)
    # the grin
    shape = {'calm': (-17, 21, 0, 22, 0, 28), 'alt': (-13, 20, 0, 18, 0, 33), 'agit': (-16, 16, 0, 12, 0, 48)}[frame]
    x0, y0, ux, uy, lx, ly = shape
    upper = bezier(P(x0, y0), P(x0 * .45, uy), P(-x0 * .45, uy), P(-x0, y0), 18)
    lower = bezier(P(-x0, y0), P(-x0 * .55, ly), P(x0 * .55, ly), P(x0, y0), 18)
    mouth = S.mask().poly(upper + lower).arr()
    lip = S.mask(blur=1.2).poly(upper + lower).arr()
    S.add((lip - mouth).clip(0, 1)[..., None] * C(.10, .10, .10))
    S.paint(mouth, C(.006, .006, .008))
    teeth = S.mask()
    for k in range(9):
        u = 0.12 + k * 0.095
        i = int(u * 18)
        tx, ty = upper[i]
        teeth.rect(tx - R(1.0), ty, tx + R(1.0), ty + R(2.6 if frame != 'calm' else 2.0))
    if frame == 'agit':
        S.paint(teeth.arr() * mouth, C(.36, .35, .32), 0.6)
    if frame == 'alt':
        hand = S.mask()
        hand.chain([(262, 250), (236, 176), (214, 138)], [9, 7, 5.5])
        hand.ell_rot(208, 124, 7, 10, -20)
        for k, a in enumerate((-118, -100, -84, -70)):
            b = math.radians(a)
            p0 = (203 + k * 3.4, 116 - k * 0.8)
            p1 = (p0[0] + math.cos(b) * 10, p0[1] + math.sin(b) * 10)
            p2 = (p1[0] + math.cos(b - 0.7) * 8, p1[1] + math.sin(b - 0.7) * 8)
            hand.chain([p0, p1, p2], [2.0, 1.7, 1.3])
        S.volume(hand.arr(), C(.02, .02, .025), C(.30, .30, .31), blur=3, light=(-2, -3))
    if frame == 'agit':
        S.glow(rg, C(1, 1, 1), 2.5, 0.9)
        S.glow(rg, C(.7, .8, 1), 8, 0.45)
    S.vignette(0.5)
    S.desaturate(0.85)
    S.finish(out('monsters', 'listener', frame + '.png'), ncol=56, grain=0.045, dither=0.03)


# =====================================================================
#  PEOPLE — the Manager
# =====================================================================
def manager():
    S = Scene(w=120, h=150, seed=707)
    S.fill(C(.035, .04, .045))
    glow_bg = S.mask(blur=6)
    for (x, y, w, h) in ((4, 14, 30, 22), (86, 10, 30, 22), (8, 44, 22, 16), (92, 40, 24, 18)):
        glow_bg.rect(x, y, x + w, y + h)
    S.add(glow_bg.arr()[..., None] * C(.10, .28, .18))
    skin_d, skin_l = C(.30, .19, .15), C(.86, .68, .56)
    # torso: jacket, shirt, tie, lanyard + badge
    jacket = S.mask().poly([(4, 150), (9, 124), (28, 111), (48, 105), (72, 105), (92, 111), (111, 124), (116, 150)]).arr()
    S.volume(jacket, C(.04, .045, .05), C(.20, .22, .25), blur=6, light=(0, 3))
    shirt = S.mask().poly([(48, 105), (60, 128), (72, 105), (66, 103), (54, 103)]).arr()
    S.volume(shirt, C(.40, .42, .44), C(.82, .84, .86), blur=2, light=(0, 2))
    tie = S.mask().poly([(58, 110), (62, 110), (64, 140), (60, 146), (56, 140)]).arr()
    S.paint(tie, C(.28, .07, .07))
    lap = S.mask().line([(48, 105), (55, 130), (52, 150)], 0.8).line([(72, 105), (65, 130), (68, 150)], 0.8).arr()
    S.paint(lap, C(.02, .02, .03), 0.8)
    lan = S.mask().line([(50, 106), (74, 132)], 0.8).line([(70, 106), (78, 132)], 0.8).arr()
    S.paint(lan, C(.55, .10, .10))
    S.paint(S.mask().rect(71, 131, 87, 148).arr(), C(.88, .88, .84))
    S.paint(S.mask().rect(73, 134, 78, 140).arr(), C(.30, .32, .34))
    S.paint(S.mask().rect(79, 134, 85, 135.5).rect(79, 137, 84, 138.2).arr(), C(.25, .25, .25))
    S.paint(S.mask().rect(71, 143, 87, 145).arr(), C(.80, .15, .12))
    # neck + head
    neck = S.mask().limb((60, 90), (60, 108), 8.5, 9.5).arr()
    S.volume(neck, skin_d, skin_l * 0.8, blur=3, light=(0, 2))
    S.darken(S.mask().ell(60, 95, 11, 5).arr() * neck, 0.28, blur=2)
    head = S.mask().ell(60, 60, 21.5, 25).poly([(39, 64), (81, 64), (76, 82), (66, 91), (54, 91), (44, 82)]).arr()
    ears = S.mask().ell(38.5, 66, 3.6, 6.4).ell(81.5, 66, 3.6, 6.4).arr()
    S.volume(ears, skin_d, skin_l * 0.85, blur=1.5, light=(0, 1))
    S.volume(head, skin_d, skin_l, blur=5, light=(0, 3), gamma=0.9)
    stub = np.clip((S.noise(1, 1, seed=71) - 0.45) * 3, 0, 1) * S.mask().poly([(44, 76), (76, 76), (72, 86), (60, 92), (48, 86)]).arr()
    S.paint(stub, C(.18, .12, .10), 0.35)
    feat = S.mask()
    bags = S.mask()
    for ex in (51, 69):
        S.paint(S.mask().ell(ex, 66, 3.8, 1.9).arr(), C(.86, .86, .82))
        S.paint(S.mask().circ(ex + 0.3, 66, 1.6).arr(), C(.22, .17, .12))
        S.paint(S.mask().circ(ex + 0.3, 66, 0.75).arr(), C(.03, .03, .03))
        feat.line([(ex - 4, 65), (ex, 63.8), (ex + 4, 65)], 0.9, caps=False)
        bags.line([(ex - 3.4, 69), (ex, 70.2), (ex + 3.4, 69)], 0.9, caps=False)
    brows = S.mask().line([(46, 60.5), (51, 58.5), (56, 59.5)], 1.6).line([(64, 59.5), (69, 58.5), (74, 60.5)], 1.6).arr()
    S.paint(brows, C(.10, .07, .06))
    S.paint(feat.arr(), C(.08, .05, .05))
    S.darken(bags.arr(), 0.3, blur=0.4)
    S.add(gblur(S.mask().line([(60, 63), (60.4, 75)], 1.2).arr(), 0.6)[..., None] * C(.10, .08, .07))
    S.darken(S.mask().line([(56.5, 77.5), (63.5, 77.5)], 1.2).arr(), 0.35, blur=0.5)
    S.paint(S.mask().ell(60, 85.2, 5.5, 1.1).arr(), C(.42, .24, .22))
    S.add(gblur(S.mask().ell(60, 86.8, 4, 0.7).arr(), 0.5)[..., None] * C(.10, .07, .06))
    # hair
    hair = S.mask().ell(60, 45, 23.5, 15).poly([(37, 46), (38, 62), (41, 58), (44, 47)]).poly([(83, 46), (82, 62), (79, 58), (76, 47)]).arr()
    S.volume(hair, C(.03, .02, .02), C(.20, .14, .10), blur=2.5, light=(1, -2))
    fringe = S.mask().poly([(40, 47), (52, 43), (70, 44), (79, 50), (66, 46), (54, 48)]).arr()
    S.paint(fringe, C(.07, .05, .04))
    # headset
    band = S.mask().line([(36, 62), (40, 40), (60, 29), (80, 40), (84, 62)], 2.6, caps=False).arr()
    S.volume(band, C(.04, .04, .05), C(.30, .31, .33), blur=1, light=(0, -1))
    cups = S.mask().ell(36, 67, 6, 8.5).ell(84, 67, 6, 8.5).arr()
    S.volume(cups, C(.03, .03, .035), C(.28, .29, .31), blur=2, light=(1, -1))
    boom = S.mask().line([(36, 73), (40, 84), (50, 89)], 1.2).arr()
    S.paint(boom, C(.12, .12, .13))
    S.paint(S.mask().ell(51.5, 89, 2.6, 1.6).arr(), C(.05, .05, .05))
    # CRT key light from the front-below, red REC kicker from the right
    S.light([(60, 170, 165, 1.5, C(.72, 1.0, .84)), (128, 60, 75, 0.5, C(1.0, .28, .22))], ambient=0.40)
    S.vignette(0.55)
    S.finish(out('people', 'manager.png'), ncol=56, grain=0.02, dither=0.035)


# =====================================================================
#  PEOPLE — Tactical Mobile Force strike team
# =====================================================================
def corridor(S):
    vx, vy = 160, 100
    S.fill(C(.05, .05, .055))
    walls = S.mask().poly([(0, 0), (vx - 30, vy - 22), (vx - 30, vy + 26), (0, 240)]).poly(
        [(320, 0), (vx + 30, vy - 22), (vx + 30, vy + 26), (320, 240)]).arr()
    concrete = S.noise(3, 4, seed=91)
    S.paint(walls, C(.20, .20, .21)[None, None, :] * (0.7 + 0.6 * concrete)[..., None])
    floor = S.mask().poly([(0, 240), (vx - 30, vy + 26), (vx + 30, vy + 26), (320, 240)]).arr()
    S.paint(floor, S.lin(C(.05, .05, .06), C(.16, .16, .17), (0, vy + 26), (0, 240)))
    ceil = S.mask().poly([(0, 0), (vx - 30, vy - 22), (vx + 30, vy - 22), (320, 0)]).arr()
    S.paint(ceil, C(.06, .06, .07))
    pipes = S.mask()
    for (ax, ay, w) in ((30, 0, 4), (90, 0, 3), (250, 0, 3.5), (300, 0, 2.5)):
        pipes.line([(ax, ay + 6), (vx + (ax - vx) * 0.19, vy - 22 + 3)], w)
    S.volume(pipes.arr(), C(.05, .05, .06), C(.30, .30, .32), blur=1, light=(0, -1))
    haz = S.mask()
    for k in range(9):
        y = 150 + k * 9
        haz.poly([(0, y), (14, y - 8), (14, y - 3), (0, y + 5)])
    S.paint(S.mask().poly([(0, 140), (16, 136), (16, 230), (0, 240)]).arr(), C(.55, .45, .05))
    S.paint(haz.arr(), C(.04, .04, .03))
    S.paint(S.mask().ell(290, 60, 6, 4).arr(), C(1, .2, .1))


def operator(S, cx, hy, s, aim=(-1, 0.55), seed=0):
    R = lambda r: r * s  # noqa: E731
    P = lambda dx, dy: (cx + dx * s, hy + dy * s)  # noqa: E731
    gear_d, gear_l = C(.05, .055, .05), C(.36, .38, .32)
    body = S.mask().poly([P(-32, 25), P(-27, 15), P(-11, 12), P(11, 12), P(27, 15), P(32, 25), P(27, 72), P(23, 140), P(-23, 140), P(-27, 72)])
    ba = body.arr()
    S.volume(ba, gear_d, gear_l, blur=5 * s, light=(-1, -2))
    carrier = S.mask().poly([P(-19, 22), P(19, 22), P(21, 70), P(-21, 70)]).arr()
    S.volume(carrier, C(.03, .035, .03), C(.18, .20, .16), blur=3 * s, light=(-1, -2))
    pouch = S.mask()
    for k in (-13, 0, 13):
        pouch.rect(*P(k - 5.5, 42), *P(k + 5.5, 62))
    pa = pouch.arr()
    S.volume(pa, C(.04, .045, .04), C(.24, .26, .21), blur=1.5 * s, light=(-1, -1))
    S.darken(S.mask().rect(*P(-21, 41), *P(21, 42.5)).arr(), 0.5)
    S.paint(S.mask().rect(*P(-30, 26), *P(-21, 34)).arr(), C(.62, .58, .30))
    S.paint(S.mask().poly([P(-27.5, 30), P(-25.5, 27.5), P(-23.5, 30), P(-25.5, 32.5)]).arr(), C(.08, .08, .06))
    # balaclava head + helmet + quad NVG
    face = S.mask().ell(*P(0, 9), R(9.5), R(8)).arr()
    S.volume(face, C(.01, .01, .012), C(.09, .09, .10), blur=2 * s, light=(0, -1))
    helmet = S.mask().ell(*P(0, -2), R(14), R(11.5)).rect(*P(-14, -2), *P(14, 3)).arr()
    S.darken(S.mask().ell(*P(0, 13), R(11), R(4)).arr(), 0.7, blur=1)
    S.volume(helmet, C(.03, .035, .03), C(.24, .26, .21), blur=3 * s, light=(-1, -2))
    S.paint(S.mask().rect(*P(-15, 0), *P(15, 2)).arr(), C(.06, .06, .05))
    S.paint(S.mask().rect(*P(-3, -6), *P(3, 1)).arr(), C(.07, .07, .07))
    lens = S.mask()
    for (dx, r) in ((-9.5, 2.3), (-3.4, 2.7), (3.4, 2.7), (9.5, 2.3)):
        S.paint(S.mask().circ(*P(dx, 4.5), R(r + 1.1)).arr(), C(.06, .06, .06))
        lens.circ(*P(dx, 4.5), R(r))
    la = lens.arr()
    S.paint(la, C(.35, 1.0, .45))
    # rifle
    ax, ay = aim
    L = math.hypot(ax, ay)
    ax, ay = ax / L, ay / L
    stock = P(16, 40)
    muzzle = (stock[0] + ax * R(78), stock[1] + ay * R(78))
    rifle = S.mask().line([stock, muzzle], R(5.5)).line([stock, (stock[0] + ax * R(30), stock[1] + ay * R(30) + R(9))], R(4))
    ra = rifle.arr()
    arms = S.mask().chain([P(-27, 20), P(-40, 54), (stock[0] + ax * R(48), stock[1] + ay * R(48))], [R(6.5), R(5.2), R(4.4)])
    arms.chain([P(27, 20), P(36, 50), (stock[0] + ax * R(12), stock[1] + ay * R(12) + R(4))], [R(6.5), R(5.2), R(4.4)])
    pads = S.mask().ell(*P(-27, 19), R(8), R(6)).ell(*P(27, 19), R(8), R(6)).arr()
    am = arms.arr()
    S.darken(shift(am, 2 * s, 2 * s), 0.45, blur=1.5)
    S.volume(am, gear_d * 0.8, gear_l * 0.85, blur=2.5 * s, light=(-1, -2))
    S.volume(pads, gear_d, gear_l * 1.1, blur=2 * s, light=(-1, -2))
    S.rim(am, C(.45, .60, .75), -1, -1, 0.45)
    S.volume(ra, C(.02, .02, .02), C(.20, .20, .21), blur=1, light=(-1, -1))
    S.rim(np.maximum(ba, helmet), C(.75, .30, .22), 1, -1, 0.55)
    S.rim(np.maximum(ba, helmet), C(.45, .60, .75), -1, -1, 0.35)
    return la, muzzle, (ax, ay)


def tmf_squad():
    S = Scene(seed=808)
    corridor(S)
    lights = []
    lenses = []
    for (cx, hy, s, aim) in ((168, 108, 0.36, (-0.8, 0.6)), (72, 102, 0.52, (0.3, 1.0)),
                             (220, 86, 0.72, (-0.4, 0.9)), (122, 66, 1.05, (-1.0, 0.55))):
        la, muzzle, d = operator(S, cx, hy, s, aim)
        lenses.append(la)
        lights.append((muzzle, d, s))
    S.light([(290, 60, 200, 0.55, C(1, .25, .15)), (160, 140, 260, 0.55, C(.55, .65, .78))], ambient=0.55)
    for (m, d, s) in lights:
        S.beam(m, (m[0] + d[0] * 260, m[1] + d[1] * 260), 1.5 * s, 46, C(.85, .92, 1.0), 0.28 + 0.2 * s, blur=4)
        S.glow(S.mask().circ(m[0], m[1], 2.2 * s + 0.8).arr(), C(1, 1, 1), 3 + 3 * s, 1.4)
    for la in lenses:
        S.glow(la, C(.3, 1, .4), 2.2, 1.1)
    S.add(gblur((S.noise(30, 2, seed=92) * 0.06), 2))
    S.vignette(0.6)
    S.finish(out('people', 'tmf.png'), ncol=52, grain=0.025, dither=0.04)


# =====================================================================
#  MENU ART — the control room (title / breach / dawn)
# =====================================================================
def screen_feed(img_path, w, h, tint, static=0.0, rng=None):
    from PIL import Image
    im = Image.open(img_path).convert('RGB').resize((w, h), Image.BOX)
    a = np.asarray(im, np.float32) / 255.0
    lum = a.mean(-1)
    if static:
        lum = lum * (1 - static) + rng.random(lum.shape).astype(np.float32) * static
    col = lum[..., None] * tint * 1.25
    col[::2] *= 0.72
    return col


def control_room(variant):
    W, H = 480, 270
    S = Scene(w=W, h=H, seed=909)
    rng = np.random.default_rng(910)
    S.fill(C(.05, .055, .065))
    panel = S.mask()
    for x in range(0, W, 60):
        panel.rect(x, 0, x + 0.8, 196)
    S.paint(panel.arr(), C(.02, .02, .025), 0.6)
    # door on the left wall
    door = S.mask().rect(26, 58, 86, 196).arr()
    S.paint(door, C(.025, .025, .03))
    S.paint(S.mask().rect(24, 56, 88, 58).rect(24, 56, 26, 196).rect(86, 56, 88, 196).arr(), C(.12, .12, .13))
    # monitor bank
    S.paint(S.mask().rect(112, 16, 368, 150).arr(), C(.035, .035, .04))
    feeds = ['doctor_insane', 'glass_man', 'sad_guy', 'guilt', 'locust', 'listener']
    srcs = []
    tint = {'title': C(.55, 1.0, .72), 'breach': C(1.0, .35, .30), 'dawn': C(.65, 1.0, .78)}[variant]
    for i, mid in enumerate(feeds):
        col, row = i % 3, i // 3
        x0, y0 = 120 + col * 82, 22 + row * 64
        hous = S.mask().rect(x0, y0, x0 + 76, y0 + 60).arr()
        S.volume(hous, C(.06, .06, .065), C(.20, .20, .21), blur=3, light=(0, -2))
        sx, sy, sw, sh = x0 + 6, y0 + 5, 64, 48
        frame = 'agit' if variant == 'breach' else 'calm'
        feed = screen_feed(out('monsters', mid, frame + '.png'), sw, sh, tint,
                           static=0.65 if variant == 'breach' else 0.08, rng=rng)
        S.c[sy:sy + sh, sx:sx + sw] = feed
        S.paint(S.mask().rect(x0 + 66, y0 + 54, x0 + 69, y0 + 57).arr(),
                C(1, .15, .1) if (variant != 'dawn') else C(.2, 1, .4))
        srcs.append((sx + sw / 2, sy + sh / 2))
    for (x, y) in ((70, 70), (70, 104), (402, 70), (402, 104)):
        if 26 < x < 90 and variant == 'breach':
            continue
        S.paint(S.mask().rect(x - 22, y - 14, x + 22, y + 14).arr(), C(.07, .07, .08))
        bars = S.mask()
        for k in range(5):
            bars.rect(x - 17, y - 10 + k * 4.5, x - 17 + rng.uniform(8, 32), y - 8.4 + k * 4.5)
        S.paint(bars.arr(), tint * 0.8)
    if variant == 'breach':
        fig = S.mask()
        fig.limb((52, 196), (54, 120), 4.5, 3.6).limb((50, 196), (40, 170), 2, 2).limb((58, 196), (68, 168), 2, 2)
        fig.ell(56, 112, 6, 6).poly([(50, 108), (63, 106), (74, 64)])
        fig.chain([(52, 128), (40, 150), (36, 176)], [2, 1.6, 1.3]).chain([(56, 128), (70, 150), (74, 178)], [2, 1.6, 1.3])
        S.paint(S.mask().rect(26, 58, 86, 196).arr(), C(.30, .05, .04))
        S.paint(fig.arr(), C(.01, .005, .005))
    # desk
    S.paint(S.mask().poly([(0, 196), (W, 196), (W, 214), (0, 214)]).arr(), C(.17, .16, .15))
    S.paint(S.mask().rect(0, 214, W, H).arr(), C(.06, .06, .065))
    S.paint(S.mask().poly([(20, 200), (150, 200), (146, 188), (26, 188)]).arr(), C(.10, .10, .11))
    btn = S.mask()
    for k in range(18):
        btn.circ(34 + (k % 9) * 12, 192 + (k // 9) * 5, 1.4)
    S.paint(btn.arr(), C(.9, .3, .2))
    S.paint(S.mask().poly([(176, 205), (300, 205), (304, 213), (172, 213)]).arr(), C(.12, .12, .13))
    keys = S.mask()
    for k in range(30):
        keys.rect(180 + (k % 15) * 8, 206.5 + (k // 15) * 3, 185 + (k % 15) * 8, 208 + (k // 15) * 3)
    S.paint(keys.arr(), C(.30, .30, .31))
    S.paint(S.mask().rect(318, 186, 330, 202).arr(), C(.40, .38, .34))
    S.paint(S.mask().ell(324, 186, 6, 1.6).arr(), C(.10, .07, .05))
    S.paint(S.mask().poly([(352, 200), (392, 196), (398, 206), (356, 210)]).arr(), C(.62, .60, .55))
    S.paint(S.mask().ell(430, 205, 14, 4).arr(), C(.75, .65, .05))
    S.paint(S.mask().ell(430, 200, 9, 6).rect(421, 200, 439, 204).arr(), C(.85, .08, .05))
    # the Manager, from behind (absent in breach)
    chair = S.mask().poly([(286, 176), (292, 168), (372, 168), (378, 176), (384, 270), (280, 270)]).arr()
    if variant != 'breach':
        mgr = S.mask().ell(332, 150, 16, 19).poly([(298, 182), (310, 170), (354, 170), (366, 182), (370, 200), (294, 200)])
        ma = mgr.arr()
        S.volume(ma, C(.02, .02, .025), C(.10, .10, .11), blur=4, light=(0, -2))
        hs = S.mask().line([(318, 148), (322, 133), (332, 129), (342, 133), (346, 148)], 2.2, caps=False).ell(316, 152, 3.8, 6).ell(348, 152, 3.8, 6).arr()
        S.paint(hs, C(.02, .02, .02))
        S.rim(ma, tint * 0.9, -1, -1, 0.9, blur=0.8)
        S.rim(hs, tint * 0.7, -1, -1, 0.6, blur=0.6)
    else:
        chair = S.mask().poly([(300, 180), (310, 170), (352, 172), (360, 182), (364, 270), (296, 270)]).arr()
    S.volume(chair, C(.015, .015, .02), C(.08, .08, .09), blur=6, light=(0, -3))
    S.rim(chair, tint * 0.5, -1, -1, 0.5)
    # light
    srcs_l = [(x, y, 230, 0.34, tint) for (x, y) in srcs]
    if variant == 'breach':
        srcs_l.append((30, 20, 520, 1.1, C(1, .15, .08)))
        amb = 0.18
    elif variant == 'dawn':
        srcs_l.append((0, 80, 600, 1.25, C(1, .80, .55)))
        amb = 0.42
    else:
        amb = 0.22
    S.light(srcs_l, ambient=amb)
    for (x, y) in srcs:
        S.glow(S.mask().rect(x - 32, y - 24, x + 32, y + 24).arr(), tint, 8, 0.35)
    S.add(S.noise(40, 2, seed=911)[..., None] * C(.02, .03, .03))
    S.vignette(0.65)
    S.finish(out('ui', variant + '.png'), ncol=64, grain=0.02, dither=0.035)


FRAMES = ('calm', 'alt', 'agit')
SUBJECTS = {
    'doctor': lambda: [doctor_insane(f) for f in FRAMES],
    'glass': lambda: [glass_man(f) for f in FRAMES],
    'sad': lambda: [sad_guy(f) for f in FRAMES],
    'guilt': lambda: [guilt(f) for f in FRAMES],
    'locust': lambda: [locust(f) for f in FRAMES],
    'listener': lambda: [listener(f) for f in FRAMES],
    'manager': manager,
    'tmf': tmf_squad,
    'room': lambda: [control_room(v) for v in ('title', 'breach', 'dawn')],
}

if __name__ == '__main__':
    names = sys.argv[1:] or list(SUBJECTS)
    for n in names:
        SUBJECTS[n]()
        print('rendered', n)
