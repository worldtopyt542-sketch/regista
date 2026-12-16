# ==== FORMAT "LUNGO": compilation orizzontale per YouTube, dai video gia' fatti ====
# Piano di monetizzazione (Fra 12/12): YouTube paga solo con 1.000 iscritti + 8.000 ore di visione (le views degli
# Shorts non contano come ore). Una volta a settimana si monta un video 16:9 di 8-12 minuti con i Facts gia' fatti
# della stessa categoria della scaletta (versione lunga TikTok, 65-80 s l'uno, dalla Release "anteprime"):
# video verticale al centro, sfondo sfocato dello stesso video, numero e titolo del capitolo a sinistra, logo a destra.
# Niente video nuovi (Fra 12/12: prima si finisce di usare il materiale che c'e').
# Esce: mp4 + miniatura 1280x720 + descrizione con capitoli e crediti, tutto nella Release "lunghi", e un messaggio
# Telegram con i link: per ora si carica a mano su YouTube (l'upload via API senza verifica Google resta privato).
# Uso: python src/lungo.py [--categoria "Black holes"] [--lingue en,it,es] [--prova]
import argparse, datetime as dt, json, os, re, subprocess, sys, tempfile, textwrap
import requests

sys.path.insert(0, os.path.dirname(__file__))
import comune
from comune import ARCHIVIO, CONFIG, RADICE, carica, salva

W, H = 1920, 1080
FPS = 30
CHIUSURA_SEC = 4.0      # ogni Facts finisce con la chiusura animata (like/follow): resta solo nell'ultimo capitolo
INTRO_SEC = 4
MIN_CAPITOLI = 5        # sotto, il video e' troppo corto per fare ore di visione
MAX_CAPITOLI = 10
NOME_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})_n(\d{3})(?:_m(\d+))?_([a-z]{2})(_tiktok)?\.mp4$")
CAPITOLO = {"en": "Chapter", "it": "Capitolo", "es": "Capitulo", "hi": "अध्याय"}
INTRO = {"en": "{n} off-scale facts about {cat}", "it": "{n} fatti fuori scala: {cat}", "es": "{n} datos fuera de escala: {cat}",
         "hi": "{cat}: {n} अविश्वसनीय फैक्ट्स"}


def cfg():
    return carica(CONFIG, {}).get("lungo") or {}


def repo_api():
    repo = os.environ.get("MEDIA_REPO") or os.environ.get("GITHUB_REPOSITORY") or "worldtopyt542-sketch/regista"
    return f"https://api.github.com/repos/{repo}"


def intestazioni():
    t = os.environ.get("MEDIA_TOKEN") or os.environ.get("GITHUB_TOKEN")
    return {"Accept": "application/vnd.github+json", **({"Authorization": "Bearer " + t} if t else {})}


def asset_anteprime():
    """[{name, url}] di tutti gli asset della Release anteprime."""
    r = requests.get(f"{repo_api()}/releases/tags/anteprime", headers=intestazioni(), timeout=60)
    r.raise_for_status()
    out, pagina = [], 1
    rid = r.json()["id"]
    while True:
        a = requests.get(f"{repo_api()}/releases/{rid}/assets", headers=intestazioni(), timeout=60,
                         params={"per_page": 100, "page": pagina}).json()
        out += [{"name": x["name"], "url": x["browser_download_url"]} for x in a]
        if len(a) < 100:
            return out
        pagina += 1


def migliori_video(assets, lingua):
    """{numero scaletta: asset} con la versione piu' recente (data, poi Modifica), preferendo quella lunga TikTok."""
    scelta = {}
    for a in assets:
        m = NOME_RE.match(a["name"])
        if not m or m.group(4) != lingua:
            continue
        chiave = (m.group(1), int(m.group(3) or 0), bool(m.group(5)))
        n = int(m.group(2))
        if n not in scelta or chiave > scelta[n][0]:
            scelta[n] = (chiave, a)
    return {n: a for n, (_, a) in scelta.items()}


