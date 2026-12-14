# ==== CAROSELLI (Fra 14/12): post a slide per Instagram (4:5) e TikTok (foto, 9:16) ====
# Stessi soggetti della scaletta dei video (contenuti che piacevano), raccontati in 7 slide da sfogliare:
# copertina col gancio (MAI lo spoiler del #1), 5 slide con un fatto e una foto vera (NASA, pubblico dominio),
# slide finale con la domanda per i commenti e l'invito a salvare. Zero spesa: foto NASA + grafica disegnata da noi.
# Una versione per social (regola copertine 12/12): Instagram 1080x1350, TikTok 1080x1920 dentro la zona sicura.
# Flusso: workflow "Caroselli" -> caroselli/<id>.json (ramo stato) + album su Telegram con ✅/❌ ->
# il Pubblicatore (pubblica.py) chiama giro() ogni 15 min e pubblica gli approvati via Buffer, uno al giorno per lingua.
import datetime as dt, json, os, random, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import comune

RADICE = comune.RADICE
CARTELLA = os.path.join(RADICE, "caroselli")
SFONDO = "#011933"  # blu notte del logo
FORMATI = {  # social -> (larghezza, altezza, riquadro utile x0, y0, x1, y1)
    "instagram": (1080, 1350, 80, 80, 1000, 1270),
    "tiktok": (1080, 1920, 70, 240, 930, 1480),  # zona sicura comune (editor.SICURA_*)
}
SCORRI = {"en": "SWIPE", "it": "SCORRI", "es": "DESLIZA", "hi": "स्वाइप करें"}
SALVA = {"en": "SAVE IT  ·  FOLLOW FOR MORE", "it": "SALVALO  ·  SEGUICI PER ALTRI", "es": "GUÁRDALO  ·  SÍGUENOS",
         "hi": "सेव करें  ·  और के लिए फॉलो करें"}
FOTO = {"en": "Image", "it": "Immagine", "es": "Imagen", "hi": "Image"}


def conf(cfg=None):
    cfg = comune.carica(comune.CONFIG, {}) if cfg is None else cfg
    return cfg.get("caroselli") or {}


def accento(cod, cfg=None):
    import editor
    nome = (comune.brand(cfg).get("colori_lingua") or {}).get(cod)
    return (editor.PALETTE.get(nome) or {}).get("accento") or comune.brand(cfg).get("colore", "#FFD400")


def font(cod, size):
    return ImageFont.truetype(comune.file_font(comune.font_lingua(cod)), size)


def a_capo(draw, testo, cod, size, larghezza):
    f = font(cod, size)
    righe, riga = [], ""
    for p in testo.split():
        prova = f"{riga} {p}".strip()
        if draw.textlength(prova, font=f) <= larghezza or not riga:
            riga = prova
        else:
            righe.append(riga)
            riga = p
    return f, righe + ([riga] if riga else [])


def adatta(draw, testo, cod, larghezza, max_righe, grande, piccolo=34):
    """Il font piu' grande con cui il testo sta in max_righe senza tagli (regola copertine 13/12: mai '…')."""
    for size in range(grande, piccolo - 1, -4):
        f, righe = a_capo(draw, testo, cod, size, larghezza)
        if len(righe) <= max_righe and all(draw.textlength(r, font=f) <= larghezza for r in righe):
            return f, righe, size
    f, righe = a_capo(draw, testo, cod, piccolo, larghezza)
    return f, righe, piccolo


def scrivi(draw, xy, righe, f, colore, interlinea=1.18, ombra=True):
    x, y = xy
    h = int(f.size * interlinea)
    for r in righe:
        if ombra:
            draw.text((x + 3, y + 3), r, font=f, fill=(0, 0, 0, 170))
        draw.text((x, y), r, font=f, fill=colore)
        y += h
    return y


def stelle(w, h, seme=0):
    """Sfondo di riserva (se la foto NASA non arriva): cielo stellato disegnato da noi."""
    rnd = random.Random(seme)
    im = Image.new("RGB", (w, h), SFONDO)
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(int(w * h / 2500)):
        x, y, r = rnd.randrange(w), rnd.randrange(h), rnd.choice((1, 1, 1, 2, 2, 3))
        c = rnd.randint(140, 255)
        d.ellipse((x, y, x + r, y + r), fill=(c, c, min(255, c + 20)))
    alone = Image.new("RGB", (w, h), (0, 0, 0))
    ImageDraw.Draw(alone).ellipse((w * .1, h * .2, w * .9, h * .7), fill=(40, 30, 110))
    return Image.blend(im, alone.filter(ImageFilter.GaussianBlur(220)), 0.45)


