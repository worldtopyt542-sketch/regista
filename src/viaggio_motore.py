"""Motore del viaggio nello spazio (viaggio_motore.py): disegna un fotogramma 16:9 alla volta, tutto nostro.
La camera vola in avanti, la navicella resta al centro. Pianeti e lune sono sfere 3D con le mappe vere (NASA, USGS, Solar
System Scope), nebulose e galassie sono foto vere, i buchi neri piegano davvero la luce (traiettorie dei fotoni attorno a
un buco nero di Schwarzschild). I colori sono in luce lineare fino all'ultimo passo."""
import math, os
import cv2
import numpy as np
from numba import njit

W, H, FPS = 1920, 1080, 30
F = 1080.0                      # focale in pixel (~83 gradi in orizzontale)
CX, CY = W / 2, 455.0           # punto di fuga
NAVE = (W / 2, 640.0)           # centro della navicella
SCALA_NAVE = 0.70
cv2.setNumThreads(1)
LIN = ((np.arange(256) / 255.0) ** 2.2).astype(np.float32)


# ---------- disegno a basso livello ----------
@njit(cache=True, fastmath=True)
def _bil(tex, u, v):
    """Colore della mappa (0-1 x 0-1) con interpolazione; in orizzontale la mappa si richiude."""
    h, w = tex.shape[0], tex.shape[1]
    x = (u - math.floor(u)) * w - 0.5
    y = min(max(v * h - 0.5, 0.0), h - 1.001)
    x0 = math.floor(x); y0 = int(y); fx = x - x0; fy = y - y0
    a = int(x0) % w; b = (a + 1) % w
    k00 = (1 - fx) * (1 - fy); k01 = fx * (1 - fy); k10 = (1 - fx) * fy; k11 = fx * fy
    return (tex[y0, a, 0] * k00 + tex[y0, b, 0] * k01 + tex[y0 + 1, a, 0] * k10 + tex[y0 + 1, b, 0] * k11,
            tex[y0, a, 1] * k00 + tex[y0, b, 1] * k01 + tex[y0 + 1, a, 1] * k10 + tex[y0 + 1, b, 1] * k11,
            tex[y0, a, 2] * k00 + tex[y0, b, 2] * k01 + tex[y0 + 1, a, 2] * k10 + tex[y0 + 1, b, 2] * k11)


@njit(cache=True, fastmath=True)
def _cielo(out, tex, m, f, cx, cy, forza):
    """Sfondo lontano: la Via Lattica guardata nella direzione m."""
    h, w = out.shape[0], out.shape[1]
    for y in range(h):
        for x in range(w):
            dx = (x - cx) / f; dy = (y - cy) / f
            n = 1.0 / math.sqrt(dx * dx + dy * dy + 1)
            a = (m[0, 0] * dx + m[0, 1] * dy + m[0, 2]) * n
            b = (m[1, 0] * dx + m[1, 1] * dy + m[1, 2]) * n
            c = (m[2, 0] * dx + m[2, 1] * dy + m[2, 2]) * n
            r, g, bl = _bil(tex, math.atan2(a, c) / (2 * math.pi) + 0.5, math.asin(max(-1.0, min(1.0, b))) / math.pi + 0.5)
            out[y, x, 0] = r * forza; out[y, x, 1] = g * forza; out[y, x, 2] = bl * forza


@njit(cache=True, fastmath=True)
def _stelle(img, st, col, dist, vel, prof, f, cx, cy, lung, luce):
    """Stelle che scorrono: ogni stella e' una scia dal punto di adesso a quello di un attimo prima."""
    h, w = img.shape[0], img.shape[1]
    for i in range(st.shape[0]):
        z = (st[i, 2] - dist) % prof + 0.6
        z2 = z + vel * lung
        x0 = cx + f * st[i, 0] / z; y0 = cy + f * st[i, 1] / z
        x1 = cx + f * st[i, 0] / z2; y1 = cy + f * st[i, 1] / z2
        if (x1 < -20 or x1 > w + 20 or y1 < -20 or y1 > h + 20):
            continue
        dx = x0 - x1; dy = y0 - y1
        L = math.sqrt(dx * dx + dy * dy)
        if L > 420:
            dx *= 420 / L; dy *= 420 / L; L = 420.0
        r = min(2.1, 0.62 + 5.0 * st[i, 3] / z)          # raggio del tratto
        dentro = min(1.0, (prof - z) / (prof * 0.25)) * min(1.0, z / 1.6)
        e = luce * st[i, 3] * dentro * min(1.6, 0.16 + 9.0 / z) / (1 + L * 0.012)
        n = int(L / 0.8) + 1
        e2 = e * (1.0 if n == 1 else 0.70)
        ri = int(r * 2.2) + 1
        for k in range(n):
            t = k / max(1, n - 1)
            px = x1 + dx * t; py = y1 + dy * t
            g = e2 * (0.18 + 0.82 * t) if n > 1 else e2
            ix = int(px); iy = int(py)
            for yy in range(max(0, iy - ri), min(h, iy + ri + 1)):
                for xx in range(max(0, ix - ri), min(w, ix + ri + 1)):
                    q = ((xx - px) ** 2 + (yy - py) ** 2) / (r * r)
                    if q < 5:
                        a = g * math.exp(-q * 1.4)
                        img[yy, xx, 0] += a * col[i, 0]; img[yy, xx, 1] += a * col[i, 1]; img[yy, xx, 2] += a * col[i, 2]


