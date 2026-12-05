"""Scale Check: confronti di grandezza animati, disegnati da noi (nessuna licenza di terzi).
Gli oggetti (scala.json, diametri veri in km) stanno uno accanto all'altro, appoggiati sulla stessa linea;
la telecamera parte inquadrando l'oggetto precedente e si allontana finche' entra tutto quello nuovo.
I nomi li mette il montaggio (etichetta #N nella lingua del video): qui sotto ogni sfera c'e' solo la misura."""
import json, math, os, subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(RADICE, "assets", "fonts", "InterDisplay-Black.otf")
SPAZIO = 0.12  # spazio fra due oggetti, in frazione del diametro del piu' piccolo dei due
CENTRO_Y = 0.47  # linea dei centri: gli oggetti sono allineati al centro, cosi' il gigante arriva come un muro


def catalogo():
    with open(os.path.join(RADICE, "scala.json"), encoding="utf-8") as f:
        return json.load(f)["oggetti"]


def cerca(testo, cat=None):
    """Chiave di scala.json per un nome in qualunque lingua ('Giove', 'VY Canis Majoris'...), o None."""
    cat = cat or catalogo()
    t = (testo or "").lower()
    for k, o in sorted(cat.items(), key=lambda x: -max(len(n) for n in x[1]["nome"].values())):
        if k in t or any(n.lower() in t for n in o["nome"].values()):
            return k
    return None


def misura(km):
    """12756 -> '12 756 km'; le stelle giganti (misura incerta) con '~'. Cifre e spazi: si leggono in ogni lingua."""
    return ("~" if km >= 1e7 else "") + f"{int(round(km)):,} km".replace(",", "\u2009")


def posizioni(oggetti):
    """Centro x (km) di ogni oggetto: in fila, da sinistra, ognuno staccato dal precedente."""
    xs, x = [], 0.0
    for i, o in enumerate(oggetti):
        r = o["km"] / 2
        if i:
            x += oggetti[i - 1]["km"] / 2 + SPAZIO * min(o["km"], oggetti[i - 1]["km"]) + r
        xs.append(x)
    return xs


def camera(oggetti, xs, i):
    """(centro x in km, km per pixel) che inquadra l'oggetto i con un po' di margine."""
    d = oggetti[i]["km"]
    return xs[i], d / (W * 0.62)


ALONE = 0.35  # alone delle stelle, in frazione del raggio


