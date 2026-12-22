# ==== COMUNE: percorsi, stato, brand kit, lingue, didascalie, gruppi di clip pronte ====
# Il "prodotto" e' replicabile: per un nuovo canale si cambia solo il blocco "brand" (+ assets) in config.json.
import datetime, json, os, secrets

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = os.path.join(RADICE, "config.json")
ARCHIVIO = os.path.join(RADICE, "archivio.json")
PRONTE = os.path.join(RADICE, "pronte")
ISPIRAZIONI = os.path.join(RADICE, "ispirazioni.json")  # video di altri canali mandati con /linka (src/ispirazione.py)
LINEE_GUIDA = os.path.join(RADICE, "linee_guida.json")  # cosa e' piaciuto / non piaciuto (scritto da src/feedback.py)  # un file per gruppo di clip (scritto da clipper/fatti, letto da pubblica)

BOTTONI = [[{"text": "✅ Pubblica", "callback_data": "ok"}, {"text": "❌ Scarta", "callback_data": "no"}]]


def carica(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def salva(path, dati):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False, indent=1)


BRAND_BASE = {
    "nome": "Planet Off Scale",
    "handle": "@planetoffscale",
    "colore": "#FFD400",
    "logo_video": "assets/logo_video.png",
    "logo_generato": True,  # bollino/scritta disegnati da src/logo.py col colore del video
    "font": "Inter Display Black",
    "nicchia": "viral videos",
    "tono": "awe-struck documentary narrator: short, vivid, factual sentences",
    "hashtag_fissi": ["#shorts"],
    "cta": {"en": "FOLLOW FOR MORE"},
}


def brand(cfg=None):
    cfg = carica(CONFIG, {}) if cfg is None else cfg
    return {**BRAND_BASE, **(cfg.get("brand") or {})}


def lingue(cfg):
    return cfg.get("lingue") or {"en": {"nome": "English", "voce": "en-US-GuyNeural"}}


FONT_FILE = {  # nome del font (come lo chiama libass) -> file in assets/fonts (licenza OFL)
    "Inter Display Black": "InterDisplay-Black.otf",
    "Mukta ExtraBold": "Mukta-ExtraBold.ttf",  # Hindi: Inter non ha la devanagari; Mukta ha devanagari E latino (OFL)
}


def font_lingua(cod, cfg=None):
    """Font delle scritte di quella lingua: config lingue.<cod>.font, altrimenti quello del brand."""
    cfg = carica(CONFIG, {}) if cfg is None else cfg
    return (lingue(cfg).get(cod) or {}).get("font") or brand(cfg).get("font") or BRAND_BASE["font"]


def file_font(nome=None):
    """Percorso del file di un font (per Pillow, che misura e disegna con il file e non col nome)."""
    f = FONT_FILE.get(nome or "") or FONT_FILE["Inter Display Black"]
    return os.path.join(RADICE, "assets", "fonts", f)


_SCALE = {}


def scala_font(nome=None):
    """In ASS la dimensione e' l'altezza di riga del font, non la grandezza delle lettere: Mukta ha righe molto
    alte (spazio per i segni sopra e sotto la devanagari) e a parita' di numero le lettere uscirebbero piccole.
    Fattore per cui moltiplicare le dimensioni perche' le lettere siano grandi come in Inter (1 per Inter)."""
    f = FONT_FILE.get(nome or "") or FONT_FILE["Inter Display Black"]
    if f not in _SCALE:
        from PIL import ImageFont

        def occhio(file):  # altezza delle maiuscole / altezza di riga
            font = ImageFont.truetype(os.path.join(RADICE, "assets", "fonts", file), 100)
            a, d = font.getmetrics()
            _, t, _, b = font.getbbox("H")
            return (b - t) / (a + d)
        k = occhio(FONT_FILE["Inter Display Black"]) / occhio(f)
        _SCALE[f] = 1.0 if abs(k - 1) < 0.05 else round(0.9 * k, 2)  # la devanagari ha bisogno di un po' d'aria
    return _SCALE[f]


def ammiraglia(cfg=None):
    """Lingua del canale di punta (config pubblica.ammiraglia.lingua, Fra 12/12: Hindi), o None."""
    cfg = carica(CONFIG, {}) if cfg is None else cfg
    a = (cfg.get("pubblica") or {}).get("ammiraglia") or {}
    return a.get("lingua") if a.get("lingua") in lingue(cfg) else None


def cta(cod, cfg=None):
    c = brand(cfg)["cta"]
    return c.get(cod) or c.get("en") or ""


def hashtag_lingua(cod, cfg=None):
    """Hashtag fissi di un canale-lingua (config lingue.<cod>.hashtag), es. Hindi: #hindifacts #अंतरिक्ष."""
    cfg = carica(CONFIG, {}) if cfg is None else cfg
    return list((lingue(cfg).get(cod) or {}).get("hashtag") or []) if cod else []


