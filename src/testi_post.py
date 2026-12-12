"""Testo del post su misura per ogni piattaforma (Jaja, 09/12), costruito dai testi del gruppo (titolo, descrizione,
hashtag, crediti): nessuna chiamata in piu' a Gemini, vale anche per i video gia' pronti.
- YouTube: titolo con un'emoji del soggetto; in descrizione #shorts + 2 hashtag del soggetto (YouTube mostra i primi 3).
- TikTok: prima riga gancio con emoji, 4 hashtag del soggetto + quello del brand, niente #shorts.
- Instagram: prima riga d'impatto, invito a salvare e condividere (spinge la diffusione), 5 hashtag, niente #shorts."""

# emoji del soggetto: la prima regola che trova una parola (in EN, IT o ES) nel titolo o nella descrizione
EMOJI = [
    (("black hole", "buco nero", "buchi neri", "agujero negro", "agujeros negros"), "🕳️"),
    (("sound", "suono", "suoni", "sonido", "sonidos", "listen", "ascolta", "escucha"), "🔊"),
    (("supernova", "explod", "esplod", "neutron", "neutroni", "neutrones", "magnetar", "pulsar"), "💥"),
    (("galax", "galass", "nebul", "milky way", "via lattea", "vía láctea", "universe", "universo"), "🌌"),
    (("rocket", "razzo", "razzi", "cohete", "launch", "lancio", "lanzamiento", "mission", "missione", "misión",
      "starship", "spacex", "artemis", "apollo", "astronaut", "astronauta"), "🚀"),
    (("asteroid", "comet", "cometa", "meteor", "meteora", "meteorito"), "☄️"),
    (("moon", "luna", "lune", "lunas"), "🌕"),
    (("sun", "sole", " sol ", "solar flare", "brillamento", "llamarada"), "☀️"),
    (("star", "stella", "stelle", "estrella", "estrellas"), "⭐"),
    (("earth", "terra", "tierra"), "🌍"),
    (("telescope", "telescopio", "webb", "hubble"), "🔭"),
    (("planet", "pianet", "planeta", "saturn", "jupiter", "giove", "júpiter", "mars", "marte", "venus", "venere",
      "neptun", "nettuno", "uranus", "urano", "mercur", "exoplanet", "esopianet", "exoplaneta"), "🪐"),
]
INVITO_IG = {
    "en": "💾 Save it for later · 📤 Send it to someone who needs to see this",
    "it": "💾 Salvalo per dopo · 📤 Mandalo a chi deve assolutamente vederlo",
    "es": "💾 Guárdalo para después · 📤 Envíaselo a quien tiene que verlo",
}
# domanda finale (Fra 12/12: 0 commenti su 21 post): i commenti spingono la distribuzione su tutti e tre i social
DOMANDA = {
    "en": "💬 Which one surprised you the most? Tell me in the comments 👇",
    "it": "💬 Quale ti ha sorpreso di più? Scrivilo nei commenti 👇",
    "es": "💬 ¿Cuál te sorprendió más? Cuéntamelo en los comentarios 👇",
}
FISSI = {"#shorts", "#short"}


RADICI = {"explod", "esplod", "galax", "galass", "nebul", "pianet", "mercur", "neptun", "exoplanet", "esopianet",
          "astronaut", "asteroid", "comet", "meteor"}  # radici: valgono come inizio di parola (galaxy, galassie...)


def emoji(titolo, desc=""):
    """Parole intere (con plurale in -s/-es), le RADICI come inizio di parola: "star" non scatta su "start"."""
    import re
    t = f" {titolo} {desc} ".lower()
    for parole, e in EMOJI:
        for p in parole:
            p = p.strip()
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


def per_piattaforma(servizio, titolo, desc, tags, credito, lingua="en", invito=None):
    """(titolo, testo) del post per 'youtube', 'tiktok' o 'instagram'."""
    e = emoji(titolo, desc)
    soggetto, brand = _tags(tags)
    titolo_e = titolo if e in titolo else f"{titolo} {e}"
    if servizio == "youtube":
        h = " ".join(["#shorts"] + soggetto[:2] + [brand])
        return titolo_e[:100], _unisci(desc, domanda(lingua), h, credito)[:4900]
    if servizio == "instagram":
        inv = (invito or {}).get(lingua) or INVITO_IG.get(lingua) or INVITO_IG["en"]
        h = " ".join(soggetto[:4] + [brand])
        return titolo_e[:100], _unisci(f"{e} {titolo}", desc, domanda(lingua), inv, credito, h)[:2150]
    if servizio == "tiktok":
        h = " ".join(soggetto[:4] + [brand])
        return titolo_e[:90], _unisci(f"{e} {titolo}", desc, domanda(lingua), h, credito)[:2150]
    return titolo, _unisci(titolo, desc, tags, credito)


def tutti(servizi, titolo, desc, tags, credito, lingua="en", invito=None):
    return {s: per_piattaforma(s, titolo, desc, tags, credito, lingua, invito) for s in servizi}
