# ==== FOTO PROFILO DEI SOCIAL PER LINGUA (YouTube, TikTok, Instagram) ====
# Modello scelto da Andrea il 12/12 (canale HI): sfondo bianco, logo ufficiale, bollino con la sigla della lingua
# nel colore del canale (brand.colori_lingua), sotto PLANET e la pillola blu con OFFSCALE. Si parte da qui per
# ogni canale nuovo.
#   python src/profilo_social.py        -> assets/profilo_social_<lingua>.png (800x800) per ogni lingua
#   python src/profilo_social.py hi     -> solo hindi
import os, sys
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(__file__))
import comune

LATO = 800
NAVY = "#0E2638"
GIALLO = "#F4CC49"


def crea(cod, dest, cfg=None, lato=LATO):
    import editor
    cfg = comune.carica(comune.CONFIG, {}) if cfg is None else cfg
    b = comune.brand(cfg)
    colore = editor.PALETTE.get((b.get("colori_lingua") or {}).get(cod), {}).get("accento") or b["colore"]
    s = lambda v: round(v * lato / 510)  # misure prese sulla foto profilo ES (cerchio di 510 px)
    font = comune.file_font("Inter Display Black")
    im = Image.new("RGBA", (lato, lato), "white")
    lg = Image.open(os.path.join(comune.RADICE, b.get("logo_icona") or "assets/logo_pianeta.png")).convert("RGBA")
    k = s(330) / lg.width
    lg = lg.resize((s(330), round(lg.height * k)), Image.LANCZOS)
    im.alpha_composite(lg, (s(92), s(62)))
    d = ImageDraw.Draw(im)

    def scritta(t, dim, cx, cy, **kw):
        f = ImageFont.truetype(font, s(dim))
        l, tp, r, bt = d.textbbox((0, 0), t, font=f)
        d.text((cx - (l + r) / 2, cy - (tp + bt) / 2), t, font=f, **kw)

    d.rounded_rectangle((s(340), s(110), s(460), s(172)), radius=s(31), fill=colore, outline=NAVY, width=s(5))
    scritta(cod.upper(), 38, s(400), s(141), fill=NAVY)
    parole = b["nome"].upper().split()
    scritta(parole[0], 46, s(252), s(378), fill=NAVY, stroke_width=s(3), stroke_fill="#D7F0F5")
    d.rounded_rectangle((s(118), s(398), s(384), s(456)), radius=s(29), fill=NAVY)
    scritta("".join(parole[1:]), 44, s(251), s(428), fill=NAVY, stroke_width=s(3), stroke_fill=GIALLO)
    im.convert("RGB").save(dest, optimize=True)
    return dest


def main():
    cfg = comune.carica(comune.CONFIG, {})
    for cod in sys.argv[1:] or list(comune.lingue(cfg)):
        print("->", crea(cod, os.path.join(comune.RADICE, "assets", f"profilo_social_{cod}.png"), cfg))


if __name__ == "__main__":
    main()