@njit(cache=True, fastmath=True)
def _sfera(img, tex, notte, C, R, rot, giro, luce, f, cx, cy, atm, atm_f, emette, colore, anello, nor, ambiente, vela):
    """Sfera 3D con mappa, luce, atmosfera, lato notturno e (se c'e') anelli con le ombre giuste."""
    h, w = img.shape[0], img.shape[1]
    con_anello = anello.shape[0] > 1
    con_notte = notte.shape[0] > 1
    est = R * (2.4 if con_anello else 1.0 + 0.10 * (atm_f > 0))
    Z = C[2]
    if Z < 0.05:
        return
    d2 = C[0] ** 2 + C[1] ** 2 + Z * Z
    # La prospettiva allunga le sfere lontane dal centro (sembrano uova): il disco si disegna tondo, come lo
    # vedrebbe chi si gira a guardarlo. (ax, ay, az) e' la direzione del centro, (e.., g..) destra e basso visti da li'.
    d = math.sqrt(d2)
    ax = C[0] / d; ay = C[1] / d; az = Z / d
    e = math.sqrt(ax * ax + az * az)
    ex = az / e; ez = -ax / e
    gx = -ay * ax / e; gy = e; gz = -ay * az / e
    sx = cx + f * C[0] / Z; sy = cy + f * C[1] / Z
    r = f * est / math.sqrt(max(d2 - est * est, 0.02 * d2)) + 4
    x0 = int(max(0.0, min(float(w), sx - r))); x1 = int(max(0.0, min(float(w), sx + r + 1)))
    y0 = int(max(0.0, min(float(h), sy - r))); y1 = int(max(0.0, min(float(h), sy + r + 1)))
    lx, ly, lz = luce[0], luce[1], luce[2]
    for y in range(y0, y1):
        for x in range(x0, x1):
            qx = (x - sx) / f; qy = (y - sy) / f
            n = 1.0 / math.sqrt(qx * qx + qy * qy + 1)
            dx = (ax + qx * ex + qy * gx) * n; dy = (ay + qy * gy) * n; dz = (az + qx * ez + qy * gz) * n
            b = dx * C[0] + dy * C[1] + dz * Z
            p2 = d2 - b * b
            dist = math.sqrt(max(p2, 0.0))
            px = b / f * n                                  # quanto e' largo un pixel laggiu'
            al = min(1.0, max(0.0, (R - dist) / px + 0.5)) if b > 0 else 0.0
            cr = cg = cb = 0.0
            ts = 1e9
            if al > 0:
                ts = b - math.sqrt(max(R * R - p2, 0.0))
                nx = (dx * ts - C[0]) / R; ny = (dy * ts - C[1]) / R; nz = (dz * ts - Z) / R
                q = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz); nx *= q; ny *= q; nz *= q
                bx = rot[0, 0] * nx + rot[0, 1] * ny + rot[0, 2] * nz
                by = rot[1, 0] * nx + rot[1, 1] * ny + rot[1, 2] * nz
                bz = rot[2, 0] * nx + rot[2, 1] * ny + rot[2, 2] * nz
                u = math.atan2(bx, -bz) / (2 * math.pi) + 0.5 + giro
                v = math.asin(max(-1.0, min(1.0, by))) / math.pi + 0.5
                cr, cg, cb = _bil(tex, u, v)
                mu = max(0.0, -(nx * dx + ny * dy + nz * dz))    # 1 al centro del disco, 0 al bordo
                if emette > 0:                                     # stella: due trame che scorrono, bordo piu' scuro
                    r2, g2, b2 = _bil(tex, u * 1.0 + 0.37 - giro * 1.6, 1 - v)
                    k = emette * (0.30 + 0.70 * mu ** 0.55)
                    l1 = 0.3 * cr + 0.6 * cg + 0.1 * cb; l2 = 0.3 * r2 + 0.6 * g2 + 0.1 * b2
                    s = 0.45 + 1.1 * (0.6 * l1 + 0.4 * l2)
                    s = s * s
                    cr = k * s * colore[0]; cg = k * s ** 1.12 * colore[1]; cb = k * s ** 1.3 * colore[2]
                else:
                    nl = nx * lx + ny * ly + nz * lz
                    di = max(0.0, min(1.0, (nl + 0.04) / 1.04))
                    if con_anello and di > 0:                      # ombra degli anelli sul pianeta
                        den = lx * nor[0] + ly * nor[1] + lz * nor[2]
                        hx = dx * ts - C[0]; hy = dy * ts - C[1]; hz = dz * ts - Z
                        tt = -(hx * nor[0] + hy * nor[1] + hz * nor[2]) / den
                        if tt > 0:
                            rr = math.sqrt((hx + lx * tt) ** 2 + (hy + ly * tt) ** 2 + (hz + lz * tt) ** 2) / R
                            if 1.24 < rr < 2.27:
                                di *= 1 - 0.75 * anello[int((rr - 1.24) / 1.03 * (anello.shape[0] - 1)), 3]
                    k = di * 1.25 + ambiente
                    er = cr; eg = cg; eb = cb
                    cr = cr * k * colore[0]; cg = cg * k * colore[1]; cb = cb * k * colore[2]
                    if con_notte and nl < 0.12:
                        q1, q2, q3 = _bil(notte, u, v)
                        s = min(1.0, (0.12 - nl) * 4) * 1.6
                        cr += q1 * s; cg += q2 * s * 0.85; cb += q3 * s * 0.6
                    if vela > 0:                                  # foschia (Titano, Venere)
                        s = vela * (0.35 + 0.65 * (1 - mu)) * (di + ambiente)
                        cr = cr * (1 - vela) + atm[0] * s; cg = cg * (1 - vela) + atm[1] * s; cb = cb * (1 - vela) + atm[2] * s
                    s = atm_f * (1 - mu) ** 3 * max(0.0, min(1.0, nl * 1.3 + 0.25))
                    cr += atm[0] * s; cg += atm[1] * s; cb += atm[2] * s
            elif atm_f > 0 and b > 0 and emette == 0:              # alone dell'aria fuori dal bordo
                q = (dist - R) / (R * 0.024)
                if q < 4.5:
                    nx = (dx * b - C[0]) / dist; ny = (dy * b - C[1]) / dist; nz = (dz * b - Z) / dist
                    s = atm_f * 0.55 * math.exp(-q) * max(0.0, min(1.0, (nx * lx + ny * ly + nz * lz) * 1.3 + 0.3))
                    img[y, x, 0] += atm[0] * s; img[y, x, 1] += atm[1] * s; img[y, x, 2] += atm[2] * s
            ar = 0.0
            if con_anello:
                den = dx * nor[0] + dy * nor[1] + dz * nor[2]
                if abs(den) > 1e-5:
                    ta = (C[0] * nor[0] + C[1] * nor[1] + Z * nor[2]) / den
                    if ta > 0:
                        hx = dx * ta - C[0]; hy = dy * ta - C[1]; hz = dz * ta - Z
                        rr = math.sqrt(hx * hx + hy * hy + hz * hz) / R
                        if 1.24 < rr < 2.27:
                            i = (rr - 1.24) / 1.03 * (anello.shape[0] - 1.01)
                            i0 = int(i); fi = i - i0
                            ar = anello[i0, 3] * (1 - fi) + anello[i0 + 1, 3] * fi
                            bb = hx * lx + hy * ly + hz * lz                # ombra del pianeta sugli anelli
                            om = 1.0
                            if bb < 0:
                                pp = math.sqrt(max(0.0, rr * rr * R * R - bb * bb)) / R
                                om = min(1.0, max(0.04, (pp - 0.96) / 0.08))
                            g0 = 0.95 * om * (1.0 if (den * (lx * nor[0] + ly * nor[1] + lz * nor[2])) < 0 else 0.55)
                            r1 = (anello[i0, 0] * (1 - fi) + anello[i0 + 1, 0] * fi) * g0
                            g1 = (anello[i0, 1] * (1 - fi) + anello[i0 + 1, 1] * fi) * g0
                            b1 = (anello[i0, 2] * (1 - fi) + anello[i0 + 1, 2] * fi) * g0
                            if al > 0 and ta > ts:
                                ar *= 1 - al
                                img[y, x, 0] = img[y, x, 0] * (1 - ar) + r1 * ar; img[y, x, 1] = img[y, x, 1] * (1 - ar) + g1 * ar; img[y, x, 2] = img[y, x, 2] * (1 - ar) + b1 * ar
                                ar = 0.0
            if al > 0:
                img[y, x, 0] = img[y, x, 0] * (1 - al) + cr * al; img[y, x, 1] = img[y, x, 1] * (1 - al) + cg * al; img[y, x, 2] = img[y, x, 2] * (1 - al) + cb * al
            if ar > 0:
                img[y, x, 0] = img[y, x, 0] * (1 - ar) + r1 * ar; img[y, x, 1] = img[y, x, 1] * (1 - ar) + g1 * ar; img[y, x, 2] = img[y, x, 2] * (1 - ar) + b1 * ar


