"""Mascotte dei video (navicella.py): una navicella spaziale cartoon disegnata qui (contorni spessi, colori piatti,
occhi un po' storti), disegno nostro, nessuna grafica di terzi. Il viso sta nella cupola: la bocca segue la voce, gli occhi
sbattono, la navicella ondeggia, le luci sul bordo lampeggiano e sotto tremolano due razzetti (niente raggio).
Stessa interfaccia di robot.py: traccia(audio, dur, cartella, accento) -> lista concat per ffmpeg."""
import math, os

from PIL import Image, ImageDraw

from robot import livelli

LATO_W, LATO_H = 420, 300
FPS_BOCCA = 12
SS = 4                     # supersampling: si disegna 4 volte piu' grande e si riduce (bordi morbidi)
FASI = 8                   # posizioni dell'ondeggiamento
INK = (20, 18, 31, 255)    # contorno


def _rgb(c, a=255):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def disegna(bocca=0, occhi=True, fase=0, accento="#FFD400"):
    """bocca: 0 chiusa, 1 socchiusa, 2 aperta. fase: 0..FASI-1 (ondeggia e lampeggia). Ritorna un'immagine RGBA.
    Disco grigio da 'garage' con cupola di vetro trasparente (il viso dentro), fari davanti, motore dietro."""
    w, h = LATO_W * SS, LATO_H * SS
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = SS
    lw = 5 * s
    dy = round(math.sin(2 * math.pi * fase / FASI) * 8 * s)
    cx = w // 2 + 28 * s
    acc = _rgb(accento)

    def ell(x0, y0, x1, y1, fill, outline=INK, width=lw):
        d.ellipse([cx + x0 * s, y0 * s + dy, cx + x1 * s, y1 * s + dy], fill=fill, outline=outline, width=width)

    def poly(punti, fill, outline=INK, width=lw):
        d.polygon([(cx + x * s, y * s + dy) for x, y in punti], fill=fill, outline=outline, width=width)

    # motore dietro (a sinistra): cilindro con la fiamma che tremola
    fiamma = 26 + (fase % 3) * 9
    poly([(-176, 136), (-176 - fiamma, 150), (-176, 164)], (255, 150, 30, 255), width=3 * s)
    poly([(-176, 142), (-176 - fiamma * 0.55, 150), (-176, 158)], (255, 240, 160, 255), outline=None, width=0)
    d.rounded_rectangle([cx - 182 * s, 122 * s + dy, cx - 128 * s, 178 * s + dy], 10 * s,
                        fill=(96, 104, 112, 255), outline=INK, width=lw)
    for k in range(3):  # alette del cilindro
        x = cx + (-170 + k * 14) * s
        d.line([(x, 126 * s + dy), (x, 174 * s + dy)], fill=INK, width=3 * s)
    # scafo grigio: pancia scura, parte alta chiara
    ell(-160, 150, 168, 232, (88, 96, 106, 255))
    ell(-162, 128, 170, 206, (156, 166, 176, 255))
    d.arc([cx - 162 * s, 128 * s + dy, cx + 170 * s, 206 * s + dy], 200, 340, fill=(205, 214, 222, 255), width=6 * s)
    d.arc([cx - 162 * s, 128 * s + dy, cx + 170 * s, 206 * s + dy], 0, 360, fill=INK, width=lw)
    # strisce di segnalazione col colore del video
    for xs in (-96, -10, 76):
        poly([(xs, 176), (xs + 26, 176), (xs + 18, 198), (xs - 8, 198)], acc, width=3 * s)
    # fari davanti (a destra)
    for xf, yf, r in ((132, 172, 15), (156, 160, 12)):
        ell(xf - r - 4, yf - r - 4, xf + r + 4, yf + r + 4, (70, 76, 84, 255), width=3 * s)
        ell(xf - r, yf - r, xf + r, yf + r, (255, 248, 200, 255) if fase % 4 else (255, 255, 255, 255), width=2 * s)
    # cupola di vetro trasparente: il viso si vede dentro
    vetro = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(vetro).chord([cx - 92 * s, 36 * s + dy, cx + 92 * s, 220 * s + dy], 180, 360, fill=(170, 235, 220, 110))
    im.alpha_composite(vetro)
    d = ImageDraw.Draw(im)
    for ex, er, pr in ((-32, 21, 5), (26, 26, 7)):
        po = 6 if ex < 0 else -3  # pupille un po' storte
        if occhi:
            ell(ex - er, 84 - er, ex + er, 84 + er, (255, 255, 255, 255), width=4 * s)
            ell(ex - pr + po, 84 - pr + 2, ex + pr + po, 84 + pr + 2, INK, width=1)
        else:
            d.line([(cx + (ex - er) * s, 86 * s + dy), (cx + (ex + er) * s, 86 * s + dy)], fill=INK, width=lw)
    if bocca == 0:
        d.arc([cx - 18 * s, 98 * s + dy, cx + 18 * s, 114 * s + dy], 20, 160, fill=INK, width=4 * s)
    else:
        alta = 9 if bocca == 1 else 17
        ell(-17, 102, 17, 102 + alta, (90, 20, 40, 255), width=4 * s)
        if bocca == 2:
            d.chord([cx - 11 * s, (102 + alta - 9) * s + dy, cx + 11 * s, (102 + alta - 1) * s + dy], 180, 360,
                    fill=(255, 110, 140, 255))
    # bordo e riflesso del vetro sopra al viso
    d.arc([cx - 92 * s, 36 * s + dy, cx + 92 * s, 220 * s + dy], 180, 360, fill=INK, width=lw)
    d.arc([cx - 74 * s, 50 * s + dy, cx + 60 * s, 180 * s + dy], 205, 250, fill=(255, 255, 255, 230), width=7 * s)
    # ghiera tra vetro e scafo, con le luci che lampeggiano
    d.arc([cx - 100 * s, 106 * s + dy, cx + 108 * s, 150 * s + dy], 0, 180, fill=INK, width=lw + 2 * s)
    for k, xl in enumerate((-70, -30, 10, 50, 86)):
        acceso = (k + fase) % 2 == 0
        ell(xl - 7, 140 - 7, xl + 7, 140 + 7, acc if acceso else (60, 66, 72, 255), width=2 * s)
    return im.resize((LATO_W, LATO_H), Image.LANCZOS)


