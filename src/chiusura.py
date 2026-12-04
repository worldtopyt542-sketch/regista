"""Schermata di chiusura (ultimi secondi del video), come negli Shorts virali: logo del canale, invito a like e follow
e i canali dove trovarci (YouTube, Instagram, TikTok) con l'handle. Le icone sono i loghi ufficiali (assets/social),
usati solo come rimando ai canali. Testi per lingua: config.json -> brand.chiusura."""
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


SOCIAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "social")


def _icona(nome, lato):
    """Logo ufficiale del social (assets/social, glifi da Simple Icons CC0 nei colori del marchio): solo come
    rimando al canale, senza modificarlo."""
    return Image.open(os.path.join(SOCIAL, f"{nome}.png")).convert("RGBA").resize((lato, lato), Image.LANCZOS)


def crea(out, logo_png, accento="#FFD400", lingua="en", handle="@planetoffscale", testi=None):
    """PNG 1080x1920 trasparente: velo scuro + logo + invito + icone dei canali + handle."""
    domanda, invito = (testi or {}).get(lingua) or TESTI.get(lingua) or TESTI["en"]
    im = Image.new("RGBA", (W, H), (6, 8, 22, 238))
    d = ImageDraw.Draw(im)
    logo = Image.open(logo_png).convert("RGBA")
    lh = 252  # stessa altezza del logo in tutte le lingue (con la sigla IT/ES e' solo piu' largo)
    lw = min(980, round(logo.width * lh / logo.height))
    logo = logo.resize((lw, round(logo.height * lw / logo.width)), Image.LANCZOS)
    im.alpha_composite(logo, ((W - lw) // 2, 470 + (lh - logo.height) // 2))
    y = 470 + lh + 70  # passi fissi: le righe non si spostano con gli accenti (È, Ó)
    _centrato(d, y, domanda, ImageFont.truetype(FONT, 92), _rgb(accento), stroke=6)
    y += 126
    _centrato(d, y, invito, ImageFont.truetype(FONT, 66), (255, 255, 255, 255), stroke=5)
    y += 160
    lato, gap = 150, 60
    x = (W - 3 * lato - 2 * gap) // 2
    for nome in ("youtube", "instagram", "tiktok"):
        im.alpha_composite(_icona(nome, lato), (x, y))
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
        editor.LINGUA = cod
        print(crea(f"anteprima/chiusura_{cod}.png", editor.logo_copertina(), "#FFD400", cod))
