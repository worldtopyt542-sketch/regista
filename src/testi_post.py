"""Testo del post su misura per ogni piattaforma (Jaja, 09/12), costruito dai testi del gruppo (titolo, descrizione,
hashtag, crediti): nessuna chiamata in piu' a Gemini, vale anche per i video gia' pronti.
- YouTube: titolo con un'emoji del soggetto; in descrizione #shorts + 2 hashtag del soggetto (YouTube mostra i primi 3).
- TikTok: prima riga gancio con emoji, 4 hashtag del soggetto + quello del brand, niente #shorts.
- Instagram: prima riga d'impatto, invito a salvare e condividere (spinge la diffusione), 5 hashtag, niente #shorts.
- Eventi (Andrea 01/01): nei giorni di eventi_post.json (es. Capodanno) una frase e gli hashtag dell'evento (evento).
- Tutti (Fra 14/12): fonti in due righe corte in fondo (fonti_breve) e una curiosita' extra vera (bonus)."""

# emoji del soggetto: la prima regola che trova una parola (in EN, IT o ES) nel titolo o nella descrizione
EMOJI = [
    (("black hole", "buco nero", "buchi neri", "agujero negro", "agujeros negros", "ब्लैक होल", "कृष्ण विवर"), "🕳️"),
    (("sound", "suono", "suoni", "sonido", "sonidos", "listen", "ascolta", "escucha"), "🔊"),
    (("supernova", "explod", "esplod", "neutron", "neutroni", "neutrones", "magnetar", "pulsar"), "💥"),
    (("galax", "galass", "nebul", "milky way", "via lattea", "vía láctea", "universe", "universo", "आकाशगंगा", "ब्रह्मांड"), "🌌"),
    (("rocket", "razzo", "razzi", "cohete", "launch", "lancio", "lanzamiento", "mission", "missione", "misión",
      "starship", "spacex", "artemis", "apollo", "astronaut", "astronauta", "रॉकेट", "मिशन", "अंतरिक्ष यात्री", "इसरो"), "🚀"),
    (("asteroid", "comet", "cometa", "meteor", "meteora", "meteorito"), "☄️"),
    (("moon", "luna", "lune", "lunas", "चंद्रमा", "चाँद", "चांद"), "🌕"),
    (("sun", "sole", " sol ", "solar flare", "brillamento", "llamarada", "सूरज", "सूर्य"), "☀️"),
    (("star", "stella", "stelle", "estrella", "estrellas"), "⭐"),
    (("earth", "terra", "tierra"), "🌍"),
    (("telescope", "telescopio", "webb", "hubble"), "🔭"),
    (("planet", "pianet", "planeta", "saturn", "jupiter", "giove", "júpiter", "mars", "marte", "venus", "venere",
      "neptun", "nettuno", "uranus", "urano", "mercur", "exoplanet", "esopianet", "exoplaneta", "ग्रह", "मंगल", "शनि", "बृहस्पति"), "🪐"),
]
INVITO_IG = {
    "en": "💾 Save it for later · 📤 Send it to someone who needs to see this",
    "it": "💾 Salvalo per dopo · 📤 Mandalo a chi deve assolutamente vederlo",
    "es": "💾 Guárdalo para después · 📤 Envíaselo a quien tiene que verlo",
    "hi": "💾 बाद के लिए सेव करें · 📤 उस दोस्त को भेजें जिसे यह ज़रूर देखना चाहिए",
}
# domanda finale (Fra 12/12: 0 commenti su 21 post): i commenti spingono la distribuzione su tutti e tre i social
DOMANDA = {
    "en": "💬 Which one surprised you the most? Tell me in the comments 👇",
    "it": "💬 Quale ti ha sorpreso di più? Scrivilo nei commenti 👇",
    "es": "💬 ¿Cuál te sorprendió más? Cuéntamelo en los comentarios 👇",
    "hi": "💬 आपको सबसे ज़्यादा किसने चौंकाया? कमेंट में बताइए 👇",
}
FISSI = {"#shorts", "#short"}