def sfondo(foto, w, h, seme=0):
    """Foto riempita al formato (taglio al centro) e scurita in basso, dove sta il testo."""
    try:
        im = Image.open(foto).convert("RGB")
        s = max(w / im.width, h / im.height)
        im = im.resize((max(w, round(im.width * s)), max(h, round(im.height * s))), Image.LANCZOS)
        x, y = (im.width - w) // 2, (im.height - h) // 2
        im = im.crop((x, y, x + w, y + h))
    except Exception:
        im = stelle(w, h, seme)
    velo = Image.new("L", (w, h))
    dv = ImageDraw.Draw(velo)
    for yy in range(h):  # 25% in alto -> 82% in basso
        dv.line((0, yy, w, yy), fill=int(255 * (0.25 + 0.57 * (yy / h) ** 1.4)))
    return Image.composite(Image.new("RGB", (w, h), (1, 8, 20)), im, velo)


def testata(im, cod, n, tot, box, cfg=None):
    """Logo ufficiale + handle in alto a sinistra, contatore 2/7 in alto a destra."""
    x0, y0, x1, _ = box
    d = ImageDraw.Draw(im, "RGBA")
    icona = editor_logo()
    if icona:
        lg = Image.open(icona).convert("RGBA")
        lg.thumbnail((96, 96))
        im.paste(lg, (x0, y0), lg)
    f = font(cod, 34)
    d.text((x0 + 110, y0 + 28), comune.brand(cfg).get("handle", ""), font=f, fill="white")
    if n and tot:
        t = f"{n}/{tot}"
        tw = d.textlength(t, font=f)
        d.rounded_rectangle((x1 - tw - 36, y0 + 20, x1, y0 + 76), 28, fill=(0, 0, 0, 150))
        d.text((x1 - tw - 18, y0 + 26), t, font=f, fill="white")


def editor_logo():
    p = comune.brand().get("logo_icona")
    p = p and os.path.join(RADICE, p)
    return p if p and os.path.exists(p) else None


