# ==== AGENT PUBBLICATORE + PROGRAMMATORE + REPORT ====
# Ogni 15 min: legge Telegram (solo dalla chat del proprietario: link -> coda, ✅ -> programma il gruppo in TUTTE
# le sue lingue, ognuna nel prossimo orario migliore del suo pubblico), programma da solo i gruppi auto-approvati,
# pubblica quelli scaduti via Buffer (canali per lingua) o Upload-Post, alle 20 UTC manda il report del giorno.
import datetime as dt, json, os, re, sys, tempfile
from zoneinfo import ZoneInfo
import requests

sys.path.insert(0, os.path.dirname(__file__))
import carosello, comune
from telegram import rete  # riprova se la rete chiude la connessione
from comune import CONFIG, RADICE, carica, salva

STATO = os.path.join(RADICE, "pubblica.json")
TG = "https://api.telegram.org/bot{t}/{m}"
URL_RE = re.compile(r"https?://\S+")
YT_RE = re.compile(r"(?:shorts/|watch\?v=|youtu\.be/|\"video_id\"\s*:\s*\")([\w-]{11})")
ORARI = {  # fasce di massimo traffico serale/pausa pranzo per ogni pubblico
    "en": {"tz": "America/New_York", "ore": ["12:15", "17:30", "20:30"]},
    "it": {"tz": "Europe/Rome", "ore": ["13:15", "18:30", "21:15"]},
    "es": {"tz": "America/Mexico_City", "ore": ["13:30", "19:00", "21:30"]},
    "hi": {"tz": "Asia/Kolkata", "ore": ["13:00", "19:30", "21:45"]},
    "pcm": {"tz": "Africa/Lagos", "ore": ["13:00", "19:00", "21:00"]},
}


def tg(token, metodo, **dati):
    if metodo == "answerCallbackQuery":  # Telegram la accetta solo per pochi minuti: se e' tardi, pazienza
        try:
            return _tg(token, metodo, **dati)
        except Exception as e:
            print("   Telegram: conferma del pulsante scaduta, continuo", e)
            return None
    return _tg(token, metodo, **dati)


def _tg(token, metodo, **dati):
    j = rete(lambda: requests.post(TG.format(t=token, m=metodo), json=dati, timeout=60)).json()
    if not j.get("ok") and "message is not modified" in str(j.get("description")):
        return {}  # gli stessi bottoni di prima: niente da cambiare, non e' un errore
    if not j.get("ok"):
        raise RuntimeError(f"Telegram {metodo}: {j.get('description')}")
    return j["result"]


def leggi_didascalia(cap):
    """titolo / descrizione / hashtag / riga '🔥 ... · LINGUA · Credit: canale'."""
    righe = [r for r in cap.split("\n") if r.strip() and not URL_RE.fullmatch(r.strip())]
    tags = " ".join(r for r in righe[1:] if r.startswith("#"))
    fuoco = next((r for r in righe if r.startswith("🔥")), "")
    pezzi = [x.strip() for x in fuoco.split("·")]
    lingua = next((x.lower() for x in pezzi if x.lower() in ORARI), "en")
    canale = fuoco.split("Credit:")[-1].strip() if "Credit:" in fuoco else ""
    desc = " ".join(r for r in righe[1:] if not r.startswith(("#", "🔥")))
    return righe[0], desc, tags, canale, lingua


GIORNI = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]


def ore_del_giorno(o, giorno, imparate=None):
    """Planning (Fra 13/12): orari di quella lingua per quel giorno. config orari.<lingua>:
    - "ore": orari di base (ora locale del pubblico);
    - "fasi": [{"dal": "AAAA-MM-GG", "ore": [...]}] -> da quella data valgono quelle (es. canale nuovo: 1 al giorno, poi 3);
    - "giorni": {"sab": [...], "dom": [...]} -> quel giorno della settimana orari diversi (weekend: picco al mattino),
      anche dentro una fase;
    - imparate: orari migliori letti dalle views (statistiche.orari_migliori), sostituiscono quelli di base, non il weekend."""
    ore, giorni = list(o.get("ore") or []), o.get("giorni") or {}
    for f in sorted(o.get("fasi") or [], key=lambda f: f.get("dal", "")):
        if f.get("dal", "9") <= giorno.isoformat():
            ore, giorni = list(f.get("ore") or ore), f.get("giorni") or giorni
    giorno_sett = giorni.get(GIORNI[giorno.weekday()])
    if giorno_sett:
        return sorted(giorno_sett)
    if imparate:
        usate = {h[:2] for h in imparate}
        ore = sorted((list(imparate) + [h for h in ore if h[:2] not in usate])[:len(ore)])
    return ore


def ore_imparate(lingua, o):
    """Orari che le views hanno premiato per quella lingua (statistiche.json -> orari_migliori), se orari.<lingua>.impara."""
    if not o.get("impara", True):
        return None
    try:
        stat = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "statistiche.json")))
        return (stat.get("orari_migliori") or {}).get(lingua) or None
    except Exception:
        return None


def prossimo_slot(lingua, occupati, cfg, dopo=None):
    """Prossimo orario di punta libero di quella lingua. dopo: mai prima di questo istante (canale di punta)."""
    if cfg.get("prova"):  # prova: pubblica al prossimo giro (entro 15 min), non aspetta l'orario di punta
        t = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=1)
        return t, f"{lingua}|prova|{t.isoformat()}"
    o = (cfg.get("orari") or {}).get(lingua) or ORARI.get(lingua) or ORARI["en"]
    tz = ZoneInfo(o["tz"])
    ora = dt.datetime.now(tz)
    imparate = ore_imparate(lingua, o)
    for d in range(60):
        g = (ora + dt.timedelta(days=d)).date()
        for hm in ore_del_giorno(o, g, imparate):
            h, m = map(int, hm.split(":"))
            t = dt.datetime(g.year, g.month, g.day, h, m, tzinfo=tz)
            k = f"{lingua}|{t.astimezone(dt.timezone.utc).isoformat()}"
            if t > ora + dt.timedelta(minutes=10) and k not in occupati and (dopo is None or t >= dopo):
                return t, k
    raise RuntimeError("nessun orario libero nei prossimi 60 giorni")


def ore_instagram(lingua, giorno, cfg):
    """Fra 22/12 (piano Instagram): le ore ("HH", ora del pubblico) in cui un video di quella lingua va ANCHE su
    Instagram (config pubblica.ritmo_instagram: fasi con dal/al, poi 'dopo'). None = ogni orario (lingua non elencata)."""
    r = cfg.get("ritmo_instagram") or {}
    g = giorno.isoformat()
    fase = next((f for f in r.get("fasi") or [] if f.get("dal", "") <= g <= f.get("al", "9999")), None)
    if fase is None:
        if g < min((f.get("dal", "9999") for f in r.get("fasi") or []), default="0000"):
            return None  # il ritmo non e' ancora cominciato
        fase = r.get("dopo") or {}
    if giorno.weekday() >= 5 and "weekend" in fase:  # sabato e domenica hanno orari loro (config pubblica.orari)
        return (fase["weekend"] or {}).get(lingua)
    return (fase.get("ore") or {}).get(lingua)


def servizi_post(p, cfg):
    """I social di un post in programma: quelli del post ('solo': recupero, spinta) o tutti; Instagram solo nelle
    ore del ritmo Instagram di quella lingua (meno Reel ma nelle ore migliori, test 4 contro 2 al giorno)."""
    servizi = list(p.get("solo") or cfg.get("piattaforme", ["tiktok", "instagram", "youtube"]))
    if "instagram" in servizi and p.get("quando") and not p.get("solo"):
        o = (cfg.get("orari") or {}).get(p.get("lingua")) or ORARI.get(p.get("lingua")) or ORARI["en"]
        t = dt.datetime.fromisoformat(p["quando"]).astimezone(ZoneInfo(o["tz"]))
        ore = ore_instagram(p.get("lingua"), t.date(), cfg)
        if ore is not None and f"{t:%H}" not in ore:
            servizi.remove("instagram")
    return servizi


def url_pubblico(percorso, nome):
    """Mette il video online come asset di una Release GitHub (repo pubblico) e ritorna il link diretto."""
    repo = os.environ.get("MEDIA_REPO") or os.environ["GITHUB_REPOSITORY"]
    token = os.environ.get("MEDIA_TOKEN") or os.environ["GITHUB_TOKEN"]
    h = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json"}
    tag = "clip-" + dt.date.today().strftime("%Gw%V")  # una a settimana: un file per social, max 1000 per Release
    r = requests.get(f"https://api.github.com/repos/{repo}/releases/tags/{tag}", headers=h, timeout=60)
    if r.status_code == 404:
        r = requests.post(f"https://api.github.com/repos/{repo}/releases", headers=h, timeout=60,
                          json={"tag_name": tag, "name": tag, "body": "Clip pubblicate"})
    r.raise_for_status()
    up = requests.post(f"https://uploads.github.com/repos/{repo}/releases/{r.json()['id']}/assets",
                       params={"name": nome}, data=open(percorso, "rb"), timeout=600,
                       headers={**h, "Content-Type": "video/mp4"})
    up.raise_for_status()
    return up.json()["browser_download_url"]


def canali_lingua(lingua, cfg):
    """Buffer: id dei canali di quella lingua (config pubblica.canali). None = tutti (solo se la mappa e' vuota).
    Se la lingua ha un suo account Buffer (secret BUFFER_API_KEY_IT ecc.) valgono tutti i canali di quell'account."""
    import buffer
    if buffer.chiave_lingua(lingua):
        return (cfg.get("canali") or {}).get(lingua) or None
    mappa = {k: v for k, v in (cfg.get("canali") or {}).items() if v}
    if not mappa:
        return None if lingua == "en" else []
    return mappa.get(lingua, [])


def ha_destinazione(lingua, cfg):
    if cfg.get("servizio", "buffer") == "buffer":
        import buffer, diretto
        if diretto.attivi(lingua, cfg):
            return True
        return bool(buffer.chiave_lingua(lingua)) or canali_lingua(lingua, cfg) != []
    return bool((cfg.get("profili") or {}).get(lingua) or (lingua == "en" and os.environ.get("UPLOAD_POST_USER")))


def testo_post(titolo, desc, tags, credito):
    return f"{titolo}\n\n{desc}\n\n{tags}" + (f"\n\n{credito}" if credito else "")


def _attesa(e):
    return {"attesa": e.attesa} if getattr(e, "attesa", None) else {}


