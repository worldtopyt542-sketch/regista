"""Logo generato al volo (numpy + ffmpeg), colorato con l'accento del video.
bollino(): solo icona, per la filigrana nel video (l'anello esce dal cerchio: "fuori scala").
scritta(): icona + nome del brand su due righe, per copertine e profilo."""
import hashlib, os, subprocess, tempfile
import numpy as np

S = 3  # supersampling: si disegna 3x e si riduce, bordi lisci
PIANETA, LUCE, FONDO = "#2B3FBF", "#6F86FF", "#0B0F2A"


def _hex(c):
    c = c.lstrip("#")
    return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def _sopra(img, maschera, col, alpha=1.0):
    a = (maschera * alpha)[..., None]
    img[..., :3] = img[..., :3] * (1 - a) + col * a
    img[..., 3:] = img[..., 3:] * (1 - a) + a


def _png(img, path):
    h, w, _ = img.shape
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-i", "-",
                    "-vf", f"scale={w // S}:{h // S}:flags=area", path],
                   input=(np.clip(img, 0, 1) * 255).astype(np.uint8).tobytes(), check=True)
    return path


def pianeta(img, cx, cy, r, anello, rx=2.0, ry=0.42, spessore=0.13, inclinazione=-0.32):
    """Pianeta con bande e luce in alto a sinistra; l'anello passa dietro (meta' alta) e davanti (meta' bassa)."""
    h, w, _ = img.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    c, s = np.cos(inclinazione), np.sin(inclinazione)
    u = ((xx - cx) * c + (yy - cy) * s) / (r * rx)
    v = (-(xx - cx) * s + (yy - cy) * c) / (r * ry)
    giro = np.clip((spessore / 2 - np.abs(np.sqrt(u * u + v * v) - 1)) * r * rx * 0.5, 0, 1)
    col_anello = _hex(anello)
    _sopra(img, giro * (v < 0), col_anello)
    dd = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    disco = np.clip((1 - dd) * r * 0.5, 0, 1)
    lx, ly = (xx - cx + 0.35 * r) / r, (yy - cy + 0.35 * r) / r
    t = np.clip(1 - np.sqrt(lx * lx + ly * ly) / 1.6, 0, 1)[..., None]
    col = _hex(PIANETA) * (1 - t) + _hex(LUCE) * t
    banda = ((np.abs(np.sin((yy - cy) / r * np.pi * 1.6 + 0.4)) > 0.93) * 0.12)[..., None]
    col = (col * (1 - banda) + banda) * (1 - (np.clip(dd, 0, 1) ** 3 * 0.45)[..., None])
    a = disco[..., None]
    img[..., :3] = img[..., :3] * (1 - a) + col * a
    img[..., 3:] = img[..., 3:] * (1 - a) + a
    _sopra(img, giro * (v >= 0), col_anello)


def _cache(tipo, *chiave):
    h = hashlib.md5("|".join(map(str, chiave)).encode()).hexdigest()[:10]
    cartella = os.path.join(tempfile.gettempdir(), "logo_cache")
    os.makedirs(cartella, exist_ok=True)
    return os.path.join(cartella, f"{tipo}_{h}.png")


