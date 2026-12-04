"""Mascotte dei video (navicella.py): una navicella spaziale cartoon disegnata qui (contorni spessi, colori piatti,
occhi un po' storti), nessuna grafica di terzi. Il viso sta nella cupola: la bocca segue la voce, gli occhi
sbattono, la navicella ondeggia, le luci sul bordo lampeggiano e sotto tremolano due razzetti (niente raggio).
Stessa interfaccia di robot.py: traccia(audio, dur, cartella, accento) -> lista concat per ffmpeg."""
import math, os

from PIL import Image, ImageDraw

from robot import livelli

LATO_W, LATO_H = 360, 300
FPS_BOCCA = 12
SS = 4                     # supersampling: si disegna 4 volte piu' grande e si riduce (bordi morbidi)
FASI = 8                   # posizioni dell'ondeggiamento
INK = (20, 18, 31, 255)    # contorno


def _rgb(c, a=255):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def disegna(bocca=0, occhi=True, fase=0, accento="#FFD400"):
    """bocca: 0 chiusa, 1 socchiusa, 2 aperta. fase: 0..FASI-1 (ondeggia e lampeggia). Ritorna un'immagine RGBA."""
    w, h = LATO_W * SS, LATO_H * SS
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = SS
    lw = 5 * s                                     # spessore del contorno
    dy = round(math.sin(2 * math.pi * fase / FASI) * 9 * s)
    cx = w // 2
    acc = _rgb(accento)

    def ell(x0, y0, x1, y1, fill, outline=INK, width=lw):
        d.ellipse([x0, y0 + dy, x1, y1 + dy], fill=fill, outline=outline, width=width)

    # niente raggio sotto: e' una navicella da viaggio, non un disco che rapisce. Ai lati due ugelli con la fiamma.
    # antenna storta
    d.line([(cx + 24 * s, 50 * s + dy), (cx + 44 * s, 24 * s + dy)], fill=INK, width=lw + 4 * s)
    d.line([(cx + 24 * s, 50 * s + dy), (cx + 44 * s, 24 * s + dy)], fill=(150, 160, 140, 255), width=4 * s)
    ell(cx + 33 * s, 8 * s, cx + 55 * s, 30 * s, acc if fase % 2 == 0 else (255, 255, 255, 255))
    # cupola di vetro verdina
    ell(cx - 84 * s, 34 * s, cx + 84 * s, 210 * s, (178, 240, 205, 255))
    d.chord([cx - 66 * s, 48 * s + dy, cx + 30 * s, 150 * s + dy], 200, 260, fill=(236, 255, 240, 255))  # riflesso
    fiamma = 30 + (fase % 3) * 10                   # sotto: due razzetti con la fiamma che tremola
    for xu in (-70, 70):
        x0 = cx + xu * s
        d.rectangle([x0 - 14 * s, 222 * s + dy, x0 + 14 * s, 240 * s + dy], fill=(110, 118, 104, 255), outline=INK, width=3 * s)
        d.polygon([(x0 - 11 * s, 241 * s + dy), (x0 + 11 * s, 241 * s + dy), (x0, (241 + fiamma) * s + dy)],
                  fill=(255, 150, 30, 255), outline=INK, width=3 * s)
        d.polygon([(x0 - 6 * s, 242 * s + dy), (x0 + 6 * s, 242 * s + dy), (x0, (242 + fiamma * 0.55) * s + dy)],
                  fill=(255, 240, 160, 255))
    # scafo: metallo grigio-verde un po' vissuto, fascia col colore del video, bulloni e una toppa
    ell(cx - 170 * s, 140 * s, cx + 170 * s, 232 * s, (92, 100, 86, 255))
    ell(cx - 172 * s, 122 * s, cx + 172 * s, 206 * s, (176, 186, 164, 255))
    d.chord([cx - 160 * s, 128 * s + dy, cx + 160 * s, 196 * s + dy], 0, 180, fill=acc)
    d.arc([cx - 172 * s, 122 * s + dy, cx + 172 * s, 206 * s + dy], 0, 360, fill=INK, width=lw)
    for xb in (-150, -95, 95, 150):                 # bulloni sulla parte alta
        yb = 150 + abs(xb) * 0.03
        ell(cx + (xb - 4) * s, (yb - 4) * s, cx + (xb + 4) * s, (yb + 4) * s, (120, 128, 112, 255), width=2 * s)
    d.rectangle([cx + 98 * s, 132 * s + dy, cx + 126 * s, 148 * s + dy], fill=(150, 112, 80, 255),
                outline=INK, width=3 * s)            # toppa arrugginita
    # luci sul bordo: si accendono a turno
    for k, xl in enumerate((-120, -60, 0, 60, 120)):
        acceso = (k + fase) % 2 == 0
        yl = 188 - abs(xl) * 0.12
        ell(cx + (xl - 11) * s, (yl - 11) * s, cx + (xl + 11) * s, (yl + 11) * s,
            (255, 236, 150, 255) if acceso else (64, 70, 60, 255), width=3 * s)
    # viso dentro la cupola: occhi un po' diversi (stile cartoon), bocca che parla
    for ex, er, pr in ((-30, 21, 5), (28, 26, 7)):
        if occhi:
            ell(cx + (ex - er) * s, (84 - er) * s, cx + (ex + er) * s, (84 + er) * s, (255, 255, 255, 255), width=4 * s)
            po = 6 if ex < 0 else -3  # pupille che guardano un po' storte
            ell(cx + (ex - pr + po) * s, (84 - pr + 2) * s, cx + (ex + pr + po) * s, (84 + pr + 2) * s, INK, width=1)
        else:
            d.line([(cx + (ex - er) * s, 86 * s + dy), (cx + (ex + er) * s, 86 * s + dy)], fill=INK, width=lw)
    if bocca == 0:
        d.arc([cx - 18 * s, 98 * s + dy, cx + 18 * s, 114 * s + dy], 20, 160, fill=INK, width=4 * s)
    else:
        alta = 9 if bocca == 1 else 17
        ell(cx - 17 * s, 102 * s, cx + 17 * s, (102 + alta) * s, (90, 20, 40, 255), width=4 * s)
        if bocca == 2:
            d.chord([cx - 11 * s, (102 + alta - 9) * s + dy, cx + 11 * s, (102 + alta - 1) * s + dy], 180, 360,
                    fill=(255, 110, 140, 255))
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