def pubblica_buffer(percorso, titolo, desc, tags, canale, lingua, cfg, lungo=None, per_social=None, vede=""):
    """lungo: versione da oltre 60 s, solo per TikTok (paga solo da 1 minuto); gli altri canali hanno la corta."""
    import buffer
    credito = canale if "\n" in canale or canale.startswith("🎥") else (f"Credit: {canale}" if canale else "")
    prova = cfg.get("prova")  # modalita' prova: solo YouTube, video privato, nessun effetto sull'algoritmo
    servizi = ["youtube"] if prova else cfg.get("piattaforme", ["tiktok", "instagram", "youtube"])
    esiti = []
    import testi_post
    invito = comune.brand().get("invito_instagram")
    testi = lambda srv: testi_post.tutti(srv, titolo, desc, tags, credito, lingua, invito, vede)  # testo su misura per social
    import diretto  # social senza Buffer (config pubblica.diretto + secret del canale): src/diretto.py
    for srv in diretto.attivi(lingua, cfg, servizi):
        if srv == "tiktok" and lungo:
            f_srv = lungo  # TikTok paga da 1 minuto: anche diretto esce la versione lunga
        else:
            f_srv = (per_social or {}).get(srv, percorso)
        t_titolo, t_testo = testi([srv])[srv]
        esiti.append(diretto.pubblica(srv, f_srv, t_titolo, t_testo, tags.split(), lingua, bool(prova), cfg))
        servizi = [s for s in servizi if s != srv]
    tiktok_lungo = bool(lungo) and "tiktok" in servizi
    if tiktok_lungo:
        servizi = [s for s in servizi if s != "tiktok"]
    file_social = {}  # stesso file = un solo caricamento; con la copertina di ogni social sono file diversi
    for srv in servizi:
        file_social.setdefault((per_social or {}).get(srv, percorso), []).append(srv)
    for f_video, srvs in file_social.items():
        url = url_pubblico(f_video, f"{dt.datetime.now():%Y%m%d%H%M%S}_{lingua}_{'-'.join(srvs)}.mp4")
        buffer.CHIAVE = buffer.chiave_lingua(lingua)  # account Buffer della lingua (se c'e'), altrimenti quello principale
        try:
            esiti += buffer.pubblica(url, titolo, testi(srvs), srvs,
                                     canali_lingua(lingua, cfg), "private" if prova else "public")
        except RuntimeError as e:
            if "nessun canale" not in str(e):  # social non collegato per questa lingua: si salta e basta
                esiti += [{"servizio": x, "ok": False, "errore": str(e)[:500], **_attesa(e)} for x in srvs]
    if tiktok_lungo:
        url = url_pubblico(lungo, f"{dt.datetime.now():%Y%m%d%H%M%S}_{lingua}_tiktok.mp4")
        buffer.CHIAVE = buffer.chiave_lingua(lingua)
        try:
            esiti += buffer.pubblica(url, titolo, testi(["tiktok"]), ["tiktok"],
                                     canali_lingua(lingua, cfg), "private" if prova else "public")
        except Exception as e:  # es. nessun TikTok per questa lingua: gli altri canali restano pubblicati
            esiti.append({"servizio": "tiktok", "ok": False, "errore": str(e)[:500], **_attesa(e)})
    if not esiti:
        raise RuntimeError("nessun canale Buffer collegato")
    falliti = [f"{e['servizio']}: {e['errore']}" for e in esiti if not e["ok"]]
    if falliti and len(falliti) == len(esiti):
        attese = [e["attesa"] for e in esiti if e.get("attesa")]
        if attese:
            raise buffer.LimiteBuffer("Buffer: " + " | ".join(falliti), max(attese))
        raise RuntimeError("Buffer: " + " | ".join(falliti))
    return json.dumps(esiti)


def pubblica(percorso, titolo, desc, tags, canale, lingua, cfg, lungo=None, per_social=None, vede=""):
    if not comune.lingua_ok(f"{titolo} {desc}", lingua):  # Fra 17/12: mai un post nella lingua sbagliata
        raise RuntimeError(f"testo non in {lingua.upper()}: non pubblico (titolo: {titolo[:60]})")
    if cfg.get("servizio", "buffer") == "buffer":
        return pubblica_buffer(percorso, titolo, desc, tags, canale, lingua, cfg, lungo, per_social, vede)
    return pubblica_uploadpost(percorso, titolo, desc, tags, canale, lingua, cfg)


def pubblica_uploadpost(percorso, titolo, desc, tags, canale, lingua, cfg):
    """Upload-Post: un profilo per lingua (config pubblica.profili), altrimenti UPLOAD_POST_USER."""
    chiave = os.environ.get("UPLOAD_POST_API_KEY")
    utente = (cfg.get("profili") or {}).get(lingua) or os.environ.get("UPLOAD_POST_USER")
    if not (chiave and utente):
        raise RuntimeError("mancano i secret UPLOAD_POST_API_KEY / UPLOAD_POST_USER")
    dati = [("user", utente), ("title", f"{titolo} {tags}"[:100]),
            ("description", testo_post(titolo, desc, tags, canale if canale.startswith("🎥") else (f"Credit: {canale}" if canale else "")))]
    dati += [("platform[]", p) for p in cfg.get("piattaforme", ["tiktok", "instagram", "youtube"])]
    with open(percorso, "rb") as f:
        r = requests.post("https://api.upload-post.com/api/upload", headers={"Authorization": "Apikey " + chiave},
                          data=dati, files={"video": f}, timeout=900)
    if r.status_code >= 300:
        raise RuntimeError(f"Upload-Post HTTP {r.status_code}: {r.text[:300]}")
    return r.text


def scarica_video(token, file_id, g=None, lingua=None, tiktok=False, breve=False):
    """Il video da Telegram; se Telegram non lo da' (i bot scaricano solo fino a 20 MB: versioni lunghe TikTok,
    video lunghi) lo stesso file dalla Release 'anteprime', dove lo mette chi produce."""
    try:
        return scarica_da_tg(token, file_id)
    except Exception as e:
        nome = nome_copertina(g, lingua, tiktok=tiktok, nomi=nomi_anteprime(), breve=breve) if g and lingua else None
        if not nome:
            raise
        repo = os.environ.get("GITHUB_REPOSITORY", "")
        print(f"   Telegram non da' il video ({str(e)[:80]}): lo prendo dalla Release, {nome.replace('.jpg', '.mp4')}")
        dest = tempfile.mktemp(suffix=".mp4")
        with requests.get(f"https://github.com/{repo}/releases/download/anteprime/{nome.replace('.jpg', '.mp4')}",
                          stream=True, timeout=300) as r:
            r.raise_for_status()
            with open(dest, "wb") as f:
                for b in r.iter_content(1 << 20):
                    f.write(b)
        return dest


def scarica_da_tg(token, file_id):
    path = tg(token, "getFile", file_id=file_id)["file_path"]
    dest = tempfile.mktemp(suffix=".mp4")
    with requests.get(f"https://api.telegram.org/file/bot{token}/{path}", stream=True, timeout=300) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for b in r.iter_content(1 << 20):
                f.write(b)
    return dest


_ASSET_ANTEPRIME = None


def nome_copertina(g, lingua, tiktok=False, nomi=None, breve=False):
    """Nome della copertina (.jpg nella Release 'anteprime') del video di quella lingua. I gruppi nuovi lo hanno
    salvato; per i vecchi si cerca per numero della scaletta (e Modifica), preferendo il giorno in cui e' stato creato."""
    v = (g.get("versioni") or {}).get(lingua) or {}
    nome = v.get("copertina")
    if not nome and g.get("scaletta"):
        coda = f"_n{int(g['scaletta']):03d}" + (f"_m{g['modifica']}" if g.get("modifica") else "") + f"_{lingua}.jpg"
        trovati = sorted(n for n in (nomi or []) if n.endswith(coda) and n[:10] <= (g.get("creato") or "9")[:10])
        nome = trovati[-1] if trovati else None
    if nome and tiktok:
        nome = nome.replace(".jpg", "_tiktok.jpg")
    elif nome and breve:  # versione corta del canale di punta (fatti.py: <video>_breve.mp4 e le sue copertine)
        nome = nome.replace(".jpg", "_breve.jpg")
    return nome


def scarica_copertina(nome):
    """La copertina dalla Release 'anteprime' (repo pubblico). None se non c'e' piu'."""
    if not nome:
        return None
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    r = requests.get(f"https://github.com/{repo}/releases/download/anteprime/{nome}", timeout=120)
    if r.status_code != 200 or len(r.content) < 1000:
        return None
    dest = tempfile.mktemp(suffix=".jpg")
    with open(dest, "wb") as f:
        f.write(r.content)
    return dest


def nomi_anteprime():
    """Nomi dei file nella Release 'anteprime' (una volta per giro)."""
    global _ASSET_ANTEPRIME
    if _ASSET_ANTEPRIME is None:
        _ASSET_ANTEPRIME = []
        try:
            repo = os.environ["GITHUB_REPOSITORY"]
            h = {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Accept": "application/vnd.github+json"}
            rel = requests.get(f"https://api.github.com/repos/{repo}/releases/tags/anteprime", headers=h, timeout=60).json()
            for p in range(1, 12):
                pag = requests.get(f"https://api.github.com/repos/{repo}/releases/{rel['id']}/assets",
                                   params={"per_page": 100, "page": p}, headers=h, timeout=60).json()
                _ASSET_ANTEPRIME += [a["name"] for a in pag]
                if len(pag) < 100:
                    break
        except Exception as e:
            print("   anteprime non lette:", e)
    return _ASSET_ANTEPRIME


FOTOGRAMMI_COPERTINA = 2  # la copertina come primi fotogrammi (~0,07 s): le app la usano come anteprima del video


def copertina_per(g, lingua, video, cfg, tiktok=False, nomi=None, piattaforma="instagram", breve=False):
    """Copertina da mettere in testa al video, una per social (Fra 12/12: impaginata per come quel social la mostra,
    src/copertina.PIATTAFORME). Instagram dei video nuovi: quella della Release (fatta dalla clip pulita). TikTok,
    YouTube e i video creati prima di pubblica.copertine_centrate_dal: la rifaccio adesso dal video stesso.
    Se qualcosa va storto uso quella della Release."""
    dal = cfg.get("copertine_centrate_dal")
    vecchio = bool(dal and (g.get("creato") or "")[:16] < dal)
    if piattaforma != "instagram" and not vecchio:  # video nuovi: quella del social fatta dalla clip pulita (fatti.py)
        nome = nome_copertina(g, lingua, tiktok=tiktok, nomi=nomi, breve=breve)
        pronta = scarica_copertina(nome.replace(".jpg", f"_cop_{piattaforma}.jpg")) if nome else None
        if pronta:
            return pronta
    if piattaforma != "instagram" or vecchio:
        try:
            import copertina, editor
            titolo = ((g.get("versioni") or {}).get(lingua) or {}).get("titolo") or g.get("titolo", "")
            out = video.replace(".mp4", f"_cop_{piattaforma}.jpg")
            prima, editor.LINGUA = editor.LINGUA, lingua
            try:
                copertina.crea(video, titolo, out, (g.get("variante") or {}).get("palette"),
                               cartella=tempfile.mkdtemp(), pulita=False, piattaforma=piattaforma)
            finally:
                editor.LINGUA = prima
            if os.path.exists(out) and os.path.getsize(out) > 1000:
                return out
        except Exception as e:
            print("   copertina non rifatta, uso quella vecchia:", str(e)[:160])
    return scarica_copertina(nome_copertina(g, lingua, tiktok=tiktok, nomi=nomi, breve=breve))


def fotogrammi_copertina(srv, cfg):
    """Fra 17/12: su YouTube la copertina resta ~0,5 s (config pubblica.secondi_copertina_youtube): gli Shorts senza
    Programma Partner fanno solo scegliere un fotogramma, e cosi' YouTube la propone piu' spesso. Altrove 2 fotogrammi."""
    if srv == "youtube":
        return max(FOTOGRAMMI_COPERTINA, round(float(cfg.get("secondi_copertina_youtube", 0.5)) * 30))
    return FOTOGRAMMI_COPERTINA


def con_copertina(video, jpg, fotogrammi=FOTOGRAMMI_COPERTINA):
    """Mette la copertina come primi fotogrammi del video (YouTube, Instagram e TikTok prendono il primo fotogramma;
    Buffer non ha un campo per la copertina, solo thumbnailOffset). Se qualcosa va storto resta il video com'e'."""
    if not jpg:
        return video
    import subprocess
    out = tempfile.mktemp(suffix="_cop.mp4", dir=os.path.dirname(video) or None)  # uno per social
    durata = fotogrammi / 30
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-t", f"{durata:.4f}", "-i", jpg,
           "-i", video, "-f", "lavfi", "-t", f"{durata:.4f}", "-i", "anullsrc=r=44100:cl=stereo", "-filter_complex",
           "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30,format=yuv420p[c];"
           "[1:v]scale=1080:1920,setsar=1,fps=30,format=yuv420p[v];[1:a]aresample=44100,"
           "aformat=channel_layouts=stereo[a];[c][2:a][v][a]concat=n=2:v=1:a=1[ov][oa]",
           "-map", "[ov]", "-map", "[oa]", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out]
    try:
        subprocess.run(cmd, check=True, timeout=600)
        return out
    except Exception as e:
        print("   copertina non messa:", e)
        return video


def segna(token, chat, msg_id, testo):
    try:
        tg(token, "editMessageReplyMarkup", chat_id=chat, message_id=msg_id,
           reply_markup={"inline_keyboard": [[{"text": testo, "callback_data": "fatto"}]]})
    except Exception as e:
        print("   segna:", e)


