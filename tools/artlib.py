"""
artlib — a tiny procedural pixel-art renderer for THE OBSERVATION WING.

Scenes are composed in float RGB at a low "pixel" resolution (default
320x240). Shapes are drawn as anti-aliased coverage masks (supersampled
4x, then box-filtered down), shaded with gradients / volume / rim light,
lit by point lights, and finally quantized to a small palette with
ordered (Bayer) dithering so the result reads as hand-made pixel art.
"""

import math
import random

import numpy as np
from PIL import Image, ImageDraw

BAYER4 = (np.array([[0, 8, 2, 10],
                    [12, 4, 14, 6],
                    [3, 11, 1, 9],
                    [15, 7, 13, 5]], np.float32) / 16.0) - 0.47


def C(*rgb):
    """Colour helper: C(r,g,b) with 0..1 floats -> float32 array."""
    return np.array(rgb, np.float32)


def hexc(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def gblur(a, sigma):
    """Separable gaussian blur for HxW or HxWxN float arrays."""
    if sigma <= 0:
        return a
    r = int(3 * sigma) + 1
    x = np.arange(-r, r + 1, dtype=np.float32)
    k = np.exp(-(x ** 2) / (2 * sigma ** 2))
    k /= k.sum()
    out = a.astype(np.float32)
    for axis in (0, 1):
        pad = [(0, 0)] * out.ndim
        pad[axis] = (r, r)
        p = np.pad(out, pad, mode='edge')
        acc = np.zeros_like(out)
        n = out.shape[axis]
        for i in range(2 * r + 1):
            sl = [slice(None)] * out.ndim
            sl[axis] = slice(i, i + n)
            acc += k[i] * p[tuple(sl)]
        out = acc
    return out


def shift(a, dx, dy):
    """Integer shift with zero fill (for rim lighting / offsets)."""
    out = np.zeros_like(a)
    h, w = a.shape[:2]
    dx, dy = int(round(dx)), int(round(dy))
    xs0, xs1 = max(0, -dx), min(w, w - dx)
    ys0, ys1 = max(0, -dy), min(h, h - dy)
    xd0, yd0 = max(0, dx), max(0, dy)
    if xs1 > xs0 and ys1 > ys0:
        out[yd0:yd0 + (ys1 - ys0), xd0:xd0 + (xs1 - xs0)] = a[ys0:ys1, xs0:xs1]
    return out


def bezier(p0, p1, p2, p3, n=24):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x = u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0]
        y = u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]
        pts.append((x, y))
    return pts


class Mask:
    """Anti-aliased coverage mask, drawn at supersampled resolution."""

    def __init__(self, sc, blur=0.0):
        self.sc = sc
        self.blur = blur
        s = sc.ss
        self.im = Image.new('L', (sc.w * s, sc.h * s), 0)
        self.d = ImageDraw.Draw(self.im)

    def _p(self, p):
        s = self.sc.ss
        return (p[0] * s, p[1] * s)

    def ell(self, cx, cy, rx, ry, v=255):
        s = self.sc.ss
        self.d.ellipse([(cx - rx) * s, (cy - ry) * s, (cx + rx) * s, (cy + ry) * s], fill=v)
        return self

    def circ(self, cx, cy, r, v=255):
        return self.ell(cx, cy, r, r, v)

    def ell_rot(self, cx, cy, rx, ry, ang, v=255, n=56):
        a = math.radians(ang)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for i in range(n):
            t = 2 * math.pi * i / n
            x, y = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
        return self.poly(pts, v)

    def poly(self, pts, v=255):
        self.d.polygon([self._p(p) for p in pts], fill=v)
        return self

    def rect(self, x0, y0, x1, y1, v=255):
        s = self.sc.ss
        self.d.rectangle([x0 * s, y0 * s, x1 * s, y1 * s], fill=v)
        return self

    def line(self, pts, w, v=255, caps=True):
        s = self.sc.ss
        pp = [self._p(p) for p in pts]
        self.d.line(pp, fill=v, width=max(1, int(round(w * s))), joint='curve')
        if caps and w * s > 2:
            r = w * s / 2
            for (x, y) in (pp[0], pp[-1]):
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=v)
        return self

    def limb(self, p0, p1, r0, r1, v=255):
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        L = math.hypot(dx, dy) or 1e-6
        nx, ny = -dy / L, dx / L
        self.poly([(p0[0] + nx * r0, p0[1] + ny * r0), (p1[0] + nx * r1, p1[1] + ny * r1),
                   (p1[0] - nx * r1, p1[1] - ny * r1), (p0[0] - nx * r0, p0[1] - ny * r0)], v)
        self.circ(p0[0], p0[1], r0, v)
        self.circ(p1[0], p1[1], r1, v)
        return self

    def chain(self, pts, radii, v=255):
        if not isinstance(radii, (list, tuple)):
            radii = [radii] * len(pts)
        for i in range(len(pts) - 1):
            self.limb(pts[i], pts[i + 1], radii[i], radii[i + 1], v)
        return self

    def bez(self, p0, p1, p2, p3, w0, w1, v=255, n=24):
        pts = bezier(p0, p1, p2, p3, n)
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            self.limb(pts[i], pts[i + 1], (w0 + (w1 - w0) * t0) / 2, (w0 + (w1 - w0) * t1) / 2, v)
        return self

    def arr(self):
        sc = self.sc
        a = np.asarray(self.im.resize((sc.w, sc.h), Image.BOX), np.float32) / 255.0
        if self.blur:
            a = gblur(a, self.blur)
        return np.clip(a, 0, 1)