@njit(cache=True, fastmath=True)
def _alone(img, x, y, r, col, forza, t):
    """Corona luminosa di una stella: cala con la distanza, con raggi appena mossi."""
    h, w = img.shape[0], img.shape[1]
    est = r * 7 + 60
    for yy in range(max(0, int(y - est)), min(h, int(y + est))):
        for xx in range(max(0, int(x - est)), min(w, int(x + est))):
            dx = xx - x; dy = yy - y
            d = math.sqrt(dx * dx + dy * dy)
            if d >= est:
                continue
            a = math.atan2(dy, dx)
            q = max(0.0, d / r - 1)
            ra = 1 + 0.22 * math.sin(a * 7 + t * 0.21) * math.sin(a * 3 - t * 0.13 + 1) + 0.12 * math.sin(a * 19 - t * 0.3)
            s = forza * (0.75 * math.exp(-q * 3.2 / ra) + 0.16 / (1 + q * q * 2.5)) * (1 - d / est) ** 1.5
            img[yy, xx, 0] += s * col[0]; img[yy, xx, 1] += s * col[1]; img[yy, xx, 2] += s * col[2]


@njit(cache=True, fastmath=True)
def _buco(out, al, tex, m, C, R, f, cx, cy, nor, ax, ay, x0, y0, passo, tempo, forza_cielo, rumore):
    """Buco nero: ogni raggio di luce viene seguito mentre curva; R = raggio dell'orizzonte."""
    h, w = out.shape[0], out.shape[1]
    nh, nw = rumore.shape
    for j in range(h):
        for i in range(w):
            dx = (x0 + (i + 0.5) * passo - cx) / f; dy = (y0 + (j + 0.5) * passo - cy) / f
            n = 1.0 / math.sqrt(dx * dx + dy * dy + 1)
            vx = dx * n; vy = dy * n; vz = n
            b = vx * C[0] + vy * C[1] + vz * C[2]
            # si parte dal punto a 16 raggi dal buco (piu' lontano la luce va dritta)
            px = (0 - C[0]) / R; py = (0 - C[1]) / R; pz = (0 - C[2]) / R
            d2 = px * px + py * py + pz * pz
            bb = b / R
            imp2 = d2 - bb * bb
            lim = 16.0
            bordo = min(1.0, max(0.0, (13.0 - math.sqrt(max(imp2, 0.0))) / 4.0))
            if bordo <= 0:
                al[j, i] = 0; continue
            if d2 > lim * lim:
                s = bb - math.sqrt(max(lim * lim - imp2, 0.0))
                px += vx * s; py += vy * s; pz += vz * s
            hx = py * vz - pz * vy; hy = pz * vx - px * vz; hz = px * vy - py * vx
            h2 = hx * hx + hy * hy + hz * hz
            cr = cg = cb = 0.0; tr = 1.0; preso = False
            lato = px * nor[0] + py * nor[1] + pz * nor[2]
            for k in range(260):
                r2 = px * px + py * py + pz * pz
                r = math.sqrt(r2)
                if r < 1.0:
                    preso = True; break
                if r > lim + 1 and k > 3:
                    break
                dt = max(0.035, min(0.7, (r - 0.9) * 0.13))
                g = -1.5 * h2 / (r2 * r2 * r)
                vx += px * g * dt; vy += py * g * dt; vz += pz * g * dt
                qx = px + vx * dt; qy = py + vy * dt; qz = pz + vz * dt
                l2 = qx * nor[0] + qy * nor[1] + qz * nor[2]
                if lato * l2 < 0:                                     # attraversa il disco di gas
                    u = lato / (lato - l2)
                    ix = px + (qx - px) * u; iy = py + (qy - py) * u; iz = pz + (qz - pz) * u
                    rd = math.sqrt(ix * ix + iy * iy + iz * iz)
                    if 2.5 < rd < 10.5:
                        a1 = ix * ax[0] + iy * ax[1] + iz * ax[2]; a2 = ix * ay[0] + iy * ay[1] + iz * ay[2]
                        ang = math.atan2(a2, a1)
                        om = 1.5 / rd ** 1.5
                        fa = 0.0
                        for giri in range(2):                         # due copie sfalsate: il gas scorre senza strapparsi
                            tc = tempo / 14.0 + giri * 0.5
                            fr = tc - math.floor(tc)
                            aa = (ang - om * (fr - 0.5) * 14.0) / (2 * math.pi) + math.floor(tc) * 0.37 + giri * 0.21
                            q = rumore[int((rd - 2.5) / 8.0 * (nh - 1)), int((aa - math.floor(aa)) * nw) % nw]
                            fa += q * (1 - abs(2 * fr - 1))
                        d = min(1.0, (rd - 2.5) * 2.2) * min(1.0, (10.5 - rd) / 4.5)
                        den = d * (0.25 + 1.25 * fa)
                        # la parte che gira verso di noi e' piu' luminosa
                        tx = -a2 / rd; ty = a1 / rd
                        wx = ax[0] * tx + ay[0] * ty; wy = ax[1] * tx + ay[1] * ty; wz = ax[2] * tx + ay[2] * ty
                        be = 0.62 / math.sqrt(rd)
                        dop = 1.0 / (1 + be * (wx * vx + wy * vy + wz * vz))
                        e = den * dop ** 3 * (4.2 / rd) ** 1.7 * 1.5
                        cal = min(1.0, max(0.0, (rd - 2.5) / 6.5))
                        cr += tr * e * 1.0; cg += tr * e * (0.70 - 0.36 * cal); cb += tr * e * (0.42 - 0.34 * cal)
                        tr *= 1 - min(0.85, den * 0.7)
                lato = l2
                px, py, pz = qx, qy, qz
            if not preso:
                q = 1.0 / math.sqrt(vx * vx + vy * vy + vz * vz); vx *= q; vy *= q; vz *= q
                a = m[0, 0] * vx + m[0, 1] * vy + m[0, 2] * vz
                bbb = m[1, 0] * vx + m[1, 1] * vy + m[1, 2] * vz
                c = m[2, 0] * vx + m[2, 1] * vy + m[2, 2] * vz
                r1, g1, b1 = _bil(tex, math.atan2(a, c) / (2 * math.pi) + 0.5, math.asin(max(-1.0, min(1.0, bbb))) / math.pi + 0.5)
                cr += r1 * tr * forza_cielo; cg += g1 * tr * forza_cielo; cb += b1 * tr * forza_cielo
            out[j, i, 0] = cr; out[j, i, 1] = cg; out[j, i, 2] = cb; al[j, i] = bordo


