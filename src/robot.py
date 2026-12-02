"""Avatar parlante dei video (robot.py): un robottino cartoon fatto a blocchi (pixel art disegnata qui, nessuna grafica di terzi).
La bocca si apre quando la voce e' forte, gli occhi sbattono ogni tanto. Si sovrappone in basso a destra."""
import os, subprocess
import numpy as np

PX = 14                 # lato di un "blocco" in pixel
GW, GH = 22, 27         # griglia del disegno (blocchi)
LATO_W, LATO_H = GW * PX, GH * PX
FPS_BOCCA = 12


def _hex(c):
    c = c.lstrip("#")
    return [int(c[i:i + 2], 16) for i in (0, 2, 4)] + [255]


def disegna(bocca=0, occhi=True, accento="#FFD400"):
    """bocca: 0 chiusa, 1 socchiusa, 2 aperta. Ritorna RGBA (LATO_H, LATO_W, 4)."""
    g = np.zeros((GH, GW, 4), np.uint8)

    def r(x0, y0, x1, y1, col):
        g[y0:y1, x0:x1] = _hex(col) if isinstance(col, str) else col

    acc = _hex(accento)
    # antenna con la punta che brilla del colore del video
    r(10, 0, 12, 2, acc); r(10, 2, 12, 4, "#8A94A6")
    # testa: contorno scuro, metallo azzurrino, riflesso
    r(2, 4, 20, 18, "#1B2233"); r(3, 5, 19, 17, "#9FB3C8"); r(3, 5, 19, 6, "#C9D8E8"); r(3, 16, 19, 17, "#7E92A8")
    # orecchie-bulloni
    r(0, 8, 2, 13, "#1B2233"); r(20, 8, 22, 13, "#1B2233"); r(0, 9, 2, 12, acc); r(20, 9, 22, 12, acc)
    # visore
    r(4, 7, 18, 15, "#10151F")
    if occhi:
        r(6, 8, 9, 11, "#39E6FF"); r(13, 8, 16, 11, "#39E6FF"); r(6, 8, 7, 9, "#E8FCFF"); r(13, 8, 14, 9, "#E8FCFF")
    else:
        r(6, 10, 9, 11, "#39E6FF"); r(13, 10, 16, 11, "#39E6FF")
    # guance
    r(4, 12, 6, 13, "#FF7A9A"); r(16, 12, 18, 13, "#FF7A9A")
    # bocca
    if bocca == 0:
        r(9, 13, 13, 14, "#39E6FF")
    elif bocca == 1:
        r(9, 12, 13, 14, "#39E6FF"); r(10, 13, 12, 14, "#0A0E16")
    else:
        r(9, 12, 13, 15, "#39E6FF"); r(10, 13, 12, 15, "#0A0E16"); r(10, 14, 12, 15, "#FF5A7A")
    # collo e corpo
    r(8, 18, 14, 19, "#1B2233"); r(9, 18, 13, 19, "#5D6C80")
    r(3, 19, 19, 27, "#1B2233"); r(4, 20, 18, 27, "#7E92A8"); r(4, 20, 18, 21, "#9FB3C8")
    r(8, 22, 14, 25, "#10151F"); r(9, 23, 11, 24, acc); r(12, 23, 13, 24, "#39E6FF")  # pannello sul petto
    return np.repeat(np.repeat(g, PX, 0), PX, 1)


def _png(arr, path):
    h, w, _ = arr.shape
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-i", "-",
                    path], input=arr.tobytes(), check=True)
    return path


def livelli(audio, fps=FPS_BOCCA):
    """Volume della voce per fotogramma (0-1)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", audio, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    passo = 16000 // fps
    n = max(1, len(x) // passo)
    rms = np.sqrt(np.mean(x[:n * passo].reshape(n, passo) ** 2, axis=1)) if len(x) >= passo else np.zeros(1)
    return rms / (rms.max() or 1)


def traccia(audio, dur, cartella, accento="#FFD400", fps=FPS_BOCCA):
    """Lista concat (immagini con durata) per ffmpeg: il robot che 'parla' sopra la voce."""
    os.makedirs(cartella, exist_ok=True)
    file = {}
    for b in (0, 1, 2):
        for o in (True, False):
            file[(b, o)] = _png(disegna(b, o, accento), os.path.join(cartella, f"avatar_{b}{int(o)}.png"))
    v = livelli(audio, fps)
    n = int(dur * fps) + 1
    righe = []
    for i in range(n):
        lv = v[i] if i < len(v) else 0
        bocca = 2 if lv > 0.45 else 1 if lv > 0.18 else 0
        occhi = (i % (fps * 3)) not in (0, 1)  # sbatte gli occhi ogni 3 secondi
        righe += [f"file '{os.path.abspath(file[(bocca, occhi)])}'", f"duration {1 / fps:.4f}"]
    righe.append(f"file '{os.path.abspath(file[(0, True)])}'")
    lista = os.path.join(cartella, "avatar.txt")
    with open(lista, "w") as f:
        f.write("\n".join(righe) + "\n")
    return lista
