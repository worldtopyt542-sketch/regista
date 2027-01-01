# ==== CAROSELLI (Fra 14/12): post a slide per Instagram (4:5) e TikTok (foto, 9:16) ====
# Stessi soggetti della scaletta dei video (contenuti che piacevano), raccontati in 7 slide da sfogliare:
# copertina col gancio (MAI lo spoiler del #1), 5 slide con un fatto e una foto vera (NASA, pubblico dominio),
# slide finale con la domanda per i commenti e l'invito a salvare. Zero spesa: foto NASA + grafica disegnata da noi.
# Una versione per social (regola copertine 12/12): Instagram 1080x1350, TikTok 1080x1920 dentro la zona sicura.
# Flusso: workflow "Caroselli" -> caroselli/<id>.json (ramo stato) + album su Telegram con ✅/❌ ->
# il Pubblicatore (pubblica.py) chiama giro() ogni 15 min e pubblica gli approvati via Buffer, uno al giorno per lingua.
import datetime as dt, json, os, random, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import accessibile, comune

RADICE = comune.RADICE
CARTELLA = os.path.join(RADICE, "caroselli")
SFONDO = "#011933"  # blu notte del logo
FORMATI = {  # social -> (larghezza, altezza, riquadro utile x0, y0, x1, y1)
    "instagram": (1080, 1350, 80, 80, 1000, 1270),
    "tiktok": (1080, 1920, 70, 240, 930, 1480),  # zona sicura comune (editor.SICURA_*)
}
SCORRI = {"en": "SWIPE", "it": "SCORRI", "es": "DESLIZA", "hi": "स्वाइप करें"}
SALVA = {"en": "SAVE IT  ·  FOLLOW FOR MORE", "it": "SALVALO  ·  SEGUICI PER ALTRI", "es": "GUÁRDALO  ·  SÍGUENOS",
         "hi": "सेव करें  ·  और के लिए फॉलो करें"}
FOTO = {"en": "Image", "it": "Immagine", "es": "Imagen", "hi": "Image"}
ILLUSTRAZIONE = {"en": "Illustration", "it": "Illustrazione", "es": "Ilustración", "hi": "चित्रण"}


def conf(cfg=None):
    cfg = comune.carica(comune.CONFIG, {}) if cfg is None else cfg
    return cfg.get("caroselli") or {}


def accento(cod, cfg=None):
    import editor
    nome = (comune.brand(cfg).get("colori_lingua") or {}).get(cod)
    return (editor.PALETTE.get(nome) or {}).get("accento") or comune.brand(cfg).get("colore", "#FFD400")


def font(cod, size):
    return ImageFont.truetype(comune.file_font(comune.font_lingua(cod)), size)


def a_capo(draw, testo, cod, size, larghezza):
    f = font(cod, size)
    righe, riga = [], ""
    for p in testo.split():
        prova = f"{riga} {p}".strip()
        if draw.textlength(prova, font=f) <= larghezza or not riga:
            riga = prova
        else:
            righe.append(riga)
            riga = p
    return f, righe + ([riga] if riga else [])


def adatta(draw, testo, cod, larghezza, max_righe, grande, piccolo=34):
    """Il font piu' grande con cui il testo sta in max_righe senza tagli (regola copertine 13/12: mai '…')."""
    for size in range(grande, piccolo - 1, -4):
        f, righe = a_capo(draw, testo, cod, size, larghezza)
        if len(righe) <= max_righe and all(draw.textlength(r, font=f) <= larghezza for r in righe):
            return f, righe, size
    f, righe = a_capo(draw, testo, cod, piccolo, larghezza)
    return f, righe, piccolo


def scrivi(draw, xy, righe, f, colore, interlinea=1.18, ombra=True):
    x, y = xy
    h = int(f.size * interlinea)
    for r in righe:
        if ombra:
            draw.text((x + 3, y + 3), r, font=f, fill=(0, 0, 0, 170))
        draw.text((x, y), r, font=f, fill=colore)
        y += h
    return y


def stelle(w, h, seme=0):
    """Sfondo di riserva (se la foto NASA non arriva): cielo stellato disegnato da noi."""
    rnd = random.Random(seme)
    im = Image.new("RGB", (w, h), SFONDO)
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(int(w * h / 2500)):
        x, y, r = rnd.randrange(w), rnd.randrange(h), rnd.choice((1, 1, 1, 2, 2, 3))
        c = rnd.randint(140, 255)
        d.ellipse((x, y, x + r, y + r), fill=(c, c, min(255, c + 20)))
    alone = Image.new("RGB", (w, h), (0, 0, 0))
    ImageDraw.Draw(alone).ellipse((w * .1, h * .2, w * .9, h * .7), fill=(40, 30, 110))
    return Image.blend(im, alone.filter(ImageFilter.GaussianBlur(220)), 0.45)


# ---------- buchi neri disegnati (Fra 17/12: le foto NASA dei buchi neri sono quasi nere, non si capisce) ----------
BUCO_NERO = ("black hole", "quasar", "sagittarius a", "sgr a", "m87", "ton 618", "event horizon", "singularity",
             "buco nero", "buchi neri", "agujero negro", "agujeros negros", "ब्लैक होल")
PALETTE_BN = [  # stop di colore (intensita' -> rgb): oro caldo, rosso brace, bianco-azzurro (quasar)
    [(0, (0, 0, 0)), (.18, (90, 18, 4)), (.42, (230, 90, 20)), (.7, (255, 190, 80)), (1, (255, 248, 225))],
    [(0, (0, 0, 0)), (.2, (80, 6, 10)), (.45, (210, 45, 25)), (.72, (255, 140, 60)), (1, (255, 235, 200))],
    [(0, (0, 0, 0)), (.2, (20, 30, 90)), (.45, (80, 130, 230)), (.72, (180, 215, 255)), (1, (250, 252, 255))],
]


def e_buco_nero(*testi):
    t = " ".join(x or "" for x in testi).lower()
    return any(k in t for k in BUCO_NERO)


_DISEGNI = {}


def rumore(w, h, rnd, ottave=(3, 6, 12, 24, 48), pesi=None):
    """Rumore frattale morbido (nuvole) 0..1: griglie casuali ingrandite e sommate. Solo numpy + PIL."""
    import numpy as np
    pesi = pesi or [1 / (1.6 ** i) for i in range(len(ottave))]
    tot = np.zeros((h, w), np.float32)
    for n, p in zip(ottave, pesi):
        g = Image.fromarray((np.array([[rnd.random() for _ in range(n + 1)] for _ in range(int(n * h / w) + 2)]) * 255).astype("uint8"))
        tot += p * np.asarray(g.resize((w, h), Image.BICUBIC), np.float32) / 255
    tot -= tot.min()
    return tot / max(float(tot.max()), 1e-6)


NEBULOSE = [((70, 20, 120), (10, 90, 140)), ((120, 25, 70), (30, 40, 140)), ((20, 70, 120), (90, 30, 130)),
            ((110, 50, 20), (40, 20, 110))]


