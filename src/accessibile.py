# ==== TESTO ALTERNATIVO (Fra 22/12): cosa si vede, per chi non vede e usa un lettore dello schermo ====
# - Caroselli: Instagram ha il campo vero (alt text) per ogni foto: una descrizione per slide, dai testi che stanno
#   gia' sulla slide, nella lingua del canale. Nessuna chiamata a Gemini. TikTok via Buffer non ha il campo.
# - Video: il campo non esiste (Instagram lo esclude per i Reel, Buffer non lo prevede per i video): in fondo al testo
#   del post puo' andare una riga "👁 Nel video si vede: ...". Gemini guarda alcuni fotogrammi al momento di pubblicare: una
#   chiamata per gruppo, tutte le lingue insieme, tenuta nello stato. Spenta (Fra 22/12: niente
#   descrizione nel testo del post); si accende con config pubblica.descrizione_video.
import os, tempfile

import comune

MAX_ALT = 1000  # limite di Instagram e di Buffer
MAX_RIGA = 260
FOTOGRAMMI = 8
SPENTO = False  # Gemini non ha risposto in questo giro: non si aspetta di nuovo a ogni post

PAROLE = {
    "en": {"slide": "Slide {n} of {tot}.", "foto": "Image of {nome}.", "copertina": "Cover with an image from space.",
           "buco_nero": "Illustration of a black hole surrounded by a disc of glowing gas.",
           "stella_neutroni": "Illustration of a neutron star, a small and very bright blue-white sphere.",
           "cielo": "Illustration of a starry sky.", "finale": "Closing slide with the channel logo.",
           "testo": "Text on the slide:", "generico": "Carousel \"{titolo}\".", "video": "👁 In this video:"},
    "it": {"slide": "Slide {n} di {tot}.", "foto": "Immagine di {nome}.", "copertina": "Copertina con un'immagine dello spazio.",
           "buco_nero": "Illustrazione di un buco nero circondato da un disco di gas luminoso.",
           "stella_neutroni": "Illustrazione di una stella di neutroni, una sfera bianco-azzurra piccola e luminosissima.",
           "cielo": "Illustrazione di un cielo stellato.", "finale": "Slide finale con il logo del canale.",
           "testo": "Testo sulla slide:", "generico": "Carosello \"{titolo}\".", "video": "👁 Nel video si vede:"},
    "es": {"slide": "Diapositiva {n} de {tot}.", "foto": "Imagen de {nome}.", "copertina": "Portada con una imagen del espacio.",
           "buco_nero": "Ilustración de un agujero negro rodeado por un disco de gas brillante.",
           "stella_neutroni": "Ilustración de una estrella de neutrones, una esfera blanquiazul pequeña y muy brillante.",
           "cielo": "Ilustración de un cielo estrellado.", "finale": "Diapositiva final con el logo del canal.",
           "testo": "Texto en la imagen:", "generico": "Carrusel \"{titolo}\".", "video": "👁 En el video se ve:"},
    "hi": {"slide": "स्लाइड {n}/{tot}।", "foto": "{nome} की तस्वीर।", "copertina": "अंतरिक्ष की तस्वीर वाला कवर।",
           "buco_nero": "चमकती गैस की डिस्क से घिरे ब्लैक होल का चित्रण।",
           "stella_neutroni": "न्यूट्रॉन तारे का चित्रण, एक छोटा और बेहद चमकीला नीला-सफेद गोला।",
           "cielo": "तारों भरे आसमान का चित्रण।", "finale": "चैनल के लोगो वाली आखिरी स्लाइड।",
           "testo": "स्लाइड पर लिखा है:", "generico": "कैरोसेल \"{titolo}\"।", "video": "👁 वीडियो में दिखता है:"},
}


def parole(lingua):
    return PAROLE.get(lingua) or PAROLE["en"]


def _corto(testo, massimo):
    """Taglia a fine parola."""
    testo = " ".join((testo or "").split())
    return testo if len(testo) <= massimo else testo[:massimo - 1].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


def _frasi(*pezzi):
    pezzi = [" ".join((p or "").split()) for p in pezzi]
    return " ".join(p if p[-1] in ".!?।…:" else p + "." for p in pezzi if p)