# ---------- fonti in breve (Fra 14/12: troppe righe di fonti su Instagram) ----------
# Una riga "📚 Fonti: NASA, ESA, Wikipedia" (dove abbiamo verificato i dati) e una "🎥 Video: ..." (chi ha girato
# le immagini). I CC BY tengono autore, licenza e link corto (CC BY lo chiede); NASA, Pexels e Pixabay solo il nome.
FONTI_SEP = "\n\n📚"  # fatti.con_fonti: da qui in giu' la descrizione ha i siti delle verifiche
ETICHETTE = {
    "en": ("Sources", "Video", "public domain", "original animation", "not endorsed by NASA", "Bonus fact", "edited"),
    "it": ("Fonti", "Video", "pubblico dominio", "animazione originale", "NASA non sponsorizza il canale", "Curiosità extra", "modificato"),
    "es": ("Fuentes", "Video", "dominio público", "animación original", "sin respaldo de NASA", "Dato extra", "editado"),
    "hi": ("स्रोत", "वीडियो", "पब्लिक डोमेन", "ओरिजिनल एनिमेशन", "NASA इस चैनल का समर्थन नहीं करता", "बोनस तथ्य", "एडिट किया गया"),
}
SITI = {"nasa.gov": "NASA", "esa.int": "ESA", "eso.org": "ESO", "wikipedia.org": "Wikipedia", "jpl.nasa.gov": "NASA",
        "esahubble.org": "ESA/Hubble", "esawebb.org": "ESA/Webb", "space.com": "Space.com", "britannica.com": "Britannica",
        "noaa.gov": "NOAA", "spacex.com": "SpaceX", "isro.gov.in": "ISRO", "nationalgeographic.com": "National Geographic",
        "science.nasa.gov": "NASA", "cnes.fr": "CNES", "jaxa.jp": "JAXA", "nature.com": "Nature", "sciencedirect.com": "ScienceDirect"}


def _etichette(lingua):
    return ETICHETTE.get(lingua) or ETICHETTE["en"]


def _corto(url):
    import re
    return re.sub(r"^https?://(www\.)?", "", url.strip()).rstrip("/")


def _sito(dominio):
    d = _corto(dominio).split("/")[0].lower()
    for k, v in sorted(SITI.items(), key=lambda kv: -len(kv[0])):
        if d == k or d.endswith("." + k):
            return v
    return d


def corpo_e_fonti(desc):
    """(descrizione senza i siti delle verifiche, nomi dei siti) da una descrizione di fatti.con_fonti."""
    desc = desc or ""
    i = desc.find(FONTI_SEP)
    if i < 0:
        return desc, []
    riga = desc[i + len(FONTI_SEP):].strip().split("\n")[0]
    siti = riga.split(":", 1)[-1] if ":" in riga else riga
    nomi = [_sito(s) for s in siti.split(",") if s.strip()]
    return desc[:i].rstrip(), list(dict.fromkeys(nomi))


def _video(credito):
    """[(nome, cc_by, link)] e se c'e' NASA, da qualunque formato di crediti (clipper, fatti, ambient, caroselli)."""
    import re
    out, nasa = [], False
    for r in (credito or "").splitlines():
        r = r.strip().lstrip("-• ").strip()
        if not r or r.endswith(":") and len(r) < 25:
            continue
        basso = r.lower()
        if "does not endorse" in basso or basso.startswith("license:") or "nasa footage is public domain" in basso:
            nasa = nasa or "nasa" in basso
            continue
        r = re.sub(r"^(🎥|📸)\s*(footage|images|original)?:?\s*", "", r, flags=re.I)
        url = (re.search(r"https?://\S+", r) or [None])[0]
        cc = "cc by" in basso or "creativecommons" in basso or "\" by " in r  # clipper: solo YouTube CC BY
        if "\" by " in r:  # clipper: Original: "titolo" by Autore — url
            nome = r.rsplit("\" by ", 1)[-1].split(" — ")[0].strip()
        elif basso.startswith("wikimedia commons"):  # foto vere (foto_vere.py) di pubblico dominio o CC0
            nome = "Wikimedia Commons"
        elif " via wikimedia commons" in basso:  # CC BY: prima il nome dell'autore
            nome = r.split(" (")[0].strip()
        elif "nasa" in basso.split(":")[0] or (url and "nasa.gov" in url and not cc):
            nome, nasa = "NASA", True
        elif "pexels" in basso:
            nome = "Pexels"
        elif "pixabay" in basso:
            nome = "Pixabay"
        elif basso.startswith("original") or "animazione originale" in basso:
            nome = None  # animazione nostra
        else:
            nome = re.split(r"\s*[(,:]", r)[0].strip()[:70] or None
        if cc:  # la versione della licenza e' quella della riga (foto Commons: CC BY 2.0, 3.0...), non sempre 4.0
            cc = (re.search(r"cc by (\d\.\d)", basso) or [None, "4.0"])[1]
        out.append((nome, cc, _corto(url) if cc and url else ""))
    return out, nasa