def segna_gruppo(token, g, testo):
    """Aggiorna i bottoni del gruppo per TUTTI i membri (cosi' nessuno approva due volte); restano 👍/👎."""
    for chiave in (g.get("msg_tutti") or [g.get("msg_bottoni")]) if g else []:
        if not chiave:
            continue
        c, m = chiave.split(":")
        try:
            tg(token, "editMessageReplyMarkup", chat_id=c, message_id=m, reply_markup={"inline_keyboard": [
                [{"text": testo, "callback_data": "fatto"}],
                [{"text": "👍", "callback_data": f"su:{g['id']}"}, {"text": "👎", "callback_data": f"giu:{g['id']}"}]]})
        except Exception as e:
            print("   segna:", e)


def riga_voti(st, gid, membri):
    """'👍 Jaja · 👎 Fra' e, se il video piace a tutti i membri, il segnale che e' pronto (basta un ✅)."""
    voti = {f.get("chat") or f["chi"]: f for f in st["feedback"] if f.get("gruppo") == gid and f.get("voto")}
    if not voti:
        return None
    testo = " · ".join(f"{'👍' if f['voto'] == 'su' else '👎'} {f['chi']}" for f in voti.values())
    if len(membri) > 1 and all((voti.get(c) or {}).get("voto") == "su" for c in membri):
        testo = "💚 Piace a tutti e due: basta un ✅ per pubblicarla"
    return testo


def aggiorna_voti(token, st, g, membri):
    """Mostra a tutti i membri come e' stato votato il video; i bottoni ✅/❌ restano finche' nessuno decide."""
    if not g or g["id"] in st["gruppi_fatti"]:
        return
    riga = riga_voti(st, g["id"], membri)
    if not riga:
        return
    import telegram
    fermato = any(f.get("gruppo") == g["id"] and f.get("voto") == "giu" for f in st["feedback"])
    tastiera = (telegram.bottoni_voto(g["id"]) if g.get("auto") and not fermato else telegram.bottoni_gruppo(g["id"], list(g["versioni"])))
    tastiera = [[{"text": riga, "callback_data": "fatto"}]] + tastiera
    for chiave in g.get("msg_tutti") or [g.get("msg_bottoni")]:
        if chiave:
            c, m = chiave.split(":")
            try:
                tg(token, "editMessageReplyMarkup", chat_id=c, message_id=m, reply_markup={"inline_keyboard": tastiera})
            except Exception as e:
                print("   voti:", e)


def in_sospeso(st, tutti, solo_look=True):
    """Video prodotti, mai approvati ne' scartati, dal piu' recente (solo_look: solo quelli con la grafica di oggi)."""
    return [g for gid, g in sorted(tutti.items(), reverse=True)
            if gid not in st["gruppi_fatti"] and gid not in st["in_attesa"]
            and any(v.get("file_id") for v in g.get("versioni", {}).values()) and (not solo_look or comune.look_ok(g))]


def classifica(st, tutti, membri):
    """Video in sospeso ordinati dai vostri voti: prima quelli che piacciono a tutti, poi per 👍 meno 👎.
    Esclusi quelli con almeno un 👎 o mai votati."""
    out = []
    for g in in_sospeso(st, tutti):
        voti = {f.get("chat") or f["chi"]: f["voto"] for f in st["feedback"] if f.get("gruppo") == g["id"] and f.get("voto")}
        su, giu = list(voti.values()).count("su"), list(voti.values()).count("giu")
        if su and not giu:
            out.append((all(voti.get(c) == "su" for c in membri), su, g["id"], g))
    return [g for *_, g in sorted(out, key=lambda x: x[:3], reverse=True)]


def mai_votati(st, tutti):
    """Video in sospeso che nessuno ha ancora votato: prima quelli col punteggio del revisore piu' alto, poi i recenti."""
    votati = {f.get("gruppo") for f in st["feedback"] if f.get("voto")}
    lista = [g for g in in_sospeso(st, tutti) if g["id"] not in votati]
    return sorted(lista, key=lambda g: -((g.get("revisione") or {}).get("punteggio") or 0))  # sort stabile


def auto_pronto(g, st, adesso):
    """Un video auto-approvato va in programma solo dopo la finestra di veto (revisore.attesa_ore dall'arrivo su
    Telegram) e solo se nessuno ha messo 👎: un vostro 👎 lo ferma e torna ad aspettare il ✅."""
    if any(f.get("gruppo") == g["id"] and f.get("voto") == "giu" for f in st["feedback"]):
        return False
    if not comune.look_ok(g):  # grafica vecchia: non esce da sola, va rifatto
        return False
    rev = g.get("revisione") or {}
    if not rev.get("auto"):
        return True  # auto-approvati alla vecchia maniera (auto_pubblica_sopra del clipper): come prima
    ore = float(((carica(CONFIG, {}).get("revisore") or {}).get("attesa_ore")) or 0)
    try:
        arrivo = dt.datetime.fromisoformat(rev.get("data") or g.get("creato"))
    except (TypeError, ValueError):
        return True
    if arrivo.tzinfo is None:
        arrivo = arrivo.replace(tzinfo=dt.timezone.utc)
    return adesso >= arrivo + dt.timedelta(hours=ore)


def ordine_vota(st, tutti, membri):
    """Ordine dell'unico carosello /vota (Fra 14/12: Vota, Revisiona e Proponi erano la stessa cosa): prima i video
    con soli 👍 (💚 in cima), poi i mai votati (punteggio del revisore piu' alto prima), poi tutti gli altri da decidere."""
    ordine = [g["id"] for g in classifica(st, tutti, membri) + mai_votati(st, tutti)]
    ordine += [g["id"] for g in in_sospeso(st, tutti) if g["id"] not in ordine]
    return list(dict.fromkeys(ordine))


def vota(token, st, chat, tutti, membri, titolo="🗳 Video da decidere"):
    """/vota (e i vecchi /revisiona, /proponi): tutti i video non pubblicati ne' scartati nel carosello, uno alla volta,
    nell'ordine di ordine_vota. 👍/👎 = voto, ✅ = pubblica, ⚙️ = modifiche."""
    gids = ordine_vota(st, tutti, membri)
    su = len(classifica(st, tutti, membri))
    testo = f"{titolo}: {{n}} video, uno alla volta qui sotto" + (f" (i primi {su} hanno gia' un 👍)" if su else "") \
        + ". Basta il ✅ di uno per pubblicare."
    return carosello.revisiona(token, st, chat, tutti, membri, gids, testo)


def proponi(token, st, tutti, membri, quanti=None, riempi=False):
    """Proposta del giorno: apre a ogni membro lo stesso carosello di /vota (niente piu' video sciolti in chat)."""
    n = 0
    for c in membri:
        try:
            n = vota(token, st, c, tutti, membri, "🏆 Proposta del giorno")
        except Exception as e:
            print("   proposta:", c, e)
    return n


def ora_della_proposta(cfg, adesso):
    """True se e' l'ora della proposta di ogni giorno (pubblica.proposta_giornaliera) e oggi non e' ancora partita."""
    pg = cfg.get("proposta_giornaliera") or {}
    if not pg.get("ora"):
        return False
    locale = adesso.astimezone(ZoneInfo(pg.get("fuso", "Europe/Rome")))
    h, m = map(int, pg["ora"].split(":"))
    return (locale.hour, locale.minute) >= (h, m)


def rimanda(token, st, tutti, chats, quanti, lista=None):
    """Rimanda ai membri i video gia' pronti ma mai decisi (stesso file, nessun ricaricamento) coi pulsanti nuovi.
    Gli id dei messaggi vanno in pubblica.json -> extra, cosi' ✅/👍/vocali funzionano anche su queste copie."""
    import telegram
    lista = in_sospeso(st, tutti)[:quanti] if lista is None else lista
    cfg = carica(CONFIG, {}).get("pubblica", {})
    for c in chats if lista is None else []:
        tg(token, "sendMessage", chat_id=c, text=f"📦 Ti mando {len(lista)} video gia' pronti e mai pubblicati: "
           "votali 👍/👎, rispondi con un vocale se qualcosa non va, ✅ per pubblicare (basta uno dei due).")
    for g in lista:
        ex = st["extra"].setdefault(g["id"], {"bottoni": [], "copie": {}})
        for c in chats:
            try:
                pronte = [cod for cod, v in g["versioni"].items() if v.get("file_id")]
                for cod in [cod for cod in pronte if ha_destinazione(cod, cfg)] or pronte[:1]:  # solo le lingue coi canali
                    v = g["versioni"][cod]
                    m = tg(token, "sendVideo", chat_id=c, video=v["file_id"], disable_notification=True,
                           caption=(f"{v.get('titolo', g['titolo'])}\n\n{v.get('descrizione', '')}\n\n"
                                    + " ".join(v.get("hashtags") or []) + f"\n\n{cod.upper()}")[:1000])
                    ex["copie"].setdefault(cod, []).append(f"{c}:{m['message_id']}")
                tastiera = telegram.bottoni_gruppo(g["id"], list(g["versioni"]))
                riga = riga_voti(st, g["id"], chats)
                m = tg(token, "sendMessage", chat_id=c, text=f"🎬 {g['titolo']}\n🎙 Rispondi al video con un vocale o un testo per dire cosa cambiare.",
                       reply_markup={"inline_keyboard": ([[{"text": riga, "callback_data": "fatto"}]] if riga else []) + tastiera})
                ex["bottoni"].append(f"{c}:{m['message_id']}")
            except Exception as e:
                print("   rimanda:", g["id"], c, e)
        unisci_extra(st, g)
    return len(lista)


def unisci_extra(st, g):
    """Aggiunge (solo in memoria) al gruppo i messaggi rimandati: bottoni sincronizzati e risposte riconosciute."""
    ex = st["extra"].get(g["id"])
    if not ex:
        return
    base = g.get("msg_tutti") or [m for m in [g.get("msg_bottoni")] if m]
    g["msg_tutti"] = list(dict.fromkeys(base + ex["bottoni"]))
    for cod, copie in ex["copie"].items():
        if cod in g["versioni"]:
            g["versioni"][cod]["copie"] = list(dict.fromkeys((g["versioni"][cod].get("copie") or []) + copie))


AVVISI_GIORNI = (7, 1, 0)


def scadenze_da_avvisare(lista, oggi, gia):
    """[(chiave, testo)] per le scadenze arrivate a una soglia (7/1/0 giorni) non ancora avvisata.
    Dopo la scadenza: un avviso al giorno finche' qualcuno non aggiorna la data in config.json."""
    out = []
    for s in lista or []:
        try:
            giorni = (dt.date.fromisoformat(s["scade"]) - oggi).days
        except Exception:
            continue
        soglia = min((g for g in AVVISI_GIORNI if giorni <= g), default=None) if giorni >= 0 else oggi.isoformat()
        if soglia is None:
            continue
        chiave = f"{s['cosa']}|{s['scade']}|{soglia}"
        if chiave in gia:
            continue
        quando = ("oggi" if giorni == 0 else f"tra {giorni} giorni" if giorni > 1 else "domani") if giorni >= 0 \
            else f"da {-giorni} giorni"
        icona = "⛔" if giorni <= 0 else "⚠️" if giorni <= 7 else "⏰"
        out.append((chiave, f"{icona} Scadenza: {s['cosa']} scade {quando} ({s['scade']}).\n"
                            f"Come rinnovarla: {s.get('come', '-')}\n"
                            "Poi aggiornate la data in config.json -> scadenze (o chiedetelo a Claude)."))
    return out


def nome_di(u):
    return u.get("first_name") or u.get("username") or str(u.get("id"))


def indice_messaggi(tutti):
    """'chat:msg' -> id del gruppo: serve a capire a quale video si riferisce un vocale/testo di risposta."""
    out = {}
    for gid, g in tutti.items():
        for k in [g.get("msg_bottoni"), *(g.get("msg_tutti") or [])]:
            if k:
                out[k] = gid
        for v in g.get("versioni", {}).values():
            for k in [v.get("msg"), *(v.get("copie") or [])]:
                if k:
                    out[k] = gid
    return out


