"""Schermata di chiusura (ultimi secondi del video), animata come gli end screen degli Shorts virali:
il video si sfoca dietro, la foto profilo del canale entra con un rimbalzo (anello col colore del video e bollino "+"),
un dito "tocca" prima LIKE (il cuore si riempie e volano cuoricini) e poi FOLLOW (diventa FOLLOWING, il "+" diventa
spunta), sotto le icone dei canali. Le icone sono i loghi ufficiali (assets/social), usati solo come rimando ai canali.
Testi per lingua: config.json -> brand.chiusura (domanda, invito) e brand.chiusura_pulsanti (like, follow, following).

crea()          -> PNG statico 1080x1920 (l'ultimo fotogramma), per anteprime e test
crea_animata()  -> .mov con trasparenza (qtrle), da sovrapporre con ingresso_ffmpeg() + filtro_ffmpeg()"""
import math, os, subprocess, tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
FPS = 30
DURATA = 3.2  # secondi dell'animazione (poi resta fermo l'ultimo fotogramma)
RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = INTER = os.path.join(RADICE, "assets", "fonts", "InterDisplay-Black.otf")
SOCIAL = os.path.join(RADICE, "assets", "social")
TESTI = {  # (domanda, invito): sovrascrivibili da brand.chiusura
    "en": ("ENJOYED THIS?", "LIKE & FOLLOW FOR MORE"),
    "it": ("TI È PIACIUTO?", "LASCIA UN LIKE E SEGUICI"),
    "es": ("¿TE GUSTÓ?", "DALE LIKE Y SÍGUENOS"),
    "hi": ("पसंद आया?", "लाइक करें और फॉलो करें"),
}
PULSANTI = {  # (like, follow, following): sovrascrivibili da brand.chiusura_pulsanti
    "en": ("LIKE", "FOLLOW", "FOLLOWING"),
    "it": ("LIKE", "SEGUI", "SEGUITO"),
    "es": ("LIKE", "SEGUIR", "SIGUIENDO"),
    "hi": ("LIKE", "FOLLOW", "FOLLOWING"),
}
INK = (20, 18, 31, 255)
ROSSO = (254, 44, 85, 255)  # il rosso del cuore e del "+" (quello dei social)
SS = 2  # gli sprite si disegnano al doppio e si riducono: bordi lisci

# tempi dell'animazione (secondi dall'inizio della chiusura)
T_LIKE, T_FOLLOW = 1.05, 1.95
CX, AV_Y, AV_D = W // 2, 560, 380  # foto profilo: centro e diametro
# tutto fra y=228 e y=1500 (zona sicura di TikTok, Reels e Shorts: sotto e sopra ci sono i pulsanti delle app)
NOME_Y, DOMANDA_Y, PULS_Y, PULS_H, SOC_Y = 845, 1010, 1120, 140, 1320


def _rgb(c, a=255):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def _font(size, testo=""):
    """Il font della lingua (FONT) solo per le scritte nel suo alfabeto: nome, handle e pulsanti in caratteri latini
    restano in Inter (il font devanagari non ha le lettere latine)."""
    latino = all(ord(c) < 0x250 or not c.isalpha() for c in testo)
    return ImageFont.truetype(INTER if latino and testo else FONT, size)


# ---------- curve di animazione ----------
def _clamp(x):
    return max(0.0, min(1.0, x))


def _rimbalzo(x):  # ease-out-back: supera un po' il bersaglio e torna
    x = _clamp(x)
    c = 1.9
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def _morbido(x):  # ease-in-out
    x = _clamp(x)
    return x * x * (3 - 2 * x)


def _pressione(t, t0):  # il pulsante si schiaccia al tocco e torna su con un rimbalzino
    d = t - t0
    if d < 0 or d > 0.45:
        return 1.0
    if d < 0.09:
        return 1 - 0.1 * d / 0.09
    return 0.9 + 0.1 * _rimbalzo((d - 0.09) / 0.36)