def fonti_breve(credito, siti=(), lingua="en"):
    """Al massimo due righe: '📚 Fonti: NASA, ESA, Wikipedia' e '🎥 Video: NASA (pubblico dominio), ESA/Hubble
    (CC BY 4.0, link)'. Niente piu' un credito per riga con l'URL lungo."""
    et = _etichette(lingua)
    video, nasa = _video(credito)
    pezzi, cc = [], {}
    for nome, is_cc, link in video:
        if nome is None:
            nome = et[3]
        if is_cc:
            suoi = cc.setdefault((nome, is_cc), [])
            if link and link not in suoi:
                suoi.append(link)
        elif nome not in pezzi:
            pezzi.append(nome)
    pezzi = [f"NASA ({et[2]})" if p == "NASA" else p for p in pezzi]
    pezzi += [f"{n} (CC BY {ver}, {et[6]}{', ' + ' '.join(l[:3]) if l else ''})" for (n, ver), l in cc.items()]
    righe = []
    if siti:
        righe.append(f"📚 {et[0]}: " + ", ".join(list(dict.fromkeys(siti))[:5]))
    if pezzi:
        righe.append(f"🎥 {et[1]}: " + ", ".join(pezzi) + (f" · {et[4]}" if nasa else ""))
    return "\n".join(righe) if righe else (credito or "").strip()


RADICI = {"explod", "esplod", "galax", "galass", "nebul", "pianet", "mercur", "neptun", "exoplanet", "esopianet",
          "astronaut", "asteroid", "comet", "meteor"}  # radici: valgono come inizio di parola (galaxy, galassie...)


def emoji(titolo, desc=""):
    """Parole intere (con plurale in -s/-es), le RADICI come inizio di parola: "star" non scatta su "start"."""
    import re
    t = f" {titolo} {desc} ".lower()
    for parole, e in EMOJI:
        for p in parole:
            p = p.strip()
            if any("\u0900" <= ch <= "\u097f" for ch in p):  # devanagari: niente maiuscole ne' plurali in -s
                if p in t:
                    return e
                continue
            fine = "" if p in RADICI else r"(?:s|es)?\b"
            if re.search(r"\b" + re.escape(p) + fine, t):
                return e
    return "🌌"


def _tags(tags, brand_tag="#planetoffscale"):
    """(hashtag del soggetto, hashtag del brand) dalla stringa degli hashtag del gruppo."""
    lista = [h if h.startswith("#") else "#" + h for h in (tags.split() if isinstance(tags, str) else tags or []) if h.strip("#")]
    brand = next((h for h in lista if h.lower() == brand_tag.lower()), brand_tag)
    soggetto = [h for h in dict.fromkeys(lista) if h.lower() not in FISSI and h.lower() != brand.lower()]
    return soggetto, brand


def _unisci(*pezzi):
    return "\n\n".join(p.strip() for p in pezzi if p and p.strip())


def domanda(lingua):
    return DOMANDA.get(lingua) or DOMANDA["en"]


def bonus(titolo, desc="", lingua="en"):
    """Una curiosita' vera in piu' sullo stesso soggetto (bonus_post.json, per emoji): lo spazio liberato dalle fonti
    va a qualcosa che fa salvare e commentare. Scelta fissa per titolo, cosi' lo stesso video ha sempre la stessa."""
    import json, os, zlib
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bonus_post.json"), encoding="utf-8") as f:
            banca = json.load(f)
    except (OSError, ValueError):
        return ""
    e = emoji(titolo, desc)
    fatti = [x.get(lingua) for x in banca.get(e) or banca.get("🌌") or [] if x.get(lingua)]
    fatti = [x for x in fatti if x[:40].lower() not in (desc or "").lower()]
    if not fatti:
        return ""
    return f"🤯 {_etichette(lingua)[5]}: " + fatti[zlib.crc32(titolo.encode()) % len(fatti)]