def gestisci_estraneo(token, st, chat, u):
    """Qualcuno che non e' membro scrive al bot: chiedo al proprietario se autorizzarlo (una volta sola)."""
    m = u.get("message")
    if not m or not chat or m["chat"].get("type") != "private":
        return
    chi = m["chat"]["id"]
    if str(chi) in st["richieste"]:
        return
    st["richieste"][str(chi)] = nome_di(m.get("from") or {})
    tg(token, "sendMessage", chat_id=chat,
       text=f"👤 {nome_di(m.get('from') or {})} (@{(m.get('from') or {}).get('username', '-')}) chiede di usare il bot: "
            "ricevera' gli stessi video e potra' approvarli (✅) e votarli.",
       reply_markup={"inline_keyboard": [[{"text": "✅ Autorizza", "callback_data": f"auth:{chi}"},
                                          {"text": "❌ Rifiuta", "callback_data": f"nega:{chi}"}]]})
    tg(token, "sendMessage", chat_id=chi, text="⏳ Richiesta inviata al proprietario del bot. Ti scrivo appena ti autorizza.")


def salva_feedback(token, st, u, gid, voto=None):
    m = u.get("message") or (u.get("callback_query") or {}).get("message") or {}
    chi = (u.get("message") or u.get("callback_query") or {}).get("from") or {}
    voce = {"data": dt.datetime.now(dt.timezone.utc).isoformat(), "gruppo": gid, "chi": nome_di(chi), "chat": chi.get("id")}
    if voto:
        voce["voto"] = voto
    msg = u.get("message") or {}
    if msg.get("text"):
        voce["testo"] = msg["text"][:1500]
    audio = msg.get("voice") or msg.get("audio") or msg.get("video_note")
    if audio:
        voce["audio"] = audio["file_id"]
    if voto:  # un solo voto per persona e video: l'ultimo vince
        st["feedback"] = [f for f in st["feedback"] if not (f.get("voto") and f["gruppo"] == gid
                                                              and (f.get("chat") or f["chi"]) == (voce["chat"] or voce["chi"]))]
    st["feedback"] = (st["feedback"] + [voce])[-1500:]
    return m


def visualizzazioni_yt(ids):
    chiave = os.environ.get("YOUTUBE_API_KEY")
    if not (chiave and ids):
        return None
    tot = 0
    for i in range(0, len(ids), 50):
        r = requests.get("https://www.googleapis.com/youtube/v3/videos", timeout=60,
                         params={"part": "statistics", "id": ",".join(ids[i:i + 50]), "key": chiave}).json()
        tot += sum(int(v["statistics"].get("viewCount", 0)) for v in r.get("items", []))
    return tot


def report(token, st, chat):
    oggi = dt.date.today().isoformat()
    log = st.get("log", [])
    di_oggi = [x for x in log if x["data"].startswith(oggi)]
    per_lingua = {}
    for x in di_oggi:
        per_lingua[x["lingua"]] = per_lingua.get(x["lingua"], 0) + (x["esito"] == "ok")
    errori = sum(x["esito"] != "ok" for x in di_oggi)
    per_formato = {}
    for x in di_oggi:
        if x["esito"] == "ok":
            per_formato[x.get("formato") or "?"] = per_formato.get(x.get("formato") or "?", 0) + 1
    yt_ids = [i for x in log for i in x.get("yt", [])]
    viste = visualizzazioni_yt(yt_ids)
    if viste is None and os.environ.get("BUFFER_API_KEY"):
        import buffer
        viste = buffer.visualizzazioni([i for x in log[-300:] for i in x.get("buffer", [])])
    prossimi = sorted(st["programmati"], key=lambda p: p["quando"])[:5]
    testo = [f"📊 REPORT {oggi}",
             f"Pubblicati oggi: {sum(per_lingua.values())} " + " ".join(f"{k.upper()}:{v}" for k, v in per_lingua.items()),
             "Per formato: " + (" ".join(f"{k}:{v}" for k, v in per_formato.items()) or "-"),
             f"Errori oggi: {errori}", f"In programma: {len(st['programmati'])}",
             f"Totale pubblicati: {sum(x['esito'] == 'ok' for x in log)}"]
    if viste is not None:
        testo.append(f"Visualizzazioni totali: {viste:,}".replace(",", "."))
    if prossimi:
        testo.append("Prossimi: " + ", ".join(f"{p['lingua'].upper()} {p['quando'][5:16]} UTC" for p in prossimi))
    tg(token, "sendMessage", chat_id=chat, text="\n".join(testo))


NOMI_SERVIZI = {"youtube": "YouTube", "tiktok": "TikTok", "instagram": "Instagram"}


def piattaforme_lingua(lingua, cfg, cache):
    """Dove esce un video di quella lingua: canali Buffer collegati (+ YouTube diretto), nell'ordine di config."""
    if lingua in cache:
        return cache[lingua]
    servizi = cfg.get("piattaforme", ["tiktok", "instagram", "youtube"])
    out = list(servizi)
    try:
        import buffer
        chiave = buffer.chiave_lingua(lingua) or (os.environ.get("BUFFER_API_KEY") or "").strip()
        if chiave:
            prima, buffer.CHIAVE = buffer.CHIAVE, chiave
            try:
                attivi = {c["service"] for c in buffer.canali() if not c.get("isDisconnected")}
            finally:
                buffer.CHIAVE = prima
            out = [x for x in servizi if x in attivi]
        import diretto
        out += [x for x in diretto.attivi(lingua, cfg, servizi) if x not in out]
    except Exception as e:
        print("   piattaforme", lingua, e)
    cache[lingua] = out
    return out


def testo_scaletta(st, tutti, cfg, adesso=None, cache=None, massimo=25):
    """/scaletta: i prossimi post programmati, ora italiana, lingua, titolo e piattaforme."""
    fuso = ZoneInfo((cfg.get("proposta_giornaliera") or {}).get("fuso", "Europe/Rome"))
    adesso = adesso or dt.datetime.now(dt.timezone.utc)
    prossimi = sorted((p for p in st.get("programmati") or [] if dt.datetime.fromisoformat(p["quando"]) > adesso),
                      key=lambda p: p["quando"])
    if not prossimi:
        return "🗓 Niente in programma. Approva i video con ✅ dal carosello (/vota)."
    cache = {} if cache is None else cache
    giorni = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"]
    righe = [f"🗓 SCALETTA: {len(prossimi)} post in programma (ora italiana)"]
    giorno = None
    for p in prossimi[:massimo]:
        t = dt.datetime.fromisoformat(p["quando"]).astimezone(fuso)
        if t.date() != giorno:
            giorno = t.date()
            righe.append(f"\n{giorni[t.weekday()]} {t:%d/%m}")
        g = tutti.get(p.get("gruppo")) or {}
        titolo = ((g.get("versioni") or {}).get(p["lingua"]) or {}).get("titolo") or g.get("titolo") \
            or (p.get("caption") or "").split("\n")[0] or "video"
        dove = ", ".join(NOMI_SERVIZI.get(x, x) for x in p.get("solo") or piattaforme_lingua(p["lingua"], cfg, cache)
                         if x != "youtube" or p.get("da_coda") or not yt_limitato(p["lingua"], cfg)) or "coda di YouTube"
        righe.append(f"{t:%H:%M} {p['lingua'].upper()} · {titolo[:60]} → {dove}")
    if len(prossimi) > massimo:
        righe.append(f"\n...e altri {len(prossimi) - massimo}")
    coda = {l: len(c) for l, c in (st.get("yt_coda") or {}).items() if c and yt_limitato(l, cfg)}
    if coda:
        righe.append(("\n⏸ YouTube fermo: Buffer gratuito non ci pubblica più, i video aspettano in coda ("
                      if any(l in (st.get("yt_chiuso") or {}) for l in coda) else
                      "\n▶️ YouTube: 1 video al giorno per canale, il migliore in coda (")
                     + ", ".join(f"{l.upper()} {n}" for l, n in coda.items()) + ")")
    return "\n".join(righe)[:4000]


COMANDI = [{"command": "vota", "description": "Video da decidere, uno alla volta: prima i 👍, poi i nuovi"},
           {"command": "scaletta", "description": "Prossimi post: quando e su quali piattaforme"},
           {"command": "linka", "description": "Mandami un Reel/Short/TikTok che ti piace: ne prendo spunto"},
           {"command": "soglie", "description": "Quanto manca alla monetizzazione, per lingua e social"}]


def video_di(m):
    """file_id del video mandato o inoltrato in chat (anche come file), None se non c'e'."""
    doc = m.get("document") or {}
    v = m.get("video") or (doc if (doc.get("mime_type") or "").startswith("video/") else None)
    return v and v.get("file_id")


def linka(token, st, m, u, link, testo):
    """/linka (Fra 16/12): il link (o il video) di un altro canale finisce in coda per src/ispirazione.py, che lo
    analizza al giro dopo e ne fa spunti e idee per i video futuri. Senza link il bot aspetta il prossimo messaggio."""
    chat = m["chat"]["id"]
    fid = video_di(m)
    if not link and not fid:
        carosello.stato_di(st, chat)["attesa_link"] = True
        tg(token, "sendMessage", chat_id=chat, text="🔗 Incollami il link del video che ti piace (Reel, Short, TikTok...). "
           "Se vuoi, scrivi nello stesso messaggio cosa ti piace (gancio, grafica, ritmo...). Va bene anche il video inoltrato.")
        return 0
    nota = URL_RE.sub("", testo.replace("/linka", "", 1)).strip()[:500]
    voci = [{"url": x} for x in link] or [{"file_id": fid}]
    coda = st.setdefault("ispirazioni", [])
    for v in voci:
        coda.append({**v, "nota": nota, "chat": chat, "chi": nome_di(u["message"].get("from") or {}),
                     "data": dt.datetime.utcnow().isoformat(timespec="seconds")})
    st["ispirazioni"] = coda[-50:]
    tg(token, "sendMessage", chat_id=chat, reply_to_message_id=m["message_id"],
       text=f"💡 Ricevuto ({len(voci)}): lo guardo entro pochi minuti e ti scrivo cosa ne prendo. "
            "Le idee finiscono nei prossimi video, con il nostro look e le nostre fonti (niente copia e incolla).")
    return len(voci)


def avvia_ispirazioni(filo=None):
    """I link di /linka si analizzano subito, in un filo a parte, mentre il bot continua ad ascoltare (prima
    aspettavano la fine del giro, fino a 50 minuti). Il filo scrive solo ispirazioni.json; il passo del workflow
    resta come rete di sicurezza. Ritorna il filo in corso (o None)."""
    if filo and filo.is_alive():
        return filo
    try:
        import ispirazione
        if not (os.environ.get("GEMINI_API_KEY") and ispirazione.da_fare()):
            return None
        import threading
        filo = threading.Thread(target=ispirazione.main, name="ispirazione")  # non daemon: il giro aspetta che finisca
        filo.start()
        return filo
    except Exception as e:
        print("   ispirazione:", e)
        return None


def testi_gruppo(g, lingua):
    """(titolo, descrizione, hashtag, credito, lingua) dal file del gruppo: niente piu' parsing della didascalia."""
    v = g["versioni"][lingua]
    credito = g.get("crediti") or comune.attribuzione(g.get("fonte"))
    return v["titolo"], v.get("descrizione", ""), " ".join(v.get("hashtags") or []), credito, lingua


def scegli_breve(st, v, lingua="hi"):
    """Planning (Fra 13/12): in ogni canale video da ~30 s e video piu' lunghi alternati. La corta esce se l'ultimo
    di quella lingua era lungo e questo gruppo ce l'ha; senza corta esce la normale (il turno dopo resta alla corta)."""
    ultime = st.setdefault("ultima_durata", {})
    if "punta_ultima" in st:  # (prima del 13/12 solo il canale di punta)
        ultime.setdefault("hi", st.pop("punta_ultima"))
    breve = bool(v.get("file_id_breve")) and ultime.get(lingua) != "breve"
    ultime[lingua] = "breve" if breve else "lunga"
    return breve


