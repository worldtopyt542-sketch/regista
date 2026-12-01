"""Sfondi spaziali generati da noi (nessuna licenza di terzi): nebulosa a rumore frattale + campo di stelle,
in 2160x3840, poi clip con zoom lento come le foto. Ultima riserva quando non c'e' un filmato nitido."""
import os, subprocess
import numpy as np

W, H = 2160, 3840

# coppie di colori (gas, bordo) in RGB 0-1: viola/blu, rosso/oro, ciano/verde, rosa/blu notte
TAVOLOZZE = (((0.45, 0.15, 0.75), (0.10, 0.35, 0.95)), ((0.85, 0.25, 0.10), (1.00, 0.70, 0.25)),
             ((0.10, 0.70, 0.80), (0.20, 0.85, 0.45)), ((0.90, 0.30, 0.60), (0.15, 0.20, 0.70)))


def _ingrandisci(g, h, w):
    """Interpolazione bilineare di una griglia piccola fino a h x w."""
    gy, gx = g.shape
    y = np.linspace(0, gy - 1, h)
    x = np.linspace(0, gx - 1, w)
    y0, x0 = np.floor(y).astype(int), np.floor(x).astype(int)
    y1, x1 = np.minimum(y0 + 1, gy - 1), np.minimum(x0 + 1, gx - 1)
    fy, fx = (y - y0)[:, None], (x - x0)[None, :]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)  # smoothstep: niente spigoli
    a, b = g[y0][:, x0], g[y0][:, x1]
    c, d = g[y1][:, x0], g[y1][:, x1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def rumore(rng, h, w, ottave=7, base=3):
    out, amp, tot = np.zeros((h, w), np.float32), 1.0, 0.0
    for o in range(ottave):
        k = base * 2 ** o
        out += amp * _ingrandisci(rng.random((k * 16 // 9 + 2, k + 2)).astype(np.float32), h, w)
        tot += amp
        amp *= 0.55
    return out / tot


def immagine(seme, h=H, w=W):
    """Ritorna un array h x w x 3 (0-255) con nebulosa e stelle."""
    rng = np.random.default_rng(seme)
    gas, bordo = (np.array(c, np.float32) for c in TAVOLOZZE[seme % len(TAVOLOZZE)])
    n1, n2 = rumore(rng, h, w), rumore(rng, h, w, ottave=8, base=4)
    filamenti = (1 - np.abs(2 * n2 - 1)) ** 4  # creste sottili, come i filamenti di gas
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cy, cx = rng.uniform(0.3, 0.7) * h, rng.uniform(0.3, 0.7) * w
    nucleo = np.exp(-(((yy - cy) / (0.35 * h)) ** 2 + ((xx - cx) / (0.45 * w)) ** 2))
    dens = np.clip((n1 - 0.38) * 2.4, 0, 1) ** 1.4 * (0.35 + 0.9 * nucleo) + filamenti * 0.55 * nucleo
    tinta = rumore(rng, h, w, ottave=4)[..., None]
    img = dens[..., None] * (gas * (1 - tinta) + bordo * tinta) * 1.4
    img += (nucleo ** 3)[..., None] * np.array([1.0, 0.9, 0.8], np.float32) * 0.35  # cuore luminoso
    del yy, xx
    # stelle: tante piccole + poche con alone
    n = h * w // 1200
    ys, xs = rng.integers(0, h, n), rng.integers(0, w, n)
    img[ys, xs] += rng.random((n, 1)).astype(np.float32) ** 2 * np.array([0.9, 0.95, 1.0], np.float32)
    for _ in range(60):
        cy, cx, r = rng.integers(0, h), rng.integers(0, w), rng.integers(2, 7)
        y0, y1, x0, x1 = max(cy - 6 * r, 0), min(cy + 6 * r, h), max(cx - 6 * r, 0), min(cx + 6 * r, w)
        yy, xx = np.mgrid[y0:y1, x0:x1]
        d2 = ((yy - cy) ** 2 + (xx - cx) ** 2) / float(r * r)
        img[y0:y1, x0:x1] += (np.exp(-d2 * 3) * 1.2 + np.exp(-d2 * 0.25) * 0.15)[..., None] * np.array([1, 0.95, 0.9])
    return (np.clip(img, 0, 1) ** 0.85 * 255).astype(np.uint8)


def salva_png(arr, path):
    h, w, _ = arr.shape
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                    "-i", "-", path], input=arr.tobytes(), check=True)
    return path


def clip_generata(dest, seme, secondi=10):
    """Clip 9:16 da un'immagine generata; ritorna info come le altre fonti."""
    import fonti
    png = os.path.splitext(dest)[0] + "_gen.png"
    salva_png(immagine(seme), png)
    fonti.foto_in_clip(png, dest, secondi=secondi)
    return {"id": f"gen:{seme}", "src": "generata", "foto": True, "credito": "animazione originale",
            "fonte": "Original generated animation (no third-party footage)", "centro_x": 0.5}