def cielo_profondo(w, h, rnd, seme):
    """Sfondo ricco: nebulosa a due colori, polvere scura, stelle di tre grandezze, poche stelle col bagliore a croce."""
    import numpy as np
    c1, c2 = NEBULOSE[seme % len(NEBULOSE)]
    n1, n2 = rumore(w, h, rnd), rumore(w, h, rnd)
    polvere = rumore(w, h, rnd, (8, 16, 32, 64))
    neb = (np.clip(n1 - .35, 0, 1) ** 1.6)[..., None] * np.array(c1, np.float32) * 1.6 \
        + (np.clip(n2 - .4, 0, 1) ** 1.6)[..., None] * np.array(c2, np.float32) * 1.6
    neb *= (.45 + .55 * np.clip(polvere * 1.4 - .2, 0, 1))[..., None]
    fondo = np.array([2, 6, 18], np.float32) + neb
    im = Image.fromarray(fondo.clip(0, 255).astype("uint8"))
    d = ImageDraw.Draw(im)
    for _ in range(int(w * h / 900)):
        x, y = rnd.randrange(w), rnd.randrange(h)
        c = rnd.randint(90, 200)
        d.point((x, y), fill=(c, c, min(255, c + 25)))
    for _ in range(int(w * h / 9000)):
        x, y, r = rnd.randrange(w), rnd.randrange(h), rnd.choice((1, 1, 2))
        tinta = rnd.choice(((255, 240, 220), (220, 230, 255), (255, 220, 190)))
        d.ellipse((x - r, y - r, x + r, y + r), fill=tinta)
    luci = Image.new("RGB", (w, h))
    dl = ImageDraw.Draw(luci)
    for _ in range(rnd.randint(5, 9)):  # stelle brillanti con le punte
        x, y, l = rnd.randrange(w), rnd.randrange(h), rnd.randint(18, 46)
        dl.line((x - l, y, x + l, y), fill=(150, 170, 220), width=1)
        dl.line((x, y - l, x, y + l), fill=(150, 170, 220), width=1)
        dl.ellipse((x - 3, y - 3, x + 3, y + 3), fill="white")
    luci = Image.fromarray(np.maximum(np.asarray(luci), np.asarray(luci.filter(ImageFilter.GaussianBlur(3))) * 2).clip(0, 255).astype("uint8"))
    return np.maximum(np.asarray(im, np.float32), np.asarray(luci, np.float32))


def buco_nero(w, h, seme=0, centro=.5):
    """Buco nero disegnato da noi, ricco come uno sfondo da salvaschermo (Fra 17/12: belli, non troppo semplici):
    nebulosa e stelle piegate dalla lente gravitazionale (anello di Einstein), ombra nera, anello di fotoni,
    disco di accrescimento con filamenti, grumi caldi e colore che va dal bianco (dentro) al rosso (fuori),
    il retro del disco piegato sopra e sotto l'ombra, a volte i getti di un quasar, bagliore finale.
    Sta nella meta' alta della slide (il testo e' in basso). seme cambia taglia, inclinazione, colori, posizione;
    centro = posizione orizzontale (0-1), .5 nelle slide."""
    import numpy as np
    if (w, h, seme, centro) in _DISEGNI:
        return _DISEGNI[(w, h, seme, centro)].copy()
    rnd = random.Random(seme * 7919 + 13)
    R = w * rnd.uniform(.13, .17)
    cx = w * (centro + rnd.uniform(-.06, .06))
    cy = h * (.34 if h > w * 1.5 else .36) + rnd.uniform(-.03, .03) * h
    tilt = np.radians(rnd.uniform(-14, 14))
    k = rnd.uniform(.17, .28)  # schiacciamento del disco (quanto lo vediamo di taglio)
    tipo = seme % 4  # 0, 1: oro; 2: rosso brace o azzurro; 3: quasar azzurro coi getti
    pal = PALETTE_BN[0] if tipo < 2 else PALETTE_BN[2] if tipo == 3 else PALETTE_BN[rnd.choice((1, 2))]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = (xx - cx) / R, (yy - cy) / R
    u = x * np.cos(tilt) + y * np.sin(tilt)
    v = -x * np.sin(tilt) + y * np.cos(tilt)
    r = np.hypot(u, v)
    th = np.arctan2(v, u)
    fase = [rnd.uniform(0, 6.28) for _ in range(6)]

    def liscio(a, b, t):
        t = ((t - a) / (b - a)).clip(0, 1)
        return t * t * (3 - 2 * t)

    # cielo dietro, piegato dalla lente: ogni punto vede il cielo da un'altra parte (beta = r - E^2 / r)
    cielo = cielo_profondo(w, h, rnd, seme)
    E = 1.7
    rs = np.where(r > 1, r - E * E / np.maximum(r, 1e-3), 0)
    sx = np.clip(cx + (x * rs / np.maximum(r, 1e-3)) * R, 0, w - 1).astype(np.int32)
    sy = np.clip(cy + (y * rs / np.maximum(r, 1e-3)) * R, 0, h - 1).astype(np.int32)
    cielo = cielo[sy, sx] * (1 + 1.4 * np.exp(-((r - E) / .18) ** 2))[..., None]  # anello di Einstein

    def striature(rr, tt):  # filamenti di gas che girano, a piu' scale
        lr = np.log(rr + 1e-3)
        return (1 + .26 * np.sin(14 * lr + 3 * tt + fase[0]) + .18 * np.sin(31 * lr - 5 * tt + fase[1])
                + .12 * np.sin(57 * rr + fase[2]) + .10 * np.sin(90 * lr + 2 * tt + fase[3])
                + .07 * np.sin(160 * lr - 7 * tt + fase[4])).clip(.25, 2.2)

    rd = np.hypot(u, v / k)  # raggio nel piano del disco
    td = np.arctan2(v / k, u)
    grumi = np.zeros_like(rd)
    for _ in range(14):  # grumi caldi che orbitano
        gr, ga, gs = rnd.uniform(1.4, 3.8), rnd.uniform(0, 6.28), rnd.uniform(.12, .3)
        grumi += rnd.uniform(.3, .8) * np.exp(-((rd - gr) / gs) ** 2 - ((np.angle(np.exp(1j * (td - ga)))) / (gs * 2.5)) ** 2)
    disco = ((rd / 1.6) ** -2.1 * liscio(1.05, 1.6, rd) * (1 - liscio(4.2, 5.8, rd)) * striature(rd, td) + .5 * grumi
             * liscio(1.05, 1.6, rd)) * (1 + .6 * (-u / np.maximum(rd, 1e-3)))
    doppler = 1 + .6 * (-u / np.maximum(r, 1e-3))  # il lato che viene verso di noi e' piu' luminoso
    arco = np.exp(-((r - 1.28) / .2) ** 2) * (1 - liscio(1.6, 2.1, r)) * striature(r, th) * doppler
    arco *= np.where(v < 0, 1.0, .32)  # sopra: il retro del disco piegato dalla gravita'; sotto: piu' sottile
    anello = 1.6 * np.exp(-((r - 1.04) / .035) ** 2) * (.7 + .3 * doppler)
    fuori = liscio(.97, 1.02, r)  # 0 dentro l'ombra
    davanti = (v > 0).astype(np.float32)
    lum = (disco * (1 - davanti) + arco + anello) * fuori + disco * davanti
    lum = 1 - np.exp(-1.15 * lum)  # tone mapping
    lum = lum * (.82 + .18 * liscio(4.5, 1.2, np.minimum(rd, r)))  # dentro piu' caldo, fuori piu' scuro
    xs = np.array([s[0] for s in pal], np.float32)
    rgb = np.stack([np.interp(lum, xs, [s[1][i] for s in pal]) for i in range(3)], -1)
    if tipo == 3:  # getti di particelle lungo l'asse
        lungo = np.abs(v) / 6
        getto = np.exp(-(u / (.12 + .25 * lungo)) ** 2) * np.exp(-lungo * 1.3) * liscio(.9, 1.6, np.abs(v)) \
            * (1 + .3 * np.sin(np.abs(v) * 5 + fase[5]))
        rgb += (getto * 230)[..., None] * np.array([.45, .7, 1.0])
    base = np.maximum(rgb, cielo * fuori[..., None])
    im = Image.fromarray(base.clip(0, 255).astype("uint8"))
    alone = np.asarray(im.filter(ImageFilter.GaussianBlur(R * .5)), np.float32)
    alone2 = np.asarray(im.filter(ImageFilter.GaussianBlur(R * 1.4)), np.float32)
    ombra = (1 - liscio(.9, 1.0, r)) * (1 - (disco * davanti * 3).clip(0, 1))  # l'ombra resta nera, bagliore compreso
    out = (np.asarray(im, np.float32) + .7 * alone + .45 * alone2) * (1 - .97 * ombra)[..., None]
    im = Image.fromarray(out.clip(0, 255).astype("uint8"))
    _DISEGNI[(w, h, seme, centro)] = im
    return im.copy()


