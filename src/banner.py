# ==== BANNER YOUTUBE PER LINGUA: copertina del canale 2560x1440 ====
# Cielo stellato blu notte, logo ufficiale e scritte dentro l'area sicura centrale 1546x423 (quella che si vede
# anche da telefono); il resto (TV, desktop) e' solo cielo. Bollino della lingua nel colore del canale.
#   python src/banner.py        -> assets/banner_<lingua>.png per ogni lingua
#   python src/banner.py hi     -> solo hindi
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(__file__))
import comune

W, H = 2560, 1440
GIALLO, TURCHESE = "#F4CC49", "#3CC2B4"
SICURA = (W - 1546) // 2, (H - 423) // 2, (W + 1546) // 2, (H + 423) // 2  # x0, y0, x1, y1


def _hex(c):
    c = c.lstrip("#")
    return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def cielo(accento, seme=7):
    """Blu notte con un alone del colore del canale dietro il logo, uno turchese a destra e stelle."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.ones((H, W, 3), np.float32) * _hex("#06101F")
    for cx, cy, r, col, forza in ((SICURA[0] + 500, H / 2, 900, "#0A4A6E", 0.45),
                                  (W * 0.6, H * 0.3, 700, accento, 0.18),
                                  (W * 0.78, H * 0.35, 1100, "#073B5A", 0.6)):
        t = np.clip(1 - np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r, 0, 1)[..., None] ** 1.8 * forza
        img = img * (1 - t) + _hex(col) * t
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8), "RGB")
    rng = np.random.default_rng(seme)
    stelle = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(stelle)
    for _ in range(900):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        r = rng.choice([0.8, 1.2, 1.8, 2.6], p=[0.55, 0.3, 0.12, 0.03])
        a = int(rng.uniform(90, 255))
        col = (255, 255, 255, a) if rng.random() > 0.12 else (*Image.new("RGB", (1, 1), accento).getpixel((0, 0)), a)
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)
    alone = stelle.filter(ImageFilter.GaussianBlur(3))
    im = im.convert("RGBA")
    im.alpha_composite(alone)
    im.alpha_composite(stelle)
    return im


def crea(cod, dest, cfg=None):
    """Modello del banner ES (Andrea 12/12): logo a sinistra, PLANET / OFF / SCALE su tre righe (giallo, turchese,
    giallo) e il bollino della lingua nel colore del canale accanto a SCALE. Tutto dentro l'area sicura."""
    import editor
    cfg = comune.carica(comune.CONFIG, {}) if cfg is None else cfg
    b = comune.brand(cfg)
    colore = editor.PALETTE.get((b.get("colori_lingua") or {}).get(cod), {}).get("accento") or b["colore"]
    im = cielo("#1FA5A0")
    x0, y0, x1, y1 = SICURA
    s = lambda v: round(v * 1546 / 992)  # misure prese dal banner ES visto da telefono (992 px di larghezza)

    ic = Image.open(os.path.join(comune.RADICE, b.get("logo_icona") or "assets/logo_pianeta.png")).convert("RGBA")
    k = s(330) / ic.width
    ic = ic.resize((s(330), round(ic.height * k)), Image.LANCZOS)
    im.alpha_composite(ic, (x0 + s(140), (H - ic.height) // 2))

    d = ImageDraw.Draw(im)
    font = comune.file_font("Inter Display Black")
    f = ImageFont.truetype(font, s(72))
    parole = b["nome"].upper().split()
    colori = [GIALLO, TURCHESE] + [GIALLO] * (len(parole) - 2)
    tx = x0 + s(515)
    for i, (p, c) in enumerate(zip(parole, colori)):
        l, t, r, bt = d.textbbox((0, 0), p, font=f)
        cy = y0 + s(58 + 76 * i)
        d.text((tx - l, cy - (t + bt) / 2), p, font=f, fill=c)
        fine = tx - l + r
    # bollino della lingua accanto all'ultima riga, nel colore del canale
    fb = ImageFont.truetype(font, s(34))
    l, t, r, bt = d.textbbox((0, 0), cod.upper(), font=fb)
    bx0, by0 = fine + s(14), cy - s(8)
    bx1, by1 = bx0 + (r - l) + s(36), by0 + s(48)
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=s(27), fill=colore)
    d.text(((bx0 + bx1) / 2 - (l + r) / 2, (by0 + by1) / 2 - (t + bt) / 2), cod.upper(), font=fb, fill="#0B1A2E")
    im.convert("RGB").save(dest, optimize=True)
    return dest


def main():
    cfg = comune.carica(comune.CONFIG, {})
    for cod in sys.argv[1:] or list(comune.lingue(cfg)):
        print("->", crea(cod, os.path.join(comune.RADICE, "assets", f"banner_{cod}.png"), cfg))


if __name__ == "__main__":
    main()