def programma_gruppo(token, st, g, cfg, avvisi, chi=""):
    """Mette in programma ogni lingua del gruppo che ha un canale; le altre le salta (e lo dice una volta)."""
    occupati = {p["slot"] for p in st["programmati"]} | set(st.get("slot_usati", []))
    righe = []
    import ammiraglia  # Fra 12/12: il canale di punta esce per primo, le altre lingue mai prima di lui
    punta, primo = ammiraglia.conf().get("lingua"), None
    for lingua in ammiraglia.ordina_lingue(g["versioni"]):
        v = g["versioni"][lingua]
        if not v.get("file_id"):
            continue
        if not ha_destinazione(lingua, cfg):
            avvisi.add(lingua)
            continue
        sp = ammiraglia.conf_spinta({"pubblica": cfg}) if g.get("spinta") else {}
        if sp.get("lingua") == lingua:  # Fra 17/12: video in piu' solo su quei social, nei loro orari in piu'
            cfg_sp = dict(cfg, orari=dict(cfg.get("orari") or {}, **{lingua + "+": sp.get("orari") or
                                                                        (cfg.get("orari") or {}).get(lingua) or ORARI["en"]}))
            quando, slot = prossimo_slot(lingua + "+", occupati, cfg_sp)
        else:
            quando, slot = prossimo_slot(lingua, occupati, cfg, dopo=max(
                (x for x in (None if lingua == punta else primo, fermo(st, lingua, dt.datetime.now(dt.timezone.utc))) if x),
                default=None))
        if lingua == punta and quando - dt.datetime.now(dt.timezone.utc) < dt.timedelta(hours=24):
            primo = quando  # (se il canale di punta e' pieno per giorni, le altre lingue non restano ferme)
        occupati.add(slot)
        breve = scegli_breve(st, v, lingua)
        st["programmati"].append({"gruppo": g["id"], "lingua": lingua, "file_id": v["file_id_breve"] if breve else v["file_id"],
                                  "msg": v.get("msg", ""), "copie": v.get("copie", []), "file_id_tiktok": v.get("file_id_tiktok"),
                                  "breve": breve, "slot": slot, "quando": quando.astimezone(dt.timezone.utc).isoformat(),
                                  **({"solo": list(sp.get("servizi") or ["youtube"])} if sp.get("lingua") == lingua else {})})
        righe.append(f"{lingua.upper()} {quando:%d/%m %H:%M}" + (" (30 s)" if breve else "")
                     + (" solo " + "+".join(sp.get("servizi") or ["youtube"]) if sp.get("lingua") == lingua else ""))
    st.setdefault("gruppi_fatti", []).append(g["id"])
    segna_gruppo(token, g, "🕒 " + (" · ".join(righe) or "nessun canale configurato") + (f" · da {chi}" if chi else ""))


def avvio_punta(token, st, tutti, cfg, avvisi, adesso=None):
    """Avvio del canale di punta (Fra 13/12): i video gia' rifatti SOLO in quella lingua (stessi soggetti usciti in
    EN/IT/ES) escono da soli nell'ordine di config pubblica.avvio_punta.ordine (numeri della scaletta), senza ✅.
    Ne tiene in programma al massimo 'in_coda' alla volta, cosi' i video nuovi (con la versione da 30 s) si alternano.
    Un 👎 o la grafica vecchia lo saltano. Ritorna i gruppi messi in programma."""
    a = cfg.get("avvio_punta") or {}
    lingua, ordine = a.get("lingua"), a.get("ordine") or []
    if not lingua or not ordine:
        return []
    adesso = adesso or dt.datetime.now(dt.timezone.utc)
    in_coda = sum(1 for p in st["programmati"] if p.get("lingua") == lingua
                  and dt.datetime.fromisoformat(p["quando"]) > adesso)
    no = {f.get("gruppo") for f in st.get("feedback") or [] if f.get("voto") == "giu"}
    fatti = []
    for n in ordine:
        if in_coda >= int(a.get("in_coda", 2)):
            break
        if any((tutti.get(g) or {}).get("scaletta") == n and set((tutti[g].get("versioni") or {})) == {lingua}
               for g in st["gruppi_fatti"]):
            continue  # quel soggetto e' gia' in programma o uscito nel canale di punta
        adatti = sorted((g for g in tutti.values() if g.get("scaletta") == n and g["id"] not in st["gruppi_fatti"]
                         and set(g.get("versioni") or {}) == {lingua} and (g["versioni"][lingua] or {}).get("file_id")
                         and g["id"] not in no and comune.look_ok(g, {"pubblica": cfg})),
                        key=lambda g: g.get("creato") or "", reverse=True)
        if not adatti:
            continue
        programma_gruppo(token, st, adatti[0], cfg, avvisi, "🚀 avvio canale " + lingua.upper())
        fatti.append(adatti[0]["id"])
        in_coda += 1
    return fatti


def slot_e_coperti(lingua, st, cfg, da, a):
    """Orari di punta di quella lingua tra da e a (UTC) e quanti video normali (non 'solo' un social) ci sono gia'."""
    o = (cfg.get("orari") or {}).get(lingua) or ORARI.get(lingua) or ORARI["en"]
    tz = ZoneInfo(o["tz"])
    slot = 0
    for d in range(-1, 3):
        g = (da.astimezone(tz) + dt.timedelta(days=d)).date()
        for hm in ore_del_giorno(o, g, ore_imparate(lingua, o)):
            h, m = map(int, hm.split(":"))
            if da < dt.datetime(g.year, g.month, g.day, h, m, tzinfo=tz) <= a:
                slot += 1
    coperti = sum(1 for p in st["programmati"] if p.get("lingua") == lingua and not p.get("solo")
                  and da < dt.datetime.fromisoformat(p["quando"]) <= a)
    return slot, coperti


def ora_limite(cfg, adesso):
    """True se oggi e' passato l'orario-limite (pubblica.senza_ok.ora, nel suo fuso)."""
    so = cfg.get("senza_ok") or {}
    if not so.get("ora"):
        return False
    locale = adesso.astimezone(ZoneInfo(so.get("fuso", "Europe/Rome")))
    h, m = map(int, so["ora"].split(":"))
    return (locale.hour, locale.minute) >= (h, m)


def da_rifare(g, cfg):
    """True se quel video si sta rifacendo (config senza_ok.da_rifare): la versione nuova, creata dopo, esce come le altre."""
    regole = (cfg.get("senza_ok") or {}).get("da_rifare") or []  # una regola o una lista, ognuna con la sua data
    return any(g.get("scaletta") in (r.get("numeri") or []) and (g.get("creato") or "") < (r.get("creati_prima") or "")
               for r in ([regole] if isinstance(regole, dict) else regole))


def senza_ok(token, st, tutti, cfg, avvisi, membri=(), adesso=None):
    """Andrea 21/12: ogni giorno devono uscire video. Dopo l'orario-limite (config pubblica.senza_ok), se nelle
    prossime 24 ore una lingua ha orari di punta senza video, il Pubblicatore mette in programma da solo i video
    pronti non ancora decisi, nell'ordine di /vota (prima quelli con 👍, poi il punteggio del revisore piu' alto).
    Mai quelli con un 👎, con un blocco del revisore o con la grafica vecchia. Ritorna i gruppi messi in programma."""
    adesso = adesso or dt.datetime.now(dt.timezone.utc)
    if not ora_limite(cfg, adesso):
        return []
    fino = adesso + dt.timedelta(hours=24)
    mancano = {}
    for lingua in (cfg.get("orari") or {}):
        if ha_destinazione(lingua, cfg):
            slot, coperti = slot_e_coperti(lingua, st, cfg, fermo(st, lingua, adesso) or adesso, fino)
            if slot > coperti:
                mancano[lingua] = slot - coperti
    if not mancano:
        return []
    no = {f.get("gruppo") for f in st.get("feedback") or [] if f.get("voto") == "giu"}
    fatti = []
    for gid in ordine_vota(st, tutti, membri):
        g = tutti.get(gid) or {}
        if not any(n > 0 for n in mancano.values()):
            break
        if gid in no or g.get("spinta") or (g.get("revisione") or {}).get("blocchi") or da_rifare(g, cfg):
            continue
        lingue = [c for c, v in (g.get("versioni") or {}).items() if v.get("file_id")]
        if not any(mancano.get(c, 0) > 0 for c in lingue):
            continue
        programma_gruppo(token, st, g, cfg, avvisi, "⏰ orario-limite, nessun ✅")
        fatti.append(gid)
        for c in lingue:
            if c in mancano:
                mancano[c] -= 1
    return fatti


def recupera(st, tutti, cfg, adesso=None):
    """Canale collegato tardi (Fra 12/12: Instagram ES): rimette in programma, SOLO su quei social, i video gia'
    pubblicati in quella lingua sugli altri canali, dal piu' vecchio, uno ogni 'ogni_ore'. Una volta sola per 'id'.
    config pubblica.recupera = {"id": "...", "lingue": {"es": ["instagram"]}, "ogni_ore": 3}. Ritorna quanti."""
    r = cfg.get("recupera") or {}
    if not r.get("id") or r["id"] in st.setdefault("recuperi_fatti", []):
        return 0
    st["recuperi_fatti"].append(r["id"])
    adesso = adesso or dt.datetime.now(dt.timezone.utc)
    passo = dt.timedelta(hours=float(r.get("ogni_ore", 3)))
    n = 0
    for lingua, servizi in (r.get("lingue") or {}).items():
        visti, quando = set(), adesso + dt.timedelta(minutes=5)
        for x in sorted(st.get("log") or [], key=lambda x: x.get("data", "")):
            g = tutti.get(x.get("gruppo"))
            v = ((g or {}).get("versioni") or {}).get(lingua) or {}
            if x.get("lingua") != lingua or x.get("esito") != "ok" or not v.get("file_id") or x["gruppo"] in visti:
                continue
            visti.add(x["gruppo"])
            st["programmati"].append({"gruppo": x["gruppo"], "lingua": lingua, "file_id": v["file_id"], "msg": "",
                                      "copie": [], "solo": list(servizi), "slot": f"{lingua}|recupero|{quando.isoformat()}",
                                      "quando": quando.isoformat()})
            quando += passo
            n += 1
    return n


def fermo(st, lingua, adesso):
    """Fino a quando Buffer rifiuta le richieste di quella lingua (limite del piano), o None."""
    f = (st.get("buffer_fermo") or {}).get(lingua)
    return dt.datetime.fromisoformat(f) if f and dt.datetime.fromisoformat(f) > adesso else None


def ferma(st, lingua, attesa, adesso):
    fino = adesso + dt.timedelta(seconds=int(attesa) + 60)
    st.setdefault("buffer_fermo", {})[lingua] = fino.isoformat()
    return fino


def sposta_fermi(st, cfg, adesso):
    """I post di una lingua ferma non si bruciano: passano ai primi orari liberi dopo la ripartenza."""
    n = 0
    for lingua in {p["lingua"] for p in st["programmati"]}:
        fino = fermo(st, lingua, adesso)
        if not fino:
            continue
        mossi = sorted((p for p in st["programmati"] if p["lingua"] == lingua and not senza_buffer(p, cfg)
                        and dt.datetime.fromisoformat(p["quando"]) < fino), key=lambda p: p["quando"])
        if fino - adesso < dt.timedelta(hours=2):  # limite dei 15 minuti: basta aspettare
            for p in mossi:
                p["quando"] = fino.isoformat()
            continue
        occupati = ({p["slot"] for p in st["programmati"] if p not in mossi} | set(st.get("slot_usati", [])))
        for p in mossi:
            quando, p["slot"] = prossimo_slot(lingua, occupati, cfg, dopo=fino)
            occupati.add(p["slot"])
            p["quando"] = quando.astimezone(dt.timezone.utc).isoformat()
            n += 1
    return n


def yt_limitato(lingua, cfg):
    """True se YouTube di quella lingua passa da Buffer gratuito: 1 video ogni 24 ore per canale, gli altri rifiutati."""
    y = cfg.get("youtube_buffer") or {}
    if not y.get("ore") or cfg.get("prova") or lingua in (y.get("senza_limite") or []) \
            or cfg.get("servizio", "buffer") != "buffer":
        return False
    import diretto
    return "youtube" not in diretto.attivi(lingua, cfg)


def ore_yt(lingua, cfg):
    """Ore minime tra due video della coda YouTube: 24 con Buffer gratuito, poche se il canale e' collegato da noi."""
    y = cfg.get("youtube_buffer") or {}
    return float(y.get("ore", 24.25) if yt_limitato(lingua, cfg) else y.get("ore_diretto", 5))


