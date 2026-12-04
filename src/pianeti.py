"""Pianeti 3D generati da noi (nessuna licenza di terzi): sfera con texture procedurale, luce, atmosfera, anelli,
rotazione e avvicinamento lento, in 1080x1920 a 30 fps. Si usa per i temi sui pianeti quando non c'e' un filmato
nitido (le foto NASA dei pianeti sono spesso troppo piccole per il 9:16)."""
import os, subprocess
import numpy as np
from animazione import rumore

W, H, FPS = 1080, 1920, 30
TW, TH = 2048, 1024  # texture equirettangolare

# tipo, colori (RGB 0-1), anelli. Parole chiave in inglese, italiano e spagnolo
PIANETI = {
    "jupiter": ("gas", ((0.85, 0.75, 0.62), (0.70, 0.45, 0.30), (0.95, 0.90, 0.82), (0.55, 0.35, 0.25)), False),
    "saturn": ("gas", ((0.86, 0.76, 0.55), (0.80, 0.68, 0.48), (0.90, 0.82, 0.62), (0.76, 0.64, 0.44)), True),
    "uranus": ("ghiaccio", ((0.62, 0.85, 0.88), (0.55, 0.80, 0.85), (0.70, 0.90, 0.92), (0.50, 0.75, 0.82)), False),
    "neptune": ("ghiaccio", ((0.25, 0.42, 0.85), (0.18, 0.30, 0.70), (0.40, 0.58, 0.95), (0.12, 0.22, 0.55)), False),
    "mars": ("roccia", ((0.75, 0.35, 0.18), (0.50, 0.22, 0.12), (0.88, 0.55, 0.35), (0.95, 0.95, 0.95)), False),
    "venus": ("nube", ((0.92, 0.82, 0.58), (0.80, 0.65, 0.40), (0.98, 0.92, 0.75), (0.70, 0.55, 0.35)), False),
    "mercury": ("crateri", ((0.55, 0.52, 0.50), (0.38, 0.36, 0.35), (0.70, 0.68, 0.65), (0.30, 0.28, 0.27)), False),
    "moon": ("crateri", ((0.62, 0.62, 0.62), (0.40, 0.40, 0.42), (0.78, 0.78, 0.78), (0.30, 0.30, 0.32)), False),
    "earth": ("terra", ((0.05, 0.18, 0.45), (0.20, 0.42, 0.18), (0.62, 0.52, 0.35), (0.95, 0.97, 1.00)), False),
    "pluto": ("crateri", ((0.82, 0.72, 0.60), (0.55, 0.40, 0.30), (0.95, 0.92, 0.88), (0.45, 0.32, 0.25)), False),
}
NOMI = {"jupiter": ("jupiter", "giove", "júpiter"), "saturn": ("saturn", "saturno"),
        "uranus": ("uranus", "urano"), "neptune": ("neptune", "nettuno", "neptuno"),
        "mars": ("mars", "marte"), "venus": ("venus", "venere"), "mercury": ("mercury", "mercurio"),
        "moon": ("moon", "luna", "lunar"), "earth": ("earth", "terra", "tierra"), "pluto": ("pluto", "plutone", "plutón")}
ATMOSFERA = {"earth": (0.35, 0.6, 1.0), "venus": (1.0, 0.85, 0.5), "uranus": (0.6, 0.9, 1.0),
             "neptune": (0.35, 0.55, 1.0), "jupiter": (0.9, 0.8, 0.6), "saturn": (0.95, 0.85, 0.6), "mars": (0.9, 0.5, 0.3)}


def riconosci(testo):
    """Nome del pianeta citato nel testo (query o frase), oppure None."""
    parole = set("".join(c if c.isalnum() else " " for c in (testo or "").lower()).split())
    for chiave, nomi in NOMI.items():
        if parole & set(nomi):
            return chiave
    return None