# ---------- stelle di neutroni disegnate (22/12: foto vere non ce ne sono, il carosello n008 aveva solo stelline) ----------
STELLA_NEUTRONI = ("neutron star", "pulsar", "magnetar", "kilonova", "stella di neutroni", "stelle di neutroni",
                   "estrella de neutrones", "estrellas de neutrones", "न्यूट्रॉन")
TIPI_SN = {"kilonova": ("kilonova", "collision", "collide", "merger", "merging", "gold"),
           "campo": ("magnetar", "magnetic", "magnetism"), "fari": ("pulsar", "spin", "rotat", "beam", "lighthouse"),
           "scoppio": ("supernova", "collapse", "implode", "explosion", "birth"), "vicina": ("dens", "teaspoon", "crust", "gravity")}


def e_stella_neutroni(*testi):
    t = " ".join(x or "" for x in testi).lower()
    return any(k in t for k in STELLA_NEUTRONI)


def tipo_stella(*testi):
    """Quale disegno: il primo tipo riconosciuto nei testi, guardati uno alla volta (prima il nome della slide)."""
    for x in testi:
        for tipo, chiavi in TIPI_SN.items():
            if any(k in (x or "").lower() for k in chiavi):
                return tipo
    return "fari"


def stella_neutroni(w, h, tipo="fari", seme=0):
    """Stella di neutroni disegnata da noi, nella meta' alta della slide: sfera bianco-azzurra con la crosta, alone,
    linee del campo magnetico. tipo: fari (pulsar coi due fasci), campo (magnetar), vicina (primo piano),
    scoppio (nel guscio della supernova), kilonova (due stelle che si fondono)."""
    import numpy as np
    if (w, h, tipo, seme) in _DISEGNI:
        return _DISEGNI[(w, h, tipo, seme)].copy()
    rnd = random.Random(seme * 6151 + 7)
    cx, cy = w * (.5 + rnd.uniform(-.04, .04)), h * (.26 if h > w * 1.5 else .25)
    R = w * {"vicina": .2, "scoppio": .05, "kilonova": .075, "campo": .1}.get(tipo, .085)
    tilt = np.radians(rnd.choice((-1, 1)) * rnd.uniform(18, 32))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    base = cielo_profondo(w, h, rnd, seme)
    luce = np.zeros((h, w, 3), np.float32)
    x, y = xx - cx, yy - cy
    r, th = np.hypot(x, y), np.arctan2(y, x)
    u, v = x * np.cos(tilt) + y * np.sin(tilt), -x * np.sin(tilt) + y * np.cos(tilt)  # v = asse magnetico
    caldo, freddo, viola = (np.array(c, np.float32) for c in ((255, 170, 70), (90, 165, 255), (190, 90, 255)))

    if tipo in ("scoppio", "kilonova"):  # guscio di gas in espansione, sfilacciato
        nuv = rumore(w, h, rnd, (4, 8, 16, 32, 64))
        fili = rumore(w, h, rnd, (10, 20, 40, 80, 160))
        for raggio, spesso, col, forza in ((.36, .055, caldo, 1.5), (.27, .06, np.array((255, 80, 90), np.float32), 1.1),
                                           (.17, .07, freddo if tipo == "scoppio" else viola, .9)):
            rr = r / w + (nuv - .5) * .16
            luce += (np.exp(-((rr - raggio) / spesso) ** 2) * (.25 + 1.5 * np.clip(fili - .25, 0, 1) ** 1.3) * forza)[..., None] * col
    if tipo == "fari":  # due fasci di radiazione, come un faro
        lungo = np.abs(v) / (w * .62)
        fascio = np.exp(-(u / (R * .22 + np.abs(v) * .13)) ** 2) * np.exp(-lungo * 1.5)
        cuore = np.exp(-(u / (R * .1 + np.abs(v) * .035)) ** 2) * np.exp(-lungo * 1.9)
        luce += (fascio * 1.0)[..., None] * freddo + (cuore * .9)[..., None] * np.array((225, 240, 255), np.float32)
    im = Image.fromarray((base + luce).clip(0, 255).astype("uint8"))

    centri = [(cx, cy)]
    if tipo == "kilonova":
        dd = R * 1.12
        centri = [(cx - dd, cy + dd * .35), (cx + dd, cy - dd * .35)]
    if tipo in ("fari", "campo", "vicina"):  # campo magnetico: linee di dipolo r = L sin^2(a)
        linee = Image.new("RGB", (w, h))
        d = ImageDraw.Draw(linee)
        quante, largo = {"campo": (11, 3), "fari": (6, 2), "vicina": (4, 2)}[tipo]
        for i in range(quante):
            L = R * (1.5 + i * (.62 if tipo == "campo" else .8))
            for lato in (-1, 1):
                a = np.linspace(.05, np.pi - .05, 160)
                rr = L * np.sin(a) ** 2 * (1 + .03 * np.sin(5 * a + i))
                pu, pv = lato * rr * np.sin(a), rr * np.cos(a)
                px, py = cx + pu * np.cos(tilt) - pv * np.sin(tilt), cy + pu * np.sin(tilt) + pv * np.cos(tilt)
                f = 1 - i / (quante + 3)
                col = (150, 90, 255) if tipo == "campo" and i % 2 else (90, 190, 255)
                d.line(list(zip(px.tolist(), py.tolist())), fill=tuple(int(c * f) for c in col), width=largo)
        arr = np.asarray(linee, np.float32) + 1.6 * np.asarray(linee.filter(ImageFilter.GaussianBlur(6)), np.float32) \
            + 1.4 * np.asarray(linee.filter(ImageFilter.GaussianBlur(22)), np.float32)
        im = Image.fromarray((np.asarray(im, np.float32) + arr).clip(0, 255).astype("uint8"))

    out = np.asarray(im, np.float32)
    pelle = rumore(w, h, rnd, (12, 24, 48, 96, 192))
    for px, py in centri:
        q = np.hypot(xx - px, yy - py) / R
        z = np.sqrt(np.clip(1 - q ** 2, 0, 1))  # sfera: piu' chiara al centro, bordo azzurro
        crepe = np.exp(-((pelle - .5) / .018) ** 2)  # vene luminose nella crosta
        sfera = (np.array((70, 130, 235), np.float32) * (1 - z[..., None]) + np.array((205, 230, 255), np.float32) * z[..., None]) \
            * (.72 + .5 * pelle)[..., None] + (crepe * 90)[..., None]
        dentro = np.clip((1 - q) * R / 1.5, 0, 1)[..., None]
        alone = np.exp(-np.clip(q - 1, 0, None) * 1.9) * 150 + np.exp(-np.clip(q - 1, 0, None) * .55) * 55
        out = out * (1 - dentro) + sfera * dentro + (alone[..., None] * (1 - dentro)) * np.array([.5, .75, 1.0], np.float32)
    if tipo == "kilonova":  # lampo dove si toccano e ponte di materia
        out += (np.exp(-(r / (R * .75)) ** 2) * 230)[..., None] * np.array([1, .9, .7], np.float32)
    im = Image.fromarray(out.clip(0, 255).astype("uint8"))
    out = np.asarray(im, np.float32) + .3 * np.asarray(im.filter(ImageFilter.GaussianBlur(R * .5)), np.float32)
    im = Image.fromarray(out.clip(0, 255).astype("uint8"))
    _DISEGNI[(w, h, tipo, seme)] = im
    return im.copy()