def _sfera(colore, lato, stella):
    """Sfera ombreggiata lato x lato, RGBA; le stelle hanno anche l'alone (lo sprite e' piu' grande del disco)."""
    m = int(lato * ALONE / 2) if stella else 0
    tot = lato + 2 * m
    s = Image.new("RGBA", (tot, tot), (0, 0, 0, 0))
    if stella:
        al = Image.new("RGBA", (tot, tot), (0, 0, 0, 0))
        ImageDraw.Draw(al).ellipse([m * 0.3, m * 0.3, tot - m * 0.3, tot - m * 0.3], fill=tuple(colore) + (110,))
        s = al.filter(ImageFilter.GaussianBlur(m / 2.5))
    disco = Image.new("RGBA", (lato, lato), (0, 0, 0, 0))
    d = ImageDraw.Draw(disco)
    r, g, b = colore
    passi = 24
    for k in range(passi):  # dal bordo scuro al centro chiaro, spostato verso la luce in alto a sinistra
        f = k / passi
        q = int(lato * (0.5 * (1 - f)))
        off = int(lato * 0.12 * f)
        luce = (0.35 + 0.75 * f) if not stella else (0.85 + 0.25 * f)
        c = tuple(min(255, int(v * luce)) for v in (r, g, b))
        d.ellipse([lato // 2 - q - off, lato // 2 - q - off, lato // 2 + q - off, lato // 2 + q - off], fill=c + (255,))
    disco = disco.filter(ImageFilter.GaussianBlur(lato / 90))
    maschera = Image.new("L", (lato, lato), 0)
    ImageDraw.Draw(maschera).ellipse([1, 1, lato - 2, lato - 2], fill=255)
    disco.putalpha(maschera)
    s.alpha_composite(disco, (m, m))
    return s


def _incolla(img, sp, cx, cy, mezzo):
    """Incolla lo sprite centrato in (cx, cy) con meta' lato `mezzo` px, ridimensionando solo la parte visibile."""
    x0, y0, lato = cx - mezzo, cy - mezzo, 2 * mezzo
    vx0, vy0, vx1, vy1 = max(0, x0), max(0, y0), min(W, x0 + lato), min(H, y0 + lato)
    if vx1 - vx0 < 1 or vy1 - vy0 < 1:
        return
    f = sp.width / lato
    pezzo = sp.crop((int((vx0 - x0) * f), int((vy0 - y0) * f), max(int((vx0 - x0) * f) + 1, int(math.ceil((vx1 - x0) * f))),
                     max(int((vy0 - y0) * f) + 1, int(math.ceil((vy1 - y0) * f)))))
    pezzo = pezzo.resize((max(1, int(vx1 - vx0)), max(1, int(vy1 - vy0))), Image.BILINEAR)
    img.paste(pezzo, (int(vx0), int(vy0)), pezzo)


def _stelle(seme=3):
    import random
    rnd = random.Random(seme)
    img = Image.new("RGB", (W, H), (4, 6, 14))
    d = ImageDraw.Draw(img)
    for _ in range(900):
        x, y, v = rnd.randrange(W), rnd.randrange(H), int(255 * rnd.random() ** 3)
        d.point((x, y), fill=(v, v, min(255, v + 20)))
    return img


def fotogramma(oggetti, xs, cx, kmpx, fondo, sprite, font, fino=None):
    img = fondo.copy()
    yc = H * CENTRO_Y
    fino = len(oggetti) if fino is None else fino
    for o, x, sp in zip(oggetti[:fino], xs[:fino], sprite[:fino]):
        r = o["km"] / 2 / kmpx  # raggio in pixel
        px = W / 2 + (x - cx) / kmpx
        if r < 0.6 or px + r < -10 or px - r > W + 10:
            continue
        cy = yc
        if r > 1.5 * H:  # enorme: lo sprite perderebbe dettaglio, disegno un disco pieno (si vede come un muro curvo)
            col = tuple(int(c * 0.95) for c in o["colore"])
            punti = [(px - math.sqrt(max(r * r - (y - cy) ** 2, 0)), y) for y in range(0, H + 8, 8) if abs(y - cy) < r]
            if punti:
                punti = [(max(-10.0, min(x, W + 10.0)), y) for x, y in punti]
                ImageDraw.Draw(img).polygon(punti + [(W + 10, punti[-1][1]), (W + 10, punti[0][1])], fill=col)
        else:
            _incolla(img, sp, px, cy, r * (1 + (ALONE if o.get("stella") else 0)))
        # misura sotto l'oggetto, solo se l'oggetto si vede bene
        if 40 < r < 0.55 * W:
            testo = misura(o["km"])
            dd = ImageDraw.Draw(img)
            w = dd.textlength(testo, font=font)
            dd.text((px - w / 2, yc + r + 22), testo, font=font, fill=(255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0))
    return img


def facile(t):
    return t * t * (3 - 2 * t)


def clip_confronto(dest, chiavi, i, secondi=16, seme=3, da_i=None, zoom=4.5):
    """Clip 9:16: parte dall'oggetto i-1 e si allontana finche' l'oggetto i (piu' grande) entra tutto.
    i = 0: solo il primo oggetto che si avvicina piano. Ritorna info come le altre fonti.
    zoom: secondi del movimento, poi l'immagine resta ferma. La clip e' lunga (16 s) cosi' anche la versione lunga
    per TikTok (~12 s per voce) non la fa ripartire da capo, e lo zoom si vede intero anche nella corta (~5 s)."""
    cat = catalogo()
    oggetti = [cat[k] for k in chiavi]
    xs = posizioni(oggetti)
    fondo = _stelle(seme)
    sprite = [_sfera(o["colore"], 600, o.get("stella")) for o in oggetti]
    font = ImageFont.truetype(FONT, 46)
    da = camera(oggetti, xs, max(i - 1, 0) if da_i is None else da_i)
    a = camera(oggetti, xs, i)
    if da == a:  # stesso oggetto: lento allontanamento
        da = (a[0], a[1] * 0.8)
    n = int(secondi * FPS)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                          "-pix_fmt", "yuv420p", dest], stdin=subprocess.PIPE)
    try:
        for k in range(n):
            t = facile(min(1.0, k / (FPS * min(zoom, secondi))))  # zoom nei primi secondi, poi fermo per leggere
            kmpx = math.exp(math.log(da[1]) + (math.log(a[1]) - math.log(da[1])) * t)
            # il centro si sposta col fattore di zoom (non col tempo): si resta sul vecchio oggetto finche' si e' vicini
            cx = da[0] + (a[0] - da[0]) * ((kmpx - da[1]) / (a[1] - da[1]) if a[1] != da[1] else t)
            p.stdin.write(fotogramma(oggetti, xs, cx, kmpx, fondo, sprite, font, fino=i + 1).tobytes())
    finally:
        p.stdin.close()
        p.wait()
    if p.returncode:
        raise RuntimeError("ffmpeg non ha creato la clip di Scale Check")
    return {"id": f"scala:{'-'.join(chiavi)}:{i}:{da_i}", "src": "generata", "credito": "animazione originale",
            "fonte": "Original size-comparison animation (diameters: " + ", ".join(
                dict.fromkeys(cat[k]["fonte"] for k in chiavi[:i + 1])) + ")", "centro_x": 0.5}


if __name__ == "__main__":  # anteprima: python src/scala.py earth jupiter sun
    import sys
    ch = sys.argv[1:] or ["earth", "jupiter", "sun", "betelgeuse"]
    os.makedirs("anteprima", exist_ok=True)
    cat = catalogo()
    ogg = [cat[k] for k in ch]
    xs = posizioni(ogg)
    f = ImageFont.truetype(FONT, 46)
    sp = [_sfera(o["colore"], 600, o.get("stella")) for o in ogg]
    for i in range(len(ch)):
        cx, kmpx = camera(ogg, xs, i)
        fotogramma(ogg, xs, cx, kmpx, _stelle(), sp, f, fino=i + 1).save(f"anteprima/scala_{i}.png")
    print("anteprima/scala_*.png")