# ---------- caroselli ----------
def alt_carosello(c, lingua, foto):
    """Una descrizione per slide (copertina, fatti, finale), nello stesso ordine di caroselli.disegna.
    foto: {'copertina': ..., 0..n: ...} come in disegna (percorso, 'disegno:<soggetto>:...' o niente)."""
    w = parole(lingua)
    tot = len(c["slide"]) + 2

    def immagine(k, se_foto):
        f = foto.get(k)
        if not f:
            return w["cielo"]
        return w[str(f).split(":")[1]] if str(f).startswith("disegno:") else se_foto

    out = [_frasi(immagine("copertina", w["copertina"]), w["testo"], c["titolo"], c.get("sottotitolo"))]
    for i, s in enumerate(c["slide"]):
        out.append(_frasi(w["slide"].format(n=i + 2, tot=tot), immagine(i, w["foto"].format(nome=s["nome"])), w["testo"],
                          f"{s.get('etichetta') or ''} {s['nome']}", s["testo"]))
    out.append(_frasi(w["finale"], w["testo"] if c.get("domanda") else "", c.get("domanda")))
    return [_corto(x, MAX_ALT) for x in out]


def alt_post(v, lingua, quante):
    """Gli alt di un carosello pronto; per quelli creati prima del 22/12 (senza 'alt') una descrizione generica."""
    alt = v.get("alt") or []
    if len(alt) == quante:
        return alt
    w = parole(lingua)
    return [_corto(_frasi(w["slide"].format(n=n, tot=quante), w["generico"].format(titolo=v.get("titolo", ""))), MAX_ALT)
            for n in range(1, quante + 1)]


# ---------- video ----------
PROMPT = """These are frames, in order, of a short vertical video about space titled "{titolo}".
Write a visual description for blind and low-vision people: ONE plain sentence, max 28 words, saying what is SEEN
(subjects, colours, movement).
- Only what is really visible in the frames. If you are not sure what an object is, describe its look, don't name it.
- Ignore captions, logos, progress bar, icons and the closing like/follow screen.
- Never reveal ranking positions or which one is number 1. No hashtags, no emoji, no opinions, no "the video shows".
- Same meaning in every language, natural for a native speaker: {lingue}.
Reply JSON only: {{{chiavi}}}"""


def _estrai(video, cartella):
    import editor
    durata = editor.durata(video)
    out = []
    for i in range(FOTOGRAMMI):  # dal 6% (dopo la copertina) all'82% (prima della chiusura con like e follow)
        t = durata * (0.06 + 0.76 * i / (FOTOGRAMMI - 1))
        p = os.path.join(cartella, f"f{i}.jpg")
        editor.run(["ffmpeg", "-y", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1", "-vf", "scale=432:-2", "-q:v", "4", p])
        if os.path.exists(p):
            out.append((f"Frame {i + 1}", p))
    return out


def descrivi_video(video, titolo, chiave=None):
    """{lingua: frase} con quello che si vede nel video. {} se Gemini non risponde: il post esce lo stesso."""
    global SPENTO
    chiave = chiave or (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not chiave or SPENTO:
        return {}
    import scrittore
    L = {k: v.get("nome", k) for k, v in comune.lingue(comune.carica(comune.CONFIG, {})).items()}
    try:
        with tempfile.TemporaryDirectory() as d:
            fotogrammi = _estrai(video, d)
            if not fotogrammi:
                return {}
            r = scrittore.gemini(chiave, PROMPT.format(titolo=titolo, lingue=", ".join(f'"{k}" = {n}' for k, n in L.items()),
                                                       chiavi=", ".join(f'"{k}": "..."' for k in L)), 0.2, fotogrammi, giri=1)
        return {k: _corto(r[k], MAX_RIGA) for k in L
                if isinstance(r.get(k), str) and r[k].strip() and comune.lingua_ok(r[k], k)}
    except Exception as e:
        SPENTO = True
        print("   descrizione del video non riuscita, il post esce senza:", str(e)[:150])
        return {}


def riga_video(st, gruppo, lingua, video, titolo, cfg):
    """La riga da mettere in fondo al testo ("" se spenta o non riuscita). Una sola chiamata a Gemini per gruppo."""
    if not cfg.get("descrizione_video", False):
        return ""
    memoria = st.setdefault("si_vede", {})
    frasi = memoria.get(gruppo) if gruppo else None
    if not frasi:
        frasi = descrivi_video(video, titolo)
        if frasi and gruppo:
            memoria[gruppo] = frasi
            for vecchio in list(memoria)[:-200]:
                memoria.pop(vecchio)
    return f"{parole(lingua)['video']} {frasi[lingua]}" if frasi.get(lingua) else ""