def hashtag(t, cfg=None, lingua=None):
    """Hashtag del video + quelli fissi del brand, senza doppioni. Con una lingua che ha i suoi hashtag fissi
    (lingue.<cod>.hashtag) si alternano a quelli del soggetto, cosi' anche YouTube (mostra i primi) li vede."""
    video, propri, marchio = list(t.get("hashtags") or []), hashtag_lingua(lingua, cfg), brand(cfg)["hashtag_fissi"]
    if propri:
        misti = [h for k in range(max(len(video), len(propri))) for h in (video[k:k + 1] + propri[k:k + 1])]
        tags = misti[:max(0, 8 - len(marchio))] + marchio
    else:
        tags = video + marchio
    return list(dict.fromkeys("#" + h.lstrip("#").replace(" ", "") for h in tags if h.strip("# ")))[:8]


def attribuzione(fonte):
    """Riga di credito per il post. CC BY chiede: autore, link alla fonte, licenza, e che e' stato modificato."""
    if not fonte:
        return ""
    lic, aut, url = fonte.get("licenza", ""), fonte.get("autore", ""), fonte.get("url", "")
    if lic == "CC BY":
        return f"🎥 Original: \"{fonte.get('titolo', '')[:80]}\" by {aut} — {url}\nLicense: CC BY 4.0 (creativecommons.org/licenses/by/4.0) · edited (cut, captions, music levels)"
    if lic == "Public domain":
        return f"🎥 Footage: {aut} (public domain){' — ' + url if url else ''}" + \
               ("\nNASA does not endorse this channel." if "NASA" in aut else "")
    return f"🎥 Footage: {aut}{' — ' + url if url else ''}"


def didascalia(t, cod, credito, extra=""):
    """Testo che accompagna il video su Telegram (per chi approva). Il Pubblicatore usa il file del gruppo."""
    return (f"{t['titolo']}\n\n{t.get('descrizione', '')}\n\n{' '.join(hashtag(t))}\n\n"
            f"🔥 {extra} · {cod.upper()} · Credit: {credito}")[:1000]


def nuovo_gruppo():
    return datetime.datetime.utcnow().strftime("%y%m%d%H%M") + secrets.token_hex(2)


def salva_gruppo(g):
    """Ogni gruppo e' un file nuovo: nessun conflitto git fra i workflow che producono e quello che pubblica."""
    salva(os.path.join(PRONTE, g["id"] + ".json"), g)


def gruppi():
    if not os.path.isdir(PRONTE):
        return {}
    out = {}
    for f in sorted(os.listdir(PRONTE)):
        if f.endswith(".json"):
            g = carica(os.path.join(PRONTE, f), None)
            if g and g.get("id"):
                out[g["id"]] = g
    return out


def pulisci_gruppi(giorni=21):
    """Chi produce cancella i propri gruppi vecchi (il Pubblicatore non scrive mai in pronte/)."""
    if not os.path.isdir(PRONTE):
        return
    limite = datetime.datetime.utcnow() - datetime.timedelta(days=giorni)
    for f in os.listdir(PRONTE):
        p = os.path.join(PRONTE, f)
        g = carica(p, {}) if f.endswith(".json") else {}
        try:
            if datetime.datetime.fromisoformat(g.get("creato", "")) < limite:
                os.remove(p)
        except ValueError:
            pass


def soglia_auto(cfg):
    """Punteggio sopra il quale un gruppo va in programma senza ✅ (None = sempre approvazione manuale)."""
    s = (cfg.get("pubblica") or {}).get("auto_pubblica_sopra")
    return None if s in (None, "", 0) else int(s)


def destinatari(chat_id=None):
    """Chi riceve i video: il proprietario (archivio.json) + i membri autorizzati da lui (pubblica.json -> membri)."""
    proprietario = chat_id or carica(ARCHIVIO, {}).get("chat_id")
    membri = carica(os.path.join(RADICE, "pubblica.json"), {}).get("membri") or {}
    return list(dict.fromkeys([c for c in [proprietario, *[int(m) for m in membri]] if c]))


def linee_guida():
    """Regole imparate dai feedback del team (👍/👎 e vocali): le leggono i generatori."""
    return carica(LINEE_GUIDA, {}) or {}