def schiarisci(im):
    """Foto quasi nera (tipico dello spazio profondo): contrasto e luce, senza bruciare le stelle."""
    from PIL import ImageOps, ImageStat
    if sum(ImageStat.Stat(im.convert("L").resize((64, 64))).mean) >= 45:
        return im
    im = ImageOps.autocontrast(im, cutoff=(0, 0.5))
    return im.point(lambda p: int(255 * (p / 255) ** 0.7))


def sfondo(foto, w, h, seme=0):
    """Foto riempita al formato (taglio al centro) e scurita in basso, dove sta il testo.
    foto = 'disegno:buco_nero:<n>' -> buco nero disegnato da noi. Foto troppo scura -> schiarita."""
    disegno = isinstance(foto, str) and foto.startswith("disegno:")
    try:
        if not foto:  # nessuna foto adatta: nebulosa e stelle disegnate da noi, non un fondo vuoto
            im = Image.fromarray(cielo_profondo(w, h, random.Random(seme), seme).clip(0, 255).astype("uint8"))
        elif disegno and foto.startswith("disegno:stella_neutroni"):
            im = stella_neutroni(w, h, foto.split(":")[2], int(foto.rsplit(":", 1)[-1] or 0))
        elif disegno:
            im = buco_nero(w, h, int(foto.rsplit(":", 1)[-1] or 0))
        else:
            im = schiarisci(Image.open(foto).convert("RGB"))
        s = max(w / im.width, h / im.height)
        im = im.resize((max(w, round(im.width * s)), max(h, round(im.height * s))), Image.LANCZOS)
        x, y = (im.width - w) // 2, (im.height - h) // 2
        im = im.crop((x, y, x + w, y + h))
    except Exception:
        im = stelle(w, h, seme)
    velo = Image.new("L", (w, h))
    dv = ImageDraw.Draw(velo)
    alto = 0.0 if disegno else 0.25
    for yy in range(h):  # 25% in alto (0 sul disegno) -> 82% in basso
        dv.line((0, yy, w, yy), fill=int(255 * (alto + (0.82 - alto) * (yy / h) ** 1.4)))
    return Image.composite(Image.new("RGB", (w, h), (1, 8, 20)), im, velo)


def testata(im, cod, n, tot, box, cfg=None):
    """Logo ufficiale + handle in alto a sinistra, contatore 2/7 in alto a destra."""
    x0, y0, x1, _ = box
    d = ImageDraw.Draw(im, "RGBA")
    icona = editor_logo()
    if icona:
        lg = Image.open(icona).convert("RGBA")
        lg.thumbnail((96, 96))
        im.paste(lg, (x0, y0), lg)
    f = font(cod, 34)
    d.text((x0 + 110, y0 + 28), comune.brand(cfg).get("handle", ""), font=f, fill="white")
    if n and tot:
        t = f"{n}/{tot}"
        tw = d.textlength(t, font=f)
        d.rounded_rectangle((x1 - tw - 36, y0 + 20, x1, y0 + 76), 28, fill=(0, 0, 0, 150))
        d.text((x1 - tw - 18, y0 + 26), t, font=f, fill="white")


def editor_logo():
    p = comune.brand().get("logo_icona")
    p = p and os.path.join(RADICE, p)
    return p if p and os.path.exists(p) else None