# ---------- sprite ----------
def _testo(testo, size, fill, stroke=0):
    f = _font(size * SS, testo)
    x0, y0, x1, y1 = f.getbbox(testo, stroke_width=stroke * SS)
    im = Image.new("RGBA", (x1 - x0 + 4, y1 - y0 + 4), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((2 - x0, 2 - y0), testo, font=f, fill=fill, stroke_width=stroke * SS, stroke_fill=INK)
    return im.resize((max(1, im.width // SS), max(1, im.height // SS)), Image.LANCZOS)


def _cuore(lato, fill, contorno=None, spessore=0):
    n = lato * SS
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    pts = []
    for k in range(120):
        a = 2 * math.pi * k / 120
        x = 16 * math.sin(a) ** 3
        y = 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)
        pts.append((n / 2 + x * n / 36, n * 0.46 - y * n / 36))
    ImageDraw.Draw(im).polygon(pts, fill=fill, outline=contorno, width=spessore * SS)
    return im.resize((lato, lato), Image.LANCZOS)


def _spunta(d, cx, cy, s, fill, w):
    d.line([(cx - 0.45 * s, cy + 0.02 * s), (cx - 0.12 * s, cy + 0.34 * s), (cx + 0.48 * s, cy - 0.32 * s)],
           fill=fill, width=w, joint="curve")


def _pulsante(icona, testo, fondo, inchiostro, bordo=None, larghezza=None):
    """Pillola alta PULS_H con icona a sinistra e testo; larghezza fissa se data (cosi' LIKE e FOLLOW restano fermi)."""
    h = PULS_H * SS
    t = _testo(testo, 54, inchiostro)
    ic = icona
    w = larghezza or (ic.width + 22 + t.width + 2 * 44)
    w *= SS
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=fondo,
                        outline=bordo, width=(5 * SS if bordo else 0))
    im = im.resize((w // SS, PULS_H), Image.LANCZOS)
    blocco = ic.width + 22 + t.width
    x = (im.width - blocco) // 2
    im.alpha_composite(ic, (x, (PULS_H - ic.height) // 2))
    im.alpha_composite(t, (x + ic.width + 22, (PULS_H - t.height) // 2 + 1))
    return im


def _icona_piu(lato, colore):
    n = lato * SS
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = int(n * 0.16)
    d.rounded_rectangle([0, (n - s) // 2, n, (n + s) // 2], radius=s // 2, fill=colore)
    d.rounded_rectangle([(n - s) // 2, 0, (n + s) // 2, n], radius=s // 2, fill=colore)
    return im.resize((lato, lato), Image.LANCZOS)


def _icona_spunta(lato, colore):
    n = lato * SS
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    _spunta(ImageDraw.Draw(im), n / 2, n / 2, n * 0.9, colore, int(n * 0.17))
    return im.resize((lato, lato), Image.LANCZOS)


def _bollino(fondo, segno, lato=96):
    """Bollino sotto la foto profilo: '+' rosso come su TikTok, poi la spunta."""
    n = lato * SS
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([0, 0, n - 1, n - 1], fill=(255, 255, 255, 255))
    d.ellipse([7 * SS, 7 * SS, n - 1 - 7 * SS, n - 1 - 7 * SS], fill=fondo)
    if segno == "+":
        s = int(n * 0.1)
        d.rounded_rectangle([n * 0.27, (n - s) / 2, n * 0.73, (n + s) / 2], radius=s // 2, fill=(255, 255, 255, 255))
        d.rounded_rectangle([(n - s) / 2, n * 0.27, (n + s) / 2, n * 0.73], radius=s // 2, fill=(255, 255, 255, 255))
    else:
        _spunta(d, n / 2, n / 2, n * 0.5, INK, int(n * 0.1))
    return im.resize((lato, lato), Image.LANCZOS)


def _foto(profilo, logo_png, accento):
    """Foto profilo tonda con anello del colore del video e alone. Senza foto: il logo dentro un disco scuro."""
    n = AV_D * SS
    m = 40 * SS  # spazio per l'alone
    tot = n + 2 * m
    im = Image.new("RGBA", (tot, tot), (0, 0, 0, 0))
    alone = Image.new("RGBA", (tot, tot), (0, 0, 0, 0))
    ImageDraw.Draw(alone).ellipse([m - 6 * SS, m - 6 * SS, m + n + 6 * SS, m + n + 6 * SS], fill=_rgb(accento, 170))
    im.alpha_composite(alone.filter(ImageFilter.GaussianBlur(18 * SS)))
    d = ImageDraw.Draw(im)
    d.ellipse([m, m, m + n, m + n], fill=_rgb(accento))
    bordo = 12 * SS
    interno = n - 2 * bordo
    if profilo and os.path.exists(profilo):
        f = Image.open(profilo).convert("RGBA")
        lato = min(f.size)
        f = f.crop(((f.width - lato) // 2, (f.height - lato) // 2, (f.width + lato) // 2, (f.height + lato) // 2))
        f = f.resize((interno, interno), Image.LANCZOS)
        fondo = Image.new("RGBA", (interno, interno), (8, 10, 28, 255))
        fondo.alpha_composite(f)
        f = fondo
    else:
        f = Image.new("RGBA", (interno, interno), (8, 10, 28, 255))
        lg = Image.open(logo_png).convert("RGBA")
        lw = int(interno * 0.8)
        lg = lg.resize((lw, max(1, round(lg.height * lw / lg.width))), Image.LANCZOS)
        f.alpha_composite(lg, ((interno - lg.width) // 2, (interno - lg.height) // 2))
    maschera = Image.new("L", (interno, interno), 0)
    ImageDraw.Draw(maschera).ellipse([0, 0, interno - 1, interno - 1], fill=255)
    im.paste(f, (m + bordo, m + bordo), maschera)
    return im.resize((tot // SS, tot // SS), Image.LANCZOS)


def _anello(lato, spessore):
    n = lato * SS
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([spessore * SS, spessore * SS, n - spessore * SS, n - spessore * SS],
                               outline=(255, 255, 255, 255), width=spessore * SS)
    return im.resize((lato, lato), Image.LANCZOS)


def _dito(lato=86):
    """Il 'tocco': cerchio bianco semitrasparente con bordo, come le registrazioni dello schermo dei telefoni."""
    n = lato * SS
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([0, 0, n - 1, n - 1], fill=(255, 255, 255, 120), outline=(255, 255, 255, 235), width=5 * SS)
    return im.resize((lato, lato), Image.LANCZOS)


def _icona_social(nome, lato):
    return Image.open(os.path.join(SOCIAL, f"{nome}.png")).convert("RGBA").resize((lato, lato), Image.LANCZOS)


def _velo():
    """Velo scuro sopra il video sfocato: piu' denso in alto e in basso, si vede ancora il video al centro."""
    im = Image.new("RGBA", (1, H))
    for y in range(H):
        u = abs(y / H - 0.47) / 0.53
        im.putpixel((0, y), (6, 8, 22, int(150 + 80 * u * u)))
    return im.resize((W, H))


# ---------- composizione ----------
def _metti(base, sprite, cx, cy, scala=1.0, opacita=1.0):
    if opacita <= 0.003 or scala <= 0.01:
        return
    s = sprite
    if abs(scala - 1) > 0.004:
        s = s.resize((max(1, round(s.width * scala)), max(1, round(s.height * scala))), Image.BILINEAR)
    if opacita < 0.997:
        s = s.copy()
        s.putalpha(s.getchannel("A").point(lambda v: int(v * opacita)))
    base.alpha_composite(s, (round(cx - s.width / 2), round(cy - s.height / 2)))


class _Scena:
    def __init__(self, logo_png, accento, lingua, handle, testi, pulsanti, profilo, nome):
        global FONT
        import editor
        FONT = editor.file_font(editor.font_lingua(lingua))  # hindi: font devanagari
        domanda, _ = (testi or {}).get(lingua) or TESTI.get(lingua) or TESTI["en"]
        like, follow, following = (pulsanti or {}).get(lingua) or PULSANTI.get(lingua) or PULSANTI["en"]
        self.acc = _rgb(accento)
        self.velo = _velo()
        self.foto = _foto(profilo, logo_png, accento)
        self.piu, self.ok = _bollino(ROSSO, "+"), _bollino(self.acc, "v")
        self.nome = _testo(nome.upper(), 58, (255, 255, 255, 255), stroke=3) if nome else None
        self.handle = _testo(handle, 42, (205, 210, 230, 255)) if handle else None
        self.domanda = _testo(domanda, 100, self.acc, stroke=6)
        # pulsanti: stessa larghezza prima e dopo il tocco
        cuore_vuoto = _cuore(58, (0, 0, 0, 0), (255, 255, 255, 255), 6)
        cuore_pieno = _cuore(58, ROSSO)
        piu, spunta = _icona_piu(44, INK), _icona_spunta(46, self.acc)
        lw = max(_pulsante(cuore_vuoto, like, (0, 0, 0, 0), (255, 255, 255, 255)).width, 330)
        fw = max(_pulsante(piu, follow, self.acc, INK).width, _pulsante(spunta, following, (0, 0, 0, 0), self.acc).width)
        gap = 28
        scala = min(1.0, (W - 80) / (lw + fw + gap))  # in lingue lunghe i pulsanti si stringono, non escono
        self.like = _pulsante(cuore_vuoto, like, (12, 14, 34, 215), (255, 255, 255, 255), (255, 255, 255, 255), lw)
        self.like_on = _pulsante(cuore_pieno, like, (255, 255, 255, 255), INK, None, lw)
        self.follow = _pulsante(piu, follow, self.acc, INK, None, fw)
        self.follow_on = _pulsante(spunta, following, (12, 14, 34, 225), self.acc, self.acc, fw)
        if scala < 1:
            for k in ("like", "like_on", "follow", "follow_on"):
                s = getattr(self, k)
                setattr(self, k, s.resize((round(s.width * scala), round(s.height * scala)), Image.LANCZOS))
        tot = self.like.width + gap * scala + self.follow.width
        self.like_x = (W - tot) / 2 + self.like.width / 2
        self.follow_x = (W - tot) / 2 + self.like.width + gap * scala + self.follow.width / 2
        self.cuoricino = _cuore(40, ROSSO)
        self.anello = _anello(220, 6)
        self.dito = _dito()
        self.social = [_icona_social(n, 104) for n in ("youtube", "instagram", "tiktok")]

    def fotogramma(self, t):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        _metti(im, self.velo, W / 2, H / 2, opacita=_morbido(t / 0.3))
        # foto profilo con rimbalzo + bollino
        s = _rimbalzo(t / 0.5) if t < 0.5 else 1.0
        _metti(im, self.foto, CX, AV_Y, max(0.0, s), _clamp(t / 0.15))
        b = self.ok if t >= T_FOLLOW + 0.05 else self.piu
        sb = _rimbalzo((t - (T_FOLLOW + 0.05)) / 0.35) if t >= T_FOLLOW + 0.05 else _rimbalzo((t - 0.35) / 0.35)
        _metti(im, b, CX, AV_Y + AV_D / 2 - 4, sb, _clamp((t - 0.35) / 0.1))
        # nome e handle salgono in dissolvenza
        k = _morbido((t - 0.2) / 0.35)
        if self.nome:
            _metti(im, self.nome, CX, NOME_Y + 30 * (1 - k), opacita=k)
        if self.handle:
            _metti(im, self.handle, CX, NOME_Y + 62 + 30 * (1 - k), opacita=k)
        # domanda: entra con uno scatto
        _metti(im, self.domanda, CX, DOMANDA_Y, _rimbalzo((t - 0.35) / 0.4) if t < 0.75 else 1.0,
               _clamp((t - 0.35) / 0.12))
        # pulsanti
        k = _clamp((t - 0.55) / 0.3)
        y = PULS_Y + PULS_H / 2 + 60 * (1 - _morbido(k))
        like = self.like_on if t >= T_LIKE + 0.05 else self.like
        _metti(im, like, self.like_x, y, _pressione(t, T_LIKE), k)
        pulsa = 1 + 0.045 * math.sin((t - 0.85) * 2 * math.pi * 1.6) if 0.85 < t < T_FOLLOW else 1.0
        follow = self.follow_on if t >= T_FOLLOW + 0.05 else self.follow
        _metti(im, follow, self.follow_x, y, pulsa * _pressione(t, T_FOLLOW), k)
        # onda del tocco
        for t0, x in ((T_LIKE, self.like_x), (T_FOLLOW, self.follow_x)):
            d = t - t0
            if 0 <= d < 0.5:
                _metti(im, self.anello, x, y, 0.4 + 1.6 * _morbido(d / 0.5), 1 - d / 0.5)
        # cuoricini che volano su dal LIKE
        d = t - T_LIKE
        if 0 <= d < 1.0:
            for i in range(7):
                a = -math.pi / 2 + (i - 3) * 0.32
                r = 60 + 260 * _morbido(d / 1.0) * (0.75 + 0.08 * (i % 3))
                _metti(im, self.cuoricino, self.like_x + r * math.cos(a) * 0.8, y + r * math.sin(a),
                       0.6 + 0.5 * (i % 2), 1 - _clamp((d - 0.4) / 0.6))
        # il dito: compare sul LIKE, tocca, scivola sul FOLLOW, tocca, sparisce
        if 0.75 <= t < T_FOLLOW + 0.45:
            if t < T_LIKE + 0.25:
                x = self.like_x + 30
            else:
                x = self.like_x + 30 + (self.follow_x - self.like_x) * _morbido((t - T_LIKE - 0.25) / (T_FOLLOW - T_LIKE - 0.35))
            premi = 0.82 if any(0 <= t - t0 < 0.12 for t0 in (T_LIKE, T_FOLLOW)) else 1.0
            op = min(_clamp((t - 0.75) / 0.15), _clamp((T_FOLLOW + 0.45 - t) / 0.2))
            _metti(im, self.dito, x, y + 34, premi, op)
        # canali
        lato, gap = 104, 44
        x0 = (W - 3 * lato - 2 * gap) / 2 + lato / 2
        for i, ic in enumerate(self.social):
            k = _clamp((t - 0.7 - 0.08 * i) / 0.25)
            _metti(im, ic, x0 + i * (lato + gap), SOC_Y + lato / 2 + 30 * (1 - _morbido(k)), _rimbalzo(k) if k < 1 else 1, k)
        return im


def _scena(logo_png, accento, lingua, handle, testi, pulsanti, profilo, nome):
    return _Scena(logo_png, accento, lingua, handle, testi, pulsanti, profilo, nome)


def crea(out, logo_png, accento="#FFD400", lingua="en", handle="@planetoffscale", testi=None, pulsanti=None,
         profilo=None, nome=""):
    """PNG 1080x1920 trasparente: l'ultimo fotogramma della chiusura (stato finale: like e follow gia' toccati)."""
    _scena(logo_png, accento, lingua, handle, testi, pulsanti, profilo, nome).fotogramma(DURATA).save(out)
    return out


def crea_animata(out, logo_png, accento="#FFD400", lingua="en", handle="@planetoffscale", testi=None, pulsanti=None,
                 profilo=None, nome=""):
    """.mov 1080x1920 con trasparenza (QuickTime Animation), DURATA secondi a FPS."""
    sc = _scena(logo_png, accento, lingua, handle, testi, pulsanti, profilo, nome)
    n = round(DURATA * FPS)
    with tempfile.TemporaryDirectory() as d:
        for i in range(n):
            sc.fotogramma(i / FPS).save(os.path.join(d, f"f{i:03d}.png"), compress_level=1)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", os.path.join(d, "f%03d.png"),
                        "-c:v", "qtrle", "-pix_fmt", "argb", out], check=True)
    return out


def ingresso_ffmpeg(path, da):
    """Argomenti di input per la chiusura: il .mov parte al secondo 'da'; un vecchio PNG resta in loop."""
    if path.endswith(".mov"):
        return ["-itsoffset", f"{da:.3f}", "-i", path]
    return ["-loop", "1", "-i", path]


def filtro_ffmpeg(video, idx, da, uscita, dur=None):
    """Pezzo di filter_complex: dal secondo 'da' il video si sfoca e scurisce, sopra la chiusura animata.
    video: etichetta d'ingresso (es. '[0:v]'); idx: indice dell'input della chiusura; uscita: etichetta finale."""
    sfoca = (f"{video}split[cz0][cz1];[cz1]gblur=sigma=26:enable='gte(t,{da:.3f})',format=rgba,"
             f"fade=t=in:st={da:.3f}:d=0.3:alpha=1[czb];[cz0][czb]overlay=0:0[czv];")
    if dur is None:  # PNG statico (vecchie chiusure): entra in dissolvenza
        return (sfoca + f"[{idx}:v]format=rgba,fade=t=in:st={da:.2f}:d=0.35:alpha=1[czc];"
                f"[czv][czc]overlay=0:0:shortest=1{uscita}")
    return sfoca + f"[{idx}:v]format=rgba[czc];[czv][czc]overlay=0:0:eof_action=repeat{uscita}"


if __name__ == "__main__":  # anteprima: python src/chiusura.py [mov]
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    import comune, editor
    os.makedirs("anteprima", exist_ok=True)
    editor.WORK = "anteprima"
    b = comune.brand()
    for cod in ("it", "en", "es"):
        editor.LINGUA = cod
        args = (editor.logo_copertina(), editor.colori()[0], cod, b.get("handle", ""), b.get("chiusura"),
                b.get("chiusura_pulsanti"), editor.foto_profilo(cod), b.get("nome", ""))
        print(crea(f"anteprima/chiusura_{cod}.png", *args))
        for t in (0.4, 1.25):
            _scena(*args).fotogramma(t).save(f"anteprima/chiusura_{cod}_{t}.png")
        if sys.argv[1:2] == ["mov"]:
            print(crea_animata(f"anteprima/chiusura_{cod}.mov", *args))
