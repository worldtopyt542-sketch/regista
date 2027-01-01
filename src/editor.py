# ==== EDITOR + CRITIC + VOCE (collaudati sul notebook Colab) ====
import asyncio, json, os, re, shutil, subprocess, urllib.parse, urllib.request

W, H, FPS = 1080, 1920, 30
WORK = "lavoro"
SKIP_WORDS = ("©", "copyright", "courtesy of", "used with permission", "all rights reserved")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        raise RuntimeError("Errore ffmpeg:\n" + r.stderr[-1500:])
    return r.stdout


def durata(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", path])
    return float(out.strip())


# ---------- Voce AI (Edge TTS) con tempi delle parole ----------
VELOCITA = "+0%"  # ritmo della voce (Edge TTS), es. "+12%": fatti.py lo prende da config.json -> fatti.velocita_voce


async def _tts(testo, voce, mp3):
    import edge_tts
    try:
        com = edge_tts.Communicate(testo, voce, rate=VELOCITA, boundary="WordBoundary")
    except TypeError:
        com = edge_tts.Communicate(testo, voce, rate=VELOCITA)
    parole = []
    with open(mp3, "wb") as f:
        async for c in com.stream():
            if c["type"] == "audio":
                f.write(c["data"])
            elif c["type"] == "WordBoundary":
                parole.append((c["offset"] / 1e7, (c["offset"] + c["duration"]) / 1e7, c["text"]))
    return parole


def voce_ai(testo, voce, mp3):
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop and loop.is_running():  # Colab ha gia' un loop attivo
        import nest_asyncio
        nest_asyncio.apply()
        return loop.run_until_complete(_tts(testo, voce, mp3))
    return asyncio.run(_tts(testo, voce, mp3))


# ---------- Agent EDITOR: sottotitoli + montaggio 9:16 ----------
def t_ass(s):
    cs = int(round(s * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _stesso_numero(prima, dopo, testo):
    """True se la voce ha spezzato in due un numero che nel testo e' intero ("23." + "4", "940." + "000").
    "Nel 1969. 4 anni dopo" resta di due parole: nel testo c'e' lo spazio."""
    prima = prima.strip()
    a_cavallo = (re.search(r"\d[.,]$", prima) and re.match(r"\d", dopo)) or \
                (re.search(r"\d$", prima) and re.match(r"[.,]\d", dopo))
    return bool(a_cavallo) and prima + dopo in testo


def gruppi_parole(parole, testo, dur, n=3):
    if not parole:  # nessun tempo dalla voce: divido il testo in modo uniforme
        w = testo.split()
        passo = dur / max(1, len(w))
        parole = [(i * passo, (i + 1) * passo, x) for i, x in enumerate(w)]
    # la voce a volte stacca la punteggiatura ("A" + "*"): la riattacco alla parola prima ("A*", non "A *")
    unite = []
    for a, b, w in parole:
        if unite and w.strip() and not any(c.isalnum() for c in w):
            pa, _, pw = unite[-1]
            unite[-1] = (pa, b, pw + w.strip())
        elif unite and _stesso_numero(unite[-1][2], w.strip(), testo):  # "23." + "4" -> "23.4"
            pa, _, pw = unite[-1]
            unite[-1] = (pa, b, pw.strip() + w.strip())
        else:
            unite.append((a, b, w))
    parole = unite
    # gruppi di 3 parole; ogni parola resta visibile fino all'inizio della successiva
    tempi = [(a, parole[k + 1][0] if k + 1 < len(parole) else dur, w)
             for k, (a, b, w) in enumerate(parole)]
    return [tempi[i:i + n] for i in range(0, len(tempi), n)]


FONT = "Inter Display Black"  # font del marchio (assets/fonts, licenza OFL)
ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


def ass_filtro(path):
    return f"ass={path}:fontsdir={os.path.join(ASSETS, 'fonts')}"


def _brand():
    import comune
    return comune.brand()


def ass_colore(hexrgb, alpha="00"):
    """'#FFD400' -> '&H0000D4FF' (ASS vuole alpha+BGR)."""
    h = hexrgb.lstrip("#")
    return f"&H{alpha}{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def logo_path():
    """Filigrana del video: il bollino generato con l'accento della palette in corso (brand 'logo_generato'),
    altrimenti il PNG fisso del brand kit."""
    b = _brand()
    if b.get("logo_generato", True):
        import logo
        return logo.bollino(colori()[0], icona=logo_icona())
    return os.path.join(os.path.dirname(ASSETS), b["logo_video"])


LINGUA = None  # lingua del video in corso (fatti.py): i canali non principali hanno la sigla accanto al logo


def logo_icona():
    """Logo ufficiale del canale (brand.logo_icona, PNG trasparente), o None per il pianeta disegnato da logo.py."""
    p = _brand().get("logo_icona")
    p = p and os.path.join(os.path.dirname(ASSETS), p)
    return p if p and os.path.exists(p) else None


def logo_copertina():
    """Icona + nome del canale per copertine, profilo e chiusura, con l'accento della palette in corso.
    Nei canali non principali (brand.lingua_principale, di solito 'en') c'e' il riquadro con la sigla (IT, ES)."""
    b = _brand()
    if b.get("logo_generato", True):
        import logo
        sigla = LINGUA if LINGUA and LINGUA != b.get("lingua_principale", "en") else None
        return logo.scritta(b["nome"], colori()[0], b.get("font") or FONT, lingua=sigla, icona=logo_icona())
    return os.path.join(os.path.dirname(ASSETS), b["logo_video"])


def foto_profilo(lingua=None):
    """Foto profilo del canale (quella caricata su YouTube/Instagram/TikTok) per la chiusura: brand.foto_profilo
    con {lingua} (es. assets/profilo_{lingua}.png), poi assets/avatar_<lingua>.png, poi assets/avatar.png."""
    lingua = lingua or LINGUA or _brand().get("lingua_principale", "en")
    radice = os.path.dirname(ASSETS)
    for p in (_brand().get("foto_profilo"), f"assets/avatar_{lingua}.png", "assets/avatar.png"):
        if p and os.path.exists(os.path.join(radice, p.format(lingua=lingua))):
            return os.path.join(radice, p.format(lingua=lingua))
    return None


CORNICE = 12  # spessore della barra-cornice

# Combinazioni di colori: ogni video ne usa una (scelta da fatti.py), cosi' il canale non sembra sempre uguale.
# accento = numero, parola detta e cornice; box = rettangolo dietro al titolo in alto.
PALETTE = {
    "oro":      {"accento": "#FFD400", "box": "#000000"},
    "ghiaccio": {"accento": "#00E5FF", "box": "#0B1E3F"},
    "nebulosa": {"accento": "#FF4FD8", "box": "#3A0CA3"},
    "vulcano":  {"accento": "#FF8A00", "box": "#6B1A00"},
    "aurora":   {"accento": "#3DFFB0", "box": "#053B2F"},
    "marte":    {"accento": "#FF5A4D", "box": "#4A0A12"},
    "cometa":   {"accento": "#FFC94A", "box": "#12305E"},
    # i tre colori del logo (09/12), uno per canale/lingua: brand.colori_lingua
    "giallo":   {"accento": "#FFD401", "box": "#011933"},
    "turchese": {"accento": "#04EFD3", "box": "#011933"},
    "arancio":  {"accento": "#FF9F1C", "box": "#011933"},
    # Hindi (Fra 12/12, canale di punta): l'arancio scuro del bordo degli anelli del logo, zafferano come l'India
    "zafferano": {"accento": "#FF7A00", "box": "#011933"},
}
LOOK = None  # nome della palette del video in corso; None = colore del brand


def colori():
    """(accento, box) in esadecimale per il video in corso. Il colore del canale (brand.colori_lingua, es. EN giallo,
    IT turchese, ES arancio) vince sulla palette a rotazione."""
    fissa = (_brand().get("colori_lingua") or {}).get(LINGUA)
    if fissa in PALETTE:
        return PALETTE[fissa]["accento"], PALETTE[fissa]["box"]
    if LOOK in PALETTE:
        return PALETTE[LOOK]["accento"], PALETTE[LOOK]["box"]
    return _brand()["colore"], "#000000"


# ZONA SICURA comune a TikTok, Reels e Shorts (Fra 11/12): le app coprono il video sopra y=220 (barra in alto),
# sotto y=1500 (descrizione, nome, musica) e a destra di x=940 da y=700 (like, commenti, condividi).
SICURA_SU, SICURA_GIU, SICURA_DX = 228, 1500, 940
SCHEDA_Y = 690  # cartellino con il ritratto dello scienziato: alto 464, finisce sopra i sottotitoli
MASCOTTE_H = 170  # navicella: piu' piccola, in basso a destra ma dentro la zona sicura (sotto i sottotitoli)
LOGO_LATO, LOGO_X, LOGO_Y = 140, 28, SICURA_SU + 8  # bollino in alto a sinistra, sotto la barra delle app


STELLA = 74  # lato della stella che fa da testa alla barra-cornice


def stella_path():
    """Stellina a 5 punte (disegnata qui) con alone, colori del video: e' la 'testa' della barra di avanzamento."""
    import math
    from PIL import Image, ImageDraw, ImageFilter
    acc = colori()[0]
    path = os.path.join(WORK, f"stella_{acc.lstrip('#')}.png")
    if os.path.exists(path):
        return path
    os.makedirs(WORK, exist_ok=True)
    ss, lato = 4, STELLA * 4
    c = lato / 2
    punte = [(c + (lato * (0.46 if k % 2 == 0 else 0.2)) * math.sin(math.pi * k / 5),
              c * 1.06 - (lato * (0.46 if k % 2 == 0 else 0.2)) * math.cos(math.pi * k / 5)) for k in range(10)]
    alone = Image.new("RGBA", (lato, lato), (0, 0, 0, 0))
    ImageDraw.Draw(alone).polygon(punte, fill=tuple(int(acc.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) + (200,))
    alone = alone.filter(ImageFilter.GaussianBlur(9 * ss))
    im = Image.new("RGBA", (lato, lato), (0, 0, 0, 0))
    im.alpha_composite(alone)
    d = ImageDraw.Draw(im)
    d.polygon(punte, fill=(255, 214, 10, 255), outline=(20, 18, 31, 255), width=4 * ss)
    interno = [(c + (x - c) * 0.55, c * 1.06 + (y - c * 1.06) * 0.55 - 2 * ss) for x, y in punte]
    d.polygon(interno, fill=(255, 241, 150, 255))
    im.resize((STELLA, STELLA), Image.LANCZOS).save(path)
    return path


TESTA_BARRA = "stella"  # testa della barra nel video in corso: "stella" o "razzo" (fatti.py la alterna fra i video)
RAZZO = 92  # lato del razzo


def razzo_path():
    """Razzetto (disegnato qui, punta in su) con fiamma e alone, colori del video: testa alternativa della barra.
    Nel filtro gira nelle 4 direzioni, cosi' punta sempre verso dove sta andando lungo la cornice."""
    from PIL import Image, ImageDraw, ImageFilter
    acc = colori()[0]
    path = os.path.join(WORK, f"razzo_{acc.lstrip('#')}.png")
    if os.path.exists(path):
        return path
    os.makedirs(WORK, exist_ok=True)
    ss = 4
    n = RAZZO * ss
    a = tuple(int(acc.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    ink = (20, 18, 31, 255)
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    alone = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    da = ImageDraw.Draw(alone)
    da.ellipse([n * 0.3, n * 0.62, n * 0.7, n * 0.98], fill=(255, 140, 30, 210))
    da.ellipse([n * 0.3, n * 0.1, n * 0.7, n * 0.75], fill=a + (130,))
    im.alpha_composite(alone.filter(ImageFilter.GaussianBlur(7 * ss)))
    d = ImageDraw.Draw(im)
    cx, w = n / 2, n * 0.24  # meta' larghezza del corpo
    # fiamma: esterna arancio, interna gialla
    d.polygon([(cx - w * 0.55, n * 0.72), (cx, n * 0.99), (cx + w * 0.55, n * 0.72)], fill=(255, 120, 20, 255))
    d.polygon([(cx - w * 0.3, n * 0.72), (cx, n * 0.89), (cx + w * 0.3, n * 0.72)], fill=(255, 230, 90, 255))
    # alette
    for s in (-1, 1):
        d.polygon([(cx + s * w * 0.8, n * 0.48), (cx + s * w * 1.55, n * 0.72), (cx + s * w * 1.5, n * 0.8),
                   (cx + s * w * 0.8, n * 0.72)], fill=a + (255,), outline=ink, width=3 * ss)
    # corpo con punta ogivale
    corpo = [(cx - w, n * 0.74), (cx - w, n * 0.38)]
    for k in range(1, 20):
        t = k / 20
        corpo.append((cx - w * (1 - t) ** 0.6, n * 0.38 - n * 0.32 * t))
    corpo.append((cx, n * 0.04))
    corpo += [(2 * cx - x, y) for x, y in reversed(corpo[1:-1])] + [(cx + w, n * 0.74)]
    d.polygon(corpo, fill=(240, 242, 250, 255), outline=ink, width=3 * ss)
    # punta colorata e oblo'
    punta = [(x, y) for x, y in corpo if y <= n * 0.2]
    d.polygon(punta, fill=a + (255,), outline=ink, width=3 * ss)
    r = w * 0.48
    d.ellipse([cx - r, n * 0.42 - r, cx + r, n * 0.42 + r], fill=(60, 120, 230, 255), outline=ink, width=3 * ss)
    d.ellipse([cx - r * 0.45, n * 0.42 - r * 0.6, cx - r * 0.05, n * 0.42 - r * 0.2], fill=(200, 230, 255, 255))
    im.resize((RAZZO, RAZZO), Image.LANCZOS).save(path)
    return path


def testa_path():
    return razzo_path() if TESTA_BARRA == "razzo" else stella_path()


def _overlay_razzo(base, razzo, p, uscita):
    """Il razzo punta nella direzione di marcia: giu' (lato sinistro), destra (in basso), su (lato destro),
    sinistra (in alto). Quattro copie ruotate, ognuna accesa solo sul suo lato."""
    per = 2 * (W + H)
    p = f"min({p},{per - 1})"
    lati = [(f"lt({p},{H})", "hflip,vflip"), (f"between({p},{H},{H + W - 0.001})", "transpose=1"),
            (f"between({p},{H + W},{2 * H + W - 0.001})", "null"), (f"gte({p},{2 * H + W})", "transpose=2")]
    x, y = _testa(p, "x", RAZZO), _testa(p, "y", RAZZO)
    out = f"{razzo}format=rgba,split=4[rz0][rz1][rz2][rz3];"
    prima = base
    for k, (quando, rot) in enumerate(lati):
        dopo = uscita if k == 3 else f"[rzo{k}]"
        out += (f"[rz{k}]{rot}[rzr{k}];{prima}[rzr{k}]overlay=x='{x}':y='{y}':shortest=1:"
                f"enable='{quando}'{dopo}" + (";" if k < 3 else ""))
        prima = dopo
    return out


def filtro_marchio(d, ingresso, logo, uscita, y_logo=LOGO_Y, stella=None, logo_fino=None):
    """Pezzo di filtergraph: logo piccolo in alto a sinistra (filigrana) + barra di avanzamento a cornice.
    La cornice si colora col tempo partendo dall'angolo in alto a sinistra: giu' a sinistra, a destra in basso,
    su a destra, a sinistra in alto, fino a chiudersi alla fine del video."""
    col = "0x" + colori()[0].lstrip("#") + "@0.6"  # tratto percorso semitrasparente: si vede il video sotto
    T, per = CORNICE, 2 * (W + H)
    p = f"(t/{d:.2f}*{per})"  # pixel di cornice gia' colorati
    return (f"{logo}scale={LOGO_LATO}:-1,format=rgba,colorchannelmixer=aa=0.85[logo];"
            f"{ingresso}drawbox=x=0:y=0:w={W}:h={H}:color=white@0.18:t={T}[m0];"
            f"color=c={col}:s={T}x{H}:d={d:.2f},format=rgba,split[sx][dx];"
            f"color=c={col}:s={W}x{T}:d={d:.2f},format=rgba,split[gi][su];"
            f"[m0][sx]overlay=x=0:y='min(0,{p}-{H})':shortest=1[m1];"
            f"[m1][gi]overlay=x='min(0,{p}-{H}-{W})':y={H - T}:shortest=1[m2];"
            f"[m2][dx]overlay=x={W - T}:y='max(0,{2 * H + W}-{p})':shortest=1[m3];"
            f"[m3][su]overlay=x='max(0,{per}-{p})':y=0:shortest=1[m4];"
            + ((_overlay_razzo("[m4]", stella, p, "[m5]") + ";" if TESTA_BARRA == "razzo" else
                f"{stella}format=rgba[st];[m4][st]overlay=x='{_testa(p, 'x')}':y='{_testa(p, 'y')}':shortest=1[m5];")
               if stella else "")
            + f"[{'m5' if stella else 'm4'}][logo]overlay=x={LOGO_X}:y={y_logo}{':shortest=1' if stella else ''}"
            + (f":enable='lt(t,{logo_fino:.2f})'" if logo_fino else "") + uscita)


def _testa(p, asse, S=STELLA):
    """Posizione (angolo in alto a sinistra) della stella sulla testa della barra: stesso giro della cornice."""
    T, per = CORNICE, 2 * (W + H)
    p = f"min({p},{per - 1})"
    if asse == "x":
        e = f"if(lt({p},{H}),{T / 2},if(lt({p},{H + W}),{p}-{H},if(lt({p},{2 * H + W}),{W - T / 2},{per}-{p})))"
    else:
        e = f"if(lt({p},{H}),{p},if(lt({p},{H + W}),{H - T / 2},if(lt({p},{2 * H + W}),{2 * H + W}-{p},{T / 2})))"
    return f"min(max(({e})-{S / 2},0),{(W if asse == 'x' else H) - S})"


TETTO_MB = 18.5  # il bot di Telegram scarica file fino a 20 MB: sopra, il Pubblicatore non avrebbe il video


def banda(durata_s):
    """Mbit/s massimi del video finale: il piu' possibile (qualita'), ma il file deve stare sotto TETTO_MB.
    Le versioni lunghe per TikTok (oltre 60 s) non ci stanno comunque: il Pubblicatore le prende dalla Release;
    restano sotto i 48 MB, il massimo che il bot puo' caricare su Telegram."""
    tetto = 48 if durata_s > 60 else TETTO_MB
    return round(max(1.5, min(8.0, tetto * 8 / max(durata_s, 1) - 0.25)), 2)


def marchia(video, out, chiusura=0.0):
    """Format riconoscibile su ogni video: logo 'bug' + barra di avanzamento (usato da Top 5 e Facts).
    chiusura: secondi finali con la schermata di chiusura, dove il logo piccolo sparisce (c'e' quello grande)."""
    d = durata(video)
    con_stella = _brand().get("stella_barra", True)
    fc = filtro_marchio(d, "[0:v]", "[1:v]", "[v]", stella="[2:v]" if con_stella else None,
                        logo_fino=(d - chiusura) if chiusura else None)
    extra = ["-loop", "1", "-i", testa_path()] if con_stella else []
    mbit = banda(d)
    run(["ffmpeg", "-y", "-i", video, "-loop", "1", "-i", logo_path(), *extra, "-filter_complex", fc,
         "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-maxrate", f"{mbit}M",
         "-bufsize", f"{2 * mbit}M", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", out])
    return out


FONTE_DETTA = {"en": "SOURCE", "it": "FONTE", "es": "FUENTE", "hi": "स्रोत"}


FONTE_FS, FONTE_PAD_X, FONTE_PAD_Y, FONTE_X, FONTE_BASSO = 30, 20, 12, 48, H - SICURA_GIU + 10  # sopra la descrizione dell'app
FONTE_SEC, FONTE_SFUMA = 2.5, 0.3  # Issue #182: il riquadro fonte resta 2.5 s per scena, poi sfuma e libera la vista


def percorso_font(font=None):
    """File del font (Pillow misura col file): Inter per le lingue latine, Mukta per l'Hindi."""
    import comune
    return comune.file_font(font)


def righe_fonte(testo, dur, acc, font=None):
    """'SOURCE: NASA' in UN solo riquadro scuro arrotondato (un'unica forma vettoriale, poi il testo sopra senza box):
    con BorderStyle 3 libass disegnava un box per pezzo di colore e i due rettangoli si sovrapponevano."""
    from PIL import ImageFont
    fp = percorso_font(font)
    import comune
    fs = round(FONTE_FS * comune.scala_font(font))
    a, d = ImageFont.truetype(fp, 100).getmetrics()  # in ASS la dimensione e' l'altezza di riga, non l'em
    f = ImageFont.truetype(fp, round(fs * 100 / (a + d)))
    w = round(f.getlength(testo) + 2 * FONTE_PAD_X)
    h = round(FONTE_FS * 1.15 + 2 * FONTE_PAD_Y)
    x0, y0, r = FONTE_X, H - FONTE_BASSO - h, h // 2
    k = round(r * 0.45)  # pillola: angoli tondi con curve di Bezier
    forma = (f"m {r} 0 l {w - r} 0 b {w - k} 0 {w} {r - k} {w} {r} b {w} {h - r + k} {w - k} {h} {w - r} {h} "
             f"l {r} {h} b {k} {h} 0 {h - r + k} 0 {r} b 0 {r - k} {k} 0 {r} 0")
    parola, _, resto = testo.partition(":")
    fine = min(dur, FONTE_SEC + FONTE_SFUMA)
    fad = f"\\fad(120,{round(FONTE_SFUMA * 1000)})" if fine < dur else ""
    return [f"Dialogue: 0,{t_ass(0)},{t_ass(fine)},Fonte,,0,0,0,,{{\\an7\\pos({x0},{y0})\\bord0\\shad0{fad}"
            f"\\1c&H1A0E0B&\\1a&H30&\\p1}}{forma}{{\\p0}}",
            f"Dialogue: 1,{t_ass(0)},{t_ass(fine)},Fonte,,0,0,0,,{{\\an4\\pos({x0 + FONTE_PAD_X},{y0 + h // 2})"
            f"\\bord0\\shad0{fad}\\fs{fs}\\c{acc}&}}{parola}:{{\\c&H00FFFFFF&}}{resto}"]


PARTICELLE_SEC, PARTICELLE_N = 3.0, 54  # Issue #182: stelle in parallasse nei primi 3 s del video (fatte col codice)


def _cerchio(r):
    k = r * 0.55
    return (f"m {r} 0 b {r} {k} {k} {r} 0 {r} b {-k} {r} {-r} {k} {-r} 0 "
            f"b {-r} {-k} {-k} {-r} 0 {-r} b {k} {-r} {r} {-k} {r} 0")


def righe_particelle(dur, seme=7):
    """Stelline che partono dal centro e scappano verso i bordi: le vicine sono piu' grandi, piu' chiare e piu'
    veloci (parallasse), cosi' l'immagine sembra avere profondita'. Tutto dentro la zona sicura."""
    import math, random
    rnd = random.Random(seme)
    fine = min(dur, PARTICELLE_SEC)
    cx, cy = W // 2 - 70, (SICURA_SU + SICURA_GIU) // 2
    righe = []
    for i in range(PARTICELLE_N):
        z = rnd.random() ** 1.6  # 0 = lontana, 1 = vicina
        a = rnd.uniform(0, 2 * math.pi)
        d0 = rnd.uniform(40, 260)
        d1 = d0 + 180 + 900 * z
        x0, y0 = cx + d0 * math.cos(a), cy + d0 * math.sin(a)
        x1, y1 = cx + d1 * math.cos(a), cy + d1 * math.sin(a)
        t0 = rnd.uniform(0, fine * 0.35)
        r = round(2 + 5 * z, 1)
        alfa = format(round(0xB0 - 0x90 * z), "02X")  # le lontane piu' trasparenti
        ms = round((fine - t0) * 1000)
        righe.append(f"Dialogue: 0,{t_ass(t0)},{t_ass(fine)},Fonte,,0,0,0,,{{\\an5\\bord0\\shad0\\blur{1 + z:.1f}"
                     f"\\clip(0,{SICURA_SU},{SICURA_DX},{SICURA_GIU})\\1c&H00FFFFFF&\\1a&H{alfa}&"
                     f"\\move({x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f},0,{ms})\\fad(150,400)\\p1}}{_cerchio(r)}{{\\p0}}")
    return righe


def righe_classifica(classifica, attuale, dur, acc):
    """Classifica laterale dei Top 5 (a sinistra, a meta' altezza, piccola): resta per tutto il video.
    Le posizioni gia' svelate mostrano il nome, quella in corso e' evidenziata, le altre mostrano solo il numero."""
    out, y0, passo = [], 760, 74
    for k, (num, nome) in enumerate(classifica):
        nome = (nome or "").upper()
        if len(nome) > 16:  # taglio a fine parola: in devanagari un taglio a meta' spezza le sillabe
            corto = nome[:16].rsplit(" ", 1)[0] if " " in nome[:16] else nome[:15]
            nome = corto.rstrip() + "\u2026"
        if attuale == -1 or 0 <= k < attuale:  # -1 = finale: tutte svelate; -2 = gancio: tutte nascoste
            stile, testo = "{\\alpha&H20&}", f"{num} {nome}"
        elif k == attuale:  # la riga in corso entra con un piccolo scatto, col colore del video
            stile, testo = "{\\c" + acc + "&\\fscx118\\fscy118\\t(0,220,\\fscx100\\fscy100)}", f"{num} {nome}"
        else:  # ancora da svelare: solo il numero (feedback: niente "???")
            stile, testo = "{\\alpha&H60&}", f"{num}"
        out.append(f"Dialogue: 2,{t_ass(0)},{t_ass(dur)},Lista,,0,0,0,,{{\\pos(34,{y0 + k * passo})}}{stile}{testo}")
    return out


def a_capo(testo, font_path, size, larghezza):
    """Divide il titolo in righe che stanno in 'larghezza' pixel; ritorna [(riga, larghezza_px)]."""
    from PIL import ImageFont
    f = ImageFont.truetype(font_path, size)
    misura = lambda t: f.getlength(t)
    righe, cur = [], ""
    for parola in testo.split():
        prova = (cur + " " + parola).strip()
        if cur and misura(prova) > larghezza:
            righe.append(cur)
            cur = parola
        else:
            cur = prova
    if cur:
        righe.append(cur)
    if len(righe) == 2:  # due righe bilanciate: il taglio che rende la riga piu' lunga la piu' corta possibile
        p = testo.split()
        righe = min(([" ".join(p[:k]), " ".join(p[k:])] for k in range(1, len(p))),
                    key=lambda r: max(misura(r[0]), misura(r[1])))
    return [(r, misura(r)) for r in righe]


TESTA_Y, TESTA_FS, TESTA_PAD, TESTA_LARGA = SICURA_SU + 12, 54, 22, 680  # stretto: non tocca il bollino


TESTA_FS_MIN = 40


def righe_testata(titolo, dur, box_ass, font, max_righe=None):
    """Titolo in alto in UN solo rettangolo colorato, largo quanto la riga piu' lunga e centrato (come in copertina).
    max_righe: nei Top 5 il numero grande sta subito sotto, quindi un titolo piu' lungo si rimpicciolisce (n097, 22/12)."""
    import comune
    fp, fs = percorso_font(font), TESTA_FS
    righe = a_capo(titolo, fp, fs, TESTA_LARGA)
    while max_righe and len(righe) > max_righe and fs > TESTA_FS_MIN:
        fs -= 2
        righe = a_capo(titolo, fp, fs, TESTA_LARGA)
    grande = f"\\fs{round(fs * comune.scala_font(font))}" if fs != TESTA_FS else ""
    passo = round(fs * 1.18)
    w = round(max(l for _, l in righe) + 2 * TESTA_PAD + 8)
    h = passo * len(righe) + 2 * TESTA_PAD - 8
    x0, y0 = round((W - w) / 2), TESTA_Y
    colore = box_ass.replace("&H", "").rstrip("&")
    alfa, bgr = colore[:2], colore[2:]
    out = [f"Dialogue: 0,{t_ass(0)},{t_ass(dur)},Testa,,0,0,0,,{{\\an7\\pos({x0},{y0})\\bord0\\shad0"
           f"\\1c&H{bgr}&\\1a&H{alfa}&\\p1}}m 0 0 l {w} 0 {w} {h} 0 {h}{{\\p0}}"]
    for k, (r, _) in enumerate(righe):
        out.append(f"Dialogue: 1,{t_ass(0)},{t_ass(dur)},Testa,,0,0,0,,{{\\an8\\pos({W // 2},{y0 + TESTA_PAD - 4 + k * passo})"
                   f"\\bord0\\shad0{grande}}}{r}")
    return out


CAP_ENTRA_MS, CAP_SFUMA = 120, 3  # Issue #212/#217: ogni gruppo di parole entra con un fade-in rapido, ombra morbida


def testo_entra(primo):
    """Tag ASS dei sottotitoli: il primo frame di un gruppo nuovo entra in dissolvenza (gli altri no, niente
    sfarfallio quando cambia la parola gialla); \\blur sfuma bordo e ombra, il riempimento resta netto."""
    return "{" + (f"\\fad({CAP_ENTRA_MS},0)" if primo else "") + f"\\blur{CAP_SFUMA}" + "}"


CONTA_NUMERI, CONTA_SEC, CONTA_PASSO = True, 0.5, 0.05  # Issue #250: la cifra detta conta da 0 al valore (config fatti.numeri_animati)
_NUMERO = re.compile(r"^(\D*?)(\d[\d.,]*\d|\d)(\D*)$")


def _formato_numero(cifre):
    """'13,800' / '13.800' / '4.6' / '1,5' -> (valore, separatore migliaia, separatore decimali, decimali).
    Un separatore seguito da esattamente 3 cifre (in tutti i gruppi) e' delle migliaia, altrimenti e' il decimale."""
    seps = [c for c in cifre if c in ".,"]
    if not seps:
        return int(cifre), "", "", 0
    ultimo = cifre.rfind(seps[-1])
    gruppi = re.split(r"[.,]", cifre)
    if len(set(seps)) == 1 and all(len(g) == 3 for g in gruppi[1:]) and (len(seps) > 1 or len(gruppi[-1]) == 3):
        return int("".join(gruppi)), seps[0], "", 0
    intero, dec = cifre[:ultimo], cifre[ultimo + 1:]
    mig = next((c for c in intero if c in ".,"), "")
    return float(intero.replace(mig, "") + "." + dec) if dec else int(intero.replace(mig, "")), mig, seps[-1], len(dec)


def numero_contato(parola, f):
    """La parola con la cifra al punto f (0..1) del conteggio, nello stesso formato ('4.6' a meta' -> '2.3').
    None se la parola non e' un numero da animare (niente cifre, sotto 10, anni come 1969)."""
    m = _NUMERO.match(parola)
    if not m:
        return None
    pre, cifre, post = m.groups()
    try:
        val, mig, dec, nd = _formato_numero(cifre)
    except ValueError:
        return None
    if val < 10 or (not mig and not dec and 1000 <= val <= 2100 and len(cifre) == 4):
        return None
    v = val * max(0.0, min(1.0, f))
    intero = int(v) if nd else int(round(v))
    testo = f"{intero:,}".replace(",", mig) if mig else str(intero)
    if nd:
        testo += dec + f"{v - int(v):.{nd}f}"[2:]
    return pre + testo + post


def prima_di_dirla(parola, dopo):
    """Una cifra ancora da pronunciare si vede a zero (poi conta quando la voce la dice), non gia' al valore finale."""
    if not (CONTA_NUMERI and dopo):
        return parola
    zero = numero_contato(parola, 0)
    return parola if zero is None else zero


def righe_conta(a, b, g, i, acc, pulisci):
    """Sottotitolo col numero pronunciato (parola i del gruppo g) che conta da 0 al valore nei primi CONTA_SEC.
    [] se la parola non e' un numero: allora resta la riga normale."""
    w = g[i][2]
    if not CONTA_NUMERI or numero_contato(pulisci(w).upper(), 1) is None:
        return []
    giallo, bianco = "{\\c" + acc + "&}", r"{\c&H00FFFFFF&}"
    durata = min(CONTA_SEC, (b - a) * 0.8)
    passi = max(1, int(durata / CONTA_PASSO))
    out = []
    for k in range(passi + 1):
        t0 = a + k * CONTA_PASSO if k < passi else a + passi * CONTA_PASSO
        t1 = a + (k + 1) * CONTA_PASSO if k < passi else b
        if t1 <= t0:
            continue
        f = 1 - (1 - k / passi) ** 2  # parte veloce e rallenta sul valore vero
        num = numero_contato(pulisci(w).upper(), f)
        txt = " ".join((giallo + num + bianco) if j == i else prima_di_dirla(pulisci(x).upper(), j > i)
                       for j, (_, _, x) in enumerate(g))
        out.append(f"Dialogue: 0,{t_ass(t0)},{t_ass(t1)},Cap,,0,0,0,,{testo_entra(i == 0 and k == 0)}{txt}")
    return out


RITARDATI = ("Rank", "Cap", "Fonte", "Timbro", "Lista")  # la testata e' uguale in tutti i segmenti: resta


def dopo_dissolvenza(righe, ritardo):
    """Sposta l'inizio delle scritte del segmento a `ritardo` secondi (quelle finite prima spariscono)."""
    out, t0 = [], t_ass(ritardo)
    for r in righe:
        if r.startswith("Dialogue:"):
            campi = r.split(",", 9)
            if campi[3] in RITARDATI:
                inizio, fine = (sum(float(x) * m for x, m in zip(c.split(":"), (3600, 60, 1))) for c in campi[1:3])
                if fine <= ritardo:
                    continue
                if inizio < ritardo:
                    campi[1] = t0
                    r = ",".join(campi)
        out.append(r)
    return out


def scrivi_ass(path, gruppi, etichetta, dur, credito, hook="", font=None, cap=84, cta="", testata="", fonte="",
               lingua="en", classifica=None, attuale=-1, timbro="", timbro_da=None, particelle=False, ritardo=0.0):
    """ritardo: le scritte del segmento (numero, sottotitoli, fonte, timbro) partono solo dopo la dissolvenza
    d'ingresso (Issue #217), cosi' non si sovrappongono a quelle del segmento prima che sta sfumando.
    fonte: organizzazione delle immagini (NASA, ESA/Hubble...) mostrata in un riquadro piccolo in basso a sinistra.
    classifica: [(numero, nome)] dei Top 5 per la lista laterale; attuale: indice in corso (-1 tutte svelate, -2 nessuna).
    timbro: scritta grande del gancio (es. 'TOP 5') che entra con uno scatto nei primi secondi."""
    b = _brand()
    import comune
    if not font:
        font = comune.font_lingua(lingua)
    accento, box = colori()
    acc = ass_colore(accento)
    box_ass = ass_colore(box, "30")  # box del titolo, leggermente trasparente
    pulisci = lambda s: s.replace("{", "(").replace("}", ")").replace("\n", " ")
    k = comune.scala_font(font)  # Hindi (Mukta): lettere grandi come in Inter
    righe = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        # tutto centrato (margini uguali a destra e a sinistra); niente testo nel 10% alto e nel 15% basso
        f"Style: Cap,{font},{round(cap * k)},&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,7,3,2,140,140,600,1",
        f"Style: Rank,{font},{round(190 * k)},{acc},&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,9,4,8,100,100,374,1",
        f"Style: Hook,{font},{round(70 * k)},&H00000000,&H000000FF,{acc},&H00000000,-1,0,0,0,100,100,0,0,3,18,0,8,100,100,244,1",
        f"Style: Cred,{font},{round(34 * k)},&H00FFFFFF,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2,1,2,140,140,440,1",
        # testata fissa per tutto il video (come gli Shorts di riferimento): chi scorre senza audio capisce subito
        f"Style: Testa,{font},{round(54 * k)},&H00FFFFFF,&H000000FF,{box_ass},&H00000000,-1,0,0,0,100,100,0,0,3,16,0,8,100,100,215,1",
        # riquadro fonte: piccolo, in basso a sinistra, sopra la cornice; non ruba l'occhio ai sottotitoli
        f"Style: Fonte,{font},{round(30 * k)},&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1",
        f"Style: Cta,{font},{round(54 * k)},&H00000000,&H000000FF,{acc},&H00000000,-1,0,0,0,100,100,0,0,3,14,0,2,140,140,440,1",
        # classifica laterale: righe piccole a sinistra, ognuna nel suo riquadro scuro semitrasparente
        f"Style: Lista,{font},{round(36 * k)},&H00FFFFFF,&H000000FF,&H70000000,&H00000000,-1,0,0,0,100,100,0,0,3,8,0,4,0,0,0,1",
        f"Style: Timbro,{font},{round(230 * k)},{acc},&H000000FF,&H00000000,&HA0000000,-1,0,0,0,100,100,0,0,1,12,6,5,0,0,0,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    if particelle:  # sotto a tutto il resto (layer 0, scritte prima)
        righe += righe_particelle(dur)
    if testata:
        righe += righe_testata(pulisci(testata).upper(), dur, box_ass, font, 3 if classifica else None)
    if etichetta:  # "#3 BOOTES VOID": numero grande, nome sotto piu' piccolo e bianco
        num, _, nome = pulisci(etichetta).partition(" ")
        nome = ("\\N{\\fs" + str(round(72 * k)) + "\\c&H00FFFFFF&}" + nome.upper()) if nome else ""
        # il numero entra con uno scatto (grande -> giusto, con un piccolo rimbalzo)
        pop = "{\\fad(80,0)\\fscx175\\fscy175\\frz-8\\t(0,180,\\fscx92\\fscy92\\frz2)\\t(180,320,\\fscx100\\fscy100\\frz0)}"
        righe.append(f"Dialogue: 0,{t_ass(0)},{t_ass(dur)},Rank,,0,0,{410 if testata else 330},,{pop}{num}{nome}")
    if classifica:
        righe += righe_classifica(classifica, attuale, dur, acc)
    if timbro:  # "TOP 5" grande al centro nel gancio: si capisce subito che e' una classifica
        da = 0.05 if timbro_da is None else timbro_da  # Space Sounds: compare quando parte il suono vero
        fine = min(dur, 2.6) if timbro_da is None else dur
        corto = min(1.0, 8 / max(len(timbro), 1))  # scritte lunghe ("क्या हो अगर?") restano dentro lo schermo
        righe.append(f"Dialogue: 3,{t_ass(da)},{t_ass(fine)},Timbro,,0,0,0,,{{\\pos(540,820)\\fad(0,200)\\fs{round(230 * k * corto)}"
                     f"\\fscx240\\fscy240\\frz-12\\t(0,200,\\fscx95\\fscy95\\frz-6)\\t(200,330,\\fscx105\\fscy105)"
                     f"\\t(330,450,\\fscx100\\fscy100)}}{pulisci(timbro).upper()}")
    if hook:  # titolo-gancio in un box nero per i primi 3 secondi
        righe.append(f"Dialogue: 0,{t_ass(0)},{t_ass(min(3, dur))},Hook,,0,0,0,,{pulisci(hook).upper()}")
    giallo, bianco = "{\\c" + acc + "&}", r"{\c&H00FFFFFF&}"
    for g in gruppi:  # la parola pronunciata diventa gialla (#FFD400)
        for i, (a, b, _) in enumerate(g):
            conta = righe_conta(a, b, g, i, acc, pulisci)  # Issue #250: la cifra detta conta fino al valore
            if conta:
                righe += conta
                continue
            txt = " ".join((giallo + pulisci(w).upper() + bianco) if j == i else prima_di_dirla(pulisci(w).upper(), j > i)
                           for j, (_, _, w) in enumerate(g))
            righe.append(f"Dialogue: 0,{t_ass(a)},{t_ass(b)},Cap,,0,0,0,,{testo_entra(i == 0)}{txt}")
    if fonte:
        parola = FONTE_DETTA.get(lingua, "SOURCE")
        righe += righe_fonte(f"{parola}: {pulisci(fonte).upper()}", dur, acc, font)
    if credito:  # vuoto = credito solo nella descrizione del post
        righe.append(f"Dialogue: 0,{t_ass(0)},{t_ass(dur)},Cred,,0,0,0,,{pulisci(credito)}")
    if cta and dur > 2:  # invito a seguire/commentare negli ultimi 3 s, entra con uno scatto
        righe.append(f"Dialogue: 1,{t_ass(max(0.4, dur - 3))},{t_ass(dur)},Cta,,0,0,0,,"
                     f"{{\\fad(150,0)\\fscx130\\fscy130\\t(0,200,\\fscx100\\fscy100)}}\u2b50 {pulisci(cta).upper()}")
    if ritardo:
        righe = dopo_dissolvenza(righe, ritardo)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(righe) + "\n")


ZOOM, ZOOM_SEC = 0.15, 4.0  # Issue #182: zoom lento +15% in 4 s, curva morbida (parte e arriva piano)


DISSOLVI_SCRITTE = 0.3  # = config fatti.dissolvenza: le scritte entrano a dissolvenza finita


def zoom_espr(zoom=None, sec=None):
    """Espressione ffmpeg del fattore di zoom: 1 -> 1+ZOOM in ZOOM_SEC secondi con curva cubica, poi fermo."""
    zoom, sec = ZOOM if zoom is None else zoom, ZOOM_SEC if sec is None else sec
    return f"(1+{zoom}*(3*pow(min(t/{sec},1),2)-2*pow(min(t/{sec},1),3)))"


def monta_segmento(clip, audio, parole, testo, etichetta, credito, out, n, hook="", font=None, cta="",
                   testata="", stacco=False, centro=0.5, fonte="", lingua="en", avatar=None, classifica=None,
                   attuale=-1, timbro="", chiusura=None, timbro_da=None, particelle=False,
                   scheda=None, scheda_nome=""):
    """scheda: PNG col ritratto dello scienziato (foto_vere.scheda), entra quando la voce lo nomina.
    stacco=True: lampo bianco + whoosh all'inizio del segmento (cambio scena dei format di riferimento);
    stacco="suono": solo il whoosh, per quando i segmenti si uniscono in dissolvenza (unisci(dissolvi=...))."""
    dur = durata(audio) + (1.4 if chiusura else 0.25)  # con la chiusura resta un attimo dopo la voce
    if chiusura:
        cta = ""  # l'invito e' nella schermata di chiusura
    ass = os.path.join(WORK, f"seg{n}.ass")
    scrivi_ass(ass, gruppi_parole(parole, testo, dur), etichetta, dur, credito, hook, font, cta=cta, testata=testata,
               fonte=fonte, lingua=lingua, classifica=classifica, attuale=attuale, timbro=timbro, timbro_da=timbro_da,
               particelle=particelle, ritardo=DISSOLVI_SCRITTE if stacco == "suono" else 0.0)
    z = zoom_espr()
    c = min(max(float(centro or 0.5), 0.0), 1.0)  # dove sta il soggetto (0 = sinistra, 1 = destra)
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}:x='(iw-ow)*{c:.3f}':y='(ih-oh)/2',"
          f"scale=w='trunc({W}*{z}/2)*2':h='trunc({H}*{z}/2)*2':eval=frame,crop={W}:{H},"
          f"fps={FPS},setsar=1,{'fade=t=in:st=0:d=0.18:color=white,' if stacco is True else ''}{ass_filtro(ass)}")
    if stacco:  # whoosh sintetico (rumore rosa filtrato): nessun file audio di terzi
        af = ["-filter_complex", "anoisesrc=d=0.6:c=pink:a=0.6,highpass=f=500,lowpass=f=6000,"
              "afade=t=in:d=0.08,afade=t=out:st=0.12:d=0.45,volume=0.35[w];[1:a]apad[v];"
              "[v][w]amix=inputs=2:duration=first:normalize=0[a]", "-map", "0:v:0", "-map", "[a]"]
    else:
        af = ["-af", "apad", "-map", "0:v:0", "-map", "1:a:0"]
    run(["ffmpeg", "-y", "-stream_loop", "-1", "-i", clip, "-i", audio,
         "-t", f"{dur:.2f}", "-vf", vf, *af,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-ar", "44100", "-ac", "2", out])
    if avatar:  # (prima della chiusura: la schermata finale la copre, niente navicella sopra) mascotte parlante in basso a destra (navicella; "robot" = il robottino di prima), la bocca segue la voce
        import importlib
        av = importlib.import_module("robot" if _brand().get("mascotte") == "robot" else "navicella")
        lista = av.traccia(audio, dur, os.path.join(WORK, f"avatar{n}"), colori()[0])
        tmp = out + ".av.mp4"
        run(["ffmpeg", "-y", "-i", out, "-f", "concat", "-safe", "0", "-i", lista, "-filter_complex",
             f"[1:v]format=rgba,scale={av.LATO_W * MASCOTTE_H // av.LATO_H}:{MASCOTTE_H}:flags=neighbor[a];"
             f"[0:v][a]overlay=x={SICURA_DX - 10 - av.LATO_W * MASCOTTE_H // av.LATO_H}:y={SICURA_GIU - 6 - MASCOTTE_H}:shortest=1[v]",
             "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-pix_fmt", "yuv420p", "-c:a", "copy", tmp])
        os.replace(tmp, out)
    if scheda:  # a destra, sotto il numero e sopra i sottotitoli, dentro la zona sicura
        import foto_vere
        da = foto_vere.istante(scheda_nome, parole, dur)
        tmp = out + ".scheda.mp4"
        run(["ffmpeg", "-y", "-i", out, "-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.2f}", "-i", scheda, "-filter_complex",
             f"[1:v]format=rgba,fade=t=in:st={da}:d=0.3:alpha=1[s];"
             f"[0:v][s]overlay=x={SICURA_DX}-w-14:y='{SCHEDA_Y}+40*pow(1-min(max((t-{da})/0.3,0),1),2)':enable='gte(t,{da})'[v]",
             "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-pix_fmt", "yuv420p", "-c:a", "copy", "-t", f"{dur:.2f}", tmp])
        os.replace(tmp, out)
    if chiusura:  # schermata finale animata negli ultimi 3 s: il video si sfoca, entrano foto profilo, like e follow
        import chiusura as ch
        da = max(0.3, dur - 3.2)
        tmp = out + ".fine.mp4"
        run(["ffmpeg", "-y", "-i", out, *ch.ingresso_ffmpeg(chiusura, da), "-filter_complex",
             ch.filtro_ffmpeg("[0:v]", 1, da, "[v]", dur if chiusura.endswith(".mov") else None),
             "-map", "[v]", "-map", "0:a", "-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-pix_fmt", "yuv420p", "-c:a", "copy", tmp])
        os.replace(tmp, out)


def voce_e_suono(voce, suono, out, pausa=0.25):
    """Space Sounds: la voce, una piccola pausa, poi il suono vero (un'unica traccia audio per il segmento)."""
    run(["ffmpeg", "-y", "-i", voce, "-i", suono, "-filter_complex",
         f"[0:a]aresample=44100,aformat=channel_layouts=stereo,apad=pad_dur={pausa}[v];"
         "[1:a]aresample=44100,aformat=channel_layouts=stereo[s];[v][s]concat=n=2:v=0:a=1[a]",
         "-map", "[a]", "-c:a", "aac", "-b:a", "192k", out])
    return out


def tappeto(dur, out):
    """Tappeto 'dark ambient' generato da ffmpeg (due sinusoidi basse + rumore scuro): libero da diritti."""
    run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=f=55:d={dur:.1f}", "-f", "lavfi", "-i", f"sine=f=82.4:d={dur:.1f}",
         "-f", "lavfi", "-i", f"anoisesrc=d={dur:.1f}:c=brown:a=0.4",
         "-filter_complex", "[0:a][1:a][2:a]amix=inputs=3:normalize=0,lowpass=f=420,tremolo=f=0.15:d=0.5,"
         f"afade=t=in:d=1.5,afade=t=out:st={max(0, dur - 2):.1f}:d=2,volume=0.22",
         "-ac", "2", "-ar", "44100", out])
    return out


def colonna(dur, out, tema):
    """Musica sintetizzata (src/musica.py) portata a circa -28 LUFS: si sente (piu' coinvolgente) ma resta sotto la voce."""
    import musica as mu
    grezza = mu.genera(tema, dur, out + ".grezza.wav")
    run(["ffmpeg", "-y", "-i", grezza, "-af", "loudnorm=I=-28:TP=-9:LRA=11", "-ar", "44100", "-ac", "2", out])
    return out


def filtro_dissolvi(durate, sec):
    """Issue #217: dissolvenza fra segmenti senza spostare la voce. Ogni segmento tiene fermo l'ultimo frame
    per `sec` (tpad) e il successivo ci entra sopra esattamente quando parte il suo audio (offset = somma delle
    durate vere), quindi video e voce restano allineati e la durata non cambia."""
    n = len(durate)
    parti = [f"[{i}:v]settb=AVTB,fps={FPS},tpad=stop_mode=clone:stop_duration={sec}[p{i}]" for i in range(n)]
    prec, t = "[p0]", 0.0
    for i in range(1, n):
        t += durate[i - 1]
        uscita = "[v]" if i == n - 1 else f"[x{i}]"
        parti.append(f"{prec}[p{i}]xfade=transition=fade:duration={sec}:offset={t:.3f}{uscita}")
        prec = uscita
    return ";".join(parti)


def unisci(segmenti, out, musica=False, dissolvi=0.0):
    """musica: False, True (tappeto scuro) o il nome di un tema di src/musica.py.
    dissolvi: secondi di dissolvenza fra un segmento e l'altro (0 = taglio netto, copia senza ricodificare)."""
    lista = os.path.join(WORK, "lista.txt")
    with open(lista, "w") as f:
        for s in segmenti:
            f.write(f"file '{os.path.abspath(s)}'\n")
    tmp = os.path.join(WORK, "unito.mp4")
    if dissolvi and len(segmenti) > 1:
        durate = [durata(s) for s in segmenti]
        ingressi = [x for s in segmenti for x in ("-i", s)]
        run(["ffmpeg", "-y", *ingressi, "-f", "concat", "-safe", "0", "-i", lista, "-filter_complex",
             filtro_dissolvi(durate, dissolvi), "-map", "[v]", "-map", f"{len(segmenti)}:a",
             "-t", f"{sum(durate):.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-pix_fmt", "yuv420p", "-c:a", "copy", tmp])
    else:
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", tmp])
    if musica:  # la voce resta sopra: il tappeto sta circa 18 dB sotto
        letto = (colonna(durata(tmp), os.path.join(WORK, "tappeto.wav"), musica) if isinstance(musica, str)
                 else tappeto(durata(tmp), os.path.join(WORK, "tappeto.wav")))
        con = os.path.join(WORK, "unito_musica.mp4")
        run(["ffmpeg", "-y", "-i", tmp, "-i", letto, "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:normalize=0[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-ar", "44100", con])
        tmp = con
    # volume standard dei social: -14 LUFS
    run(["ffmpeg", "-y", "-i", tmp, "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
         "-c:a", "aac", "-ar", "44100", "-b:a", "192k", "-movflags", "+faststart", out])


def lufs(video):
    r = subprocess.run(["ffmpeg", "-i", video, "-af", "loudnorm=I=-14:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True, errors="replace")
    m = re.search(r'"input_i"\s*:\s*"(-?[\d.]+)"', r.stderr)
    return float(m.group(1)) if m else None


# ---------- Agent CRITIC: controlli automatici ----------
def critic(video, max_sec=60, min_sec=0):
    info = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                           "-of", "json", video]))
    v = [s for s in info["streams"] if s["codec_type"] == "video"]
    a = [s for s in info["streams"] if s["codec_type"] == "audio"]
    dur = float(info["format"]["duration"])
    problemi = []
    if not v or (int(v[0]["width"]), int(v[0]["height"])) != (W, H):
        problemi.append("formato diverso da 1080x1920 (9:16)")
    if not a:
        problemi.append("manca l'audio")
    if dur > max_sec:
        problemi.append(f"durata {dur:.0f}s, oltre {max_sec}s")
    if dur < min_sec:
        problemi.append(f"durata {dur:.0f}s, sotto {min_sec}s")
    vol = lufs(video)
    if vol is None or not (-16 <= vol <= -12):
        problemi.append(f"volume {vol} LUFS invece di circa -14")
    print(f"Critic: durata {dur:.1f}s, volume {vol} LUFS")
    if problemi:
        print("Critic: DA CORREGGERE ->", "; ".join(problemi))
    else:
        print("Critic: OK (formato 9:16, audio presente, durata giusta)")
    return not problemi
