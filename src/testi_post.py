"""Testo del post su misura per ogni piattaforma (Jaja, 09/12), costruito dai testi del gruppo (titolo, descrizione,
hashtag, crediti): nessuna chiamata in piu' a Gemini, vale anche per i video gia' pronti.
- YouTube: titolo con un'emoji del soggetto; in descrizione #shorts + 2 hashtag del soggetto (YouTube mostra i primi 3).
- TikTok: prima riga gancio con emoji, 4 hashtag del soggetto + quello del brand, niente #shorts.
- Instagram: prima riga d'impatto, invito a salvare e condividere (spinge la diffusione), 5 hashtag, niente #shorts."""

# emoji del soggetto: la prima regola che trova una parola (in EN, IT o ES) nel titolo o nella descrizione
EMOJI = [
    (("black hole", "buco nero", "buchi neri", "agujero negro", "agujeros negros", "ब्लैक होल", "कृष्ण विवर"), "🕳️"),
    (("sound", "suono", "suoni", "sonido", "sonidos", "listen", "ascolta", "escucha", "आवाज़", "आवाज", "ध्वनि"), "🔊"),
    (("supernova", "explod", "esplod", "neutron", "neutroni", "neutrones", "magnetar", "pulsar", "सुपरनोवा", "विस्फोट", "न्यूट्रॉन"), "💥"),
    (("galax", "galass", "nebul", "milky way", "via lattea", "vía láctea", "universe", "universo", "आकाशगंगा", "ब्रह्मांड", "नेबुला"), "🌌"),
    (("rocket", "razzo", "razzi", "cohete", "launch", "lancio", "lanzamiento", "mission", "missione", "misión",
      "starship", "spacex", "artemis", "apollo", "astronaut", "astronauta", "रॉकेट", "मिशन", "अंतरिक्ष यात्री"), "🚀"),
    (("asteroid", "comet", "cometa", "meteor", "meteora", "meteorito", "क्षुद्रग्रह", "धूमकेतु", "उल्का"), "☄️"),
    (("moon", "luna", "lune", "lunas", "चंद्रमा", "चाँद", "चांद"), "🌕"),
    (("sun", "sole", " sol ", "solar flare", "brillamento", "llamarada", "सूर्य", "सूरज"), "☀️"),
    (("star", "stella", "stelle", "estrella", "estrellas", "तारा", "तारे", "तारों"), "⭐"),
    (("earth", "terra", "tierra", "पृथ्वी", "धरती"), "🌍"),
    (("telescope", "telescopio", "webb", "hubble", "टेलीस्कोप", "दूरबीन"), "🔭"),
    (("planet", "pianet", "planeta", "saturn", "jupiter", "giove", "júpiter", "mars", "marte", "venus", "venere",
      "neptun", "nettuno", "uranus", "urano", "mercur", "exoplanet", "esopianet", "exoplaneta", "ग्रह", "मंगल", "बृहस्पति", "शनि"), "🪐"),
]
INVITO_IG = {
    "en": "💾 Save it for later · 📤 Send it to someone who needs to see this",
    "it": "💾 Salvalo per dopo · 📤 Mandalo a chi deve assolutamente vederlo",
    "es": "💾 Guárdalo para después · 📤 Envíaselo a quien tiene que verlo",
    "hi": "💾 बाद के लिए सेव करें · 📤 उसे भेजें जिसे ये ज़रूर देखना चाहिए",
}
# domanda finale (Fra 12/12: 0 commenti su 21 post): i commenti spingono la distribuzione su tutti e tre i social
DOMANDA = {
    "en": "💬 Which one surprised you the most? Tell me in the comments 👇",
    "it": "💬 Quale ti ha sorpreso di più? Scrivilo nei commenti 👇",
    "es": "💬 ¿Cuál te sorprendió más? Cuéntamelo en los comentarios 👇",
    "hi": "💬 किसने आपको सबसे ज़्यादा चौंकाया? कमेंट में बताइए 👇",
}
# hashtag della lingua (per i canali con un pubblico che cerca nella sua lingua): prendono la meta' dei posti
# degli hashtag del soggetto, il resto resta al soggetto. EN/IT/ES: nessuno (i loro sono gia' quelli del soggetto).
HASHTAG_LINGUA = {
    "hi": ["#अंतरिक्ष", "#hindifacts", "#ब्रह्मांड"],
}
FISSI = {"#shorts", "#short"}


RADICI = {"explod", "esplod", "galax", "galass", "nebul", "pianet", "mercur", "neptun", "exoplanet", "esopianet",
          "astronaut", "asteroid", "comet", "meteor"}  # radici: valgono come inizio di parola (galaxy, galassie...)


def emoji(titolo, desc=""):
    """Parole intere (con plurale in -s/-es), le RADICI come inizio di parola: "star" non scatta su "start".
    Le parole in devanagari (hindi) si cercano come pezzo di testo: i segni vocalici rompono il \\b delle regex."""
    import re
    t = f" {titolo} {desc} ".lower()
    for parole, e in EMOJI:
        for p in parole:
            p = p.strip()
            if any("\u0900" <= c <= "\u097f" for c in p):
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


def _misto(soggetto, lingua, quanti):
    """`quanti` hashtag: quelli del soggetto piu' (fino a meta') quelli della lingua, senza doppioni."""
    extra = [h for h in HASHTAG_LINGUA.get(lingua, []) if h.lower() not in {s.lower() for s in soggetto}]
    n = min(len(extra), quanti // 2)
    return soggetto[:quanti - n] + extra[:n]


def per_piattaforma(servizio, titolo, desc, tags, credito, lingua="en", invito=None):
    """(titolo, testo) del post per 'youtube', 'tiktok' o 'instagram'."""
    e = emoji(titolo, desc)
    soggetto, brand = _tags(tags)
    titolo_e = titolo if e in titolo else f"{titolo} {e}"
    if servizio == "youtube":
        h = " ".join(["#shorts"] + _misto(soggetto, lingua, 2) + [brand])
        return titolo_e[:100], _unisci(desc, domanda(lingua), h, credito)[:4900]
    if servizio == "instagram":
        inv = (invito or {}).get(lingua) or INVITO_IG.get(lingua) or INVITO_IG["en"]
        h = " ".join(_misto(soggetto, lingua, 4) + [brand])
        return titolo_e[:100], _unisci(f"{e} {titolo}", desc, domanda(lingua), inv, credito, h)[:2150]
    if servizio == "tiktok":
        h = " ".join(_misto(soggetto, lingua, 4) + [brand])
        return titolo_e[:90], _unisci(f"{e} {titolo}", desc, domanda(lingua), h, credito)[:2150]
    return titolo, _unisci(titolo, desc, tags, credito)


def tutti(servizi, titolo, desc, tags, credito, lingua="en", invito=None):
    return {s: per_piattaforma(s, titolo, desc, tags, credito, lingua, invito) for s in servizi}