def stile_unito():
    """Stile del look: i vostri 👍/👎 (linee_guida.json) contano di piu'; le views (statistiche.json) aggiungono
    preferenze e scarti solo dove voi non avete deciso niente."""
    lg = linee_guida().get("stile") or {}
    try:
        import statistiche
        sv = statistiche.stile()
    except Exception:
        sv = {}
    out = dict(lg)
    for k in ("palette_preferite", "musiche_preferite", "palette_evitare", "musiche_evitare"):
        tema = k.split("_")[0]
        deciso = set(lg.get(f"{tema}_preferite") or []) | set(lg.get(f"{tema}_evitare") or [])
        out[k] = list(dict.fromkeys(list(lg.get(k) or []) + [x for x in sv.get(k) or [] if x not in deciso]))
    return out


def ispirazioni():
    return carica(ISPIRAZIONI, {})


def spunti_ispirazione(massimo=8):
    """Regole prese dai video mandati con /linka, le piu' recenti prima, senza doppioni."""
    out = []
    for rec in reversed(ispirazioni().get("lista") or []):
        out += [s for s in rec.get("spunti") or [] if s not in out]
    return out[:massimo]


def idee_ispirate():
    """Video nostri nati dai link /linka, in formato scaletta (n da 10001): fatti.prossime li fa per primi."""
    return [i for rec in ispirazioni().get("lista") or [] for i in rec.get("idee") or []]


def regole_prompt():
    lg = linee_guida()
    regole, prove = lg.get("regole") or [], lg.get("da_provare") or []
    testo = ""
    if regole:
        testo += ("\n\nTEAM FEEDBACK on previous videos (both owners agree: follow these rules strictly, "
                  "they override the defaults above):\n" + "\n".join(f"- {r}" for r in regole[:15]))
    try:
        import statistiche
        views = statistiche.lezioni()
    except Exception:
        views = []
    if views:
        testo += ("\nREAL VIEWS of our published videos say (data, not opinions: follow unless a team rule above "
                  "says otherwise):\n" + "\n".join(f"- {r}" for r in views[:8]))
    spunti = spunti_ispirazione()
    if spunti:
        testo += ("\nINSPIRATION from other creators' videos the owners loved (apply the mechanism to our topic, never "
                  "copy their titles or sentences; team rules above win):\n" + "\n".join(f"- {r}" for r in spunti))
    if prove:
        testo += "\nThe owners disagree on some points: try these compromises today:\n" + "\n".join(f"- {r}" for r in prove[:5])
    return testo


