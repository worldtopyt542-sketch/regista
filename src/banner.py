# ==== BANNER YOUTUBE PER LINGUA: copertina del canale 2560x1440 ====
# Cielo stellato blu notte, logo ufficiale e scritte dentro l'area sicura centrale 1546x423 (quella che si vede
# anche da telefono); il resto (TV, desktop) e' solo cielo. Slogan nella lingua del canale, col suo font e colore.
#   python src/banner.py        -> assets/banner_<lingua>.png per ogni lingua
#   python src/banner.py hi     -> solo hindi
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(__file__))
import comune

W, H = 2560, 1440
SICURA = (W - 1546) // 2, (H - 423) // 2, (W + 1546) // 2, (H + 423) // 2  # x0, y0, x1, y1


def _hex(c):
    c = c.lstrip("#")
    return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def cielo(accento, seme=7):
    """Blu notte con un alone del colore del canale dietro il logo, uno turchese a destra e stelle."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    img = np.ones((H, W, 3), np.float32) * _hex("#011933")
    for cx, cy, r, col, forza in ((SICURA[0] + 260, H / 2, 900, "#0A4A6E", 0.9),
                                  (SICURA[0] + 260, H / 2, 520, accento, 0.22),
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
    import editor
    cfg = comune.carica(comune.CONFIG, {}) if cfg is None else cfg
    b = comune.brand(cfg)
    accento = editor.PALETTE.get((b.get("colori_lingua") or {}).get(cod), {}).get("accento") or b["colore"]
    im = cielo(accento)
    x0, y0, x1, y1 = SICURA

    # logo ufficiale a sinistra, alto quanto l'area sicura
    ic = Image.open(os.path.join(comune.RADICE, b.get("logo_icona") or "assets/logo_pianeta.png")).convert("RGBA")
    k = 423 / ic.height
    ic = ic.resize((round(ic.width * k), round(ic.height * k)), Image.LANCZOS)
    im.alpha_composite(ic, (x0, (H - ic.height) // 2))

    d = ImageDraw.Draw(im)
    tx = x0 + ic.width + 50
    largo = x1 - tx
    nome = b["nome"].upper()
    f_nome = ImageFont.truetype(comune.file_font("Inter Display Black"), 150)
    while d.textlength(nome, font=f_nome) > largo and f_nome.size > 60:
        f_nome = ImageFont.truetype(comune.file_font("Inter Display Black"), f_nome.size - 4)
    slogan = (b.get("slogan") or {}).get(cod) or ""
    f_lingua = comune.file_font(comune.font_lingua(cod, cfg))
    f_sl = ImageFont.truetype(f_lingua, 82)
    while slogan and d.textlength(slogan, font=f_sl) > largo and f_sl.size > 36:
        f_sl = ImageFont.truetype(f_lingua, f_sl.size - 2)
    f_fonti = ImageFont.truetype(comune.file_font("Inter Display Black"), 44)
    fonti = "NASA  ·  ESA  ·  HUBBLE  ·  JAMES WEBB"

    righe = [(nome, f_nome, "#FFFFFF"), (slogan, f_sl, accento), (fonti, f_fonti, "#9FD8E8")]
    righe = [r for r in righe if r[0]]
    alt = [d.textbbox((0, 0), t, font=f) for t, f, _ in righe]
    spazio = 34
    tot = sum(a[3] - a[1] for a in alt) + spazio * (len(righe) - 1)
    y = (H - tot) // 2
    for (t, f, col), a in zip(righe, alt):
        if f is f_nome:  # ombra morbida sotto il nome
            om = Image.new("RGBA", (W, H))
            ImageDraw.Draw(om).text((tx - a[0] + 6, y - a[1] + 8), t, font=f, fill=(0, 0, 0, 170))
            im.alpha_composite(om.filter(ImageFilter.GaussianBlur(10)))
            d = ImageDraw.Draw(im)
        d.text((tx - a[0], y - a[1]), t, font=f, fill=col)
        y += (a[3] - a[1]) + spazio
    im.convert("RGB").save(dest, optimize=True)
    return dest


def main():
    cfg = comune.carica(comune.CONFIG, {})
    for cod in sys.argv[1:] or list(comune.lingue(cfg)):
        print("->", crea(cod, os.path.join(comune.RADICE, "assets", f"banner_{cod}.png"), cfg))


if __name__ == "__main__":
    main()