def _avvolgi(a):
    """Rende la mappa continua fra il bordo destro e il sinistro (niente cucitura sulla sfera)."""
    w = np.sin(np.linspace(0, np.pi, a.shape[1], dtype=np.float32)) ** 2
    w = w.reshape((1, -1) + (1,) * (a.ndim - 2))
    return a * w + np.roll(a, a.shape[1] // 2, axis=1) * (1 - w)


def _rum(rng, ottave, base):
    return _avvolgi(rumore(rng, TH, TW, ottave=ottave, base=base))


def _rampa(t, colori):
    """t in 0-1 -> colore interpolato fra 4 colori."""
    c = np.array(colori, np.float32)
    x = np.clip(t, 0, 1) * (len(c) - 1)
    i = np.minimum(x.astype(int), len(c) - 2)
    f = (x - i)[..., None]
    return c[i] * (1 - f) + c[i + 1] * f


def texture(nome, seme=0):
    """Mappa equirettangolare TH x TW x 3 (0-1) del pianeta."""
    tipo, colori, _ = PIANETI[nome]
    rng = np.random.default_rng(seme)
    lat = np.linspace(-1, 1, TH, dtype=np.float32)[:, None] * np.ones((1, TW), np.float32)
    n = _rum(rng, 6, 4)
    if tipo in ("gas", "ghiaccio"):
        forza = 0.35 if tipo == "gas" else 0.08
        fasce = np.sin((lat + forza * (n - 0.5)) * (22 if tipo == "gas" else 9) + rng.uniform(0, 6)) * 0.5 + 0.5
        fini = np.sin((lat + 0.6 * forza * n) * 70) * 0.5 + 0.5
        img = _rampa(0.75 * fasce + 0.25 * fini, colori)
        if nome == "jupiter":  # grande macchia rossa
            yy, xx = np.mgrid[0:TH, 0:TW].astype(np.float32)
            m = np.exp(-(((yy - TH * 0.64) / (TH * 0.035)) ** 2 + ((xx - TW * 0.6) / (TW * 0.04)) ** 2))
            img = img * (1 - m[..., None] * 0.8) + m[..., None] * np.array([0.78, 0.30, 0.18]) * 0.8
    elif tipo == "nube":
        vortici = _rum(rng, 7, 3)
        img = _rampa(0.5 * vortici + 0.5 * (np.sin(lat * 6 + 4 * vortici) * 0.5 + 0.5), colori)
    elif tipo == "terra":
        terra = _rum(rng, 8, 3) > 0.52
        dett = _rum(rng, 6, 6)
        img = np.where(terra[..., None], _rampa(dett * 0.8 + 0.1, (colori[1], colori[1], colori[2], colori[2])),
                       np.array(colori[0]) * (0.8 + 0.4 * dett[..., None]))
        ghiaccio = np.clip((np.abs(lat) - 0.84 + 0.08 * (dett - 0.5)) * 25, 0, 1)[..., None]
        img = img * (1 - ghiaccio) + ghiaccio * np.array(colori[3])
        nuvole = np.clip((_rum(rng, 7, 5) - 0.5) * 3.5, 0, 1)[..., None]
        img = img * (1 - nuvole) + nuvole * np.array(colori[3])
    else:  # roccia e crateri
        img = _rampa(n * 1.2 - 0.1, colori[:3] + (colori[1],))
        if tipo == "crateri" or nome == "mars":
            for _ in range(260 if tipo == "crateri" else 80):
                cy, cx = rng.integers(0, TH), rng.integers(0, TW)
                r = int(rng.pareto(2.2) * 6 + 3)
                y0, y1, x0, x1 = max(cy - 2 * r, 0), min(cy + 2 * r, TH), max(cx - 2 * r, 0), min(cx + 2 * r, TW)
                yy, xx = np.mgrid[y0:y1, x0:x1]
                d = np.sqrt((yy - cy) ** 2 + ((xx - cx) * 0.5) ** 2) / r
                bordo = np.exp(-((d - 1) / 0.15) ** 2) * 0.25 - (d < 1) * 0.12
                img[y0:y1, x0:x1] *= (1 + bordo)[..., None]
        if nome == "mars":
            calotta = np.clip((np.abs(lat) - 0.9 + 0.06 * (n - 0.5)) * 30, 0, 1)[..., None]
            img = img * (1 - calotta) + calotta * np.array(colori[3])
    return np.clip(img, 0, 1).astype(np.float32)


def stelle(seme, h=H, w=W):
    rng = np.random.default_rng(seme + 7)
    sfondo = np.zeros((h, w, 3), np.float32)
    n = h * w // 900
    ys, xs = rng.integers(0, h, n), rng.integers(0, w, n)
    sfondo[ys, xs] = rng.random((n, 1)).astype(np.float32) ** 3 * np.array([0.9, 0.95, 1.0], np.float32)
    return sfondo


def scena(sfondo, scala=1.0, anelli=False, atm=None, inclin=0.18, fx=0.5, fy=0.5):
    """Precalcola tutto cio' che non cambia con la rotazione; ritorna disegna(tex, rot) -> array h x w x 3 uint8.
    fx, fy: centro del pianeta (frazioni del fotogramma)."""
    h, w, _ = sfondo.shape
    R = 0.40 * w * scala
    cy, cx = h * fy, w * fx
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = (xx - cx) / R, (yy - cy) / R
    del yy, xx
    r2 = x * x + y * y
    sotto = sfondo.copy()
    luce = np.array([-0.55, -0.35, 0.76], np.float32)
    luce /= np.linalg.norm(luce)
    dentro = r2 < 1.0
    z = np.sqrt(np.clip(1 - r2, 0, 1))
    alfa = np.clip((1 - np.sqrt(r2)) * R / 1.5, 0, 1)[..., None]  # bordo morbido (antialias)
    if atm is not None:  # alone fuori dal disco
        alone = np.exp(-np.clip(np.sqrt(r2) - 1, 0, None) * 18)[..., None] * (~dentro)[..., None]
        sotto += alone * np.array(atm, np.float32) * 0.35
    fattore, op_d, col_d = None, None, None
    if anelli:
        a = 0.28  # quanto si vedono "aperti"
        v = y / np.sin(a)
        rr = np.sqrt(x * x + v * v)
        zr = v * np.cos(a)  # profondita' dell'anello: sotto il centro sta davanti
        fini = np.sin(rr * 90) * 0.12 + np.sin(rr * 23 + 1) * 0.1 + 0.78
        dens = (np.clip((rr - 1.22) * 8, 0, 1) * np.clip((2.28 - rr) * 12, 0, 1)  # bordi morbidi
                * np.where(rr < 1.55, 0.35, 1.0)                      # anello C, piu' tenue
                * (1 - 0.92 * np.exp(-((rr - 1.95) / 0.025) ** 2)))   # divisione di Cassini
        op = np.clip(dens * fini * 0.9, 0, 1)[..., None]
        colr = np.array([0.98, 0.90, 0.72], np.float32) * (0.55 + 0.45 * fini)[..., None]
        colr = colr * np.where((x > 0.15) & (zr < 0) & ~dentro, 0.35, 1.0)[..., None]  # ombra del pianeta dietro
        dietro = ((zr < 0) | ~dentro)[..., None]
        sotto = sotto * (1 - op * dietro) + colr * op * dietro
        davanti = (zr >= 0) & dentro
        vo = (y + 0.08) / np.sin(a)  # ombra degli anelli sul pianeta, appena sopra la fascia davanti
        ro = np.sqrt(x * x + vo * vo)
        fattore = 1 - 0.35 * (dentro & (vo > 0) & (ro > 1.25) & (ro < 2.2) & ~davanti)[..., None]
        op_d, col_d = op * davanti[..., None], colr
    # solo il quadrato del pianeta cambia da un fotogramma all'altro
    y0, y1 = max(int(cy - R) - 2, 0), min(int(cy + R) + 3, h)
    x0, x1 = max(int(cx - R) - 2, 0), min(int(cx + R) + 3, w)
    q = (slice(y0, y1), slice(x0, x1))
    xq, yq, zq = x[q], y[q], z[q]
    ci, si = np.cos(inclin), np.sin(inclin)  # inclinazione dell'asse: rotazione attorno a x
    py, pz = yq * ci - zq * si, yq * si + zq * ci
    lon0 = np.arctan2(xq, pz) / (2 * np.pi)
    ty = np.clip(((np.arcsin(np.clip(py, -1, 1)) / np.pi) + 0.5) * (TH - 1), 0, TH - 1).astype(np.int32)
    diff = np.clip(xq * luce[0] + yq * luce[1] + zq * luce[2], 0, 1)
    lum = (0.03 + 1.05 * diff ** 0.8)[..., None]
    extra = 0 if atm is None else ((1 - zq) ** 3)[..., None] * np.array(atm, np.float32) * (0.15 + 0.85 * diff[..., None]) * 0.9
    aq = alfa[q]
    base = sotto.copy()
    dopo = lambda img: img
    if anelli:
        base = base * (1 - alfa) * fattore  # fuori dal quadrato il pianeta non c'e'
        base = base * (1 - op_d) + col_d * op_d
        fq, oq, cq = fattore[q], op_d[q], col_d[q]
        dopo = lambda img: (img * fq) * (1 - oq) + cq * oq
    sq = sotto[q]

    def disegna(tex, rot):
        tx = (((lon0 + rot / (2 * np.pi)) % 1.0) * (TW - 1)).astype(np.int32)
        pianeta = tex[ty, tx] * lum + extra
        img = base.copy()
        img[q] = dopo(sq * (1 - aq) + pianeta * aq)
        return (np.clip(img, 0, 1) ** 0.9 * 255).astype(np.uint8)
    return disegna


def fotogramma(tex, sfondo, rot, scala=1.0, anelli=False, atm=None, inclin=0.18):
    """Un solo fotogramma: la sfera ruotata di 'rot' radianti sopra lo sfondo."""
    return scena(sfondo, scala, anelli, atm, inclin)(tex, rot)


# inquadrature diverse dello stesso pianeta (scala, centro x, centro y): nello stesso video mai due volte uguale
VISTE = ((1.0, 0.5, 0.5), (1.9, 0.68, 0.72), (2.4, 0.28, 0.30), (1.45, 0.5, 0.80), (3.0, 0.75, 0.35))


def clip_pianeta(dest, nome, seme=0, secondi=10, w=W, h=H, fps=FPS, vista=0):
    """Clip 9:16 del pianeta che ruota lentamente; ritorna info come le altre fonti.
    vista: quante volte questo pianeta e' gia' comparso nel video (cambia l'inquadratura)."""
    sc, fx, fy = VISTE[vista % len(VISTE)]
    tipo, _, anelli = PIANETI[nome]
    tex = texture(nome, seme)
    sfondo = stelle(seme, h, w)
    n = int(secondi * fps)
    giro = 0.9 if tipo in ("gas", "ghiaccio") else 0.5  # radianti in tutta la clip
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                          "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                          "-pix_fmt", "yuv420p", dest], stdin=subprocess.PIPE)
    disegna = scena(sfondo, (0.9 if anelli else 1.0) * sc, anelli, ATMOSFERA.get(nome), fx=fx, fy=fy)
    try:
        for k in range(n):
            p.stdin.write(disegna(tex, giro * k / max(n - 1, 1)).tobytes())
    finally:
        p.stdin.close()
        p.wait()
    if p.returncode:
        raise RuntimeError("ffmpeg non ha creato la clip del pianeta")
    return {"id": f"pianeta:{nome}:{seme}:{vista}", "src": "generata", "credito": "animazione originale",
            "fonte": "Original 3D animation (no third-party footage)", "centro_x": 0.5}


if __name__ == "__main__":  # anteprima: python src/pianeti.py saturn
    import sys
    nome = sys.argv[1] if len(sys.argv) > 1 else "saturn"
    os.makedirs("anteprima", exist_ok=True)
    from animazione import salva_png
    salva_png(fotogramma(texture(nome), stelle(0), 0.3, 1.0, PIANETI[nome][2], ATMOSFERA.get(nome)),
              f"anteprima/pianeta_{nome}.png")
    print(f"anteprima/pianeta_{nome}.png")