def apri_issue(titolo, testo, etichette=("feedback",)):
    """Issue su GitHub assegnata a tutti i proprietari (config.json -> team.github). Ritorna (numero, url) o None."""
    import requests
    repo, tok = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not (repo and tok):
        return None
    team = (carica(CONFIG, {}).get("team") or {}).get("github") or []
    corpo = {"title": titolo, "body": testo, "labels": list(etichette), "assignees": team}
    for tentativo in (corpo, {k: v for k, v in corpo.items() if k != "assignees"}):  # se un assegnatario non va
        try:
            r = requests.post(f"https://api.github.com/repos/{repo}/issues", json=tentativo, timeout=60,
                              headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
            if r.status_code < 300:
                return r.json()["number"], r.json()["html_url"]
            print("Issue:", r.status_code, r.text[:200])
        except Exception as e:
            print("Issue non creata:", e)
    return None


def look_ok(g, cfg=None):
    """Il video ha la grafica di oggi? (Fra, 10/12: su Telegram si propongono solo video col look aggiornato a tutte
    le modifiche chieste). Valgono i video creati da pubblica.look_dal in poi; i piu' vecchi restano in pronte/ ma
    non si votano, non si propongono e non escono da soli finche' non vengono rifatti."""
    cfg = carica(CONFIG, {}) if cfg is None else cfg
    dal = ((cfg.get("pubblica") or {}).get("look_dal") or "").strip()
    if not dal:
        return True
    creato = str((g or {}).get("creato") or "")[:19].replace(" ", "T")
    return not creato or creato >= dal[:19]  # tutti i format scrivono 'creato': senza, non si sa e si lascia passare


# ---------- controllo lingua (Fra 17/12: il carosello EN era uscito in italiano, mai piu') ----------
PAROLE_LINGUA = {
    "en": set("the of and is are was in to it that this with for you your from be by on at its than one what which "
              "would could if into how why".split()),
    "it": set("il lo la gli le di del della dei delle che è e un una per con non sono più come nel nella dal dalla "
              "questo questa anche se ti tuo sua suo".split()),
    "es": set("el la los las de del que es y un una por con para no son más como en se su lo al este esta muy "
              "también te tu".split()),
}


# parole in piu' per giudicare UNA frase (corta): solo parole che nelle altre lingue del canale non esistono o quasi
PAROLE_FRASE = {
    "en": set("the of and is are was were it that this these those with for you your from by its than what which would "
              "could into how why where when they their there has have had been more most only every wait number one two "
              "three four five years light earth sun moon planet planets stars space black hole holes follow like "
              "between over under about just can will not never but as at or if we our ever next".split()),
    "it": set("il lo gli di del della dei delle dell che è e sono ha hanno più meno come nel nella nello dal dalla sul "
              "sulla questo questa questi queste anche ogni numero uno due tre quattro cinque anni luce terra sole "
              "luna pianeta pianeti stelle stella spazio buco buchi neri nero segui aspetta fino oltre circa volte "
              "ma non per in un i al alla ai ed perché quando dove solo mai ci si c'è cosa tutto loro nostro".split()),
    "es": set("el los las del que es y son ha han más menos como en este esta estos estas también cada número uno dos "
              "tres cuatro cinco años luz tierra sol luna planeta planetas estrellas estrella espacio agujero agujeros "
              "negros negro sigue síguenos espera hasta unos veces pero no por un una al a muy cuando donde nunca se "
              "qué todo su sus nuestro nuestra hay está fue".split()),
}
# parole di piu' lingue: valgono per tutte, non sono una prova contro nessuna (22/12: "Sopravviveresti vicino a una
# magnetar? Diccelo nei commenti!" risultava spagnolo per "a" e "una", e il carosello n008 usci' senza italiano)
for _lingue, _parole in {
    ("en", "it", "es"): "a no come me",
    ("it", "es"): "un una al con la le lo se su te tu ti si mi era solo grande cielo contra tanto cosa poco",
    ("en", "it"): "in",
    ("it",): "ad alle agli allo dai dagli degli nei negli sui tra fra se sei siamo hai abbiamo stato era erano loro "
             "tuo tua suo sua cui chi quale quanto tutti tutta ancora già poi così proprio senza verso dentro sotto "
             "sopra quello quella molto poco scrivilo dillo diccelo commenti vicino mondo cielo nostra",
    ("es",): "ti te eres somos ser sido eran todos todas otra otros ya así sin dentro bajo sobre ese esa eso mucho "
             "poco dinos comentarios cerca mundo cielo tu tus nos lo le les",
}.items():
    for _k in _lingue:
        PAROLE_FRASE[_k] |= set(_parole.split())


def punti_frase(testo):
    """{cod: quante parole tipiche di quella lingua ci sono nella frase}, contate una volta sola."""
    import re
    parole = set(re.findall(r"[a-zàèéìíòóùúñü]+", (testo or "").lower()))
    return {k: len(parole & v) for k, v in PAROLE_FRASE.items()}


def frase_ok(testo, cod):
    """Come lingua_ok ma per una sola frase, quella che la voce sta per leggere: False solo se si riconosce bene
    un'altra lingua (almeno 2 parole in piu' di quella giusta). Nomi e numeri da soli non bastano per scartarla."""
    lettere = [ch for ch in testo or "" if ch.isalpha()]
    if not lettere:
        return True
    deva = sum(1 for ch in lettere if "\u0900" <= ch <= "\u097f") / len(lettere)
    if cod == "hi":
        scritte = sum(any("\u0900" <= ch <= "\u097f" for ch in p) for p in testo.split())
        return deva >= 0.3 or scritte >= 2 or len(testo.split()) < 3  # "NASA", "James Webb" restano in latino
    if deva > 0.2:
        return False
    if cod not in PAROLE_FRASE:
        return True
    punti = punti_frase(testo)
    return max(punti.values()) - punti[cod] < 2


def voce_ammessa(voce, base):
    """La voce parla solo la lingua di 'base' (config lingue.<cod>.voce)? Le voci "Multilingual" cambiano lingua da sole
    a meta' frase e pronunciano parole italiane all'inglese o alla spagnola (Fra 22/12): mai usarle."""
    return "multilingual" not in voce.lower() and voce.split("-")[0] == base.split("-")[0]


def lingua_ok(testo, cod):
    """True se il testo e' davvero nella lingua cod. Hindi: soprattutto lettere devanagari. en/it/es: le parole
    piu' comuni della lingua giusta devono battere quelle delle altre. Testi troppo corti per dirlo: True."""
    lettere = [ch for ch in testo or "" if ch.isalpha()]
    if not lettere:
        return True
    deva = sum(1 for ch in lettere if "\u0900" <= ch <= "\u097f") / len(lettere)
    if cod == "hi":
        return deva >= 0.3
    if deva > 0.2:
        return False
    if cod not in PAROLE_LINGUA:
        return True
    import re
    parole = re.findall(r"[a-zàèéìíòóùúñü']+", testo.lower())
    punti = {k: sum(p in v for p in parole) for k, v in PAROLE_LINGUA.items()}
    if max(punti.values()) < 3:
        return True  # troppo poco testo per giudicare
    return punti[cod] >= max(punti.values()) and punti[cod] > 0