def senza_buffer(p, cfg):
    """Post solo YouTube su un canale collegato da noi: esce anche quando Buffer e' fermo."""
    import diretto
    return p.get("solo") == ["youtube"] and "youtube" in diretto.attivi(p["lingua"], cfg)


def in_coda_yt(st, gruppo, lingua, breve=False):
    coda = st.setdefault("yt_coda", {}).setdefault(lingua, [])
    if gruppo and all(x["gruppo"] != gruppo for x in coda):
        coda.append({"gruppo": gruppo, "breve": bool(breve)})


def controlla_usciti(st, cfg, adesso):
    """Una volta al giorno per lingua (1 richiesta): cosa e' uscito davvero secondo Buffer. I video YouTube accettati
    e poi non pubblicati tornano in coda; ritorna gli altri post falliti [(lingua, social, titolo del problema)]."""
    import buffer
    falliti = []
    for lingua in cfg.get("orari") or {}:
        if st.setdefault("yt_controllo", {}).get(lingua, "") > (adesso - dt.timedelta(hours=20)).isoformat() \
                or fermo(st, lingua, adesso) or not (buffer.chiave_lingua(lingua) or lingua == "en"):
            continue
        st["yt_controllo"][lingua] = adesso.isoformat()
        prima, buffer.CHIAVE = buffer.CHIAVE, buffer.chiave_lingua(lingua)
        try:
            letti = buffer.post_recenti()
        except buffer.LimiteBuffer as e:
            ferma(st, lingua, e.attesa, adesso)
            continue
        except Exception as e:
            print("   controllo dei post usciti", lingua, str(e)[:200])
            continue
        finally:
            buffer.CHIAVE = prima
        usciti = [p for p in letti.values() if p.get("channelService") == "youtube" and p.get("status") == "sent"]
        ultimo = max((p.get("sentAt") or "" for p in usciti), default="") or "2000-01-01T00:00:00+00:00"
        invii = st.setdefault("yt_invii", {})
        invii[lingua] = max(ultimo.replace("Z", "+00:00"), invii.get(lingua, ""))
        su_yt = {x.get("gruppo") for x in st["log"] if x.get("lingua") == lingua
                 and any(p["id"] in (x.get("buffer") or []) for p in usciti)}
        visti = st.setdefault("falliti_visti", [])
        for x in st["log"]:
            for pid in x.get("buffer") or [] if x.get("lingua") == lingua else []:
                p = letti.get(pid) or {}
                if p.get("status") != "error" or pid in visti:
                    continue
                visti.append(pid)
                motivo = str((p.get("error") or {}).get("message") or "")[:160]
                print(f"   NON USCITO {lingua.upper()} {p.get('channelService')} · gruppo {x.get('gruppo')}: {motivo}")
                if p.get("channelService") == "youtube" and yt_limitato(lingua, cfg):
                    if x.get("gruppo") not in su_yt:
                        in_coda_yt(st, x.get("gruppo"), lingua)
                elif x.get("data", "") > (adesso - dt.timedelta(hours=48)).isoformat():
                    falliti.append((lingua, p.get("channelService"), motivo))
        st["falliti_visti"] = visti[-1000:]
    return falliti


def riprendi_persi(st, tutti, cfg, adesso, stat=None):
    """Una volta sola: rimette in programma i video fermati da "Too many requests" (EN dal 21/12) e in coda per
    YouTube quelli rifiutati o mai arrivati sul canale. Ritorna (programmati, in coda)."""
    if st.get("persi_ripresi"):
        return 0, 0
    st["persi_ripresi"] = adesso.isoformat()
    riusciti = {(x.get("gruppo"), x.get("lingua")) for x in st["log"] if x.get("esito") == "ok"}
    occupati = {p["slot"] for p in st["programmati"]} | set(st.get("slot_usati", []))
    gia = {(p.get("gruppo"), p["lingua"]) for p in st["programmati"]}
    n = 0
    for x in list(st["log"]):
        chi = (x.get("gruppo"), x.get("lingua"))
        v = ((tutti.get(chi[0]) or {}).get("versioni") or {}).get(chi[1]) or {}
        if "Too many requests" not in str(x.get("esito")) or chi in riusciti | gia or not v.get("file_id"):
            continue
        gia.add(chi)
        quando, slot = prossimo_slot(chi[1], occupati, cfg, dopo=fermo(st, chi[1], adesso))
        occupati.add(slot)
        st["programmati"].append({"gruppo": chi[0], "lingua": chi[1], "file_id": v["file_id"], "msg": v.get("msg", ""),
                                  "copie": v.get("copie", []), "file_id_tiktok": v.get("file_id_tiktok"), "breve": False,
                                  "slot": slot, "quando": quando.astimezone(dt.timezone.utc).isoformat()})
        n += 1
    post = ((stat or {}).get("post") or {}).values()
    su_yt = {(p["gruppo"], p["lingua"]) for p in post if p.get("yt")}
    mancanti = [(x.get("gruppo"), x.get("lingua")) for x in st["log"]
                if "LimitReachedError" in str((x.get("errori") or {}).get("youtube")) + str(x.get("esito"))]
    ieri = (adesso - dt.timedelta(hours=24)).isoformat()
    mancanti += [(p["gruppo"], p["lingua"]) for p in post if not p.get("yt") and p.get("buffer") and p["data"] < ieri]
    prima = sum(len(c) for c in st.setdefault("yt_coda", {}).values())
    for gid, lingua in mancanti:
        if (gid, lingua) not in su_yt and gid in tutti and yt_limitato(lingua, cfg):
            in_coda_yt(st, gid, lingua)
    return n, sum(len(c) for c in st["yt_coda"].values()) - prima


YT_CHIUSO = "publishing to YouTube is not available on the Free plan"  # Buffer gratuito, dal 28/12/2026 in tutti gli account


def yt_chiuso(st, lingua, errore, adesso):
    """Buffer gratuito non pubblica piu' su YouTube: si riprova una volta al giorno invece che ogni 3 ore.
    Ritorna (e' questo il caso, testo dell'avviso o None): un avviso solo per tutte le lingue, non uno per tentativo."""
    if YT_CHIUSO not in str(errore):
        return False, None
    primo = not st.get("yt_chiuso")
    st.setdefault("yt_chiuso", {}).setdefault(lingua, adesso.isoformat())
    st.setdefault("yt_invii", {})[lingua] = adesso.isoformat()
    return True, ("⏸ YouTube fermo in tutte le lingue: Buffer gratuito non ci pubblica più. TikTok e Instagram escono "
                  "come sempre, i video YouTube restano in coda. Per ripartire gratis: collegare i canali a Google con "
                  "src/collega.py (PUBBLICATORE.md). Riprovo una volta al giorno senza altri avvisi.") if primo else None


def prima_in_coda(g, cfg, adesso):
    """Video legati a una data (config youtube_buffer.prima: numero della scaletta, 'fino' compreso): passano davanti."""
    return any(g.get("scaletta") == x.get("numero") and adesso.date().isoformat() <= x.get("fino", "")
               for x in (cfg.get("youtube_buffer") or {}).get("prima") or [])


def voto_yt(g, lingua, stat):
    """Chi esce per primo su YouTube: punteggio del revisore + quanto e' piaciuto lo stesso video sugli altri social."""
    views = max((p.get("views") or 0 for p in ((stat or {}).get("post") or {}).values()
                 if p.get("gruppo") == g["id"] and p.get("lingua") == lingua), default=0)
    return ((g.get("revisione") or {}).get("punteggio") or 0) + min(40, views / 20)


def giro_youtube(st, tutti, cfg, adesso, stat=None):
    """YouTube con Buffer gratuito: un video ogni 24 ore per canale, il migliore della coda, all'orario di punta
    (config youtube_buffer.orari, finestra di 4 ore). Canale collegato senza Buffer: la coda si smaltisce, uno ogni
    'ore_diretto' ore tra le 10 e le 22 locali, in piu' dei post normali. Ritorna [(lingua, gruppo)] messi in uscita adesso."""
    y, fatti = cfg.get("youtube_buffer") or {}, []
    for lingua, coda in (st.get("yt_coda") or {}).items():
        coda[:] = [x for x in coda if (((tutti.get(x["gruppo"]) or {}).get("versioni") or {}).get(lingua) or {}).get("file_id")]
        ultimo = (st.get("yt_invii") or {}).get(lingua)
        limitato = yt_limitato(lingua, cfg)
        if not limitato:
            ultimo = ultimo or "2000-01-01T00:00:00+00:00"
        if not coda or not ultimo or (limitato and fermo(st, lingua, adesso)) \
                or any(p.get("da_coda") and p["lingua"] == lingua for p in st["programmati"]) \
                or adesso - dt.datetime.fromisoformat(ultimo) < dt.timedelta(hours=ore_yt(lingua, cfg)):
            continue
        o = (cfg.get("orari") or {}).get(lingua) or ORARI.get(lingua) or ORARI["en"]
        locale = adesso.astimezone(ZoneInfo(o["tz"]))
        h, m = map(int, ((y.get("orari") or {}).get(lingua) or "18:30").split(":"))
        if not (0 <= locale.hour * 60 + locale.minute - h * 60 - m < 240 if limitato else 10 <= locale.hour < 22):
            continue
        x = max(coda, key=lambda x: (prima_in_coda(tutti[x["gruppo"]], cfg, adesso), voto_yt(tutti[x["gruppo"]], lingua, stat)))
        coda.remove(x)
        v = tutti[x["gruppo"]]["versioni"][lingua]
        breve = bool(x.get("breve") and v.get("file_id_breve"))
        st["programmati"].append({"gruppo": x["gruppo"], "lingua": lingua, "msg": "", "copie": [], "breve": breve,
                                  "file_id": v["file_id_breve"] if breve else v["file_id"], "solo": ["youtube"],
                                  "da_coda": True, "slot": f"{lingua}|youtube|{adesso.isoformat()}",
                                  "quando": adesso.isoformat()})
        fatti.append((lingua, x["gruppo"]))
    return fatti


RIMANDA = int(os.environ.get("RIMANDA") or 0)
PROPONI = int(os.environ.get("PROPONI") or 0)
SCARTA_PRIMA = (os.environ.get("SCARTA_PRIMA") or "").strip()
RIORDINA = (os.environ.get("RIORDINA") or "").strip().lower() in ("1", "si", "sì", "true", "yes")


def ritira_extra(token, st, chats=None):
    """Toglie da Telegram le copie mandate con rimanda/proponi (video in tutte le lingue + pulsanti) e le dimentica:
    i voti restano, si torna al carosello (un video alla volta). Ritorna quanti messaggi ha tolto."""
    tolti = 0
    for ex in (st.get("extra") or {}).values():
        for rif in ex.get("bottoni", []) + [m for copie in ex.get("copie", {}).values() for m in copie]:
            chat, _, msg = str(rif).partition(":")
            if chats is not None and chat not in {str(c) for c in chats}:
                continue
            try:
                tg(token, "deleteMessage", chat_id=int(chat), message_id=int(msg))
                tolti += 1
            except Exception as e:
                print("   ritira:", rif, e)
    st["extra"] = {}
    return tolti  # es. 2026-12-04T11:51: scarta i video creati prima


def scarta_vecchi(st, tutti, prima):
    """Scarta (senza pubblicarli) i video in sospeso creati prima di 'prima' (UTC, AAAA-MM-GGTHH:MM).
    Spariscono anche dal carosello e da /rimanda e /proponi. Ritorna quanti."""
    vecchi = [g["id"] for g in in_sospeso(st, tutti, solo_look=False) if (g.get("creato") or "") < prima]
    st["gruppi_fatti"] += vecchi
    for s in (st.get("carosello") or {}).values():
        s["coda"] = [x for x in s.get("coda", []) if x not in vecchi]
    return len(vecchi)