def freccia(d, x, y, colore, lato=30):
    d.polygon([(x, y), (x + lato, y + lato // 2 + 4), (x, y + lato + 8)], fill=colore)


def slide_copertina(c, cod, foto, social, tot, cfg=None):
    w, h, *box = FORMATI[social]
    x0, y0, x1, y1 = box
    im = sfondo(foto, w, h, 1)
    testata(im, cod, 0, 0, box, cfg)
    d = ImageDraw.Draw(im, "RGBA")
    acc = accento(cod, cfg)
    larg = x1 - x0
    f, righe, size = adatta(d, c["titolo"].upper(), cod, larg, 4, 124, 60)
    fs, rs, _ = adatta(d, c.get("sottotitolo", ""), cod, larg, 3, 50, 34)
    alto = len(righe) * int(size * 1.12) + 40 + len(rs) * int(fs.size * 1.25) + 140
    y = y1 - alto
    y = scrivi(d, (x0, y), righe, f, acc, 1.12) + 40
    y = scrivi(d, (x0, y), rs, fs, "white", 1.25) + 50
    fp = font(cod, 40)
    t = SCORRI.get(cod) or SCORRI["en"]
    tw = d.textlength(t, font=fp)
    d.rounded_rectangle((x0, y, x0 + tw + 110, y + 76), 38, fill=acc)
    d.text((x0 + 32, y + 14), t, font=fp, fill=SFONDO)
    freccia(d, x0 + tw + 52, y + 19, SFONDO)
    return im


def slide_fatto(c, s, cod, foto, social, n, tot, cfg=None):
    w, h, *box = FORMATI[social]
    x0, y0, x1, y1 = box
    im = sfondo(foto, w, h, n)
    testata(im, cod, n, tot, box, cfg)
    d = ImageDraw.Draw(im, "RGBA")
    acc = accento(cod, cfg)
    larg = x1 - x0
    fe = font(cod, 150)
    etichetta = (s.get("etichetta") or "").strip() or str(n - 1)
    fn, rn, sn = adatta(d, s["nome"].upper(), cod, larg, 2, 92, 52)
    ft, rt, st_ = adatta(d, s["testo"], cod, larg - 60, 7, 50, 32)
    alto_t = len(rt) * int(st_ * 1.3) + 60
    alto = 170 + len(rn) * int(sn * 1.1) + 30 + alto_t + 60
    y = y1 - alto
    d.text((x0, y), etichetta, font=fe, fill=acc)
    y += 170
    y = scrivi(d, (x0, y), rn, fn, "white", 1.1) + 30
    d.rounded_rectangle((x0 - 10, y, x1, y + alto_t), 26, fill=(1, 25, 51, 200))
    d.rectangle((x0 - 10, y + 22, x0 - 2, y + alto_t - 22), fill=acc)
    scrivi(d, (x0 + 30, y + 30), rt, ft, "white", 1.3, ombra=False)
    if s.get("credito"):
        fc = font(cod, 26)
        t = ILLUSTRAZIONE.get(cod, "Illustration") if s["credito"] == "illustrazione" else f"{FOTO.get(cod, 'Image')}: {s['credito']}"
        d.text((x0, y + alto_t + 16), t, font=fc, fill=(255, 255, 255, 190))
    if n < tot:
        freccia(d, x1 - 30, y0 + 120 if social == "instagram" else y1 - 40, acc, 24)
    return im


def slide_finale(c, cod, foto, social, tot, cfg=None):
    w, h, *box = FORMATI[social]
    x0, y0, x1, y1 = box
    im = sfondo(foto, w, h, 99).filter(ImageFilter.GaussianBlur(18))
    d = ImageDraw.Draw(im, "RGBA")
    acc = accento(cod, cfg)
    larg = x1 - x0
    cx = (x0 + x1) // 2
    prof = os.path.join(RADICE, (comune.brand(cfg).get("foto_profilo") or "assets/profilo_{lingua}.png").format(lingua=cod))
    icona = prof if os.path.exists(prof) else editor_logo()
    y = y0 + (60 if social == "instagram" else 120)
    if icona:
        lg = Image.open(icona).convert("RGBA")
        lg.thumbnail((300, 300))
        mask = Image.new("L", lg.size)
        ImageDraw.Draw(mask).ellipse((0, 0, *lg.size), fill=255)
        tondo = Image.new("RGBA", lg.size)
        tondo.paste(lg, (0, 0), mask)
        d.ellipse((cx - lg.width // 2 - 8, y - 8, cx + lg.width // 2 + 8, y + lg.height + 8), fill=acc)
        im.paste(tondo, (cx - lg.width // 2, y), tondo)
        y += lg.height + 50
    d = ImageDraw.Draw(im, "RGBA")
    fh = font(cod, 46)
    hd = comune.brand(cfg).get("handle", "")
    d.text((cx - d.textlength(hd, font=fh) / 2, y), hd, font=fh, fill="white")
    y += 120
    fq, rq, sq = adatta(d, c.get("domanda", ""), cod, larg, 5, 70, 40)
    for r in rq:
        d.text((cx - d.textlength(r, font=fq) / 2 + 3, y + 3), r, font=fq, fill=(0, 0, 0, 170))
        d.text((cx - d.textlength(r, font=fq) / 2, y), r, font=fq, fill=acc)
        y += int(sq * 1.18)
    fs, rs, ss = adatta(d, SALVA.get(cod) or SALVA["en"], cod, larg - 80, 2, 40, 28)
    alto = len(rs) * int(ss * 1.3) + 50
    yb = max(y + 70, y1 - alto - 20)
    d.rounded_rectangle((x0, yb, x1, yb + alto), 34, outline=acc, width=5, fill=(1, 25, 51, 210))
    yy = yb + 25
    for r in rs:
        d.text((cx - d.textlength(r, font=fs) / 2, yy), r, font=fs, fill="white")
        yy += int(ss * 1.3)
    return im


def disegna(c, cod, foto, cartella, nome, cfg=None):
    """Tutte le slide di una lingua, per ogni social. foto: {'copertina': path, 0..4: path}.
    Ritorna {social: [percorsi jpg in ordine]}."""
    os.makedirs(cartella, exist_ok=True)
    tot = len(c["slide"]) + 2
    out = {}
    for social in FORMATI:
        pezzi = [slide_copertina(c, cod, foto.get("copertina"), social, tot, cfg)]
        pezzi += [slide_fatto(c, s, cod, foto.get(i), social, i + 2, tot, cfg) for i, s in enumerate(c["slide"])]
        pezzi.append(slide_finale(c, cod, foto.get("copertina"), social, tot, cfg))
        out[social] = []
        for i, im in enumerate(pezzi, 1):
            p = os.path.join(cartella, f"{nome}_{cod}_{social}_{i:02d}.jpg")
            im.save(p, quality=92)
            out[social].append(p)
    return out


# ---------- testi (Gemini) ----------
PROMPT = """You write an Instagram/TikTok CAROUSEL (swipe post) for a space channel. Topic: {titolo}.
Use exactly these {k} subjects, in this order: {voci}. Format of the video series: {formato}.
Rules:
- "titolo": cover title, 3-6 words, makes people swipe, NEVER reveals the answer or the #1 (no spoilers).
- "sottotitolo": one teasing line, max 10 words.
- "slide": one per subject, in order. "etichetta": "#5".."#1" if it is a countdown, else "". "nome": subject, max 4 words.
  "testo": 18-30 words, one striking REAL number (NASA/ESA/textbook values, never invented), a surprising twist.
  "query": 2-4 English words to find a real NASA photo of that subject.
  "soggetto": if the slide is about a SPECIFIC real person, animal, spacecraft, mission or object, or about the scientist
  who discovered it and is named in "testo", the exact English Wikipedia title ("Laika", "Ham (chimpanzee)",
  "Edwin Hubble"), so we show the REAL photo. "" for planets, moons, stars, galaxies and generic things.
- "query_copertina": 2-4 words for a striking NASA photo for the cover (not the #1 subject).
- "domanda": a question for the comments, max 12 words. "descrizione": 1-2 sentence caption. "hashtags": 6 hashtags.
Tone: {tono} Write like a human creator, not like an AI.
LANGUAGE: write every text value in ENGLISH, even if the notes below are in another language (it gets translated later). {regole}
Reply JSON only: {{"titolo":"","sottotitolo":"","slide":[{{"etichetta":"","nome":"","testo":"","query":"","soggetto":""}}],
"query_copertina":"","domanda":"","descrizione":"","hashtags":[]}}"""


def contenuto(chiave, voce, cfg=None):
    import scrittore
    b = comune.brand(cfg)
    voci = voce.get("voci") or []
    if voce.get("formato") == "scala":
        import scala
        cat = scala.catalogo()
        voci = [cat[k]["nome"]["en"] + f" (diameter about {cat[k]['km']:,} km)" for k in voci if k in cat]
    p = PROMPT.format(titolo=voce["titolo"], k=len(voci), voci="; ".join(voci), formato=voce.get("formato", "top5"),
                      tono=b.get("tono", ""), regole=comune.regole_prompt() if hasattr(comune, "regole_prompt") else "")
    for _ in range(3):
        c = scrittore.gemini(chiave, p, 0.6)
        if isinstance(c, dict) and len(c.get("slide") or []) == len(voci) and c.get("titolo"):
            return c
    raise RuntimeError("Gemini: carosello non valido")


def nomi_tradotti(x, base, cod):
    """False se un titoletto e' rimasto in inglese ("The Density" sul canale hindi, 22/12). I nomi propri restano."""
    return cod == "en" or not any(n.strip().lower() == b.strip().lower() and re.search(r"\b(the|of|a|an|and|in|its)\b", b.lower())
                                  for n, b in zip(x.get("nomi") or [], base["nomi"]))


def traduci(chiave, c, cfg=None):
    """{cod: contenuto} in tutte le lingue del canale; le query restano in inglese (servono per le foto)."""
    import scrittore
    L = comune.lingue(cfg or comune.carica(comune.CONFIG, {}))
    base = {"titolo": c["titolo"], "sottotitolo": c.get("sottotitolo", ""), "domanda": c.get("domanda", ""),
            "descrizione": c.get("descrizione", ""), "hashtags": c.get("hashtags") or [],
            "nomi": [s["nome"] for s in c["slide"]], "testi": [s["testo"] for s in c["slide"]]}
    # anche l'inglese passa dal traduttore (Fra 17/12: il carosello EN era uscito in italiano perche' Gemini
    # aveva scritto la base nella lingua delle note del team): se la base e' gia' inglese resta com'e'.
    t = scrittore.traduci(chiave, base, {k: v["nome"] for k, v in L.items()})
    out = {}
    for cod in L:
        x = t.get(cod) or base
        for _ in range(2):  # lingua sbagliata -> si ritraduce solo quella; se resta sbagliata la lingua salta
            if lingua_giusta(x, cod) and nomi_tradotti(x, base, cod):
                break
            print(f"   {cod}: testo nella lingua sbagliata, ritraduco")
            x = scrittore.traduci(chiave, base, {cod: L[cod]["nome"]}).get(cod) or base
        if not (lingua_giusta(x, cod) and nomi_tradotti(x, base, cod)):
            print(f"   {cod}: ancora nella lingua sbagliata, questa lingua salta")
            continue
        out[cod] = {"titolo": x["titolo"], "sottotitolo": x["sottotitolo"], "domanda": x["domanda"],
                    "descrizione": x["descrizione"], "hashtags": x["hashtags"],
                    "slide": [dict(s, nome=x["nomi"][i], testo=x["testi"][i]) for i, s in enumerate(c["slide"])]}
    return out


def immagini(c, voce, cartella, chiave=None):
    """Foto NASA, ma i buchi neri li disegniamo noi (Fra 17/12): le loro foto vere sono quasi nere e non si capisce
    di cosa si parla. Lo stesso per le stelle di neutroni (22/12). Carosello sui buchi neri -> tutte le slide disegnate (ognuna diversa); altrimenti solo le
    slide su un buco nero. Ritorna (foto, crediti) come foto_nasa."""
    base = int(voce.get("n") or 0) * 10
    if e_buco_nero(voce.get("titolo"), c.get("titolo"), c.get("query_copertina")):
        foto = {"copertina": f"disegno:buco_nero:{base}"}
        for i, s in enumerate(c["slide"]):
            foto[i] = f"disegno:buco_nero:{base + i + 1}"
            s["credito"] = "illustrazione"
        return foto, []
    if e_stella_neutroni(voce.get("titolo"), c.get("titolo"), c.get("query_copertina")):  # idem: nessuna foto vera
        foto = {"copertina": f"disegno:stella_neutroni:fari:{base}"}
        for i, s in enumerate(c["slide"]):
            foto[i] = f"disegno:stella_neutroni:{tipo_stella(s.get('nome'), s.get('query'), s.get('testo'))}:{base + i + 1}"
            s["credito"] = "illustrazione"
        return foto, []
    foto, crediti = foto_nasa(c, cartella, chiave)
    for i, s in enumerate(c["slide"]):
        if e_buco_nero(s.get("query"), s.get("nome")):
            foto[i] = f"disegno:buco_nero:{base + i + 1}"
            s["credito"] = "illustrazione"
        elif e_stella_neutroni(s.get("query"), s.get("nome")):
            foto[i] = f"disegno:stella_neutroni:{tipo_stella(s.get('nome'), s.get('query'), s.get('testo'))}:{base + i + 1}"
            s["credito"] = "illustrazione"
    return foto, crediti


def testo_tutto(x):
    """Tutto il testo che finisce sulle slide e nel post (formato di traduci o di caroselli/<id>.json)."""
    parti = [x.get(k) or "" for k in ("titolo", "sottotitolo", "domanda", "descrizione")]
    parti += list(x.get("nomi") or []) + list(x.get("testi") or [])
    parti += [s.get(k) or "" for s in x.get("slide") or [] for k in ("nome", "testo")]
    return " ".join(parti)


def lingua_giusta(x, cod):
    return comune.lingua_ok(testo_tutto(x), cod)


CONTROLLO_FOTO = """This photo is the full background of one slide of an Instagram carousel about space.
Slide subject: {tema}
"adatta" is true only if ALL of these hold: it shows that subject (or, for something that cannot be photographed,
an artist's view of it), not a different object; it is ONE single image, not a grid, collage, side-by-side or mosaic with
missing pieces; it is not a chart, diagram, map with labels, book or web page, slide or screenshot; it has no readable
text, labels, arrows or boxes; it is not a launch pad, building, office or people when the subject is a celestial body.
Reply JSON only: {{"adatta": true}} or {{"adatta": false, "motivo": "max 8 words"}}"""
CONTROLLO_SPENTO = False  # Gemini non ha risposto (ci mette minuti): non lo si aspetta di nuovo a ogni foto
CANDIDATE = 6  # foto guardate per ogni slide prima di passare al cielo disegnato


def foto_adatta(path, tema, chiave):
    """Gemini guarda la foto: niente grafici, pagine con testo, collage o soggetti sbagliati (controllo del 22/12).
    Senza chiave o se Gemini non risponde la foto passa, come prima."""
    global CONTROLLO_SPENTO
    if not chiave or CONTROLLO_SPENTO:
        return True
    import scrittore
    piccola = path + ".vista.jpg"
    try:
        im = Image.open(path).convert("RGB")
        im.thumbnail((768, 768))
        im.save(piccola, quality=85)
        r = scrittore.gemini(chiave, CONTROLLO_FOTO.format(tema=tema), 0.1, [("Photo", piccola)])
        if r.get("adatta") is False:
            print("   foto scartata:", str(r.get("motivo", ""))[:80])
            return False
    except Exception as e:
        CONTROLLO_SPENTO = True
        print("   controllo foto non riuscito, da qui uso le foto come sono:", str(e)[:80])
    finally:
        if os.path.exists(piccola):
            os.remove(piccola)
    return True


def cerca_foto(q, tema, usati, chiave, dest):
    """La prima foto NASA adatta alla slide, scaricata in dest. Se la ricerca non da' niente si prova con meno parole
    (mai una sola: "nebula" darebbe una nebulosa qualsiasi). None se non ce n'e' una giusta."""
    import fonti
    viste = 0
    for ricerca in [x for x in fonti.varianti(q) if x == q or " " in x]:
        while viste < CANDIDATE:
            info = fonti.nasa_foto(ricerca, usati)
            if not info:
                break
            usati.add(info["id"])
            viste += 1
            try:
                fonti.scarica(info["alt"][0], dest, 40)
            except Exception as e:
                print("   foto", ricerca, str(e)[:80])
                continue
            if foto_adatta(dest, tema, chiave):
                return info
    return None


def foto_nasa(c, cartella, chiave=None):
    """Una foto NASA (pubblico dominio) per la copertina e per ogni slide, mai la stessa due volte. Se la slide nomina
    un soggetto preciso (Laika, Edwin Hubble...) prima si cerca la sua foto vera (foto_vere.py)."""
    import foto_vere
    usati, foto, crediti = set(), {}, []
    for k, q in [("copertina", c.get("query_copertina") or c["slide"][0]["query"])] + \
                [(i, s.get("query") or s["nome"]) for i, s in enumerate(c["slide"])]:
        try:
            sogg = c["slide"][k].get("soggetto") if k != "copertina" else ""
            jpg, info = foto_vere.scegli(sogg, chiave, cartella, f"c{k}", c["slide"][k]["testo"], usati) if sogg else (None, None)
            if jpg:  # a tutta larghezza in alto, il testo della slide sta sotto (y 285-1635 = la parte che resta su Instagram)
                usati.add(info["id"])
                foto[k] = foto_vere.componi(jpg, os.path.join(cartella, f"foto_{k}.jpg"), info, (0, 1300), (400, 1000))
                crediti.append(info["fonte"])
                c["slide"][k]["credito"] = info["credito"]
                continue
            p = os.path.join(cartella, f"foto_{k}.jpg")
            tema = f"cover of '{c.get('titolo', '')}' ({q})" if k == "copertina" else f"{c['slide'][k]['nome']} ({q})"
            info = cerca_foto(q, tema, usati, chiave, p)
            if not info:
                print("   nessuna foto adatta per", q)
                continue
            foto[k] = p
            crediti.append(info["fonte"])
            if k != "copertina":
                c["slide"][k]["credito"] = "NASA"
        except Exception as e:
            print("   foto", k, q, str(e)[:120])
    return foto, crediti


def credito_post(crediti):
    """Crediti del post: NASA in breve, le foto di Wikimedia Commons per esteso (autore, licenza e link)."""
    nasa = [x for x in crediti or [] if x.startswith("NASA")]
    altre = [x for x in crediti or [] if not x.startswith("NASA")]
    righe = altre and ["📸 Images:"] + altre
    if nasa:
        righe = ["📸 Images: NASA (public domain)"] + [x.split(": ", 1)[-1] for x in nasa[:7]] + altre
        righe.append("NASA does not endorse this channel.")
    return "\n".join(righe or [])


# ---------- produzione (workflow "Caroselli") ----------
def scegli_voci(cfg=None):
    """NUMERO (es. 12 o 39-41) o i prossimi soggetti della scaletta gia' fatti in video (contenuti che piacevano)
    e non ancora usati per un carosello."""
    import fatti
    num = os.environ.get("NUMERO", "").strip()
    if num:
        return fatti.prossime({}, 0, None, num)
    fatte = comune.carica(os.path.join(RADICE, "archivio.json"), {}).get("scaletta_fatte") or []
    gia = {x.get("scaletta") for x in carica_tutti().values()}
    voci = (comune.carica(fatti.SCALETTA, {}).get("video") or [])
    candidati = [v for v in voci if v["n"] in fatte and v["n"] not in gia and v.get("formato") != "ambient"] or \
                [v for v in voci if v["n"] not in gia]
    return candidati[:int(os.environ.get("QUANTI") or conf(cfg).get("al_giorno", 1))]


def carica_tutti():
    if not os.path.isdir(CARTELLA):
        return {}
    out = {}
    for f in sorted(os.listdir(CARTELLA)):
        if f.endswith(".json"):
            c = comune.carica(os.path.join(CARTELLA, f), None)
            if c and c.get("id"):
                out[c["id"]] = c
    return out


def url_pubblico(percorso, nome):
    """La slide online come asset della Release 'caroselli' (Buffer vuole un link pubblico all'immagine)."""
    import requests
    repo = os.environ.get("MEDIA_REPO") or os.environ["GITHUB_REPOSITORY"]
    token = os.environ.get("MEDIA_TOKEN") or os.environ["GITHUB_TOKEN"]
    h = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"}
    tag = "caroselli-" + dt.date.today().strftime("%Gw%V")  # una a settimana: max 1000 file per Release (56 al giorno: a dicembre quella del mese si e' riempita)
    r = requests.get(f"https://api.github.com/repos/{repo}/releases/tags/{tag}", headers=h, timeout=60)
    if r.status_code == 404:
        r = requests.post(f"https://api.github.com/repos/{repo}/releases", headers=h, timeout=60,
                          json={"tag_name": tag, "name": tag, "body": "Slide dei caroselli"})
    r.raise_for_status()
    up = requests.post(f"https://uploads.github.com/repos/{repo}/releases/{r.json()['id']}/assets",
                       params={"name": nome}, data=open(percorso, "rb"), timeout=300,
                       headers={**h, "Content-Type": "image/jpeg"})
    up.raise_for_status()
    return up.json()["browser_download_url"]


def bottoni(cid):
    return [[{"text": "✅ Pubblica il carosello", "callback_data": f"cs:ok:{cid}"},
             {"text": "❌ Scarta", "callback_data": f"cs:no:{cid}"}]]


def invia_telegram(token, chat, car, slide_ig, cod):
    """Album con le slide Instagram di una lingua (la prima del canale di punta) + messaggio coi pulsanti."""
    import requests, telegram
    media, files = [], {}
    for i, p in enumerate(slide_ig[:10]):
        files[f"f{i}"] = open(p, "rb")
        media.append({"type": "photo", "media": f"attach://f{i}"})
    media[0]["caption"] = f"🖼 Carosello · {cod.upper()} · {car['lingue'][cod]['titolo']}"[:1000]
    telegram.rete(lambda: requests.post(f"https://api.telegram.org/bot{token}/sendMediaGroup", timeout=300,
                                        data={"chat_id": chat, "media": json.dumps(media), "disable_notification": "true"},
                                        files=files))
    testo = (f"🖼 Carosello «{car['titolo']}» ({len(slide_ig)} slide) in "
             + " ".join(l.upper() for l in car["lingue"]) + ".\nVa su Instagram e TikTok (foto), uno al giorno per lingua.")
    m = telegram.messaggio(token, chat, testo, bottoni=bottoni(car["id"]))
    return f"{chat}:{m['message_id']}"


def produci():
    cfg = comune.carica(comune.CONFIG, {})
    chiave = os.environ["GEMINI_API_KEY"]
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat = comune.carica(os.path.join(RADICE, "archivio.json"), {}).get("chat_id")
    solo = [x.strip() for x in os.environ.get("LINGUE", "").split(",") if x.strip()]
    os.makedirs(CARTELLA, exist_ok=True)
    for voce in scegli_voci(cfg):
        cid = comune.nuovo_gruppo()
        lavoro = os.path.join(RADICE, "output", "caroselli", cid)
        os.makedirs(lavoro, exist_ok=True)
        print(f"Carosello n{voce['n']:03d}: {voce['titolo']}")
        c = contenuto(chiave, voce, cfg)
        foto, crediti = immagini(c, voce, lavoro, chiave)
        tutte = traduci(chiave, c, cfg)
        if solo:
            tutte = {k: v for k, v in tutte.items() if k in solo}
        car = {"id": cid, "creato": dt.datetime.utcnow().isoformat(timespec="seconds"), "scaletta": voce["n"],
               "titolo": c["titolo"], "crediti": crediti, "lingue": {}}
        slide_ig = {}
        for cod, t in tutte.items():
            for i, s in enumerate(t["slide"]):
                s["credito"] = c["slide"][i].get("credito")
            files = disegna(t, cod, foto, os.path.join(RADICE, "output"), f"{cid}_n{voce['n']:03d}", cfg)
            slide_ig[cod] = files["instagram"]
            car["lingue"][cod] = {k: t[k] for k in ("titolo", "descrizione", "hashtags", "domanda")}
            car["lingue"][cod]["testo_slide"] = testo_tutto(t)  # per il controllo lingua prima di pubblicare
            car["lingue"][cod]["alt"] = accessibile.alt_carosello(t, cod, foto)  # testo alternativo di ogni slide
            if os.environ.get("GITHUB_TOKEN"):
                car["lingue"][cod].update({s: [url_pubblico(p, os.path.basename(p)) for p in ps] for s, ps in files.items()})
        comune.salva(os.path.join(CARTELLA, cid + ".json"), car)
        if token and chat:
            import ammiraglia
            prima = ammiraglia.ordina_lingue(car["lingue"])[0]
            try:
                car["msg"] = invia_telegram(token, chat, car, slide_ig[prima], prima)
                comune.salva(os.path.join(CARTELLA, cid + ".json"), car)
            except Exception as e:
                print("   Telegram:", str(e)[:200])


# ---------- pubblicazione (dentro il Pubblicatore) ----------
def bottone(token, st, q, chi=""):
    """✅/❌ dell'album su Telegram. Stato in pubblica.json -> caroselli: {id: {ok, da, fatti: {lingua: esito}}}."""
    import telegram
    _, azione, cid = (q.get("data") or "::").split(":", 2)
    s = st.setdefault("caroselli", {}).setdefault(cid, {"fatti": {}})
    s["ok"], s["da"] = azione == "ok", chi
    try:
        telegram._chiama(token, "answerCallbackQuery", callback_query_id=q["id"],
                         text="✅ In programma" if azione == "ok" else "❌ Scartato")
        m = q["message"]
        telegram._chiama(token, "editMessageText", chat_id=m["chat"]["id"], message_id=m["message_id"],
                         text=(m.get("text") or "") + ("\n✅ In programma" if azione == "ok" else "\n❌ Scartato")
                         + (f" · da {chi}" if chi else ""))
    except Exception as e:
        print("   carosello bottone:", e)


def orario_ok(lingua, adesso, cfg):
    ore = (conf(cfg).get("ore_utc") or {}).get(lingua) or conf(cfg).get("ora_utc", 14)
    return adesso.hour >= int(ore)


GIORNI = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]


def giorno_ok(servizio, lingua, adesso, cfg, cfg_pub=None):
    """Fra 22/12 (piano Instagram): i caroselli di un social escono solo nei suoi giorni (config caroselli.giorni,
    es. {"instagram": ["mar", "gio", "dom"]}), contati nel fuso del pubblico di quella lingua. Senza lista: ogni giorno.
    I caroselli saltati su quel social aspettano il suo giorno dopo (escono prima i piu' vecchi)."""
    giorni = (conf(cfg).get("giorni") or {}).get(servizio)
    if not giorni:
        return True
    from zoneinfo import ZoneInfo
    tz = (((cfg_pub or {}).get("orari") or {}).get(lingua) or {}).get("tz") or "Europe/Rome"
    return GIORNI[adesso.astimezone(ZoneInfo(tz)).weekday()] in giorni


def giro(st, cfg_pub, adesso=None, cfg=None):
    """Pubblica i caroselli approvati: al massimo uno al giorno per lingua e per social, dopo l'ora di config
    caroselli.ora_utc, e su ogni social solo nei suoi giorni (caroselli.giorni).
    Con caroselli.auto = true esce anche senza ✅ dopo 'attesa_ore' (il ❌ lo ferma). Ritorna gli esiti."""
    import buffer, pubblica, testi_post
    cfg = comune.carica(comune.CONFIG, {}) if cfg is None else cfg
    if not conf(cfg).get("attivo", True):
        return []
    adesso = adesso or dt.datetime.now(dt.timezone.utc)
    oggi = adesso.strftime("%Y-%m-%d")
    stato = st.setdefault("caroselli", {})
    for x in stato.values():  # fermati dal limite di richieste di Buffer: non sono usciti, si riprova
        for k in [k for k, e in (x.get("fatti") or {}).items() if e.get("esiti") and all(
                not y.get("ok") and ("Too many requests" in str(y.get("errore")) or y.get("attesa")) for y in e["esiti"])]:
            x["fatti"].pop(k)
    usciti = set()  # (lingua, social o "*", giorno): un carosello al giorno per lingua e per social
    for x in stato.values():
        for k, e in (x.get("fatti") or {}).items():
            l, _, srv = k.partition("|")
            usciti.add((l, srv or "*", e.get("data", "")[:10]))
    piattaforme = conf(cfg).get("piattaforme", ["instagram", "tiktok"])
    esiti = []
    for cid, car in sorted(carica_tutti().items()):
        s = stato.setdefault(cid, {"fatti": {}})
        if s.get("ok") is False or cid in (conf(cfg).get("scartati") or []) or car["creato"] < str(conf(cfg).get("look_dal", "")):
            continue  # fatti prima del look di oggi (buchi neri disegnati, lingua giusta): non escono
        creato = dt.datetime.fromisoformat(car["creato"]).replace(tzinfo=dt.timezone.utc)
        auto = conf(cfg).get("auto") and adesso - creato >= dt.timedelta(hours=conf(cfg).get("attesa_ore", 6))
        if not s.get("ok") and not auto:
            continue
        for lingua, v in car["lingue"].items():
            if lingua in s["fatti"] or not orario_ok(lingua, adesso, cfg):
                continue  # (lingua senza "|social": uscito ovunque prima del 22/12, o saltato)
            if not v.get("instagram") or pubblica.fermo(st, lingua, adesso):
                continue
            servizi = [srv for srv in piattaforme if f"{lingua}|{srv}" not in s["fatti"]
                       and (lingua, srv, oggi) not in usciti and (lingua, "*", oggi) not in usciti
                       and giorno_ok(srv, lingua, adesso, cfg, cfg_pub)]
            if not servizi:
                continue
            if not comune.lingua_ok(" ".join([v.get("titolo", ""), v.get("descrizione", ""), v.get("domanda", ""),
                                             v.get("testo_slide", "")]), lingua):
                s["fatti"][lingua] = {"data": adesso.isoformat(), "saltato": "lingua sbagliata"}
                print(f"Carosello {lingua.upper()} · {v['titolo'][:50]}: SALTATO, testo nella lingua sbagliata")
                continue
            credito = credito_post(car.get("crediti"))
            tags = " ".join(v.get("hashtags") or [])
            buffer.CHIAVE = buffer.chiave_lingua(lingua)
            r = []
            for servizio in servizi:
                titolo, testo = testi_post.per_piattaforma(servizio, v["titolo"], v.get("descrizione", ""), tags, credito, lingua)
                try:
                    slide = v.get(servizio) or v["instagram"]
                    e = buffer.pubblica_carosello(slide, titolo, testo, [servizio], pubblica.canali_lingua(lingua, cfg_pub),
                                                  alt=accessibile.alt_post(v, lingua, len(slide)))
                except Exception as ex:
                    e = [{"servizio": servizio, "ok": False, "errore": str(ex)[:300],
                          **({"attesa": ex.attesa} if isinstance(ex, buffer.LimiteBuffer) else {})}]
                s["fatti"][f"{lingua}|{servizio}"] = {"data": adesso.isoformat(), "esiti": e}
                usciti.add((lingua, servizio, oggi))
                r += e
                if any(x.get("attesa") for x in e):  # Buffer ha detto basta: niente altri social per ora
                    pubblica.ferma(st, lingua, max(x.get("attesa") or 0 for x in e), adesso)
                    break
            esiti.append((cid, lingua, r))
            print(f"Carosello {lingua.upper()} · {v['titolo'][:50]}: " + ", ".join(
                f"{e['servizio']} {'ok' if e.get('ok') else 'ERRORE ' + str(e.get('errore'))[:120]}" for e in r))
    return esiti


ESEMPIO = {"titolo": "5 stars that make the Sun look tiny", "sottotitolo": "Number 1 is so big light needs hours to cross it",
           "domanda": "Which one blew your mind the most?",
           "slide": [{"etichetta": f"#{5 - i}", "nome": n, "testo": t} for i, (n, t) in enumerate([
               ("Sirius", "The brightest star in our night sky is twice as wide as the Sun and burns 25 times brighter."),
               ("Rigel", "About 78 times wider than the Sun and 120,000 times brighter, 860 light-years away."),
               ("Antares", "Put it where the Sun is and its surface would reach past the orbit of Mars."),
               ("Betelgeuse", "Roughly 750 times the Sun's width: it could explode as a supernova any time in 100,000 years."),
               ("UY Scuti", "About 1,700 times wider than the Sun. Light would need 7 hours to go around it."),
           ])]}


ESEMPIO_BN = {"titolo": "5 biggest black holes ever found", "sottotitolo": "The last one could swallow our whole Solar System",
              "domanda": "Would you look into one?",
              "slide": [{"etichetta": f"#{5 - i}", "nome": n, "testo": t, "credito": "illustrazione"} for i, (n, t) in enumerate([
                  ("Sagittarius A*", "The black hole at the centre of our galaxy weighs 4 million Suns, packed in a space smaller than Mercury's orbit."),
                  ("M87*", "The first black hole ever photographed: 6.5 billion Suns, 55 million light-years away."),
                  ("NGC 4889", "About 21 billion Suns. Its event horizon is roughly 120 billion km across."),
                  ("Phoenix A", "Maybe 100 billion Suns: its event horizon would be wider than 50 Solar Systems out to Neptune."),
                  ("TON 618", "66 billion Suns, and the gas around it shines like 140 trillion Suns."),
              ])]}


def anteprima(lingue=("en", "hi")):
    """python src/caroselli.py anteprima -> slide di prova (sfondo stellato, niente rete) in anteprima/caroselli/."""
    out = os.path.join(RADICE, "anteprima", "caroselli")
    tutte = []
    bn = {"copertina": "disegno:buco_nero:10", **{i: f"disegno:buco_nero:{11 + i}" for i in range(5)}}
    for cod in lingue:
        tutte += [p for ps in disegna(ESEMPIO, cod, {}, out, "esempio").values() for p in ps]
        tutte += [p for ps in disegna(ESEMPIO_BN, cod, bn, out, "buchi_neri").values() for p in ps]
    for social, nome in [(s, n) for s in FORMATI for n in ("esempio", "buchi_neri")]:  # un foglio per social e tema
        ps = [p for p in tutte if os.path.basename(p).startswith(f"{nome}_en_{social}_")]
        ims = [Image.open(p) for p in ps]
        w, h = ims[0].size
        s = 360 / w
        foglio = Image.new("RGB", (int(w * s) * len(ims) + 10 * (len(ims) - 1), int(h * s)), "white")
        for i, im in enumerate(ims):
            foglio.paste(im.resize((int(w * s), int(h * s))), (i * (int(w * s) + 10), 0))
        foglio.save(os.path.join(out, f"foglio_{social}" + ("_buchi_neri" if nome == "buchi_neri" else "") + ".jpg"), quality=88)
    print("Anteprime in", out)


if __name__ == "__main__":
    anteprima() if sys.argv[1:2] == ["anteprima"] else produci()
