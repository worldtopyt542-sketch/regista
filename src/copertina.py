"""Copertina 1080x1920 per ogni video: un fotogramma forte, sfumature scure sopra e sotto, titolo grande nei
colori del video e logo. Uso: python src/copertina.py VIDEO "TITOLO" OUT.jpg [palette]"""
import os, subprocess, sys
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import editor

W, H = editor.W, editor.H


def _sfumatura(path, pulita=False):
    """PNG con nero trasparente al centro, scuro in alto (logo) e in basso (titolo, sopra le vecchie scritte)."""
    y = np.linspace(0, 1, H)[:, None]
    # alto scuro fino al 30% (copre testata e numero dei video gia' montati), basso scuro dal 55%
    # fotogramma pulito (clip grezza): basta un velo in alto per il logo. Video gia' montato: copre fino al 35%
    fine = 0.12 if pulita else 0.35
    a = np.clip(np.maximum(0.97 - np.maximum(y - fine, 0) / 0.08, (y - 0.55) / 0.3 * 0.9), 0, 0.97)
    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[..., 3] = (np.repeat(a, W, 1) * 255).astype(np.uint8)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-i", "-",
                    path], input=rgba.tobytes(), check=True)
    return path


def _ass(path, titolo, accento, box, font):
    acc, bx = editor.ass_colore(accento), editor.ass_colore(box, "00")
    parole = titolo.upper().replace("{", "(").replace("}", ")").split()
    # righe da 2-3 parole, a capo bilanciato
    righe, riga = [], []
    for p in parole:
        riga.append(p)
        if len(" ".join(riga)) >= 11:
            righe.append(riga); riga = []
    if riga:
        righe.append(riga)
    testo = "\\N".join(" ".join(r) for r in righe)
    # in colore: la prima parola con un numero ("5"), altrimenti l'ultima (il soggetto: MARS, MARTE), mai un articolo
    chiave = next((p for p in parole if any(ch.isdigit() for ch in p)), parole[-1])
    testo = testo.replace(chiave, "{\\c" + acc + "&}" + chiave + "{\\c&H00FFFFFF&}", 1)
    dim = 132 if len(righe) <= 3 else 112 if len(righe) == 4 else 96
    alto = max(len(righe) * dim * 62 // 100 + 40, 220)  # meta' altezza del pannello: copre y 1290-1400
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join([
            "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "", "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
            "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
            "MarginR, MarginV, Encoding",
            f"Style: T,{font},{dim},&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,80,80,0,1",
            f"Style: P,{font},10,{bx},&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1",
            f"Style: B,{font},10,&H00FFFFFF,&H000000FF,{acc},&H00000000,-1,0,0,0,100,100,0,0,3,9,0,2,0,0,{H - 1345 + alto + 30},1",
            "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
            "Dialogue: 0,0:00:00.00,0:00:10.00,B,,0,0,0,,{\\p1}m 0 0 l 260 0 260 10 0 10{\\p0}",  # trattino colorato
            f"Dialogue: 0,0:00:00.00,0:00:10.00,P,,0,0,0,,{{\\pos(0,0)\\p1}}m 50 {1345 - alto} l {W - 50} {1345 - alto} "
            f"{W - 50} {1345 + alto} 50 {1345 + alto}{{\\p0}}",
            f"Dialogue: 1,0:00:00.00,0:00:10.00,T,,0,0,0,,{{\\pos({W // 2},1345)}}{testo}", ""]))
    return path


def crea(sorgente, titolo, out, palette=None, secondo=None, cartella=None, pulita=False):
    """sorgente: video (o immagine). secondo: istante del fotogramma (default: 70% della durata).
    pulita=True: la sorgente e' una clip senza scritte (video nuovi); False: un video gia' montato."""
    cartella = cartella or os.path.dirname(os.path.abspath(out))
    vecchio, editor.LOOK = editor.LOOK, palette
    try:
        accento, box = editor.colori()
        font = editor._brand().get("font") or editor.FONT
        logo = editor.logo_copertina()
    finally:
        editor.LOOK = vecchio
    base = os.path.join(cartella, "_cop")
    ass = _ass(base + ".ass", titolo, accento, box, font)
    sf = _sfumatura(base + "_sf.png", pulita)
    ingresso = ["-i", sorgente]
    if sorgente.lower().endswith((".mp4", ".mov", ".webm")):
        t = secondo if secondo is not None else editor.durata(sorgente) * 0.7
        ingresso = ["-ss", f"{t:.2f}"] + ingresso
    editor.run(["ffmpeg", "-y", *ingresso, "-i", sf, "-i", logo, "-filter_complex",
                f"[0:v]crop=iw-40:ih-40,scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"  # via la vecchia cornice
                f"eq=saturation=1.15:contrast=1.05[b];"
                f"[b][1:v]overlay=0:0[c];[2:v]scale=560:-1[l];[c][l]overlay=x=(W-w)/2-20:y=150,"
                f"{editor.ass_filtro(ass)}[v]", "-map", "[v]", "-frames:v", "1", "-q:v", "2", out])
    return out


if __name__ == "__main__":
    crea(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