def gruppo_di(n, tutti, lingua=None):
    """Il gruppo piu' recente di quel numero di scaletta (titoli tradotti e crediti), prima quelli con quella lingua."""
    gs = [g for g in tutti.values() if g.get("scaletta") == n and g.get("crediti")]
    con = [g for g in gs if lingua in (g.get("versioni") or {})]
    gs = con or gs
    return max(gs, key=lambda g: g["id"]) if gs else None


def scegli_categoria(voci, disponibili, fatti, forzata=None):
    """(categoria, [numeri]): quella con piu' video pronti e mai usati in un lungo; i numeri gia' usati non tornano."""
    usati = {n for x in fatti for n in x.get("numeri") or []}
    per_cat = {}
    for v in voci:
        if v["n"] in disponibili and v["n"] not in usati and v.get("formato") in ("storia", "top5", "scala"):
            per_cat.setdefault(v["categoria"], []).append(v["n"])
    if forzata:
        nums = per_cat.get(forzata) or [v["n"] for v in voci if v["categoria"] == forzata and v["n"] in disponibili]
        return forzata, nums[:MAX_CAPITOLI]
    buone = {c: ns for c, ns in per_cat.items() if len(ns) >= MIN_CAPITOLI}
    if not buone:  # categorie piccole: si uniscono per tema vicino tenendo l'ordine della scaletta
        tutti = [n for ns in per_cat.values() for n in ns]
        return ("Mixed", sorted(tutti)[:MAX_CAPITOLI]) if len(tutti) >= MIN_CAPITOLI else (None, [])
    cat = max(buone, key=lambda c: (len(buone[c]), -min(buone[c])))
    return cat, buone[cat][:MAX_CAPITOLI]


def mmss(s):
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def capitoli(titoli, durate):
    """Righe '0:00 Intro' ecc.: YouTube vuole il primo a 0:00, almeno 3 capitoli, ognuno di almeno 10 s."""
    righe, t = ["0:00 Intro"], INTRO_SEC
    for titolo, d in zip(titoli, durate):
        righe.append(f"{mmss(t)} {titolo}")
        t += d
    return righe


def crediti_uniti(testi):
    """Le righe dei crediti di tutti i capitoli, senza doppioni (CC BY: autore, link, licenza sempre)."""
    righe = []
    for t in testi:
        for r in (t or "").splitlines():
            r = r.strip()
            if r and r not in righe:
                righe.append(r)
    return righe


def descrizione(lingua, titolo, righe_capitoli, crediti, cat):
    b = comune.brand()
    cta = (b.get("cta") or {}).get(lingua, "")
    tag = " ".join(["#space", "#universe", "#astronomy", "#" + re.sub(r"\W", "", cat.lower())] + b.get("hashtag_fissi", [])[1:])
    return "\n".join([titolo, "", *righe_capitoli, "", cta, "", *crediti, "", tag]).strip()


def titolo_video(lingua, cat, n, titoli):
    """(titolo, testo miniatura): Gemini se c'e' la chiave (corto, curioso, numero vero), altrimenti uno schema fisso.
    Il testo della miniatura e' di 2-4 parole (Fra 14/12: copertine con titolo corto, mai spoiler)."""
    base = INTRO.get(lingua, INTRO["en"]).format(n=n, cat=cat)
    chiave = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not chiave:
        return base, base
    try:
        import scrittore
        out = scrittore.gemini(chiave, "Write a YouTube title (max 70 characters) in " + nome_lingua(lingua)
                               + f" for a {n}-chapter space compilation about '{cat}'. Chapters: " + "; ".join(titoli)
                               + ". Curious, concrete, no clickbait lies, no emoji. Also write the thumbnail text: 2-4 "
                               "words in the same language, punchy, no numbers from a ranking, no spoilers. "
                               'Return ONLY JSON: {"titolo": "...", "miniatura": "..."}', 0.6)
        t = str(out.get("titolo") or "").strip()[:90] or base
        m = str(out.get("miniatura") or "").strip()
        return t, (m if m and len(m.split()) <= 5 else t)
    except Exception as e:
        print("   titolo AI non riuscito:", str(e)[:120])
        return base, base


