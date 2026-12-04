"""Schermata di chiusura (ultimi secondi del video), come negli Shorts virali: logo del canale, invito a like e follow
e i canali dove trovarci (YouTube, Instagram, TikTok) con l'handle. Le icone sono disegnate qui in forma semplice
(nessun file di terzi), solo come rimando grafico ai canali. Testi per lingua: config.json -> brand.chiusura."""
import os

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts", "InterDisplay-Black.otf")
TESTI = {  # (domanda, invito): sovrascrivibili da brand.chiusura
    "en": ("ENJOYED THIS?", "LIKE & FOLLOW FOR MORE"),
    "it": ("TI È PIACIUTO?", "LASCIA UN LIKE E SEGUICI"),
    "es": ("¿TE GUSTÓ?", "DALE LIKE Y SÍGUENOS"),
}
INK = (20, 18, 31, 255)


def _rgb(c, a=255):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def _centrato(d, y, testo, font, fill, stroke=0):
    x0, y0, x1, y1 = d.textbbox((0, 0), testo, font=font, stroke_width=stroke)
    d.text(((W - (x1 - x0)) / 2 - x0, y), testo, font=font, fill=fill, stroke_width=stroke, stroke_fill=INK)
    return y1 - y0


def _youtube(lato):
    im = Image.new("RGBA", (lato, lato), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([lato * 0.04, lato * 0.18, lato * 0.96, lato * 0.82], lato * 0.2, fill=(255, 0, 0, 255))
    d.polygon([(lato * 0.41, lato * 0.35), (lato * 0.41, lato * 0.65), (lato * 0.67, lato * 0.5)], fill=(255, 255, 255, 255))
    return im


def _instagram(lato):
    im = Image.new("RGBA", (lato, lato), (0, 0, 0, 0))
    grad = Image.new("RGBA", (lato, lato))
    gd = ImageDraw.Draw(grad)
    a, b = (254, 218, 117), (150, 47, 191)  # giallo -> viola, in diagonale
    for i in range(2 * lato):
        t = i / (2 * lato)
        gd.line([(i, 0), (0, i)], fill=tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3)) + (255,), width=2)
    grad = grad.transpose(Image.FLIP_TOP_BOTTOM)
    m = Image.new("L", (lato, lato), 0)
    ImageDraw.Draw(m).rounded_rectangle([lato * 0.06, lato * 0.06, lato * 0.94, lato * 0.94], lato * 0.26, fill=255)
    im.paste(grad, (0, 0), m)
    d = ImageDraw.Draw(im)
    w = max(4, lato // 14)
    d.rounded_rectangle([lato * 0.22, lato * 0.22, lato * 0.78, lato * 0.78], lato * 0.16, outline=(255, 255, 255, 255), width=w)
    d.ellipse([lato * 0.36, lato * 0.36, lato * 0.64, lato * 0.64], outline=(255, 255, 255, 255), width=w)
    d.ellipse([lato * 0.66, lato * 0.28, lato * 0.72, lato * 0.34], fill=(255, 255, 255, 255))
    return im


def _tiktok(lato):
    im = Image.new("RGBA", (lato, lato), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([lato * 0.06, lato * 0.06, lato * 0.94, lato * 0.94], lato * 0.26, fill=(10, 10, 14, 255))
    w = max(5, lato // 11)

    def nota(dx, dy, col):  # una nota musicale: gambo, bandierina, testa
        x = lato * 0.56 + dx
        d.line([(x, lato * 0.24 + dy), (x, lato * 0.66 + dy)], fill=col, width=w)
        d.arc([x - lato * 0.02, lato * 0.10 + dy, x + lato * 0.22, lato * 0.38 + dy], 180, 270, fill=col, width=w)
        d.ellipse([x - lato * 0.26, lato * 0.55 + dy, x - lato * 0.02, lato * 0.78 + dy], outline=col, width=w)
    nota(-3, -3, (37, 244, 238, 255))
    nota(3, 3, (254, 44, 85, 255))
    nota(0, 0, (255, 255, 255, 255))
    return im


def crea(out, logo_png, accento="#FFD400", lingua="en", handle="@planetoffscale", testi=None):
    """PNG 1080x1920 trasparente: velo scuro + logo + invito + icone dei canali + handle."""
    domanda, invito = (testi or {}).get(lingua) or TESTI.get(lingua) or TESTI["en"]
    im = Image.new("RGBA", (W, H), (6, 8, 22, 238))
    d = ImageDraw.Draw(im)
    logo = Image.open(logo_png).convert("RGBA")
    lw = 880
    logo = logo.resize((lw, round(logo.height * lw / logo.width)), Image.LANCZOS)
    im.alpha_composite(logo, ((W - lw) // 2, 470))
    y = 470 + logo.height + 70
    y += _centrato(d, y, domanda, ImageFont.truetype(FONT, 92), _rgb(accento), stroke=6) + 34
    y += _centrato(d, y, invito, ImageFont.truetype(FONT, 66), (255, 255, 255, 255), stroke=5) + 90
    lato, gap = 150, 60
    x = (W - 3 * lato - 2 * gap) // 2
    for icona in (_youtube, _instagram, _tiktok):
        im.alpha_composite(icona(lato), (x, y))
        x += lato + gap
    _centrato(d, y + lato + 40, handle, ImageFont.truetype(FONT, 58), (255, 255, 255, 255), stroke=4)
    im.save(out)
    return out


if __name__ == "__main__":  # anteprima: python src/chiusura.py
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    import editor
    os.makedirs("anteprima", exist_ok=True)
    editor.WORK = "anteprima"
    for cod in ("it", "en", "es"):
        print(crea(f"anteprima/chiusura_{cod}.png", editor.logo_copertina(), "#FFD400", cod))
