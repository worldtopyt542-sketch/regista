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
    fine = (LOGO_Y + 150) / H  # il velo copre tutto il logo (i video montati arrivano gia' ritagliati, senza testata)
    a = np.clip(np.maximum(0.97 - np.maximum(y - fine, 0) / 0.08, (y - 0.55) / 0.3 * 0.9), 0, 0.97)
    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[..., 3] = (np.repeat(a, W, 1) * 255).astype(np.uint8)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-i", "-",
                    path], input=rgba.tobytes(), check=True)
    return path


def _ingombro(png=None, ass=None, w=W, h=H):
    """(x0, y0, x1, y1) dei pixel visibili: di un PNG trasparente o di un .ass disegnato su un fondo trasparente.
    Serve a mettere pannello e logo attorno a quello che si vede davvero, non a una stima."""
    if ass:
        cmd = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c=black@0:s={w}x{h},format=rgba",
               "-vf", editor.ass_filtro(ass) + ":alpha=1", "-frames:v", "1"]
    else:
        w, h = _dim(png)
        cmd = ["ffmpeg", "-v", "error", "-i", png]
    raw = subprocess.run(cmd + ["-f", "rawvideo", "-pix_fmt", "rgba", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.uint8).reshape(h, w, 4)[..., 3] > 40
    ys, xs = np.nonzero(a)
    if not len(xs):
        return 0, 0, w, h
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def _dim(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0", path], capture_output=True, text=True, errors="replace", check=True).stdout
    w, h = out.strip().split(",")[:2]
    return int(w), int(h)


# Instagram mostra nella griglia del profilo solo il centro 3:4 (1080x1440, y 240-1680): logo e titolo stanno li'
# dentro, con margine (vale anche per la zona sicura di TikTok/Reels/Shorts, che coprono i primi ~230 px).
GRIGLIA_Y0, GRIGLIA_Y1 = (H - W * 4 // 3) // 2, (H + W * 4 // 3) // 2
LOGO_Y = GRIGLIA_Y0 + 80  # bordo alto del logo
CENTRO_Y = 1345       # centro verticale del titolo
LARGO_MAX = W - 200   # riga piu' lunga del titolo: lascia 100 px per lato
MARGINE_X, MARGINE_Y = 56, 46  # aria fra testo e bordo del pannello
BASSO_MAX = GRIGLIA_Y1 - 40  # il pannello del titolo non scende oltre
ALTO_LOGO, SOTTO_LOGO = 140, 50  # altezza del logo in copertina (largo 520) e aria fra logo e trattino del titolo
# Video gia' montato (pulita=False): si usa solo la parte destra-centrale del fotogramma, ingrandita. Fuori restano
# classifica laterale dei Top 5 (a sinistra, x < ~420: niente spoiler), testata in alto, navicella e fonte in basso,
# barra-cornice ai bordi. Il fotogramma e' quello d'inizio, prima che si sveli qualcosa.
RITAGLIO_MONTATO = (0.39, 0.20, 0.58, 0.62)  # x, y, larghezza, altezza in frazioni del fotogramma
SECONDO_MONTATO = 0.0  # primissimo fotogramma: il gancio (TOP 5, sottotitoli) entra dopo

# Una copertina per social (Fra 12/12), ognuna per come quel social la mostra:
# - instagram: griglia del profilo = centro 3:4 (y 240-1680), Reel 9:16 -> logo e titolo dentro il 3:4
# - tiktok: griglia del profilo 3:4 e, nel feed, didascalia in basso (y > 1440) e icone a destra (x > 940 da y 700)
#   -> titolo piu' in alto e piu' stretto, lontano dalle icone
# - youtube: Shorts mostrati interi 9:16, il titolo di YouTube copre il fondo -> titolo al centro, logo in alto
PIATTAFORME = {
    # instagram: nella griglia il contatore delle views copre ~y 1500-1680 (screenshot di Fra 13/12): pannello sopra
    "instagram": {"LOGO_Y": LOGO_Y, "CENTRO_Y": 1230, "LARGO_MAX": LARGO_MAX, "BASSO_MAX": 1480},
    "tiktok": {"LOGO_Y": LOGO_Y, "CENTRO_Y": 1120, "LARGO_MAX": 760, "BASSO_MAX": 1400},
    "youtube": {"LOGO_Y": 260, "CENTRO_Y": 980, "LARGO_MAX": W - 160, "BASSO_MAX": 1380},
}


# Fra 14/12: titolo di copertina corto, al massimo 4 righe (mai 5, mai tagliato). ~40 caratteri = 4 righe a 112 px.
MAX_CARATTERI = 40
INTERO_MAX = 56  # senza Gemini: fin qui meglio il titolo intero, un po' piu' piccolo, che tagliato a meta' del senso
RIEMPITIVI = [" ranked by scale", " ranked by speed", " ranked", " in classifica", " en ranking", " clasificados",
              " clasificadas", " classificati", " classificate", " in the universe", " nell'universo", " dell'universo",
              " del universo", " ever photographed", " mai fotografate", " jamás fotografiadas"]
_CORTI = {}
PREPOSIZIONI = {"using", "with", "from", "in", "on", "at", "by", "for", "of", "to", "con", "usando", "da", "di", "del",
                "della", "dello", "nel", "nella", "su", "per", "a", "al", "de", "en", "por", "para", "desde", "y", "e",
                "and", "but", "ma", "pero", "where", "dove", "donde", "che", "que", "which"}


def _senza_emoji(t):
    import re
    return re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]", "", t).replace("  ", " ").strip(" -:|")


def titolo_corto(titolo, lingua=None, chiave=None):
    """Titolo da copertina di al massimo MAX_CARATTERI (4 righe). Prima Gemini (se c'e' la chiave: riscrive in breve,
    stessa lingua, numeri intatti), poi regole fisse: via emoji e riempitivi, poi la parte del titolo prima o dopo
    i due punti che ci sta. Mai puntini, mai parole tagliate."""
    t = _senza_emoji(titolo or "")
    if t in _CORTI:
        return _CORTI[t]
    if len(t) <= MAX_CARATTERI:
        return t
    chiave = chiave if chiave is not None else os.environ.get("GEMINI_API_KEY")
    if chiave:
        try:
            import scrittore
            r = scrittore.gemini(chiave, "Rewrite this Shorts cover title much shorter, same language, punchy, max "
                                 f"{MAX_CARATTERI} characters, no emoji, keep the key number if any, never spoil a "
                                 "ranking winner. Reply JSON {\"titolo\": \"...\"}.\nTitle: " + t, 0.3)
            nuovo = _senza_emoji(str(r.get("titolo", "")))
            if 8 <= len(nuovo) <= MAX_CARATTERI:
                _CORTI[t] = nuovo
                return nuovo
        except Exception as e:
            print("   titolo corto: Gemini non risponde,", str(e)[:80])
    low = t
    for r in RIEMPITIVI:
        i = low.lower().find(r)
        if i >= 0:
            low = (low[:i] + low[i + len(r):]).strip(" -:|")
    if len(low) > MAX_CARATTERI and ":" in low:
        testa, coda = [x.strip() for x in low.split(":", 1)]
        if len(testa.split()) >= 3:
            low = testa
        elif len(testa) + len(coda) + 2 <= MAX_CARATTERI + 8:
            low = testa + ": " + coda
        else:
            low = coda[:1].upper() + coda[1:]
    if len(low) > MAX_CARATTERI:  # frase intera piu' corta fino a una virgola
        low = low.split(",")[0].strip()
    if len(low) > MAX_CARATTERI and len(low) <= INTERO_MAX and low == t:
        _CORTI[t] = t  # poco piu' lungo: resta intero ("Cosa succederebbe se la Terra cadesse in un buco nero")
        return t
    if len(low) > MAX_CARATTERI:  # ultima spiaggia: via il complemento finale ("... using an Earth-sized lens")
        parole = low.split()
        tagli = [i for i, p in enumerate(parole) if i >= 3 and p.lower() in PREPOSIZIONI
                 and len(" ".join(parole[:i])) <= MAX_CARATTERI + 8]
        if tagli:
            low = " ".join(parole[:tagli[-1]])
    _CORTI[t] = low if len(low) <= MAX_CARATTERI + 8 else t
    return _CORTI[t]


def _righe(titolo, soglia=11):
    parole = titolo.upper().replace("{", "(").replace("}", ")").split()
    righe, riga = [], []
    for p in parole:  # a capo appena la riga arriva a `soglia` caratteri
        riga.append(p)
        if len(" ".join(riga)) >= soglia:
            righe.append(riga); riga = []
    if riga:
        righe.append(riga)
    return parole, righe


def _intesta(font, dim, colori_box=None):
    """Intestazione .ass. WrapStyle 0: libass manda a capo con righe di lunghezza simile."""
    bx, acc = colori_box or ("&H00000000", "&H00000000")
    return [
        "[Script Info]", "ScriptType: v4.00+", "WrapStyle: 0", f"PlayResX: {W}", f"PlayResY: {H}", "", "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding",
        f"Style: T,{font},{dim},&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,{(W - LARGO_MAX) // 2},{(W - LARGO_MAX) // 2},0,1",
        f"Style: P,{font},10,{bx},&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1",
        f"Style: B,{font},10,{acc},&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]


MAX_RIGHE = 4  # Fra 14/12: mai piu' di 4 righe; se libass ne fa 5, il testo si rimpicciolisce finche' ci sta


def _n_righe(path, font, dim, alto):
    """Righe che libass ha disegnato: dall'altezza del testo, misurando una e due righe di prova alla stessa misura."""
    prova = path + ".prova.ass"
    alt = []
    for t in ("HÀ", "HÀ\\NHÀ"):
        with open(prova, "w", encoding="utf-8") as f:
            f.write("\n".join(_intesta(font, dim) + [f"Dialogue: 1,0:00:00.00,0:00:10.00,T,,0,0,0,,{{\\pos({W // 2},{H // 2})}}{t}", ""]))
        a = _ingombro(ass=prova)
        alt.append(a[3] - a[1])
    passo = max(alt[1] - alt[0], 1)
    return 1 + max(0, round((alto - alt[0]) / passo))


DIM_CON_FOTO = 104  # con la foto vera del soggetto il titolo e' un po' piu' piccolo e sta tutto in basso
FOTO_MIN = 470  # altezza che resta sempre alla foto: con 4 righe si rimpicciolisce il titolo, non lei


def _ass(path, titolo, accento, box, font, in_basso=False):
    """Titolo grande + pannello colorato + trattino d'accento. Il pannello si misura sul testo disegnato davvero:
    stesso centro del testo, stessa larghezza piu' un margine fisso, in qualunque lingua.
    in_basso=True: il pannello va in fondo alla zona visibile, sopra resta il posto per la foto."""
    acc, bx = editor.ass_colore(accento), editor.ass_colore(box, "00")

    parole = titolo.upper().replace("{", "(").replace("}", ")").split()
    testo = " ".join(parole)
    # in colore: la prima parola con un numero ("5"), altrimenti l'ultima (il soggetto: MARS), mai un articolo
    chiave = next((p for p in parole if any(ch.isdigit() for ch in p)), parole[-1])
    testo = testo.replace(chiave, "{\\c" + acc + "&}" + chiave + "{\\c&H00FFFFFF&}", 1)
    riga_t = f"Dialogue: 1,0:00:00.00,0:00:10.00,T,,0,0,0,,{{\\pos({W // 2},{CENTRO_Y})}}{testo}"
    n = len(_righe(titolo)[1])
    import comune
    dim = round((132 if n <= 3 else 112 if n == 4 else 96) * comune.scala_font(font))  # Hindi: lettere come in Inter
    if in_basso:
        dim = min(dim, round(DIM_CON_FOTO * comune.scala_font(font)))
    # a capo lo decide libass (righe bilanciate dentro LARGO_MAX); se una parola sola e' piu' larga, si rimpicciolisce
    # e se il titolo e' troppo alto per lo spazio fra logo e fondo, si rimpicciolisce: mai puntini, mai fuori
    alto_max = BASSO_MAX - (LOGO_Y + ALTO_LOGO + SOTTO_LOGO) - 2 * MARGINE_Y
    if in_basso:
        alto_max -= FOTO_MIN + SOTTO_LOGO + 38  # 38 = trattino colorato sopra il pannello
    while True:
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(_intesta(font, dim) + [riga_t, ""]))
        x0, y0, x1, y1 = _ingombro(ass=path)
        if (x1 - x0 <= LARGO_MAX and y1 - y0 <= alto_max and _n_righe(path, font, dim, y1 - y0) <= MAX_RIGHE) or dim <= 56:
            break
        dim -= 6
    sopra = y1 + MARGINE_Y - BASSO_MAX  # il pannello non esce dalla zona visibile del social
    if not in_basso:
        sopra = max(0, sopra)
    sotto = max(0, LOGO_Y + ALTO_LOGO + SOTTO_LOGO - (y0 - MARGINE_Y - sopra))  # ne' sale sopra il logo
    sopra -= sotto
    if sopra:
        riga_t = riga_t.replace(f",{CENTRO_Y})}}", f",{CENTRO_Y - sopra})}}")
        y0, y1 = y0 - sopra, y1 - sopra
    px0, px1 = max(x0 - MARGINE_X, 30), min(x1 + MARGINE_X, W - 30)
    py0, py1 = y0 - MARGINE_Y, y1 + MARGINE_Y
    cx = (px0 + px1) // 2
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(_intesta(font, dim, (bx, acc)) + [
            f"Dialogue: 0,0:00:00.00,0:00:10.00,B,,0,0,0,,{{\\pos(0,0)\\p1}}m {cx - 130} {py0 - 38} l {cx + 130} "
            f"{py0 - 38} {cx + 130} {py0 - 28} {cx - 130} {py0 - 28}{{\\p0}}",  # trattino colorato sopra il pannello
            f"Dialogue: 0,0:00:00.00,0:00:10.00,P,,0,0,0,,{{\\pos(0,0)\\p1}}m {px0} {py0} l {px1} {py0} "
            f"{px1} {py1} {px0} {py1}{{\\p0}}",
            riga_t, ""]))
    return path


def crea(sorgente, titolo, out, palette=None, secondo=None, cartella=None, pulita=False, piattaforma="instagram", foto=None):
    """sorgente: video (o immagine). secondo: istante del fotogramma (default: 70% della durata).
    pulita=True: la sorgente e' una clip senza scritte (video nuovi); False: un video gia' montato.
    piattaforma: instagram | tiktok | youtube (impaginazione di PIATTAFORME).
    foto: la foto vera del soggetto (jpg): sta intera fra il logo e il titolo, cosi' il pannello non copre mai il viso."""
    titolo = titolo_corto(titolo, editor.LINGUA)
    g = globals()
    prima = {k: g[k] for k in PIATTAFORME["instagram"]}
    g.update(PIATTAFORME.get(piattaforma) or PIATTAFORME["instagram"])
    try:
        return _crea(sorgente, titolo, out, palette, secondo, cartella, pulita, foto)
    finally:
        g.update(prima)


def _crea(sorgente, titolo, out, palette, secondo, cartella, pulita, foto=None):
    cartella = cartella or os.path.dirname(os.path.abspath(out))
    vecchio, editor.LOOK = editor.LOOK, palette
    try:
        accento, box = editor.colori()
        import comune
        font = comune.font_lingua(editor.LINGUA) if editor.LINGUA else editor._brand().get("font") or editor.FONT
        logo = editor.logo_copertina()
    finally:
        editor.LOOK = vecchio
    base = os.path.join(cartella, "_cop")
    ass = _ass(base + ".ass", titolo, accento, box, font, in_basso=bool(foto))
    if foto:
        import foto_vere
        alto, basso = LOGO_Y + ALTO_LOGO + SOTTO_LOGO, _ingombro(ass=ass)[1] - SOTTO_LOGO
        # a tutta larghezza: sfuma dietro al logo e dietro al titolo, il soggetto sta in mezzo
        sorgente = foto_vere.componi(foto[0], base + "_foto.jpg", foto[1], (max(alto - 90, 0), min(basso + 150, H)), (alto, basso))
    sf = _sfumatura(base + "_sf.png", pulita)
    ingresso = ["-i", sorgente]
    if sorgente.lower().endswith((".mp4", ".mov", ".webm")):
        t = secondo if secondo is not None else SECONDO_MONTATO if not pulita else editor.durata(sorgente) * 0.7
        ingresso = ["-ss", f"{t:.2f}"] + ingresso
    rx = RITAGLIO_MONTATO
    lx0, ly0, lx1, ly1 = _ingombro(png=logo)  # il logo si centra su quello che si vede, non sul PNG intero
    editor.run(["ffmpeg", "-y", *ingresso, "-i", sf, "-i", logo, "-filter_complex",
                f"[0:v]{'null' if foto else 'crop=iw-40:ih-40' if pulita else 'crop=iw*%s:ih*%s:iw*%s:ih*%s' % (rx[2], rx[3], rx[0], rx[1])},"
                f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"  # via cornice, classifica e scritte
                f"{'' if pulita else 'gblur=sigma=8,'}"  # video gia' montato: ammorbidisce lo zoom e i resti di scritte
                f"eq=saturation=1.15:contrast=1.05[b];"
                f"[b][1:v]overlay=0:0[c];[2:v]crop={lx1 - lx0}:{ly1 - ly0}:{lx0}:{ly0},scale=520:-1[l];[c][l]overlay=x=(W-w)/2:y={LOGO_Y},"
                f"{editor.ass_filtro(ass)}[v]", "-map", "[v]", "-frames:v", "1", "-q:v", "2", out])
    return out


if __name__ == "__main__":
    crea(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