class Scene:
    def __init__(self, w=320, h=240, ss=4, seed=0):
        self.w, self.h, self.ss = w, h, ss
        self.c = np.zeros((h, w, 3), np.float32)
        self.rng = np.random.default_rng(seed)
        random.seed(seed)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        self.xx, self.yy = xx + 0.5, yy + 0.5

    # ------------------------------------------------------------ masks
    def mask(self, blur=0.0):
        return Mask(self, blur)

    # ------------------------------------------------------------ fields
    def lin(self, c0, c1, p0, p1):
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        L2 = dx * dx + dy * dy or 1e-6
        t = np.clip(((self.xx - p0[0]) * dx + (self.yy - p0[1]) * dy) / L2, 0, 1)
        return c0 + (c1 - c0) * t[..., None]

    def rad(self, c0, c1, center, r, power=1.0):
        d = np.hypot(self.xx - center[0], self.yy - center[1]) / r
        t = np.clip(d, 0, 1) ** power
        return c0 + (c1 - c0) * t[..., None]

    def noise(self, scale, octaves=3, persistence=0.5, seed=None):
        rng = np.random.default_rng(seed) if seed is not None else self.rng
        total = np.zeros((self.h, self.w), np.float32)
        amp, norm, s = 1.0, 0.0, float(scale)
        for _ in range(octaves):
            gw = max(2, int(self.w / s) + 2)
            gh = max(2, int(self.h / s) + 2)
            g = rng.random((gh, gw)).astype(np.float32)
            im = Image.fromarray(g, 'F').resize((self.w, self.h), Image.BICUBIC)
            total += np.asarray(im, np.float32) * amp
            norm += amp
            amp *= persistence
            s = max(1.0, s / 2)
        return np.clip(total / norm, 0, 1)

    # ------------------------------------------------------------ paint ops
    def fill(self, color):
        self.c[:] = color

    def paint(self, m, color, alpha=1.0):
        a = (m * alpha)[..., None]
        self.c = self.c * (1 - a) + np.asarray(color, np.float32) * a

    def volume(self, m, c_dark, c_light, blur=3.0, light=(0, 0), gamma=1.0, alpha=1.0):
        """Fake rounded volume: interior brighter, shifted toward the light."""
        b = gblur(m, blur)
        if light != (0, 0):
            b = shift(b, light[0], light[1])
        t = np.clip(b * 1.15, 0, 1) ** gamma
        col = c_dark + (c_light - c_dark) * t[..., None]
        self.paint(m, col, alpha)

    def rim(self, m, color, dx, dy, strength=1.0, blur=0.6):
        """Light the edge of a mask that faces direction (dx,dy)."""
        edge = np.clip(m - shift(m, -dx, -dy), 0, 1)
        edge = gblur(edge, blur) if blur else edge
        self.c = self.c + edge[..., None] * np.asarray(color, np.float32) * strength

    def mul(self, field):
        f = np.asarray(field, np.float32)
        self.c = self.c * (f[..., None] if f.ndim == 2 else f)

    def add(self, field):
        f = np.asarray(field, np.float32)
        self.c = self.c + (f[..., None] if f.ndim == 2 else f)

    def darken(self, m, strength, blur=0.0):
        mm = gblur(m, blur) if blur else m
        self.c = self.c * (1 - np.clip(mm * strength, 0, 1))[..., None]

    def glow(self, m, color, radius, strength=1.0):
        g = gblur(m, radius)
        self.c = self.c + g[..., None] * np.asarray(color, np.float32) * strength

    def light(self, sources, ambient=0.3):
        """sources: (x, y, radius, intensity, (r,g,b))"""
        L = np.zeros((self.h, self.w, 3), np.float32) + np.asarray(ambient, np.float32)
        for (x, y, r, inten, col) in sources:
            d = np.hypot(self.xx - x, self.yy - y) / r
            f = np.clip(1 - d, 0, 1) ** 2 * inten
            L += f[..., None] * np.asarray(col, np.float32)
        self.c = self.c * L

    def vignette(self, strength=0.6, power=2.2):
        cx, cy = self.w / 2, self.h / 2
        d = np.hypot((self.xx - cx) / cx, (self.yy - cy) / cy) / math.sqrt(2)
        self.mul(1 - strength * np.clip(d, 0, 1) ** power)

    def beam(self, origin, target, w0, w1, color, strength=0.5, blur=3):
        """Volumetric light cone (additive)."""
        m = self.mask()
        dx, dy = target[0] - origin[0], target[1] - origin[1]
        L = math.hypot(dx, dy) or 1e-6
        nx, ny = -dy / L, dx / L
        m.poly([(origin[0] + nx * w0, origin[1] + ny * w0), (target[0] + nx * w1, target[1] + ny * w1),
                (target[0] - nx * w1, target[1] - ny * w1), (origin[0] - nx * w0, origin[1] - ny * w0)])
        a = gblur(m.arr(), blur)
        # fade along the beam
        t = np.clip(((self.xx - origin[0]) * dx + (self.yy - origin[1]) * dy) / (L * L), 0, 1)
        self.c = self.c + (a * (1 - t) ** 1.3)[..., None] * np.asarray(color, np.float32) * strength

    def tint(self, color, amount):
        self.c = self.c * (1 - amount) + self.c * np.asarray(color, np.float32) * amount

    def desaturate(self, amount):
        g = self.c.mean(axis=2, keepdims=True)
        self.c = self.c * (1 - amount) + g * amount

    # ------------------------------------------------------------ output
    def finish(self, path, ncol=40, dither=0.045, grain=0.02, mono_grain=True, scale=1, rgba_alpha=None):
        c = np.clip(self.c, 0, 1)
        if grain:
            if mono_grain:
                c = c + self.rng.normal(0, grain, (self.h, self.w, 1)).astype(np.float32)
            else:
                c = c + self.rng.normal(0, grain, (self.h, self.w, 3)).astype(np.float32)
            c = np.clip(c, 0, 1)
        img = Image.fromarray((c * 255 + 0.5).astype(np.uint8), 'RGB')
        q = img.quantize(colors=ncol, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        pal_all = np.array(q.getpalette(), np.float32).reshape(-1, 3) / 255.0
        used = np.unique(np.asarray(q))
        pal = pal_all[used]
        by = np.tile(BAYER4, (self.h // 4 + 1, self.w // 4 + 1))[:self.h, :self.w]
        cd = c + by[..., None] * dither
        d = ((cd[:, :, None, :] - pal[None, None, :, :]) ** 2).sum(-1)
        idx = d.argmin(-1).astype(np.uint8)
        if rgba_alpha is not None:
            rgb = (pal[idx] * 255 + 0.5).astype(np.uint8)
            a = (np.clip(rgba_alpha, 0, 1) * 255 + 0.5).astype(np.uint8)
            out = Image.fromarray(np.dstack([rgb, a]), 'RGBA')
        else:
            out = Image.fromarray(idx, 'P')
            out.putpalette((pal * 255 + 0.5).astype(np.uint8).flatten().tolist())
        if scale > 1:
            out = out.resize((self.w * scale, self.h * scale), Image.NEAREST)
        out.save(path, optimize=True)
        return out