def freccia(d, x, y, colore, lato=30):
    d.polygon([(x, y), (x + lato, y + lato // 2 + 4), (x, y + lato + 8)], fill=colore)


def slide_copertina(c, cod, foto, social, tot, cfg=None):
    w, h, *box = FORMATI[social]
    x0, y0, x1, y1 = box
    im = sfondo(foto, w, h, 1)
    testata(im, cod, 0, 0, box, cfg)
    d = ImageDraw.Draw(im, "RGBA")
    acc = accento(cod, cfg)
    larg = x1 - x0
    f, righe, size = adatta(d, c["titolo"].upper(), cod, larg, 4, 124, 60)
    fs, rs, _ = adatta(d, c.get("sottotitolo", ""), cod, larg, 3, 50, 34)
    alto = len(righe) * int(size * 1.12) + 40 + len(rs) * int(fs.size * 1.25) + 140
    y = y1 - alto
    y = scrivi(d, (x0, y), righe, f, acc, 1.12) + 40
    y = scrivi(d, (x0, y), rs, fs, "white", 1.25) + 50
    fp = font(cod, 40)
    t = SCORRI.get(cod) or SCORRI["en"]
    tw = d.textlength(t, font=fp)
    d.rounded_rectangle((x0, y, x0 + tw + 110, y + 76), 38, fill=acc)
    d.text((x0 + 32, y + 14), t, font=fp, fill=SFONDO)
    freccia(d, x0 + tw + 52, y + 19, SFONDO)
    return im


def slide_fatto(c, s, cod, foto, social, n, tot, cfg=None):
    w, h, *box = FORMATI[social]
    x0, y0, x1, y1 = box
    im = sfondo(foto, w, h, n)
    testata(im, cod, n, tot, box, cfg)
    d = ImageDraw.Draw(im, "RGBA")
    acc = accento(cod, cfg)
    larg = x1 - x0
    fe = font(cod, 150)
    etichetta = (s.get("etichetta") or "").strip() or str(n - 1)
    fn, rn, sn = adatta(d, s["nome"].upper(), cod, larg, 2, 92, 52)
    ft, rt, st_ = adatta(d, s["testo"], cod, larg - 60, 7, 50, 32)
    alto_t = len(rt) * int(st_ * 1.3) + 60
    alto = 170 + len(rn) * int(sn * 1.1) + 30 + alto_t + 60
    y = y1 - alto
    d.text((x0, y), etichetta, font=fe, fill=acc)
    y += 170
    y = scrivi(d, (x0, y), rn, fn, "white", 1.1) + 30
    d.rounded_rectangle((x0 - 10, y, x1, y + alto_t), 26, fill=(1, 25, 51, 200))
    d.rectangle((x0 - 10, y + 22, x0 - 2, y + alto_t - 22), fill=acc)
    scrivi(d, (x0 + 30, y + 30), rt, ft, "white", 1.3, ombra=False)
    if s.get("credito"):
        fc = font(cod, 26)
        d.text((x0, y + alto_t + 16), f"{FOTO.get(cod, 'Image')}: {s['credito']}", font=fc, fill=(255, 255, 255, 190))
    if n < tot:
        freccia(d, x1 - 30, y0 + 120 if social == "instagram" else y1 - 40, acc, 24)
    return im


def slide_finale(c, cod, foto, social, tot, cfg=None):
    w, h, *box = FORMATI[social]
    x0, y0, x1, y1 = box
    im = sfondo(foto, w, h, 99).filter(ImageFilter.GaussianBlur(18))
    d = ImageDraw.Draw(im, "RGBA")
    acc = accento(cod, cfg)
    larg = x1 - x0
    cx = (x0 + x1) // 2
    prof = os.path.join(RADICE, (comune.brand(cfg).get("foto_profilo") or "assets/profilo_{lingua}.png").format(lingua=cod))
    icona = prof if os.path.exists(prof) else editor_logo()
    y = y0 + (60 if social == "instagram" else 120)
    if icona:
        lg = Image.open(icona).convert("RGBA")
        lg.thumbnail((300, 300))
        mask = Image.new("L", lg.size)
        ImageDraw.Draw(mask).ellipse((0, 0, *lg.size), fill=255)
        tondo = Image.new("RGBA", lg.size)
        tondo.paste(lg, (0, 0), mask)
        d.ellipse((cx - lg.width // 2 - 8, y - 8, cx + lg.width // 2 + 8, y + lg.height + 8), fill=acc)
        im.paste(tondo, (cx - lg.width // 2, y), tondo)
        y += lg.height + 50
    d = ImageDraw.Draw(im, "RGBA")
    fh = font(cod, 46)
    hd = comune.brand(cfg).get("handle", "")
    d.text((cx - d.textlength(hd, font=fh) / 2, y), hd, font=fh, fill="white")
    y += 120
    fq, rq, sq = adatta(d, c.get("domanda", ""), cod, larg, 5, 70, 40)
    for r in rq:
        d.text((cx - d.textlength(r, font=fq) / 2 + 3, y + 3), r, font=fq, fill=(0, 0, 0, 170))
        d.text((cx - d.textlength(r, font=fq) / 2, y), r, font=fq, fill=acc)
        y += int(sq * 1.18)
    fs, rs, ss = adatta(d, SALVA.get(cod) or SALVA["en"], cod, larg - 80, 2, 40, 28)
    alto = len(rs) * int(ss * 1.3) + 50
    yb = max(y + 70, y1 - alto - 20)
    d.rounded_rectangle((x0, yb, x1, yb + alto), 34, outline=acc, width=5, fill=(1, 25, 51, 210))
    yy = yb + 25
    for r in rs:
        d.text((cx - d.textlength(r, font=fs) / 2, yy), r, font=fs, fill="white")
        yy += int(ss * 1.3)
    return im


def disegna(c, cod, foto, cartella, nome, cfg=None):
    """Tutte le slide di una lingua, per ogni social. foto: {'copertina': path, 0..4: path}.
    Ritorna {social: [percorsi jpg in ordine]}."""
    os.makedirs(cartella, exist_ok=True)
    tot = len(c["slide"]) + 2
    out = {}
    for social in FORMATI:
        pezzi = [slide_copertina(c, cod, foto.get("copertina"), social, tot, cfg)]
        pezzi += [slide_fatto(c, s, cod, foto.get(i), social, i + 2, tot, cfg) for i, s in enumerate(c["slide"])]
        pezzi.append(slide_finale(c, cod, foto.get("copertina"), social, tot, cfg))
        out[social] = []
        for i, im in enumerate(pezzi, 1):
            p = os.path.join(cartella, f"{nome}_{cod}_{social}_{i:02d}.jpg")
            im.save(p, quality=92)
            out[social].append(p)
    return out


# ---------- testi (Gemini) ----------
PROMPT = """You write an Instagram/TikTok CAROUSEL (swipe post) for a space channel. Topic: {titolo}.
Use exactly these {k} subjects, in this order: {voci}. Format of the video series: {formato}.
Rules:
- "titolo": cover title, 3-6 words, makes people swipe, NEVER reveals the answer or the #1 (no spoilers).
- "sottotitolo": one teasing line, max 10 words.
- "slide": one per subject, in order. "etichetta": "#5".."#1" if it is a countdown, else "". "nome": subject, max 4 words.
  "testo": 18-30 words, one striking REAL number (NASA/ESA/textbook values, never invented), a surprising twist.
  "query": 2-4 English words to find a real NASA photo of that subject.
- "query_copertina": 2-4 words for a striking NASA photo for the cover (not the #1 subject).
- "domanda": a question for the comments, max 12 words. "descrizione": 1-2 sentence caption. "hashtags": 6 hashtags.
Tone: {tono} Write like a human creator, not like an AI. {regole}
Reply JSON only: {{"titolo":"","sottotitolo":"","slide":[{{"etichetta":"","nome":"","testo":"","query":""}}],
"query_copertina":"","domanda":"","descrizione":"","hashtags":[]}}"""


def contenuto(chiave, voce, cfg=None):
    import scrittore
    b = comune.brand(cfg)
    voci = voce.get("voci") or []
    if voce.get("formato") == "scala":
        import scala
        cat = scala.catalogo()
        voci = [cat[k]["nome"]["en"] + f" (diameter about {cat[k]['km']:,} km)" for k in voci if k in cat]
    p = PROMPT.format(titolo=voce["titolo"], k=len(voci), voci="; ".join(voci), formato=voce.get("formato", "top5"),
                      tono=b.get("tono", ""), regole=comune.regole_prompt() if hasattr(comune, "regole_prompt") else "")
    for _ in range(3):
        c = scrittore.gemini(chiave, p, 0.6)
        if isinstance(c, dict) and len(c.get("slide") or []) == len(voci) and c.get("titolo"):
            return c
    raise RuntimeError("Gemini: carosello non valido")


def traduci(chiave, c, cfg=None):
    """{cod: contenuto} in tutte le lingue del canale; le query restano in inglese (servono per le foto)."""
    import scrittore
    L = comune.lingue(cfg or comune.carica(comune.CONFIG, {}))
    base = {"titolo": c["titolo"], "sottotitolo": c.get("sottotitolo", ""), "domanda": c.get("domanda", ""),
            "descrizione": c.get("descrizione", ""), "hashtags": c.get("hashtags") or [],
            "nomi": [s["nome"] for s in c["slide"]], "testi": [s["testo"] for s in c["slide"]]}
    t = scrittore.traduci(chiave, base, {k: v["nome"] for k, v in L.items() if k != "en"})
    t["en"] = base
    out = {}
    for cod in L:
        x = t.get(cod) or base
        out[cod] = {"titolo": x["titolo"], "sottotitolo": x["sottotitolo"], "domanda": x["domanda"],
                    "descrizione": x["descrizione"], "hashtags": x["hashtags"],
                    "slide": [dict(s, nome=x["nomi"][i], testo=x["testi"][i]) for i, s in enumerate(c["slide"])]}
    return out


def foto_nasa(c, cartella):
    """Una foto NASA (pubblico dominio) per la copertina e per ogni slide, mai la stessa due volte."""
    import fonti
    usati, foto, crediti = set(), {}, []
    for k, q in [("copertina", c.get("query_copertina") or c["slide"][0]["query"])] + \
                [(i, s.get("query") or s["nome"]) for i, s in enumerate(c["slide"])]:
        try:
            info = fonti.nasa_foto(q, usati)
            if not info:
                continue
            usati.add(info["id"])
            p = os.path.join(cartella, f"foto_{k}.jpg")
            fonti.scarica(info["alt"][0], p, 40)
            foto[k] = p
            crediti.append(info["fonte"])
            if k != "copertina":
                c["slide"][k]["credito"] = "NASA"
        except Exception as e:
            print("   foto", k, q, str(e)[:120])
    return foto, crediti


# ---------- produzione (workflow "Caroselli") ----------
def scegli_voci(cfg=None):
    """NUMERO (es. 12 o 39-41) o i prossimi soggetti della scaletta gia' fatti in video (contenuti che piacevano)
    e non ancora usati per un carosello."""
    import fatti
    num = os.environ.get("NUMERO", "").strip()
    if num:
        return fatti.prossime({}, 0, None, num)
    fatte = comune.carica(os.path.join(RADICE, "archivio.json"), {}).get("scaletta_fatte") or []
    gia = {x.get("scaletta") for x in carica_tutti().values()}
    voci = (comune.carica(fatti.SCALETTA, {}).get("video") or [])
    candidati = [v for v in voci if v["n"] in fatte and v["n"] not in gia and v.get("formato") != "ambient"] or \
                [v for v in voci if v["n"] not in gia]
    return candidati[:int(os.environ.get("QUANTI") or conf(cfg).get("al_giorno", 1))]


def carica_tutti():
    if not os.path.isdir(CARTELLA):
        return {}
    out = {}
    for f in sorted(os.listdir(CARTELLA)):
        if f.endswith(".json"):
            c = comune.carica(os.path.join(CARTELLA, f), None)
            if c and c.get("id"):
                out[c["id"]] = c
    return out


def url_pubblico(percorso, nome):
    """La slide online come asset della Release 'caroselli' (Buffer vuole un link pubblico all'immagine)."""
    import requests
    repo = os.environ.get("MEDIA_REPO") or os.environ["GITHUB_REPOSITORY"]
    token = os.environ.get("MEDIA_TOKEN") or os.environ["GITHUB_TOKEN"]
    h = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"}
    tag = "caroselli-" + dt.date.today().strftime("%Y%m")  # una al mese: max 1000 file per Release
    r = requests.get(f"https://api.github.com/repos/{repo}/releases/tags/{tag}", headers=h, timeout=60)
    if r.status_code == 404:
        r = requests.post(f"https://api.github.com/repos/{repo}/releases", headers=h, timeout=60,
                          json={"tag_name": tag, "name": tag, "body": "Slide dei caroselli"})
    r.raise_for_status()
    up = requests.post(f"https://uploads.github.com/repos/{repo}/releases/{r.json()['id']}/assets",
                       params={"name": nome}, data=open(percorso, "rb"), timeout=300,
                       headers={**h, "Content-Type": "image/jpeg"})
    up.raise_for_status()
    return up.json()["browser_download_url"]


def bottoni(cid):
    return [[{"text": "✅ Pubblica il carosello", "callback_data": f"cs:ok:{cid}"},
             {"text": "❌ Scarta", "callback_data": f"cs:no:{cid}"}]]


def invia_telegram(token, chat, car, slide_ig, cod):
    """Album con le slide Instagram di una lingua (la prima del canale di punta) + messaggio coi pulsanti."""
    import requests, telegram
    media, files = [], {}
    for i, p in enumerate(slide_ig[:10]):
        files[f"f{i}"] = open(p, "rb")
        media.append({"type": "photo", "media": f"attach://f{i}"})
    media[0]["caption"] = f"🖼 Carosello · {cod.upper()} · {car['lingue'][cod]['titolo']}"[:1000]
    telegram.rete(lambda: requests.post(f"https://api.telegram.org/bot{token}/sendMediaGroup", timeout=300,
                                        data={"chat_id": chat, "media": json.dumps(media), "disable_notification": "true"},
                                        files=files))
    testo = (f"🖼 Carosello «{car['titolo']}» ({len(slide_ig)} slide) in "
             + " ".join(l.upper() for l in car["lingue"]) + ".\nVa su Instagram e TikTok (foto), uno al giorno per lingua.")
    m = telegram.messaggio(token, chat, testo, bottoni=bottoni(car["id"]))
    return f"{chat}:{m['message_id']}"


def produci():
    cfg = comune.carica(comune.CONFIG, {})
    chiave = os.environ["GEMINI_API_KEY"]
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat = comune.carica(os.path.join(RADICE, "archivio.json"), {}).get("chat_id")
    solo = [x.strip() for x in os.environ.get("LINGUE", "").split(",") if x.strip()]
    os.makedirs(CARTELLA, exist_ok=True)
    for voce in scegli_voci(cfg):
        cid = comune.nuovo_gruppo()
        lavoro = os.path.join(RADICE, "output", "caroselli", cid)
        os.makedirs(lavoro, exist_ok=True)
        print(f"Carosello n{voce['n']:03d}: {voce['titolo']}")
        c = contenuto(chiave, voce, cfg)
        foto, crediti = foto_nasa(c, lavoro)
        tutte = traduci(chiave, c, cfg)
        if solo:
            tutte = {k: v for k, v in tutte.items() if k in solo}
        car = {"id": cid, "creato": dt.datetime.utcnow().isoformat(timespec="seconds"), "scaletta": voce["n"],
               "titolo": c["titolo"], "crediti": crediti, "lingue": {}}
        slide_ig = {}
        for cod, t in tutte.items():
            for i, s in enumerate(t["slide"]):
                s["credito"] = c["slide"][i].get("credito")
            files = disegna(t, cod, foto, os.path.join(RADICE, "output"), f"{cid}_n{voce['n']:03d}", cfg)
            slide_ig[cod] = files["instagram"]
            car["lingue"][cod] = {k: t[k] for k in ("titolo", "descrizione", "hashtags", "domanda")}
            if os.environ.get("GITHUB_TOKEN"):
                car["lingue"][cod].update({s: [url_pubblico(p, os.path.basename(p)) for p in ps] for s, ps in files.items()})
        comune.salva(os.path.join(CARTELLA, cid + ".json"), car)
        if token and chat:
            import ammiraglia
            prima = ammiraglia.ordina_lingue(car["lingue"])[0]
            try:
                car["msg"] = invia_telegram(token, chat, car, slide_ig[prima], prima)
                comune.salva(os.path.join(CARTELLA, cid + ".json"), car)
            except Exception as e:
                print("   Telegram:", str(e)[:200])


# ---------- pubblicazione (dentro il Pubblicatore) ----------
def bottone(token, st, q, chi=""):
    """✅/❌ dell'album su Telegram. Stato in pubblica.json -> caroselli: {id: {ok, da, fatti: {lingua: esito}}}."""
    import telegram
    _, azione, cid = (q.get("data") or "::").split(":", 2)
    s = st.setdefault("caroselli", {}).setdefault(cid, {"fatti": {}})
    s["ok"], s["da"] = azione == "ok", chi
    try:
        telegram._chiama(token, "answerCallbackQuery", callback_query_id=q["id"],
                         text="✅ In programma" if azione == "ok" else "❌ Scartato")
        m = q["message"]
        telegram._chiama(token, "editMessageText", chat_id=m["chat"]["id"], message_id=m["message_id"],
                         text=(m.get("text") or "") + ("\n✅ In programma" if azione == "ok" else "\n❌ Scartato")
                         + (f" · da {chi}" if chi else ""))
    except Exception as e:
        print("   carosello bottone:", e)


def orario_ok(lingua, adesso, cfg):
    ore = (conf(cfg).get("ore_utc") or {}).get(lingua) or conf(cfg).get("ora_utc", 14)
    return adesso.hour >= int(ore)


def giro(st, cfg_pub, adesso=None, cfg=None):
    """Pubblica i caroselli approvati: al massimo uno al giorno per lingua, dopo l'ora di config caroselli.ora_utc.
    Con caroselli.auto = true esce anche senza ✅ dopo 'attesa_ore' (il ❌ lo ferma). Ritorna gli esiti."""
    import buffer, pubblica, testi_post
    cfg = comune.carica(comune.CONFIG, {}) if cfg is None else cfg
    if not conf(cfg).get("attivo", True):
        return []
    adesso = adesso or dt.datetime.now(dt.timezone.utc)
    oggi = adesso.strftime("%Y-%m-%d")
    stato = st.setdefault("caroselli", {})
    usciti = {(l, e.get("data", "")[:10]) for s in stato.values() for l, e in (s.get("fatti") or {}).items()}
    esiti = []
    for cid, car in sorted(carica_tutti().items()):
        s = stato.setdefault(cid, {"fatti": {}})
        if s.get("ok") is False:
            continue
        creato = dt.datetime.fromisoformat(car["creato"]).replace(tzinfo=dt.timezone.utc)
        auto = conf(cfg).get("auto") and adesso - creato >= dt.timedelta(hours=conf(cfg).get("attesa_ore", 6))
        if not s.get("ok") and not auto:
            continue
        for lingua, v in car["lingue"].items():
            if lingua in s["fatti"] or (lingua, oggi) in usciti or not orario_ok(lingua, adesso, cfg):
                continue
            if not v.get("instagram"):
                continue
            credito = "📸 Images: NASA (public domain)" + "".join("\n" + c.split(": ", 1)[-1] for c in car.get("crediti", [])[:7]) \
                      + "\nNASA does not endorse this channel."
            tags = " ".join(v.get("hashtags") or [])
            buffer.CHIAVE = buffer.chiave_lingua(lingua)
            r = []
            for servizio in conf(cfg).get("piattaforme", ["instagram", "tiktok"]):
                titolo, testo = testi_post.per_piattaforma(servizio, v["titolo"], v.get("descrizione", ""), tags, credito, lingua)
                try:
                    r += buffer.pubblica_carosello(v.get(servizio) or v["instagram"], titolo, testo, [servizio],
                                                   pubblica.canali_lingua(lingua, cfg_pub))
                except Exception as e:
                    r.append({"servizio": servizio, "ok": False, "errore": str(e)[:300]})
            s["fatti"][lingua] = {"data": adesso.isoformat(), "esiti": r}
            usciti.add((lingua, oggi))
            esiti.append((cid, lingua, r))
            print(f"Carosello {lingua.upper()} · {v['titolo'][:50]}: " + ", ".join(
                f"{e['servizio']} {'ok' if e.get('ok') else 'ERRORE ' + str(e.get('errore'))[:120]}" for e in r))
    return esiti


ESEMPIO = {"titolo": "5 stars that make the Sun look tiny", "sottotitolo": "Number 1 is so big light needs hours to cross it",
           "domanda": "Which one blew your mind the most?",
           "slide": [{"etichetta": f"#{5 - i}", "nome": n, "testo": t} for i, (n, t) in enumerate([
               ("Sirius", "The brightest star in our night sky is twice as wide as the Sun and burns 25 times brighter."),
               ("Rigel", "About 78 times wider than the Sun and 120,000 times brighter, 860 light-years away."),
               ("Antares", "Put it where the Sun is and its surface would reach past the orbit of Mars."),
               ("Betelgeuse", "Roughly 750 times the Sun's width: it could explode as a supernova any time in 100,000 years."),
               ("UY Scuti", "About 1,700 times wider than the Sun. Light would need 7 hours to go around it."),
           ])]}


def anteprima(lingue=("en", "hi")):
    """python src/caroselli.py anteprima -> slide di prova (sfondo stellato, niente rete) in anteprima/caroselli/."""
    out = os.path.join(RADICE, "anteprima", "caroselli")
    tutte = []
    for cod in lingue:
        tutte += [p for ps in disegna(ESEMPIO, cod, {}, out, "esempio").values() for p in ps]
    for social in FORMATI:  # un foglio unico per social, per guardarle tutte insieme
        ps = [p for p in tutte if f"_en_{social}_" in p]
        ims = [Image.open(p) for p in ps]
        w, h = ims[0].size
        s = 360 / w
        foglio = Image.new("RGB", (int(w * s) * len(ims) + 10 * (len(ims) - 1), int(h * s)), "white")
        for i, im in enumerate(ims):
            foglio.paste(im.resize((int(w * s), int(h * s))), (i * (int(w * s) + 10), 0))
        foglio.save(os.path.join(out, f"foglio_{social}.jpg"), quality=88)
    print("Anteprime in", out)


if __name__ == "__main__":
    anteprima() if sys.argv[1:2] == ["anteprima"] else produci()