def icona_ombra(icona, lato, out):
    """Il logo ufficiale (PNG trasparente) in un quadrato lato x lato, con un alone scuro morbido dietro:
    si legge su qualsiasi filmato, anche chiaro."""
    from PIL import Image, ImageFilter
    ic = Image.open(icona).convert("RGBA")
    m = round(lato * 0.06)
    k = (lato - 2 * m) / max(ic.size)
    ic = ic.resize((round(ic.width * k), round(ic.height * k)), Image.LANCZOS)
    tela = Image.new("RGBA", (lato, lato), (0, 0, 0, 0))
    pos = ((lato - ic.width) // 2, (lato - ic.height) // 2)
    ombra = Image.new("RGBA", (lato, lato), (0, 0, 0, 0))
    ombra.paste((5, 8, 25, 255), pos, ic.getchannel("A").point(lambda v: min(255, v * 2)))
    ombra = ombra.filter(ImageFilter.GaussianBlur(lato * 0.025))
    ombra.putalpha(ombra.getchannel("A").point(lambda v: int(v * 0.85)))
    tela.alpha_composite(ombra)
    tela.alpha_composite(ic, pos)
    tela.save(out)
    return out


def profilo(icona, out, lato=1080, sfondo="#011933", scala=0.86):
    """Foto profilo quadrata: il logo ufficiale su un cielo blu notte con un alone al centro (assets/profilo_<lingua>.png,
    la usa la chiusura dentro il cerchio)."""
    from PIL import Image
    yy, xx = np.mgrid[0:lato, 0:lato].astype(np.float32) / lato
    d = np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2)
    base = _hex(sfondo)
    centro = _hex("#0A4A6E")
    t = np.clip(1 - d / 0.62, 0, 1)[..., None] ** 1.6
    img = base * (1 - t) + centro * t
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), "RGB").convert("RGBA")
    ic = Image.open(icona).convert("RGBA")
    k = lato * scala / max(ic.size)
    ic = ic.resize((round(ic.width * k), round(ic.height * k)), Image.LANCZOS)
    im.alpha_composite(ic, ((lato - ic.width) // 2, (lato - ic.height) // 2 + round(lato * (0.86 - scala) * 0.25)))
    im.convert("RGB").save(out)
    return out


def bollino(accento="#FFD400", out=None, lato=360, icona=None):
    """Filigrana del video. Con icona (brand.logo_icona): il logo ufficiale con un alone scuro.
    Senza: cerchio scuro con bordo bianco, pianeta al centro, anello color accento che esce dal cerchio."""
    out = out or _cache("bollino", accento, lato, icona or "", os.path.getmtime(icona) if icona else 0)
    if os.path.exists(out):
        return out
    if icona:
        return icona_ombra(icona, lato, out)
    W = lato * S
    img = np.zeros((W, W, 4), np.float32)
    yy, xx = np.mgrid[0:W, 0:W].astype(np.float32)
    c, R = W / 2, W * 0.36
    dd = np.sqrt((xx - c) ** 2 + (yy - c) ** 2)
    _sopra(img, np.clip((R - dd) * 0.5, 0, 1), _hex(FONDO), 0.85)
    _sopra(img, np.clip((4 * S * lato / 360 - np.abs(dd - R)) * 0.5, 0, 1), _hex("#FFFFFF"), 0.9)
    pianeta(img, c, c, R * 0.5, accento, rx=2.45, ry=0.5, spessore=0.12)
    return _png(img, out)


def _righe(nome):
    """'Planet Off Scale' -> ('PLANET', 'OFF SCALE'): prima parola sopra, il resto sotto."""
    parole = nome.upper().split()
    return (parole[0], " ".join(parole[1:])) if len(parole) > 1 else ("", parole[0] if parole else "")


def scritta(nome, accento="#FFD400", font="Inter Display Black", fontsdir=None, out=None, lingua=None, icona=None):
    """Icona + nome su due righe (la seconda in corsivo, color accento). PNG trasparente 1260x360.
    lingua: per i canali non principali (es. 'it', 'es') un riquadro con la sigla accanto a 'OFF SCALE'."""
    out = out or _cache("scritta", nome, accento, font, lingua or "", icona or "",
                        os.path.getmtime(icona) if icona else 0)
    if os.path.exists(out):
        return out
    W, H = 1260, 360
    base = out[:-4] + "_base.png"
    if icona:  # logo ufficiale al posto del pianeta disegnato
        from PIL import Image
        tela = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        tela.alpha_composite(Image.open(icona_ombra(icona, 380, out[:-4] + "_ic.png")), (-12, -10))
        os.remove(out[:-4] + "_ic.png")
        tela.save(base)
    else:
        img = np.zeros((H * S, W * S, 4), np.float32)
        pianeta(img, 180 * S, 180 * S, 95 * S, accento, rx=1.75, ry=0.42, spessore=0.14)
        _png(img, base)
    sopra, sotto = _righe(nome)
    a = accento.lstrip("#")
    bgr = f"&H00{a[4:6]}{a[2:4]}{a[0:2]}&".upper()
    ass = out[:-4] + ".ass"
    with open(ass, "w", encoding="utf-8") as f:
        f.write("\n".join([
            "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "", "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
            "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
            "MarginL, MarginR, MarginV, Encoding",
            f"Style: D,{font},60,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1",
            "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
            rf"Dialogue: 0,0:00:00.00,0:00:05.00,D,,0,0,0,,{{\pos(370,70)\fs92\fsp14}}{sopra}",
            rf"Dialogue: 0,0:00:00.00,0:00:05.00,D,,0,0,0,,{{\pos(370,170)\fs118\i1\c{bgr}}}{sotto}",
        ]) + "\n")
    fontsdir = fontsdir or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", base, "-vf",
                    f"format=rgba,ass={ass}:fontsdir={fontsdir}:alpha=1", "-frames:v", "1", out], check=True)
    for f in (base, ass):
        os.remove(f)
    if lingua:
        sigla(out, lingua.upper(), accento)
    return out


def sigla(png, testo, accento):
    """Riquadro col codice della lingua (IT, ES...) a destra della seconda riga del logo, stessa altezza."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(png).convert("RGBA")
    alfa = im.split()[3].crop((360, 175, im.width, 330))  # zona della seconda riga, dopo l'icona
    box = alfa.point(lambda v: 255 if v > 60 else 0).getbbox()
    destra = 360 + (box[2] if box else 600)
    f = ImageFont.truetype(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts",
                                        "InterDisplay-Black.otf"), 64)
    x0, y0, x1, y1 = f.getbbox(testo)
    pw, ph = (x1 - x0) + 40, 92
    larghezza = max(im.width, destra + 28 + pw + 8)
    tela = Image.new("RGBA", (larghezza, im.height), (0, 0, 0, 0))
    tela.alpha_composite(im)
    d = ImageDraw.Draw(tela)
    bx, by = destra + 28, 196
    a = accento.lstrip("#")
    d.rounded_rectangle([bx, by, bx + pw, by + ph], 18, fill=tuple(int(a[i:i + 2], 16) for i in (0, 2, 4)) + (255,))
    d.text((bx + 20 - x0, by + (ph - (y1 - y0)) / 2 - y0), testo, font=f, fill=(11, 15, 42, 255))
    tela.save(png)
    return png


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import comune
    b = comune.brand()
    ic = b.get("logo_icona")
    for f in ("assets/logo_bollino.png", "assets/logo_scritta.png", "assets/logo_video.png"):
        if os.path.exists(f):
            os.remove(f)  # si rifanno sempre: altrimenti restano quelli del logo vecchio
    bollino(b["colore"], "assets/logo_bollino.png", icona=ic)
    if ic:  # file storici del brand kit, allineati al logo nuovo
        bollino(b["colore"], "assets/logo_video.png", lato=360, icona=ic)
    scritta(b["nome"], b["colore"], b.get("font") or "Inter Display Black", out="assets/logo_scritta.png", icona=ic)
    if ic:
        for cod in comune.lingue(comune.carica(comune.CONFIG, {})):
            profilo(ic, f"assets/profilo_{cod}.png")
    print("assets/logo_bollino.png, assets/logo_scritta.png, assets/profilo_*.png")