def traccia(audio, dur, cartella, accento="#FFD400", fps=FPS_BOCCA):
    """Lista concat (immagini con durata) per ffmpeg: la navicella che 'parla' sopra la voce."""
    os.makedirs(cartella, exist_ok=True)
    file = {}

    def png(b, o, f):
        if (b, o, f) not in file:
            p = os.path.join(cartella, f"nav_{b}{int(o)}{f}.png")
            disegna(b, o, f, accento).save(p)
            file[(b, o, f)] = p
        return file[(b, o, f)]
    v = livelli(audio, fps)
    n = int(dur * fps) + 1
    righe = []
    for i in range(n):
        lv = v[i] if i < len(v) else 0
        bocca = 2 if lv > 0.45 else 1 if lv > 0.18 else 0
        occhi = (i % (fps * 3)) not in (0, 1)  # sbatte gli occhi ogni 3 secondi
        fase = (i // 2) % FASI
        righe += [f"file '{os.path.abspath(png(bocca, occhi, fase))}'", f"duration {1 / fps:.4f}"]
    righe.append(f"file '{os.path.abspath(png(0, True, 0))}'")
    lista = os.path.join(cartella, "avatar.txt")
    with open(lista, "w") as f:
        f.write("\n".join(righe) + "\n")
    return lista


if __name__ == "__main__":  # anteprima: python src/navicella.py
    os.makedirs("anteprima", exist_ok=True)
    tela = Image.new("RGBA", (LATO_W * 3, LATO_H), (12, 16, 40, 255))
    for k, (b, o) in enumerate(((0, True), (1, True), (2, False))):
        tela.alpha_composite(disegna(b, o, k * 2), (k * LATO_W, 0))
    tela.save("anteprima/navicella.png")
    print("anteprima/navicella.png")