def nome_lingua(lingua):
    return {k: v.get("nome", k) for k, v in comune.lingue(carica(CONFIG, {})).items()}.get(lingua, "English")


def traduci_titoli(lingua, titoli):
    """Titoli dei capitoli nella lingua del video: un gruppo senza versioni[lingua].titolo ha il titolo in inglese
    (13/12: due capitoli del lungo IT erano in inglese nel pannello e nella descrizione). Senza chiave restano com'erano."""
    chiave = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not titoli or not chiave or lingua == "en":
        return list(titoli)
    try:
        import scrittore
        out = scrittore.gemini(chiave, "Translate these short video titles into " + nome_lingua(lingua)
                               + ". Keep numbers and names exact, keep them short and natural. "
                               'Return ONLY JSON: {"titoli": [...]} in the same order.\n' + json.dumps(titoli), 0.2)
        tr = [str(x).strip() for x in out.get("titoli") or []]
        return [t or o for t, o in zip(tr, titoli)] if len(tr) == len(titoli) else list(titoli)
    except Exception as e:
        print("   traduzione titoli non riuscita:", str(e)[:120])
        return list(titoli)


def font(px):
    from PIL import ImageFont
    import comune  # Hindi: Mukta (devanagari), le altre lingue Inter
    p = comune.file_font(comune.font_lingua(_LINGUA)) if _LINGUA else os.path.join(RADICE, "assets", "fonts", "InterDisplay-Black.otf")
    return ImageFont.truetype(p, px) if os.path.exists(p) else ImageFont.load_default()


_LINGUA = None  # lingua del lungo in corso (la fissa accento): sceglie il font


def accento(lingua):
    global _LINGUA
    _LINGUA = lingua
    import editor
    editor.LINGUA = lingua
    return editor.colori()[0]


def logo_png():
    import editor
    return editor.logo_icona()