def main(attesa=0):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    cfg = carica(CONFIG, {}).get("pubblica", {})
    st = carica(STATO, {})
    for k, v in {"ultimo_update": 0, "coda_link": [], "pubblicati": [], "programmati": [], "log": [],
                 "gruppi_fatti": [], "in_attesa": [], "membri": {}, "richieste": {}, "feedback": [], "extra": {}}.items():
        st.setdefault(k, v)
    import diretto
    import buffer
    buffer.CANALI = st.setdefault("canali_buffer", {})  # canali gia' letti: poche richieste nel piano gratuito
    diretto.STATO = st.setdefault("token_diretti", {})  # token Instagram/TikTok rinnovati da soli (stato cifrato)
    chat = carica(os.path.join(RADICE, "archivio.json"), {}).get("chat_id")
    tutti = comune.gruppi()
    membri = [c for c in [chat, *[int(m) for m in st["membri"]]] if c]  # proprietario + autorizzati
    indice = None
    if st.get("comandi") != COMANDI:  # menu "/" di Telegram con i comandi nuovi (una volta sola)
        try:
            tg(token, "setMyCommands", commands=COMANDI)
            st["comandi"] = COMANDI
        except Exception as e:
            print("   comandi:", e)
    global RIORDINA
    if cfg.get("riordina") and st.get("riordinato") != cfg["riordina"]:  # una volta sola per data, anche senza lancio a mano
        st["riordinato"] = cfg["riordina"]
        RIORDINA = True
    if RIORDINA:  # lancio a mano "riordina": via i doppioni, si vota solo dal carosello
        print("Ritirati", ritira_extra(token, st), "messaggi rimandati")
        RIORDINA = False
        for c in membri:
            try:
                carosello.avvia(token, st, c, tutti, membri)
            except Exception as e:
                print("   carosello:", c, e)
    if cfg.get("recupera"):
        print("Recupero: rimessi in programma", recupera(st, tutti, cfg), "video")
    st["extra"] = {k: v for k, v in st["extra"].items() if k in tutti}  # i gruppi vecchi spariscono dopo 21 giorni
    for g in tutti.values():
        unisci_extra(st, g)
    global RIMANDA, PROPONI, SCARTA_PRIMA
    if SCARTA_PRIMA:
        n = scarta_vecchi(st, tutti, SCARTA_PRIMA)
        for c in membri:
            tg(token, "sendMessage", chat_id=c, text=f"🗑 Scartati {n} video vecchi (creati prima del {SCARTA_PRIMA[:16].replace('T', ' ')} UTC): "
               f"non verranno pubblicati. Restano {len(in_sospeso(st, tutti))} video col format nuovo.")
        SCARTA_PRIMA = ""
    if RIMANDA and membri:  # lancio a mano "rimanda N": una volta sola per giro
        rimanda(token, st, tutti, membri, RIMANDA)
        RIMANDA = 0
    if PROPONI and membri:
        proponi(token, st, tutti, membri, PROPONI)
        PROPONI = 0
    avvisi = set()
    upd = rete(lambda: requests.get(TG.format(t=token, m="getUpdates"),
                                    params={"offset": st["ultimo_update"] + 1, "timeout": attesa},
                                    timeout=attesa + 60)).json().get("result", [])
    for u in upd:
        st["ultimo_update"] = u["update_id"]
        mittente = (u.get("message") or (u.get("callback_query") or {}).get("message") or {}).get("chat", {}).get("id")
        if chat and mittente not in membri:  # il bot obbedisce solo al proprietario e a chi lui autorizza
            print("   update da chat non autorizzata", mittente)
            try:
                gestisci_estraneo(token, st, chat, u)
            except Exception as e:
                print("   richiesta accesso:", e)
            continue
        if u.get("message"):
            m = u["message"]
            testo = m.get("text") or m.get("caption") or ""
            nuovi = URL_RE.findall(testo)
            sc = carosello.stato_di(st, m["chat"]["id"])
            if testo.startswith("/linka") or (sc.get("attesa_link") and (nuovi or video_di(m))):
                sc.pop("attesa_link", None)
                linka(token, st, m, u, nuovi, testo)
            elif nuovi:
                st["coda_link"] = list(dict.fromkeys(st["coda_link"] + nuovi))[-50:]
                tg(token, "sendMessage", chat_id=m["chat"]["id"],
                   text=f"📥 {len(nuovi)} link in coda per il clipper (licenza verificata prima di clippare).")
            elif testo.startswith(("/vota", "/revisiona", "/da_revisionare", "/proponi")) \
                    or testo.strip().lower() in ("vota", "da revisionare", "revisiona", "proponi"):
                vota(token, st, m["chat"]["id"], tutti, membri)  # un solo comando (Fra 14/12)
            elif testo.startswith("/scaletta") or testo.strip().lower() == "scaletta":
                tg(token, "sendMessage", chat_id=m["chat"]["id"], text=testo_scaletta(st, tutti, cfg))
            elif testo.startswith("/soglie") or testo.strip().lower() == "soglie":
                import statistiche
                tg(token, "sendMessage", chat_id=m["chat"]["id"],
                   text=statistiche.soglie(statistiche.carica_stato(), carica(CONFIG, {}).get("soglie")))
            elif testo.startswith("/rimanda"):
                n = int((re.findall(r"\d+", testo) or ["5"])[0])
                rimanda(token, st, tutti, membri, min(n, 30))
            elif (testo and not testo.startswith("/")) or m.get("voice") or m.get("audio") or m.get("video_note"):
                attesa = carosello.stato_di(st, m["chat"]["id"]).pop("attesa_mod", None)  # dopo il pulsante ⚙️
                if attesa and attesa.get("gid") in tutti:
                    salva_feedback(token, st, u, attesa["gid"])
                    carosello.modifica_salvata(token, st, m["chat"]["id"], attesa["gid"], st["feedback"][-1])
                    continue
                indice = indice or indice_messaggi(tutti)
                rif = m.get("reply_to_message") or {}
                gid = (indice.get(f"{m['chat']['id']}:{rif.get('message_id')}")
                       or carosello.gid_mostrato(st, m["chat"]["id"], rif.get("message_id"))) if rif else None
                salva_feedback(token, st, u, gid)
                tg(token, "sendMessage", chat_id=m["chat"]["id"], reply_to_message_id=m["message_id"],
                   text="📝 Feedback salvato" + (f" per «{tutti[gid]['titolo'][:60]}»" if gid in tutti else " (generale)")
                        + ": lo analizzo stanotte e i prossimi video ne terranno conto.")
            continue
        q = u.get("callback_query")
        if not q:
            continue
        dato = q.get("data", "")
        msg = q["message"]
        chi = nome_di(q.get("from") or {})
        if dato.startswith("cs:"):  # caroselli a slide (src/caroselli.py): ✅/❌ sotto l'album
            import caroselli
            caroselli.bottone(token, st, q, chi)
            continue
        if dato.startswith("car:"):  # carosello: un video alla volta, 👍/👎 per passare al prossimo
            gid_car = dato.split(":")[2] if dato.count(":") >= 2 else None
            dato = carosello.bottone(token, st, q, tutti, lambda voto: salva_feedback(token, st, u, gid_car, voto))
            if not dato:
                continue
        if dato.split(":")[0] in ("auth", "nega"):  # solo il proprietario decide chi entra
            azione, nuovo = dato.split(":", 1)
            if mittente != chat:
                tg(token, "answerCallbackQuery", callback_query_id=q["id"], text="Solo il proprietario puo' autorizzare")
                continue
            tg(token, "answerCallbackQuery", callback_query_id=q["id"], text="Fatto")
            nome = st["richieste"].pop(nuovo, nuovo)
            if azione == "auth":
                st["membri"][nuovo] = nome
                membri.append(int(nuovo))
                try:  # il nuovo membro riceve subito i video in attesa
                    rimanda(token, st, tutti, [int(nuovo)], 5)
                except Exception as e:
                    print("   rimanda al nuovo membro:", e)
                segna(token, msg["chat"]["id"], msg["message_id"], f"✅ {nome} autorizzato")
                tg(token, "sendMessage", chat_id=int(nuovo), text="✅ Sei dentro! Da ora ricevi i video, puoi approvarli (✅), "
                   "votarli (👍/👎) e rispondere con un vocale per dire cosa cambiare.")
            else:
                segna(token, msg["chat"]["id"], msg["message_id"], f"❌ {nome} rifiutato")
            continue
        if dato.split(":")[0] in ("su", "giu"):  # 👍 / 👎
            voto, gid = dato.split(":", 1)
            salva_feedback(token, st, u, gid, voto)
            tg(token, "answerCallbackQuery", callback_query_id=q["id"],
               text=("👍" if voto == "su" else "👎") + " salvato. Rispondi al video con un vocale per dire cosa cambiare.")
            aggiorna_voti(token, st, tutti.get(gid), membri)
            continue
        if dato.split(":")[0] in ("dev", "nodev"):  # modifiche proposte dall'analista: basta il ✅ di uno
            azione, pid = dato.split(":", 1)
            prop = ((comune.linee_guida().get("proposte") or {}).get(pid)
                    or (comune.ispirazioni().get("proposte") or {}).get(pid))  # anche quelle nate da /linka
            fatte = st.setdefault("proposte_fatte", {})
            if pid in fatte or not prop:
                tg(token, "answerCallbackQuery", callback_query_id=q["id"], text="Gia' deciso")
                continue
            tg(token, "answerCallbackQuery", callback_query_id=q["id"], text="Fatto")
            if azione == "dev":
                issue = comune.apri_issue(prop["titolo"], prop["testo"] + f"\n\nApprovata su Telegram da {chi}.")
                esito = f"✅ Approvata da {chi}" + (f" → Issue #{issue[0]}" if issue else " (Issue non creata ⚠️)")
            else:
                esito = f"❌ Lasciata stare da {chi}"
            fatte[pid] = esito
            for k in prop.get("msg") or []:
                segna(token, *k.split(":"), esito)
            if azione == "dev" and issue:
                for c in membri:
                    tg(token, "sendMessage", chat_id=c, text=f"🛠 {esito}\n{issue[1]}")
            continue
        if ":" in dato and dato.split(":")[0] in ("ok", "no"):  # gruppo: un ✅ per tutte le lingue
            azione, gid = dato.split(":", 1)
            tg(token, "answerCallbackQuery", callback_query_id=q["id"], text="Ricevuto")
            if gid in st["gruppi_fatti"]:
                continue
            if azione == "no":
                st["gruppi_fatti"].append(gid)
                if gid in tutti:
                    segna_gruppo(token, tutti[gid], f"❌ Scartata da {chi}")
                else:
                    segna(token, msg["chat"]["id"], msg["message_id"], f"❌ Scartata da {chi}")
            elif gid in tutti:
                programma_gruppo(token, st, tutti[gid], cfg, avvisi, chi)
            else:  # il clipper non ha ancora salvato il gruppo: lo programmo al prossimo giro
                st["in_attesa"] = list(dict.fromkeys(st["in_attesa"] + [gid]))
                segna(token, msg["chat"]["id"], msg["message_id"], "⏳ Approvata, in coda")
            continue
        if dato not in ("ok", "no"):
            continue
        # vecchi messaggi (un bottone per video)
        chiave = f"{msg['chat']['id']}:{msg['message_id']}"
        tg(token, "answerCallbackQuery", callback_query_id=q["id"], text="Ricevuto")
        if dato == "no":
            segna(token, msg["chat"]["id"], msg["message_id"], "❌ Scartata")
            continue
        if chiave in st["pubblicati"] or any(p["msg"] == chiave for p in st["programmati"]):
            continue
        lingua = leggi_didascalia(msg.get("caption", ""))[4]
        occupati = {p["slot"] for p in st["programmati"]} | set(st.get("slot_usati", []))
        quando, slot = prossimo_slot(lingua, occupati, cfg)
        st["programmati"].append({"msg": chiave, "file_id": msg["video"]["file_id"], "caption": msg.get("caption", ""),
                                  "lingua": lingua, "slot": slot, "quando": quando.astimezone(dt.timezone.utc).isoformat()})
        segna(token, msg["chat"]["id"], msg["message_id"], f"🕒 {lingua.upper()} {quando:%d/%m %H:%M} (ora locale)")

    carosello.giro(token, st, tutti, membri)  # code di voto aggiornate e messaggi ridisegnati se serve

    # gruppi approvati prima che il file arrivasse + gruppi auto-approvati dal punteggio
    for gid in list(st["in_attesa"]):
        if gid in tutti and gid not in st["gruppi_fatti"]:
            programma_gruppo(token, st, tutti[gid], cfg, avvisi)
        if gid in tutti or gid in st["gruppi_fatti"]:
            st["in_attesa"].remove(gid)
    stat = carica(os.path.join(RADICE, "statistiche.json"), {})
    if cfg.get("youtube_buffer"):
        for lingua, social, motivo in controlla_usciti(st, cfg, dt.datetime.now(dt.timezone.utc)):
            print(f"   da controllare: {lingua.upper()} {social}: {motivo}")
        ripresi = riprendi_persi(st, tutti, cfg, dt.datetime.now(dt.timezone.utc), stat)
        if any(ripresi):
            print(f"Ripresi: {ripresi[0]} video in programma, {ripresi[1]} in coda per YouTube")
    avvio_punta(token, st, tutti, cfg, avvisi)  # Fra 13/12: il canale di punta parte da solo, in un ordine studiato
    try:  # Andrea 21/12: ogni giorno escono video, anche se nessuno mette ✅ (config pubblica.senza_ok)
        senza_ok(token, st, tutti, cfg, avvisi, membri)
    except Exception as e:
        print("   senza ok:", str(e)[:300])
    for gid, g in tutti.items():
        if g.get("auto") and gid not in st["gruppi_fatti"] and auto_pronto(g, st, dt.datetime.now(dt.timezone.utc)):
            programma_gruppo(token, st, g, cfg, avvisi, "🧐 revisore" if (g.get("revisione") or {}).get("auto") else "")
    if avvisi and chat:
        tg(token, "sendMessage", chat_id=chat, text="ℹ️ Nessun canale per: " + ", ".join(sorted(avvisi)).upper()
           + ". Aggiungi gli id in config.json → pubblica.canali (lista: workflow 'Buffer - diagnosi').")

    try:  # caroselli a slide approvati (Fra 14/12): Instagram + TikTok foto, uno al giorno per lingua
        import caroselli
        caroselli.giro(st, cfg)
    except Exception as e:
        print("   caroselli:", str(e)[:300])
    adesso = dt.datetime.now(dt.timezone.utc)
    for lingua, gid in giro_youtube(st, tutti, cfg, adesso, stat):
        print(f"YouTube {lingua.upper()}: dalla coda il gruppo {gid} ({len(st['yt_coda'][lingua])} in attesa)")
    sposta_fermi(st, cfg, adesso)
    for p in [p for p in st["programmati"] if dt.datetime.fromisoformat(p["quando"]) <= adesso]:
        if fermo(st, p["lingua"], adesso) and not senza_buffer(p, cfg):
            continue  # Buffer ha appena detto basta (post precedente dello stesso giro): si sposta al prossimo giro
        servizi = servizi_post(p, cfg)  # solo/recupero + ritmo Instagram (Fra 22/12)
        if "youtube" in servizi and not p.get("da_coda") and p.get("gruppo") in tutti and yt_limitato(p["lingua"], cfg):
            in_coda_yt(st, p["gruppo"], p["lingua"], p.get("breve"))  # su YouTube va il migliore del giorno
            servizi = [s for s in servizi if s != "youtube"]
            if not servizi:
                st["programmati"].remove(p)
                st.setdefault("slot_usati", []).append(p["slot"])
                continue
        voce = {"data": adesso.isoformat(), "lingua": p["lingua"], "esito": "ok", "yt": [],
                "gruppo": p.get("gruppo"), "formato": (tutti.get(p.get("gruppo")) or {}).get("formato")}
        chat_id, msg_id = (p.get("msg") or ":").split(":")
        try:
            g_pub = tutti.get(p.get("gruppo"))
            video = scarica_video(token, p["file_id"], g_pub, p["lingua"], breve=bool(p.get("breve")))
            per_social = None
            if g_pub and cfg.get("copertina_primo_fotogramma", True):  # una copertina per social (Fra 12/12)
                per_social = {srv: con_copertina(video, copertina_per(g_pub, p["lingua"], video, cfg, nomi=nomi_anteprime(),
                                                                      piattaforma=srv, breve=bool(p.get("breve"))),
                                                 fotogrammi_copertina(srv, cfg))
                              for srv in servizi}
            if p.get("gruppo") in tutti:
                testi = testi_gruppo(tutti[p["gruppo"]], p["lingua"])
            else:
                testi = leggi_didascalia(p["caption"])
            lungo = None
            if p.get("file_id_tiktok") and not p.get("breve") and not cfg.get("prova"):
                try:  # versione lunga per TikTok; se non si scarica, su TikTok va la corta
                    lungo = scarica_video(token, p["file_id_tiktok"], g_pub, p["lingua"], tiktok=True)
                    if g_pub and cfg.get("copertina_primo_fotogramma", True):
                        lungo = con_copertina(lungo, copertina_per(g_pub, p["lingua"], lungo, cfg, tiktok=True,
                                                                   nomi=nomi_anteprime(), piattaforma="tiktok"))
                except Exception as e:
                    print("   versione lunga TikTok non scaricata:", e)
            cfg_p = dict(cfg, piattaforme=servizi)
            import accessibile  # Fra 22/12: una riga con quello che si vede, per chi non vede il video
            vede = accessibile.riga_video(st, p.get("gruppo"), p["lingua"], video, testi[0], cfg)
            risposta = pubblica(video, *testi, cfg_p, lungo=lungo, per_social=per_social, vede=vede)
            voce["yt"] = list(dict.fromkeys(YT_RE.findall(risposta)))
            try:
                esiti = json.loads(risposta)
                voce["buffer"] = [e["id"] for e in esiti if e.get("ok") and not e.get("diretto")]
                voce["yt"] += [e["id"] for e in esiti if e.get("ok") and e.get("diretto")]  # views lette da YouTube
                ko = [e["servizio"] for e in esiti if not e.get("ok")]
            except Exception:
                esiti, ko = [], []
            # nei log di Actions l'esito completo di ogni social (Fra 12/12: gli errori si vedevano solo su Telegram)
            print(f"Pubblicato {p['lingua'].upper()} · gruppo {p.get('gruppo')} · {testi[0][:60]}")
            for e in esiti:
                print(f"   {e.get('servizio')}: " + ("ok " + str(e.get("id", "")) if e.get("ok") else f"ERRORE {e.get('errore')}"))
            if p.get("da_coda") and "youtube" not in ko:
                st.setdefault("yt_invii", {})[p["lingua"]] = adesso.isoformat()
                (st.get("yt_chiuso") or {}).pop(p["lingua"], None)  # YouTube e' ripartito
            limitati = [e["servizio"] for e in esiti if not e.get("ok") and e.get("attesa")]
            if limitati:  # i social rimasti fuori per il limite di Buffer escono alla ripartenza
                fino = ferma(st, p["lingua"], max(e["attesa"] for e in esiti if e.get("attesa")), adesso)
                st["programmati"].append(dict(p, solo=limitati, quando=fino.isoformat(), msg="", copie=[],
                                              slot=f"{p['lingua']}|ripresa|{fino.isoformat()}"))
            if ko:
                if any(e["servizio"] == "youtube" and e.get("diretto") for e in esiti if not e.get("ok")) \
                        and p.get("gruppo") in tutti:
                    in_coda_yt(st, p["gruppo"], p["lingua"], p.get("breve"))  # il caricamento nostro non e' riuscito
                voce["errori"] = {e["servizio"]: str(e.get("errore"))[:300] for e in esiti if not e.get("ok")}
            st["pubblicati"].append(p.get("msg") or f"{p.get('gruppo')}:{p['lingua']}")
            if msg_id:
                for k in [p.get("msg"), *p.get("copie", [])]:
                    segna(token, *k.split(":"), "✅ Pubblicata" + (f" (⚠️ non su {', '.join(ko)})" if ko else ""))
            for c in membri if ko else []:
                tg(token, "sendMessage", chat_id=c, text="⚠️ " + " | ".join(
                    f"{e['servizio']}: {e.get('errore')}" for e in esiti if not e.get("ok"))[:1000])
        except buffer.LimiteBuffer as e:  # niente di perso: il video resta in programma e riparte quando Buffer riapre
            fino = ferma(st, p["lingua"], e.attesa, adesso)
            print(f"Buffer fermo {p['lingua'].upper()} fino al {fino:%d/%m %H:%M} UTC: {str(e)[:200]}")
            if e.attesa > 7200:
                for c in membri:
                    tg(token, "sendMessage", chat_id=c, text=f"⏸ {p['lingua'].upper()}: finite le richieste gratuite di Buffer. "
                       f"I video ripartono da soli dal {fino.astimezone(ZoneInfo('Europe/Rome')):%d/%m alle %H:%M}, nessuno va perso.")
            continue
        except Exception as e:
            if p.get("da_coda"):  # rifiutato da YouTube: torna in coda e si riprova tra tre ore
                in_coda_yt(st, p.get("gruppo"), p["lingua"], p.get("breve"))
                st.setdefault("yt_invii", {})[p["lingua"]] = (adesso - dt.timedelta(
                    hours=ore_yt(p["lingua"], cfg) - 3)).isoformat()
            voce["esito"] = str(e)[:200]
            chiuso, avviso = yt_chiuso(st, p["lingua"], e, adesso) if p.get("da_coda") else (False, None)
            import traceback
            print(f"Pubblicazione FALLITA {p['lingua'].upper()} · gruppo {p.get('gruppo')}: {str(e)[:500]}")
            traceback.print_exc(limit=4)
            if msg_id:
                segna(token, chat_id, msg_id, "⚠️ Errore: " + str(e)[:40])
            testo = avviso if chiuso else f"⚠️ Pubblicazione fallita ({p['lingua']}): {str(e)[:300]}"
            for c in membri if testo else []:
                tg(token, "sendMessage", chat_id=c, text=testo)
        st["programmati"].remove(p)
        st.setdefault("slot_usati", []).append(p["slot"])
        st["log"].append(voce)

    oggi_locale = adesso.astimezone(ZoneInfo((cfg.get("proposta_giornaliera") or {}).get("fuso", "Europe/Rome"))).date().isoformat()
    if membri and st.get("ultima_proposta") != oggi_locale and ora_della_proposta(cfg, adesso):
        st["ultima_proposta"] = oggi_locale  # una volta al giorno, anche se nessuno ha votato
        try:
            proponi(token, st, tutti, membri)
        except Exception as e:
            print("   proposta del giorno:", e)
    if membri and st.get("ultimo_controllo_scadenze") != adesso.date().isoformat():  # una volta al giorno
        gia = st.setdefault("scadenze_avvisate", [])
        for chiave, testo in scadenze_da_avvisare((carica(CONFIG, {}).get("scadenze") or {}).get("lista"), adesso.date(), gia):
            for c in membri:
                tg(token, "sendMessage", chat_id=c, text=testo)
            gia.append(chiave)
        st["scadenze_avvisate"] = gia[-300:]
        st["ultimo_controllo_scadenze"] = adesso.date().isoformat()
    if chat and adesso.hour >= 20 and st.get("ultimo_report") != adesso.date().isoformat():
        for c in membri:
            report(token, st, c)
        st["ultimo_report"] = adesso.date().isoformat()
    st["pubblicati"], st["log"] = st["pubblicati"][-1000:], st["log"][-2000:]
    st["slot_usati"] = st.get("slot_usati", [])[-500:]
    st["gruppi_fatti"] = st["gruppi_fatti"][-1000:]
    salva(STATO, st)


if __name__ == "__main__":
    # Resta in ascolto per ~50 minuti: un ✅ viene letto in pochi secondi invece che al giro successivo
    # (GitHub fa partire i giri programmati anche con ore di ritardo).
    import time, traceback
    minuti = int(os.environ.get("ASCOLTO_MINUTI", "50"))
    fine = time.time() + minuti * 60
    ultimo_pronte = time.time()
    analisi = None  # filo dell'analisi dei link /linka
    while True:
        if time.time() - ultimo_pronte > 180:  # video nuovi prodotti mentre ascolto: entrano nel carosello
            carosello.aggiorna_pronte()
            ultimo_pronte = time.time()
        try:
            main(attesa=25 if minuti else 0)
        except Exception:
            traceback.print_exc()
            time.sleep(20)
        analisi = avvia_ispirazioni(analisi)
        if time.time() > fine:
            break