# ---------- aiuti ----------
def rotaz(ax, ay, az):
    cx_, sx, cy_, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    X = np.array([[1, 0, 0], [0, cx_, -sx], [0, sx, cx_]]); Y = np.array([[cy_, 0, sy], [0, 1, 0], [-sy, 0, cy_]])
    Z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return (X @ Y @ Z).astype(np.float32)


def leggi(p, largo=None):
    a = cv2.imread(p, cv2.IMREAD_COLOR)
    if a is None:
        raise FileNotFoundError(p)
    if largo and a.shape[1] > largo:
        a = cv2.resize(a, (largo, round(a.shape[0] * largo / a.shape[1])), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(a, cv2.COLOR_BGR2RGB)


def piramide(a, minimo=64):
    """La stessa immagine sempre piu' piccola: da lontano si usa quella giusta (niente sfarfallio)."""
    out = [a]
    while out[-1].shape[1] > minimo * 2 and out[-1].shape[0] > 8:
        b = out[-1]
        out.append(cv2.resize(b, (max(1, b.shape[1] // 2), max(1, b.shape[0] // 2)), interpolation=cv2.INTER_AREA))
    return out


def morbido(x, a=0.0, b=1.0):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


def rumore_disco(seme=3, nh=256, nw=2048):
    """Trama del gas attorno al buco nero: striature lunghe nel senso della rotazione, continua fra 0 e 360 gradi."""
    rng = np.random.default_rng(seme)
    out = np.zeros((nh, nw), np.float32)
    for oh, ow, p in ((6, 3, .28), (16, 5, .27), (44, 9, .25), (110, 20, .20)):
        g = rng.random((oh, ow)).astype(np.float32)
        g = np.concatenate([g, g, g], 1)
        b = cv2.resize(g, (nw * 3, nh), interpolation=cv2.INTER_CUBIC)[:, nw:2 * nw]
        out += b * p
    return np.clip((out - out.min()) / (out.max() - out.min()), 0, 1) ** 1.6


def crea_sasso(seme):
    """Asteroide: sfera ammaccata, resa in 48 angoli di rotazione (rgb con alfa)."""
    rng = np.random.default_rng(seme + 40)
    n, L = 48, 200
    c = [(rng.standard_normal(3), rng.uniform(.10, .42), rng.uniform(.25, .75)) for _ in range(26)]
    c = [(v / np.linalg.norm(v), a, b) for v, a, b in c]
    fr = [(rng.standard_normal(3) * k, rng.uniform(0, 6)) for k in (2, 2, 3, 3, 5, 6, 9, 11, 17, 21)]
    sch = np.array([1.0, rng.uniform(.62, .85), rng.uniform(.7, .95)])
    yy, xx = np.mgrid[0:L, 0:L].astype(np.float32)
    x, y = (xx - L / 2 + .5) / (L * .40), (yy - L / 2 + .5) / (L * .40)

    def raggio(p):
        p = p / (np.linalg.norm(p, axis=-1, keepdims=True) + 1e-9)
        r = 1.0 / np.sqrt(((p / sch) ** 2).sum(-1))
        for (k, f) in fr:
            r = r + 0.10 / np.linalg.norm(k) * np.sin(p @ k * 1.8 + f)
        for v, prof, amp in c:
            a = np.arccos(np.clip(p @ v, -1, 1)) / (amp * .8)
            r = r - prof * .28 * np.exp(-(a * 1.5) ** 4) + prof * .07 * np.exp(-((a - 1) * 4) ** 2)
        return r
    out = []
    l = np.array([-.62, -.45, -.64]); l /= np.linalg.norm(l)
    for i in range(n):
        R = rotaz(0.5, 2 * np.pi * i / n, 0.3).astype(np.float64)
        z = np.sqrt(np.clip(1.45 - x * x - y * y, 0, None)); vivo = z > 0
        P = np.stack([x, y, -z], -1).astype(np.float64)
        for _ in range(7):                                   # si cerca la superficie lungo z
            rr = raggio(P @ R.T)
            zz = rr ** 2 - x * x - y * y
            vivo = zz > 0
            P[..., 2] = -np.sqrt(np.clip(zz, 1e-4, None)) * 0.6 + P[..., 2] * 0.4
        dzx = cv2.Sobel(P[..., 2].astype(np.float32), -1, 1, 0, scale=1 / 8) * (L * .40)
        dzy = cv2.Sobel(P[..., 2].astype(np.float32), -1, 0, 1, scale=1 / 8) * (L * .40)
        N = np.stack([dzx, dzy, -np.ones_like(dzx)], -1); N /= np.linalg.norm(N, axis=-1, keepdims=True)
        s = np.clip(N @ l, 0, 1) ** .85 * 1.0 + .035
        a = cv2.GaussianBlur(vivo.astype(np.float32), (3, 3), 0)
        out.append(np.dstack([s * .62, s * .55, s * .48, a]).astype(np.float32))
    return out


def crea_sassi(dest):
    """Foglio con 5 asteroidi in 48 angoli (assets/navicella3d/sassi.webp): si rifa' solo se cambia il disegno."""
    from concurrent.futures import ProcessPoolExecutor
    from PIL import Image
    with ProcessPoolExecutor() as p:
        righe = [np.concatenate(r, 1) for r in p.map(crea_sasso, range(5))]
    x = np.concatenate(righe, 0)
    x = np.dstack([np.clip(x[..., :3], 0, 1) ** (1 / 2.2), x[..., 3:]])
    Image.fromarray((np.clip(x, 0, 1) * 255).astype(np.uint8)).save(dest, quality=88, method=6, exact=True)


class Nave:
    """Le pose rese da src/navicella3d.py: 7 inclinazioni x 5 luci, mischiate in base a cosa c'e' intorno."""
    def __init__(self, cartella):
        self.pose = [-12, -8, -4, 0, 4, 8, 12]
        self.p, self.a = {}, {}
        lato = (int(960 * SCALA_NAVE), int(640 * SCALA_NAVE))
        for r in self.pose:
            for ps in "ESDAV":
                x = cv2.imread(os.path.join(cartella, f"{ps}_{r:+d}.webp"), cv2.IMREAD_UNCHANGED)
                a = x[..., 3:].astype(np.float32) / 255
                c = LIN[x[..., 2::-1]] * a
                self.p[ps, r] = cv2.resize(c, lato, interpolation=cv2.INTER_AREA)
                if ps == "E":
                    self.a[r] = cv2.resize(a, lato, interpolation=cv2.INTER_AREA)
        yy, xx = np.mgrid[0:lato[1], 0:lato[0]].astype(np.float32)
        self.lato = lato

    def disegna(self, img, t, rollio, luci, energia):
        """luci: (sinistra, destra, davanti) ognuna rgb. energia: quanto spingono i motori (0-1)."""
        rollio = float(np.clip(rollio, -11.9, 11.9))
        i = int((rollio + 12) // 4); f = (rollio + 12) / 4 - i
        bx = NAVE[0] + 5 * math.sin(t * 0.37); by = NAVE[1] + 7 * math.sin(t * 0.61) + 3 * math.sin(t * 1.13)
        w, h = self.lato
        acc_c = acc_a = acc_v = None
        for r, k in ((self.pose[i], 1 - f), (self.pose[i + 1], f)):
            if k < 0.004:
                continue
            c = self.p["E", r] + self.p["S", r] * luci[0] + self.p["D", r] * luci[1] + self.p["A", r] * luci[2]
            v = self.p["V", r] * (0.22 + 0.5 * luci.mean())
            M = cv2.getRotationMatrix2D((w / 2, h * 0.53), -(rollio - r), 1.0)
            M[0, 2] += bx - w / 2 - int(bx - w / 2); M[1, 2] += by - h / 2 - int(by - h / 2)
            c, a, v = (cv2.warpAffine(z, M, (w, h), flags=cv2.INTER_LINEAR) for z in (c, self.a[r], v))
            a = a[..., None] * k
            acc_c, acc_a, acc_v = (c * k, a, v * k) if acc_c is None else (acc_c + c * k, acc_a + a, acc_v + v * k)
        x0, y0 = int(bx - w / 2), int(by - h / 2)
        ca, sa = math.cos(math.radians(rollio)), math.sin(math.radians(rollio))
        ugelli = []
        for ux, uy, r in ((0, 160, 34), (-159, 146, 23), (159, 146, 23)):   # posizione degli ugelli nel disegno intero
            X, Y = ux * SCALA_NAVE, (uy - 20) * SCALA_NAVE
            ugelli.append((bx + X * ca - Y * sa, by + 20 * SCALA_NAVE + X * sa + Y * ca, r * SCALA_NAVE * 1.45))
        z = img[y0:y0 + h, x0:x0 + w]
        z *= 1 - acc_a
        z += acc_c + acc_v
        for n, (x, y, r) in enumerate(ugelli):
            tr = 1 + 0.07 * math.sin(t * 23 + n) + 0.05 * math.sin(t * 37.3 + 2 * n)
            _alone(img, x, y, r * (0.80 + 0.12 * energia) * tr, np.array([0.18, 0.55, 1.0], np.float32), 0.42 + 0.35 * energia, t * 6 + n)


# ---------- la scena ----------
class Scena:
    def __init__(self, risorse, nave, tappe, durata, seme=7):
        """tappe: [{tipo, mappa/foto, centro (secondo in cui e' piu' vicina), lato, ...}] in ordine di tempo."""
        self.ris, self.tappe, self.durata = risorse, tappe, durata
        self.cart_nave, self.nave = nave, Nave(nave)
        self.mem = {}
        rng = np.random.default_rng(seme)
        n = 4400
        self.prof = 130.0
        st = np.zeros((n, 4), np.float32)
        ang, rag = rng.uniform(0, 2 * np.pi, n), 1.6 + 78 * rng.random(n) ** 0.62
        st[:, 0], st[:, 1], st[:, 2] = rag * np.cos(ang), rag * np.sin(ang), rng.uniform(0, self.prof, n)
        st[:, 3] = 0.22 + 0.95 * rng.random(n) ** 3.2
        tinte = np.array([[.62, .76, 1], [.85, .92, 1], [1, .97, .9], [1, .84, .62], [1, .66, .48]], np.float32)
        self.st, self.st_col = st, tinte[rng.choice(5, n, p=(.24, .34, .24, .12, .06))]
        self.disco = rumore_disco()
        # velocita': piano vicino ai corpi, veloce nei tratti vuoti; si integra una volta per tutto il viaggio
        tt = np.arange(int(durata * FPS) + 2) / FPS
        v = np.full(len(tt), 46.0, np.float64)
        for p in tappe:
            v -= 32 * np.exp(-((tt - p["centro"] + 5) / 12.0) ** 2)
        self.vel = np.maximum(v, 12.0)
        self.dist = np.cumsum(self.vel) / FPS
        self.cielo_t = piramide(leggi(os.path.join(risorse, "cielo.jpg")).copy())[0]
        self.cielo_l = LIN[self.cielo_t]
        fuori = os.path.join(risorse, "cielo_fuori.jpg")
        self.cielo_f = LIN[leggi(fuori)] if os.path.exists(fuori) else self.cielo_l * 0.25
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        self.vig = (1 - 0.30 * morbido(d, 0.65, 1.45))[..., None].astype(np.float32)
        self.dith = (rng.random((H, W, 1), np.float32) - 0.5) * 0.9 + (rng.random((H, W, 3), np.float32) - 0.5) * 0.3
        # quando si esce dalla Via Lattica il cielo cambia: restano le galassie lontane
        self.uscita = next((p["centro"] - 45 for p in tappe if p.get("fuori")), None)
        self.rientro = next((p["centro"] - 60 for p in tappe if p.get("rientro")), None)

    def carica(self, chiave, fai):
        """Tiene in memoria solo le ultime mappe usate (un'ora di viaggio ne ha una cinquantina)."""
        if chiave not in self.mem:
            if len(self.mem) > 9:
                self.mem.pop(next(iter(self.mem)))
            self.mem[chiave] = fai()
        return self.mem[chiave]

    def mappa(self, nome, satura=1.0):
        """satura < 1 smorza i colori forzati di certe mappe scientifiche (Tritone)."""
        def fai():
            a = leggi(os.path.join(self.ris, nome + ".jpg"), 4096)
            if satura != 1:
                g = cv2.cvtColor(cv2.cvtColor(a, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)
                a = cv2.addWeighted(a, satura, g, 1 - satura, 0)
            return [LIN[x] for x in piramide(a)]
        return self.carica("m:" + nome, fai)

    def foto(self, p):
        def fai():
            a = leggi(os.path.join(self.ris, p["foto"] + ".jpg"), 3400)
            h, w = a.shape[:2]
            yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
            x, y = xx / w * 2 - 1, yy / h * 2 - 1
            rng = np.random.default_rng(len(p["foto"]))
            ond = cv2.resize(rng.random((7, 9)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC) - 0.5
            forma = p.get("forma", "nube")
            d = np.sqrt(x * x + y * y) if forma != "nube" else (np.abs(x) ** 2.6 + np.abs(y) ** 2.6) ** (1 / 2.6)
            m = 1 - morbido(d + ond * (0.34 if forma == "nube" else 0.10), p.get("sfuma", 0.45), 0.97)
            m *= (1 - morbido(np.abs(x), 0.86, 1.0)) * (1 - morbido(np.abs(y), 0.86, 1.0))
            nero = p.get("nero", 0.0)
            b = np.clip(a.astype(np.float32) - 255 * nero, 0, None) * (m[..., None] ** (1 / 2.2)) / (1 - nero)
            return piramide(b.astype(np.uint8))
        return self.carica("f:" + p["foto"], fai)

    def sasso(self, k):
        def fai():
            x = cv2.imread(os.path.join(self.cart_nave, "sassi.webp"), cv2.IMREAD_UNCHANGED)
            x = np.dstack([LIN[x[..., 2::-1]], x[..., 3:].astype(np.float32) / 255])
            return [[x[r * 200:r * 200 + 200, c * 200:c * 200 + 200] for c in range(48)] for r in range(5)]
        return self.carica("sassi", fai)[k]

    # --- ogni tappa: dove si trova adesso ---
    def posizione(self, p, t):
        """(x, y, z) in raggi del corpo. Da lontano cresce piano e regolare, poi passa di lato."""
        r = p.get("ritmo", 0.062)
        vicino = p.get("vicino", 3.6)
        dt = t - p["centro"]
        z = vicino * math.exp(-r * dt) if dt < 0 else vicino - vicino * r * dt
        return p["lato"] * p.get("dx", 2.05), p.get("dy", -0.35), z

    def sfera(self, img, p, t, cx, cy):
        X, Y, Z = self.posizione(p, t)
        if Z < 0.4 or abs(X) * F / Z - F * 1.0 / max(Z - .8, .3) * (2.4 if p.get("anelli") else 1.1) > W * 0.62:
            return None
        rpx = F / Z
        if p["tipo"] == "stella":
            col = np.array(p["colore"], np.float32)
            _alone(img, cx + F * X / Z, cy + F * Y / Z, max(rpx, 1.2), col, min(1.0, 0.35 + rpx / 40) * p.get("corona", 1.0), t)
        liv = self.mappa(p["mappa"], p.get("satura", 1.0))
        k = int(np.clip(math.log2(max(liv[0].shape[1] / max(2 * math.pi * rpx, 1), 1)) + 0.2, 0, len(liv) - 1))
        no = self.mappa(p["notte"])[min(k, 3)] if p.get("notte") else np.zeros((1, 1, 3), np.float32)
        an = np.zeros((1, 4), np.float32)
        nor = np.array([0, -1, 0], np.float32)
        rot = rotaz(p.get("incl", 0.35), 0, p.get("assez", 0.3) * p["lato"])
        if p.get("anelli"):
            an = self.carica("anelli", self._anelli)
            nor = -rot[1].astype(np.float32).copy()
        l = np.array(p.get("luce", (-0.80 * p["lato"], -0.36, -0.52)), np.float32)
        l /= np.linalg.norm(l)
        sfuma = morbido(t, p["centro"] - p.get("prima", 60), p["centro"] - p.get("prima", 60) + 5)
        col = np.array(p.get("colore", (1, 1, 1)), np.float32) * sfuma
        _sfera(img, liv[k], no, np.array([X, Y, Z], np.float32), 1.0, rot, p.get("lon", 0) / 360 + t * p.get("gira", 0.0016), l, F, cx, cy,
               np.array(p.get("aria", (0, 0, 0)), np.float32), float(p.get("aria_f", 0)), float(p.get("emette", 1.25)) if p["tipo"] == "stella" else 0.0,
               col, an, nor, 0.012, float(p.get("vela", 0)))
        return cx + F * X / Z, cy + F * Y / Z, rpx * float(sfuma)

    def _anelli(self):
        a = cv2.imread(os.path.join(self.ris, "anelli.png"), cv2.IMREAD_UNCHANGED)
        riga = a[a.shape[0] // 2].astype(np.float32) / 255
        riga = cv2.resize(riga[None], (1400, 1), interpolation=cv2.INTER_AREA)[0]
        return np.concatenate([riga[:, 2::-1] ** 2.2, riga[:, 3:]], 1).astype(np.float32)

    def lastra(self, img, p, t, cx, cy):
        """Foto vera (nebulosa, ammasso, galassia) che si avvicina, si allarga e alla fine ci si passa dentro."""
        prima = p.get("prima", 56)
        dt = t - p["centro"]
        if dt < -prima or dt > 9:
            return None
        liv = self.foto(p)
        h0, w0 = liv[0].shape[:2]
        largo = p.get("largo", 2300)                          # pixel sullo schermo nel punto piu' vicino
        s = largo * math.exp(p.get("ritmo", 0.055) * dt)
        X = cx + p["lato"] * p.get("dx", 0.17) * s
        Y = cy + p.get("dy", -0.05) * s * h0 / w0
        forza = p.get("forza", 0.85) * morbido(dt, -prima, -prima + 6) * (1 - morbido(dt, 1.0, 9.0))
        k = int(np.clip(math.log2(max(w0 / s, 1)) + 0.25, 0, len(liv) - 1))
        a = liv[k]
        sc = s / a.shape[1]
        ang = p.get("angolo", 0) + p.get("gira", 0.05) * dt
        M = cv2.getRotationMatrix2D((a.shape[1] / 2, a.shape[0] / 2), ang, sc)
        M[0, 2] += X - a.shape[1] / 2; M[1, 2] += Y - a.shape[0] / 2
        r = 0.5 * math.hypot(s, s * h0 / w0) + 4
        x0, x1, y0, y1 = max(0, int(X - r)), min(W, int(X + r)), max(0, int(Y - r)), min(H, int(Y + r))
        if x1 - x0 < 2 or y1 - y0 < 2:
            return None
        M[0, 2] -= x0; M[1, 2] -= y0
        b = LIN[cv2.warpAffine(a, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR if sc < 1.6 else cv2.INTER_CUBIC)]
        z = img[y0:y1, x0:x1]
        z *= 1 - np.clip(b.max(2, keepdims=True) * 1.6 * forza, 0, 0.92)    # copre le stelle dietro
        z += b * forza
        return X, Y, s * 0.30 * float(forza)

    def buco(self, img, p, t, cx, cy, m, forza_cielo, tex):
        prima = p.get("prima", 58)
        dt = t - p["centro"]
        if dt < -prima:
            return None
        rr = p.get("ritmo", 0.068)
        Z = p.get("vicino", 15.0) * math.exp(-rr * dt) if dt < 0 else p.get("vicino", 15.0) * (1 - rr * dt)
        X, Y = p["lato"] * p.get("dx", 6.2), p.get("dy", -2.6)
        if Z < 3.5:
            return None
        rpx = F / Z
        px, py, r = cx + F * X / Z, cy + F * Y / Z, 13.2 * rpx
        x0, x1, y0, y1 = max(0, int(px - r)), min(W, int(px + r)), max(0, int(py - r)), min(H, int(py + r))
        if x1 - x0 < 4 or y1 - y0 < 4:
            return None
        passo = 1.0 if (x1 - x0) * (y1 - y0) < 260000 else 1.6 if (x1 - x0) * (y1 - y0) < 900000 else 2.0
        hh, ww = max(2, int((y1 - y0) / passo)), max(2, int((x1 - x0) / passo))
        out, al = np.zeros((hh, ww, 3), np.float32), np.zeros((hh, ww), np.float32)
        rot = rotaz(p.get("incl", 0.20), 0, p.get("assez", 0.22) * p["lato"])
        _buco(out, al, tex, m, np.array([X, Y, Z], np.float32), 1.0, F, cx, cy, rot[1].copy(), rot[0].copy(), rot[2].copy(),
              x0, y0, passo, t, forza_cielo, self.disco)
        if passo != 1.0:
            out = cv2.resize(out, (x1 - x0, y1 - y0), interpolation=cv2.INTER_CUBIC).clip(0)
            al = cv2.resize(al, (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)
        else:
            out, al = cv2.resize(out, (x1 - x0, y1 - y0)), cv2.resize(al, (x1 - x0, y1 - y0))
        sf = float(morbido(dt, -prima, -prima + 5))
        al = al[..., None] * sf
        z = img[y0:y1, x0:x1]
        z *= 1 - al
        z += out * al
        return px, py, rpx * 3.2 * sf

    def cintura(self, img, p, t, cx, cy):
        """Asteroidi veri e propri che sfilano: tanti sassi che ruotano, da lontano a vicinissimi."""
        da, a = p["centro"] - p.get("prima", 40), p["centro"] + p.get("dopo", 14)
        forza = float(morbido(t, da, da + 9) * (1 - morbido(t, a - 9, a)))
        if forza <= 0:
            return None
        rng = np.random.default_rng(int(p.get("seme", 5)))
        n = p.get("quanti", 170)
        x = rng.uniform(-34, 34, n); y = rng.uniform(-13, 13, n) - 1.5; z0 = rng.uniform(0, 70, n); g = 0.16 + 1.15 * rng.random(n) ** 3
        gir = rng.uniform(-9, 9, n); fase = rng.uniform(0, 48, n); tipo = rng.integers(0, 5, n)
        d = p.get("passo", 2.3) * (t - da)
        z = (z0 - d) % 70 + 1.2
        stretto = (np.abs(x) < 4.2) & (np.abs(y + 0) < 3.0)
        x = np.where(stretto, x + np.sign(x + 1e-6) * 4.6, x)          # mai addosso alla navicella
        for i in np.argsort(-z):
            r = F * g[i] / z[i]
            px, py = cx + F * x[i] / z[i], cy + F * y[i] / z[i]
            L = int(r * 2.5) + 2
            if r < 0.7 or px < -L or px > W + L or py < -L or py > H + L or r > 420:
                continue
            fr = self.sasso(int(tipo[i]))
            q = (fase[i] + t * gir[i] * 0.55) % 48
            s, s2, fq = fr[int(q)], fr[(int(q) + 1) % 48], q - int(q)
            s = s * (1 - fq) + s2 * fq
            M = np.array([[L / 200, 0, px - int(px)], [0, L / 200, py - int(py)]], np.float32)
            b = cv2.warpAffine(s if L > 90 else cv2.GaussianBlur(s, (0, 0), 200 / L / 2.6), M, (L + 1, L + 1), flags=cv2.INTER_LINEAR)
            x0, y0 = int(px) - L // 2, int(py) - L // 2
            u0, v0 = max(0, -x0), max(0, -y0); u1, v1 = min(L + 1, W - x0), min(L + 1, H - y0)
            if u1 <= u0 or v1 <= v0:
                continue
            b = b[v0:v1, u0:u1]
            al = b[..., 3:] * forza * min(1.0, (71 - z[i]) / 14) * min(1.0, (z[i] - 1.2) / 1.5)
            qz = img[y0 + v0:y0 + v1, x0 + u0:x0 + u1]
            qz *= 1 - al
            qz += b[..., :3] * al
        return None

    def cometa(self, img, p, t, cx, cy):
        X, Y, Z = self.posizione(p, t)
        if Z < 1.0 or t < p["centro"] - 60:
            return None
        px, py, r = cx + F * X / Z, cy + F * Y / Z, F / Z * 0.30
        sf = float(morbido(t, p["centro"] - 60, p["centro"] - 54))
        q = 4                                                      # le code sono sfumate: si disegnano a un quarto
        h, w = H // q, W // q
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        dx, dy = (xx * q - px), (yy * q - py)
        for ang, col, lar, lun, fo in ((-0.42, (.35, .62, 1.0), .10, 13, .55), (-0.20, (1.0, .86, .62), .22, 10, .50)):
            a = ang if p["lato"] > 0 else math.pi - ang
            u, v = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
            uu = np.clip(u, 0, None) / (r * lun)
            la = r * (0.8 + uu * lun * lar)
            stri = 1 + 0.28 * np.sin(v / la * 7 + 2 * np.sin(uu * 5 - t * 0.5)) * np.clip(uu * 3, 0, 1)
            s = np.exp(-(v / la) ** 2 * 1.3) * np.exp(-uu * 2.4) * (u > -r) * stri * fo * sf * morbido(u, -r, r * 1.5)
            s = cv2.resize(s.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)
            img += s[..., None] * np.array(col, np.float32)
        _alone(img, px, py, r * 0.9, np.array([.62, .95, .90], np.float32), 0.75 * sf, t)
        L = int(r * 1.7) + 3
        b = cv2.resize(self.sasso(1)[int(t * 1.7) % 48], (L, L), interpolation=cv2.INTER_AREA)
        x0, y0 = int(px - L / 2), int(py - L / 2)
        u0, v0, u1, v1 = max(0, -x0), max(0, -y0), min(L, W - x0), min(L, H - y0)
        if u1 > u0 and v1 > v0:
            b = b[v0:v1, u0:u1]; al = b[..., 3:] * sf * .9
            z = img[y0 + v0:y0 + v1, x0 + u0:x0 + u1]
            z *= 1 - al
            z += b[..., :3] * al * 1.2
        return px, py, r * 2

    def fotogramma(self, i):
        """Il fotogramma numero i di tutto il viaggio: uint8 H x W x 3."""
        t = i / FPS
        cx, cy = CX + 26 * math.sin(t * 0.071), CY + 14 * math.sin(t * 0.053 + 1)
        m = rotaz(0.42 + 0.16 * math.sin(t * 0.0041), 0.55 + t * 0.0021, 0.55 + 0.10 * math.sin(t * 0.0063))
        fuori = 0.0
        if self.uscita is not None:
            fuori = float(morbido(t, self.uscita, self.uscita + 40))
            if self.rientro is not None:
                fuori *= 1 - float(morbido(t, self.rientro, self.rientro + 40))
        q = 2
        fondo = np.empty((H // q, W // q, 3), np.float32)
        tex, fc = (self.cielo_l, 0.62 * (1 - 1.7 * min(fuori, 0.5))) if fuori < 0.5 else (self.cielo_f, 0.7 * (2 * fuori - 1))
        _cielo(fondo, tex, m, F / q, cx / q, cy / q, max(fc, 0.0))
        img = cv2.resize(fondo, (W, H), interpolation=cv2.INTER_LINEAR)
        v = float(self.vel[i])
        luci = np.full((3, 3), 0.045, np.float32) * np.array([[.8, .9, 1.15]], np.float32)
        rollio = 1.6 * math.sin(t * 0.23) + 1.0 * math.sin(t * 0.41 + 2)
        vive = [p for p in self.tappe if p["centro"] - p.get("prima", 60) <= t <= p["centro"] + 26]
        lastre = [p for p in vive if p["tipo"] == "foto"]
        dopo = [p for p in vive if p["tipo"] != "foto"]
        for p in lastre:
            self._illumina(p, self.lastra(img, p, t, cx, cy), luci, cx)
        _stelle(img, self.st, self.st_col, self.dist[i], v, self.prof, F, cx, cy, 0.085, 2.3 - 1.1 * fuori)
        for p in sorted(dopo, key=lambda p: -p["centro"]):
            if p["tipo"] in ("pianeta", "stella"):
                pos = self.sfera(img, p, t, cx, cy)
            elif p["tipo"] == "buco":
                pos = self.buco(img, p, t, cx, cy, m, max(fc, 0.0), tex)
            elif p["tipo"] == "cintura":
                pos = self.cintura(img, p, t, cx, cy)
            else:
                pos = self.cometa(img, p, t, cx, cy)
            self._illumina(p, pos, luci, cx)
        for p in vive:   # la navicella si inclina appena, girando attorno a quello che incontra
            rollio += -p["lato"] * 6.5 * math.exp(-((t - p["centro"] + 7) / 9.0) ** 2)
        self.nave.disegna(img, t, rollio, luci, (v - 12) / 34)
        # bagliore morbido sulle parti piu' chiare, fatto in piccolo
        p4 = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        p4 = np.clip(p4 - 0.55, 0, 3)
        img += cv2.resize(cv2.GaussianBlur(p4, (0, 0), 5) * 0.30 + cv2.GaussianBlur(p4, (0, 0), 20) * 0.22, (W, H), interpolation=cv2.INTER_LINEAR)
        img *= self.vig
        a = 0.72                                                   # sopra questa soglia la luce si comprime, non si brucia
        alto = img > a
        img[alto] = a + (1 - a) * (1 - np.exp(-(img[alto] - a) / (1 - a)))
        cv2.pow(np.clip(img, 0, 1, out=img), 1 / 2.2, img)
        return np.clip(img * 255 + self.dith + 0.5, 0, 255).astype(np.uint8)

    @staticmethod
    def _illumina(p, pos, luci, cx):
        """Quello che passa vicino illumina la navicella col suo colore, dal lato giusto."""
        if not pos:
            return
        x, _, r = pos
        col = np.array(p.get("riflesso") or p.get("colore") or (1, 1, 1), np.float32)
        f = min(1.0, r / 420) ** 0.8 * (1.5 if p["tipo"] == "stella" else 0.85)
        k = float(np.clip((x - cx) / 700, -1, 1))
        luci[0] += col * f * max(0.12, -k); luci[1] += col * f * max(0.12, k); luci[2] += col * f * (1 - abs(k)) * 0.8 + col * f * 0.12


if __name__ == "__main__":  # python src/viaggio_motore.py: rifa' il foglio degli asteroidi
    crea_sassi(os.path.join(os.path.dirname(__file__), "..", "assets", "navicella3d", "sassi.webp"))