def evento(titolo, lingua="en", adesso=None):
    """(frase, hashtag) dell'evento in corso nell'ora locale del canale, da eventi_post.json; ("", []) negli altri giorni.
    La frase e' fissa per titolo: lo stesso video ha sempre la stessa, video diversi no."""
    import datetime as dt, json, os, zlib
    from zoneinfo import ZoneInfo
    radice = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    try:
        with open(os.path.join(radice, "eventi_post.json"), encoding="utf-8") as f:
            eventi = json.load(f)["eventi"]
        with open(os.path.join(radice, "config.json"), encoding="utf-8") as f:
            orari = json.load(f)["pubblica"]["orari"]
        tz = ZoneInfo((orari.get(lingua) or orari["en"])["tz"])
        oggi = (adesso or dt.datetime.now(dt.timezone.utc)).astimezone(tz).date().isoformat()
        for ev in eventi:
            if ev["dal"] <= oggi <= ev["al"]:
                frasi = ev.get("frasi", {}).get(lingua) or [""]
                return frasi[zlib.crc32(titolo.encode()) % len(frasi)], list(ev.get("hashtag", {}).get(lingua) or [])
    except (OSError, ValueError, KeyError):  # un file sbagliato non ferma mai un post
        pass
    return "", []


def _componi(limite, prima, dopo, vede="", festa=""):
    """prima + riga "cosa si vede" + dopo, con la frase dell'evento dopo il primo pezzo. Se non ci sta, salta prima
    la riga e poi la frase: crediti e hashtag non si tagliano per loro."""
    for v, f in ((vede, festa), ("", festa), ("", "")):
        testo = _unisci(prima[0], f, *prima[1:], v, *dopo)
        if len(testo) <= limite:
            break
    return testo[:limite]


def per_piattaforma(servizio, titolo, desc, tags, credito, lingua="en", invito=None, vede=""):
    """(titolo, testo) del post per 'youtube', 'tiktok' o 'instagram'. vede: riga di accessibile.riga_video."""
    desc, siti = corpo_e_fonti(desc)  # i siti delle verifiche vanno nella riga corta delle fonti, in fondo
    credito = fonti_breve(credito, siti, lingua)
    extra = bonus(titolo, desc, lingua)
    e = emoji(titolo, desc)
    soggetto, brand = _tags(tags)
    festa, tag_festa = evento(titolo, lingua)
    visti = {h.lower() for h in tag_festa}
    soggetto = [h for h in soggetto if h.lower() not in visti]
    n = max(0, 4 - len(tag_festa))  # TikTok e Instagram: 5 hashtag in tutto, anche nei giorni di festa
    titolo_e = titolo if e in titolo else f"{titolo} {e}"
    if servizio == "youtube":
        h = " ".join(["#shorts"] + soggetto[:2] + tag_festa[:1] + [brand])
        return titolo_e[:100], _componi(4900, (desc, extra, domanda(lingua)), (h, credito), vede, festa)
    if servizio == "instagram":
        inv = (invito or {}).get(lingua) or INVITO_IG.get(lingua) or INVITO_IG["en"]
        h = " ".join(soggetto[:n] + tag_festa[:4] + [brand])
        return titolo_e[:100], _componi(2150, (f"{e} {titolo}", desc, extra, domanda(lingua), inv), (credito, h), vede, festa)
    if servizio == "tiktok":
        h = " ".join(soggetto[:n] + tag_festa[:4] + [brand])
        return titolo_e[:90], _componi(2150, (f"{e} {titolo}", desc, extra, domanda(lingua)), (h, credito), vede, festa)
    return titolo, _unisci(titolo, desc, tags, credito)


def tutti(servizi, titolo, desc, tags, credito, lingua="en", invito=None, vede=""):
    return {s: per_piattaforma(s, titolo, desc, tags, credito, lingua, invito, vede) for s in servizi}