def pannello(lingua, numero, totale, titolo, out):
    """PNG 1920x1080 trasparente: numero e titolo del capitolo a sinistra, logo e handle a destra; centro libero."""
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lato = (W - H * 9 // 16) // 2  # larghezza delle bande ai lati del video verticale
    col = accento(lingua)
    d.text((70, 300), f"{numero}/{totale}", font=font(150), fill=col)
    d.text((76, 480), CAPITOLO.get(lingua, "Chapter").upper(), font=font(34), fill="white")
    y = 560
    for riga in textwrap.wrap(titolo, 20)[:5]:
        d.text((74, y), riga, font=font(52), fill="white", stroke_width=3, stroke_fill="black")
        y += 66
    lp = logo_png()
    if lp:
        logo = Image.open(lp).convert("RGBA")
        logo.thumbnail((260, 260))
        img.alpha_composite(logo, (W - lato + (lato - logo.width) // 2, 330))
    b = comune.brand()
    nome = b.get("nome", "")
    d.text((W - lato // 2, 640), nome, font=font(44), fill="white", anchor="mm", stroke_width=3, stroke_fill="black")
    d.text((W - lato // 2, 700), b.get("handle", ""), font=font(34), fill=col, anchor="mm")
    img.save(out)


def sfondo_pulito(titoli, out, seme=0):
    """Fondo 16:9 tutto nostro per intro e miniatura: il pianeta citato piu' spesso nei capitoli (3D generato),
    altrimenti la nebulosa generata. Mai un fotogramma dei video montati: li' ci sono classifica e scritte (Fra 13/12)."""
    import collections
    import animazione, pianeti
    conta = collections.Counter(p for p in map(pianeti.riconosci, titoli) if p)
    if conta:
        nome = conta.most_common(1)[0][0]
        anelli = pianeti.PIANETI[nome][2]
        img = pianeti.scena(pianeti.stelle(seme, H, W), scala=0.5 if anelli else 0.68, anelli=anelli,
                            atm=pianeti.ATMOSFERA.get(nome), fx=0.72, fy=0.5)(pianeti.texture(nome, seme), 0.6)
    else:
        img = animazione.immagine(seme, H, W)
    return animazione.salva_png(img, out)


def _righe_che_entrano(d, testo, larghezza, px_max, px_min=40, max_righe=4):
    """(righe, px): il carattere piu' grande per cui il testo, a capo, sta in max_righe righe larghe al massimo cosi'."""
    for px in range(px_max, px_min - 1, -4):
        for chars in range(40, 5, -1):  # righe piu' larghe possibile: meno righe, niente "I" da sola
            righe = textwrap.wrap(testo, chars, break_long_words=False)
            if len(righe) <= max_righe and all(d.textlength(r, font=font(px)) <= larghezza for r in righe):
                return righe, px
    return textwrap.wrap(testo, 30)[:max_righe], px_min


def copertina(lingua, titolo, sfondo, out, larghezza=W, altezza=H, corto=None):
    """Intro (1920x1080: fondo scurito, titolo al centro) e miniatura (1280x720: testo corto a sinistra su blu
    notte, il soggetto nitido a destra). Fondo = sfondo_pulito, niente spoiler."""
    from PIL import Image, ImageDraw, ImageEnhance
    sf = Image.open(sfondo).convert("RGB")
    r = max(larghezza / sf.width, altezza / sf.height)
    sf = sf.resize((int(sf.width * r) + 1, int(sf.height * r) + 1))
    sf = sf.crop(((sf.width - larghezza) // 2, (sf.height - altezza) // 2,
                  (sf.width - larghezza) // 2 + larghezza, (sf.height - altezza) // 2 + altezza))
    k = larghezza / W
    col = accento(lingua)
    if k < 1:  # miniatura
        notte = Image.new("RGB", (larghezza, altezza), (6, 10, 28))
        sfum = Image.new("L", (larghezza, altezza))  # 255 = blu notte (sinistra), 0 = soggetto (destra)
        ds = ImageDraw.Draw(sfum)
        for x in range(larghezza):
            ds.line([(x, 0), (x, altezza)], fill=int(255 * max(0.0, min(1.0, (0.55 * larghezza - x) / (0.17 * larghezza)))))
        img = Image.composite(notte, sf, sfum).convert("RGBA")
        d = ImageDraw.Draw(img)
        righe, px = _righe_che_entrano(d, (corto or titolo).upper(), int(larghezza * 0.44), int(118 * k / 0.6667))
        passo = int(px * 1.15)
        y = (altezza - passo * len(righe)) // 2 + 20
        for i, riga in enumerate(righe):
            d.text((int(60 * k / 0.6667), y), riga, font=font(px), fill=col if i == 1 and len(righe) > 2 else "white",
                   stroke_width=max(3, px // 20), stroke_fill="black")
            y += passo
    else:
        img = ImageEnhance.Brightness(sf).enhance(0.45).convert("RGBA")
        d = ImageDraw.Draw(img)
        righe, px = _righe_che_entrano(d, titolo.upper(), larghezza - 240, 118, 60, 3)
        y = altezza // 2 - (len(righe) - 1) * int(px * 1.18) // 2
        for riga in righe:
            d.text((larghezza // 2, y), riga, font=font(px), fill="white", anchor="mm", stroke_width=6, stroke_fill="black")
            y += int(px * 1.18)
    lp = logo_png()
    if lp:
        logo = Image.open(lp).convert("RGBA")
        logo.thumbnail((int(190 * k), int(190 * k)))
        img.alpha_composite(logo, (int(40 * k), int(40 * k)))
    d.rectangle([0, altezza - int(18 * k), larghezza, altezza], fill=col)
    img.convert("RGB").save(out, quality=92)


def ff(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def durata(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                                capture_output=True, text=True, check=True).stdout.strip())


def capitolo(src, png, out, taglia_fine):
    """Verticale al centro su sfondo sfocato dello stesso video + pannello laterale; toglie la chiusura se serve."""
    d = durata(src)
    fine = max(5.0, d - CHIUSURA_SEC) if taglia_fine else d
    ff("-i", src, "-i", png, "-t", f"{fine:.2f}", "-filter_complex",
       f"[0:v]fps={FPS},split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
       f"boxblur=30:2,eq=brightness=-0.18[bg];[b]scale=-2:{H}[fg];[bg][fg]overlay=(W-w)/2:0[v];[v][1:v]overlay=0:0,"
       "format=yuv420p[out]", "-map", "[out]", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
       "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "160k", out)
    return durata(out)


def intro(jpg, out):
    ff("-loop", "1", "-i", jpg, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", str(INTRO_SEC),
       "-vf", f"scale={W}:{H},fps={FPS},format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
       "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "160k", "-shortest", out)


def unisci(pezzi, out):
    lista = out + ".txt"
    with open(lista, "w") as f:
        f.writelines(f"file '{p}'\n" for p in pezzi)
    ff("-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", "-movflags", "+faststart", out)


def scarica(url, out):
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(out, "wb") as f:
            for c in r.iter_content(1 << 20):
                f.write(c)
    return out


def carica_release(percorso, nome, tipo):
    """Asset della Release 'lunghi' (la crea se manca): link diretto."""
    h = intestazioni()
    r = requests.get(f"{repo_api()}/releases/tags/lunghi", headers=h, timeout=60)
    if r.status_code == 404:
        r = requests.post(f"{repo_api()}/releases", headers=h, timeout=60,
                          json={"tag_name": "lunghi", "name": "lunghi", "body": "Video lunghi per YouTube (16:9)"})
    r.raise_for_status()
    up_url = r.json()["upload_url"].split("{")[0]
    up = requests.post(up_url, params={"name": nome}, data=open(percorso, "rb"), timeout=900,
                       headers={**h, "Content-Type": tipo})
    up.raise_for_status()
    return up.json()["browser_download_url"]


def monta(lingua, numeri, cat, assets, tutti, cartella):
    """Monta il lungo di una lingua. Ritorna {video, miniatura, titolo, descrizione, durata} o None."""
    video = migliori_video(assets, lingua)
    scelti = []
    for n in numeri:
        g = gruppo_di(n, tutti, lingua)
        if n in video and g:  # senza crediti non si pubblica (licenze)
            v = (g.get("versioni") or {}).get(lingua) or {}
            scelti.append((n, video[n], v.get("titolo"), g.get("titolo", f"#{n}"), g.get("crediti", "")))
    if len(scelti) < MIN_CAPITOLI:
        print(f"   {lingua}: solo {len(scelti)} capitoli con video e crediti, serve {MIN_CAPITOLI}")
        return None
    mancano = [i for i, s in enumerate(scelti) if not s[2]]
    tradotti = traduci_titoli(lingua, [scelti[i][3] for i in mancano])
    titoli = [s[2] for s in scelti]
    for i, t in zip(mancano, tradotti):
        titoli[i] = t
    pezzi, durate = [], []
    for i, ((n, a, *_), titolo) in enumerate(zip(scelti, titoli)):
        src = scarica(a["url"], os.path.join(cartella, a["name"]))
        png = os.path.join(cartella, f"pannello_{lingua}_{i}.png")
        pannello(lingua, i + 1, len(scelti), titolo, png)
        out = os.path.join(cartella, f"cap_{lingua}_{i:02d}.mp4")
        durate.append(capitolo(src, png, out, taglia_fine=i < len(scelti) - 1))
        pezzi.append(out)
        os.remove(src)
    titolo, corto = titolo_video(lingua, cat, len(scelti), titoli)
    fondo = sfondo_pulito(titoli, os.path.join(cartella, f"fondo_{lingua}.png"))
    jpg_intro = os.path.join(cartella, f"intro_{lingua}.jpg")
    copertina(lingua, titolo, fondo, jpg_intro)
    mini = os.path.join(cartella, f"miniatura_{lingua}.jpg")
    copertina(lingua, titolo, fondo, mini, 1280, 720, corto=corto)
    intro(jpg_intro, os.path.join(cartella, f"intro_{lingua}.mp4"))
    finale = os.path.join(cartella, f"lungo_{lingua}.mp4")
    unisci([os.path.join(cartella, f"intro_{lingua}.mp4")] + pezzi, finale)
    desc = descrizione(lingua, titolo, capitoli(titoli, durate), crediti_uniti(s[4] for s in scelti), cat)
    return {"video": finale, "miniatura": mini, "titolo": titolo, "descrizione": desc,
            "durata": durata(finale), "numeri": [s[0] for s in scelti]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--categoria", default=os.environ.get("CATEGORIA") or None)
    ap.add_argument("--lingue", default=os.environ.get("LINGUE") or ",".join(cfg().get("lingue") or ["en", "it", "es"]))
    ap.add_argument("--prova", action="store_true", help="monta e basta: niente Release, Telegram e stato")
    a = ap.parse_args()
    archivio = carica(ARCHIVIO, {}) or {}
    fatti = archivio.get("lunghi") or []
    voci = carica(os.path.join(RADICE, "scaletta.json"), {}).get("video") or []
    assets = asset_anteprime()
    tutti = comune.gruppi()
    lingue = [l.strip() for l in a.lingue.split(",") if l.strip()]
    con_crediti = {g.get("scaletta") for g in tutti.values() if g.get("crediti")}
    cartella = tempfile.mkdtemp(prefix="lungo_")
    usciti = []
    for l in lingue:
        # categoria scelta per lingua: ogni canale ha i suoi video nella Release e i suoi numeri gia' usati (13/12:
        # con la scelta unica sull'hindi, EN/IT/ES restavano senza video)
        disponibili = set(migliori_video(assets, l)) & con_crediti
        cat, numeri = scegli_categoria(voci, disponibili, [x for x in fatti if x.get("lingua") == l], a.categoria)
        if not cat:
            print(f"   {l}: non ci sono abbastanza video pronti e mai usati in un lungo")
            continue
        print(f"Lungo {l}: categoria {cat}, numeri {numeri}")
        r = monta(l, numeri, cat, assets, tutti, cartella)
        if not r:
            continue
        print(f"   {l}: {r['titolo']} ({mmss(r['durata'])})\n{r['descrizione']}")
        if a.prova:
            usciti.append(l)
            continue
        oggi = dt.date.today().isoformat()
        slug = re.sub(r"\W+", "-", cat.lower())
        base = f"{oggi}_{slug}_{l}"
        link_v = carica_release(r["video"], base + ".mp4", "video/mp4")
        link_m = carica_release(r["miniatura"], base + ".jpg", "image/jpeg")
        token = os.environ.get("TELEGRAM_BOT_TOKEN")
        if token:
            import feedback
            dest = comune.destinatari()
            feedback.manda(token, dest, f"🎬 VIDEO LUNGO {l.upper()} per YouTube ({mmss(r['durata'])}, 16:9)\n"
                                        f"Fa ore di visione: servono 8.000 per la monetizzazione.\n\n"
                                        f"Video: {link_v}\nMiniatura: {link_m}\n\n"
                                        "Caricalo su YouTube come video normale (non Short) sul canale di questa lingua, "
                                        "con titolo e descrizione del messaggio sotto. Poi dagli Shorts dello stesso "
                                        "tema metti questo come 'video correlato'.")
            feedback.manda(token, dest, f"{r['titolo']}\n\n{r['descrizione']}")
        fatti.append({"data": oggi, "categoria": cat, "lingua": l, "numeri": r["numeri"], "titolo": r["titolo"],
                      "video": link_v})
        usciti.append(l)
    if usciti and not a.prova:
        archivio["lunghi"] = fatti[-200:]
        salva(ARCHIVIO, archivio)
    print("Lungo: fatto per", usciti or "nessuna lingua")


if __name__ == "__main__":
    main()
