# ==== AGENT SCENEGGIATORE + chiamate Gemini (piano gratuito) ====
# scrivi(): copione del format "Off Scale Facts" (5 fatti fuori scala, voce narrante, filmati NASA / Pixabay).
import json, re, urllib.parse, urllib.request

BASE = "https://generativelanguage.googleapis.com/v1beta/"

PROMPT = """You write scripts for "{brand}", a viral YouTube Shorts / TikTok / Reels channel: {nicchia}.
Format "Off Scale Facts": a Top 5 countdown of mind-blowing, REAL facts about one theme, narrated over real footage.
Narrator voice: {tono}.

Theme for today: {tema}
Do NOT repeat any of these already-published titles: {gia_fatti}
{spunti}

Rules:
- Only well-established facts (NASA, ESA, NOAA, National Geographic, peer-reviewed science). No myths, no rumours.
  Prefer facts with a striking NUMBER or COMPARISON of scale ("big enough to fit 1,300 Earths").
- Tone: awe and wonder, energetic and fun, NOT dark or scary. Every fact must feel unbelievable
  ("bigger than...", "faster than...", "nobody expected..."), but stay TRUE.
- Total spoken text 70-85 words, NEVER more than 92 (30-35 seconds: translations get longer, the video must end
  under 40 s). Short, punchy sentences, no filler words.
- Hook: max 12 words and it must say right away WHAT the video is about. In a countdown it must say it is a top 5
  ("Top 5 ... in the universe!" or "These are the 5 ..."), plus a dare ("Wait for number one.").
  In a story it names the subject and the promise ("This is the craziest thing about Venus.").
- Each item: "nome" = its on-screen title, 1-3 words, max 16 characters (e.g. "BOOTES VOID", "TON 618"), and "testo"
  of 10-14 words that names it, gives ONE striking REAL number or scale comparison, and ends on a surprising detail.
- Each item also has "extra": 18-24 more words that go deeper on the same fact (a second real number, a "how",
  or a "why it matters"). It is ONLY spoken in the long TikTok cut (70-80 s, it MUST pass one minute), so the item must work without it.
- Every item must show something DIFFERENT on screen: never two items about the same object or picture, and
  five different footage queries.
- Finale: max 12 words: one short wow line, then a short call to action, e.g. "Like and follow for more!"
  (vary it a little).
- For each item one footage search query (2-4 plain English words) that a stock/NASA library can match,
  e.g. "solar flare", "humpback whale", "rocket launch night". No brand names.
- "soggetto": when the item is about a SPECIFIC real person, animal, spacecraft, rocket, mission, instrument or object,
  its exact English Wikipedia article title, so we can show its REAL photo: "Laika", "Ham (chimpanzee)", "Miss Baker",
  "Yuri Gagarin", "Sputnik 1". Add the clarification in brackets when the name alone is ambiguous. Leave "" for planets,
  moons, stars, galaxies, places and generic things. "query" must still be filled in, but with
  the PLACE, spacecraft or rocket of that story ("rocket launch", "space capsule"), never a stand-in for the person or
  animal (no "stray dog", "monkey" or "scientist in lab").
- "scienziato": full name of the ONE real person who discovered, photographed, measured or predicted what the item is
  about ("Edwin Hubble", "Jocelyn Bell Burnell"), only when it is well documented, else "". When you fill it in, say
  that name in "testo" or in "extra": viewers will see their portrait. Never guess, never credit a team to one person.
- "fonte": "nasa" for space/Earth-from-orbit footage, "stock" for animals, nature, weather, oceans.
- "verifica": one public URL (nasa.gov, esa.int, noaa.gov, nationalgeographic.com, britannica.com...) that supports the fact.
- "titolo": max 60 characters, catchy and searchable (the main keyword first, e.g. "5 Biggest Stars in the Universe").
- "descrizione": the post caption, 2-3 short sentences, SEO-friendly: main keywords in the first sentence, 2 REAL
  numbers from the script, end with a question to the viewer (always with its "?"; every direct question on screen or spoken ends with "?"). Never invent data.

- LANGUAGE: write every value in ENGLISH, even if the notes or the titles above are in another language.

Reply with JSON only, no markdown:
{{"titolo": "...", "descrizione": "...", "hook": "...", "hook_query": "...", "hook_fonte": "nasa",
 "items": [{{"label": "#5", "nome": "...", "testo": "...", "query": "...", "soggetto": "", "scienziato": "", "extra": "...", "fonte": "stock", "verifica": "..."}},
           ... down to "#1"],
 "finale": "...", "finale_query": "...", "finale_fonte": "nasa",
 "hashtags": ["#space", "..."]}}
"""



def _post(url, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=150) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Gemini HTTP {e.code}: {e.read().decode('utf-8', 'ignore')[:300]}")
    except (TimeoutError, OSError) as e:  # nessuna risposta in tempo o rete interrotta
        raise RuntimeError(f"Gemini HTTP 408: nessuna risposta ({e})")


ULTIMO_BUONO = None  # il modello che ha funzionato, provato per primo al video successivo
ESCLUSI = ("image", "tts", "live", "omni", "audio", "embedding", "vision", "learnlm")


def modelli_candidati(chiave, preferito=None):
    """Tutti i modelli Gemini 'flash' utilizzabili: prima gli stabili, versione piu' recente prima."""
    with urllib.request.urlopen(BASE + "models?pageSize=200&key=" + urllib.parse.quote(chiave), timeout=60) as r:
        modelli = json.loads(r.read().decode()).get("models", [])
    nomi = [m["name"].split("/")[-1] for m in modelli
            if "generateContent" in m.get("supportedGenerationMethods", [])]
    flash = [n for n in nomi if n.startswith("gemini") and "flash" in n and not any(x in n for x in ESCLUSI)]

    def chiave_ordine(n):
        v = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
        versione = float(v.group(1)) if v else 0
        instabile = any(x in n for x in ("preview", "exp", "thinking"))
        return (instabile, -versione, "lite" in n, n)

    flash.sort(key=chiave_ordine)
    if preferito and preferito in flash:
        flash.remove(preferito)
        flash.insert(0, preferito)
    return flash


def estrai_json(testo):
    testo = testo.strip()
    testo = re.sub(r"^```(?:json)?|```$", "", testo, flags=re.M).strip()
    i = testo.find("{")
    return json.JSONDecoder().raw_decode(testo[i:])[0]  # ignora testo extra dopo il JSON


PAROLE = (60, 95)  # testo parlato: 70-85 parole = video da 30-40 s anche in IT/ES
PAROLE_LUNGO = (155, 215)  # versione lunga solo TikTok (paga solo da 60 s): 160-200 parole = 68-85 s,
# con margine perche' IT/ES tradotte possono uscire piu' corte


def frasi_lunghe(s):
    """Testo della versione lunga (TikTok): gancio, ogni voce con la sua frase 'extra', finale. None se manca qualcosa."""
    items = s.get("items") or []
    if not items or not all((it.get("extra") or "").strip() for it in items):
        return None
    return [s.get("hook", "")] + [f"{it['testo'].strip()} {it['extra'].strip()}" for it in items] + [s.get("finale", "")]


def frasi_brevi(frasi, quota=0.8):
    """Versione corta (~30 s) per il canale di punta (Fra 13/12: alternare video da 30 s e piu' lunghi): stesso gancio,
    di ogni altra frase solo la prima proposizione. None se non accorcia almeno del 20%."""
    import re
    if not frasi:
        return None
    brevi = [frasi[0]] + [re.split(r"(?<=[.!?।])\s+", (f or "").strip())[0] for f in frasi[1:]]
    if sum(len(f.split()) for f in brevi) > quota * sum(len((f or "").split()) for f in frasi):
        return None
    return brevi


def errori_lungo(s):
    frasi = frasi_lunghe(s)
    if not frasi:
        return ["manca 'extra' (versione lunga TikTok)"]
    parole = sum(len(f.split()) for f in frasi)
    if not PAROLE_LUNGO[0] <= parole <= PAROLE_LUNGO[1]:
        return [f"versione lunga di {parole} parole (obiettivo 160-200)"]
    return []


def valida(s):
    errori = []
    for k in ("titolo", "hook", "hook_query", "items", "finale"):
        if not s.get(k):
            errori.append(f"manca '{k}'")
    items = s.get("items", [])
    if len(items) != 5:
        errori.append(f"{len(items)} voci invece di 5")
    for it in items:
        if not it.get("testo") or not it.get("query"):
            errori.append("voce senza testo o query")
    import comune  # la base e' in inglese: se Gemini segue la lingua delle note del team, l'inglese usciva in hindi (20/12)
    parlato = [s.get("hook"), s.get("finale"), s.get("titolo")] + [it.get(k) for it in items for k in ("testo", "extra")]
    if not all(comune.frase_ok(f or "", "en") for f in parlato):
        errori.append("copione non in inglese")
    parole = len(s.get("hook", "").split()) + len(s.get("finale", "").split()) + \
        sum(len(it.get("testo", "").split()) for it in items)
    if not PAROLE[0] <= parole <= PAROLE[1]:
        errori.append(f"{parole} parole (obiettivo 70-85)")
    return errori


def scrivi(chiave, tema, gia_fatti, modello="auto", tentativi=3, spunti=None, brand=None, regole="", lungo=False):
    """lungo=True: serve anche la versione lunga per TikTok. Se nessun tentativo la scrive bene, ritorna il primo
    script corto valido senza 'extra' (il video esce lo stesso, su TikTok va la versione corta)."""
    brand = brand or {}
    testo_spunti = ""
    if spunti:
        testo_spunti += ("\nTrending on YouTube right now for this theme (use ONLY as inspiration for the angle; "
                        "never copy titles, never mention channels): " + " | ".join(spunti[:3]))
    prompt = PROMPT.format(brand=brand.get("nome", "Planet Off Scale"), nicchia=brand.get("nicchia", ""),
                           tono=brand.get("tono", ""), tema=tema, gia_fatti="; ".join(gia_fatti[-60:]) or "none", spunti=testo_spunti) + regole
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.9, "responseMimeType": "application/json"}}
    global ULTIMO_BUONO
    candidati = modelli_candidati(chiave, ULTIMO_BUONO or (None if modello == "auto" else modello))
    if not candidati:
        raise RuntimeError("Nessun modello Gemini 'flash' disponibile per questa chiave")
    problemi, riserva = [], None
    for m in candidati:
        for t in range(tentativi):
            print(f"   Sceneggiatore: provo {m}")
            try:
                r = _post(f"{BASE}models/{m}:generateContent?key={urllib.parse.quote(chiave)}", body)
            except RuntimeError as e:
                codice = str(e)[12:15]
                if codice in ("429", "404", "403", "400", "408", "500", "503"):
                    problemi.append(f"{m}: HTTP {codice}")
                    print(f"   Sceneggiatore: {m} non utilizzabile (HTTP {codice}), provo il successivo")
                    break
                raise
            try:
                testo = "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])
                s = estrai_json(testo)
            except Exception as e:
                problemi.append(f"{m}: risposta non leggibile")
                continue
            errori = valida(s)
            if s.get("titolo", "").strip().lower() in {g.strip().lower() for g in gia_fatti}:
                errori.append("titolo gia' pubblicato")
            extra = errori_lungo(s) if lungo and not errori else []
            if not errori and not extra:
                print(f"   Sceneggiatore: script scritto con {m}")
                ULTIMO_BUONO = m
                return ordina(s)
            if not errori and riserva is None:
                riserva = s
            errori += extra
            problemi.append(f"{m}: " + "; ".join(errori))
            print(f"   Sceneggiatore: tentativo {t + 1} con {m} scartato ({'; '.join(errori)})")
    if riserva is not None:
        print("   Sceneggiatore: versione lunga non riuscita, uso lo script corto")
        for it in riserva["items"]:
            it.pop("extra", None)
        return ordina(riserva)
    raise RuntimeError("Sceneggiatore: nessun modello ha funzionato. " + " | ".join(problemi[-6:]))


def ordina(s):
    s["items"] = sorted(s["items"], key=lambda it: -int(re.sub(r"\D", "", it.get("label", "0")) or 0))
    return s


def gemini(chiave, prompt, temp=0.5, immagini=None, audio=None, giri=6):
    """Chiamata JSON generica (con fotogrammi jpg facoltativi): prova i modelli flash finche' uno risponde.
    giri=1: un solo tentativo per modello, senza attese (per chi non puo' aspettare minuti)."""
    import base64
    global ULTIMO_BUONO
    parti = [{"text": prompt}]
    for etichetta, path in immagini or []:
        parti.append({"text": etichetta})
        parti.append({"inline_data": {"mime_type": "image/jpeg",
                                      "data": base64.b64encode(open(path, "rb").read()).decode()}})
    for etichetta, path, mime in audio or []:  # vocali di Telegram (ogg/opus): Gemini li ascolta direttamente
        parti.append({"text": etichetta})
        parti.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(open(path, "rb").read()).decode()}})
    body = {"contents": [{"parts": parti}],
            "generationConfig": {"temperature": temp, "responseMimeType": "application/json"}}
    import time
    errori = []
    for giro in range(giri):  # piano gratuito: limiti al minuto (429) e sovraccarichi (503) -> aspetta e riprova
        for m in modelli_candidati(chiave, ULTIMO_BUONO):
            try:
                r = _post(f"{BASE}models/{m}:generateContent?key={urllib.parse.quote(chiave)}", body)
                out = estrai_json("".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"]))
                ULTIMO_BUONO = m
                return out
            except Exception as e:
                errori.append(f"{m}: {str(e)[:80]}")
        if giri == 1:
            break
        attesa = min(60 * (giro + 1), 180)
        print(f"   Gemini: nessun modello libero, attendo {attesa} s (giro {giro + 1}/{giri})")
        time.sleep(attesa)
    raise RuntimeError("Gemini non risponde: " + " | ".join(errori[-3:]))


def note_lingue(lingue):
    """Istruzioni in piu' per una lingua (config lingue.<cod>.traduzione), es. Hindi: devanagari, hindi parlato."""
    try:
        import comune
        L = comune.lingue(comune.carica(comune.CONFIG, {}))
    except Exception:
        return ""
    note = [f'\n"{k}": {L[k]["traduzione"]}' for k in lingue if (L.get(k) or {}).get("traduzione")]
    return "\nNotes per language:" + "".join(note) if note else ""


SENZA_LINGUA = ("hashtags", "etichette", "nomi")  # nomi propri e tag: possono restare uguali in ogni lingua
ERRORE_TRADUZIONE = ""  # ultimo errore di Gemini in traduci (fatti.py ci riconosce la quota finita)


def problemi_traduzione(v, dati, cod, ultimo=False):
    """Cosa non va nella traduzione v di dati: [] = completa e ogni frase e' davvero nella lingua cod.
    ultimo=True (ultimo tentativo): una sola frase dubbia, che non sembra inglese, passa se tutto il resto e' giusto:
    e' il controllo a sbagliare, non Gemini (22/12: il carosello n008 era uscito senza italiano)."""
    import comune
    if not isinstance(v, dict):
        return ["manca"]
    out, dubbie = [], []
    for c, orig in dati.items():
        t = v.get(c)
        if isinstance(orig, list):
            if not isinstance(t, list) or len(t) != len(orig):
                out.append(f"{c} incompleto")
                continue
        elif orig and not (isinstance(t, str) and t.strip()):
            out.append(f"{c} vuoto")
            continue
        if c in SENZA_LINGUA:
            continue
        coppie = zip(t, orig) if isinstance(orig, list) else [(t, orig)]
        for a, b in coppie:
            if b and not (isinstance(a, str) and a.strip()):
                out.append(f"{c} con una frase vuota")
            elif a and not comune.frase_ok(a, cod):
                p = comune.punti_frase(a)
                (out if a == b or p["en"] >= max(p.values()) else dubbie).append(f"{c} in un'altra lingua: {a[:50]}")
            elif a and a == b and cod in ("it", "es") and len(a.split()) >= 5 and \
                    comune.punti_frase(a)["en"] > comune.punti_frase(a)[cod]:
                out.append(f"{c} non tradotto: {a[:50]}")
    if ultimo and cod != "hi" and len(dubbie) == 1 and not out:
        return []
    return out + dubbie


def traduci(chiave, dati, lingue, tentativi=3):
    """dati: dict in inglese. lingue: {codice: nome}. Ritorna {codice: dict tradotto} SOLO per le lingue riuscite: chi
    chiama salta le altre. Mai piu' l'inglese al posto della traduzione: la voce italiana, spagnola o hindi leggeva il
    testo inglese (Fra 22/12). Dopo il primo giro si ritraducono solo le lingue sbagliate, una alla volta."""
    global ERRORE_TRADUZIONE
    ERRORE_TRADUZIONE = ""
    out, mancano = {}, dict(lingue)
    for giro in range(tentativi):
        if not mancano:
            break
        for gruppo in ([mancano] if giro == 0 else [{k: v} for k, v in mancano.items()]):
            try:
                t = _traduci(chiave, dati, gruppo)
            except Exception as e:  # gemini() ha gia' aspettato e riprovato: inutile insistere
                ERRORE_TRADUZIONE = str(e)
                print("   Traduttore:", e)
                return out
            for k in gruppo:
                v = t.get(k) if isinstance(t, dict) else None
                guai = problemi_traduzione(v, dati, k, ultimo=giro == tentativi - 1)
                if guai:
                    print(f"   Traduttore: {k} da rifare ({'; '.join(guai[:3])})")
                else:
                    out[k] = v
        mancano = {k: v for k, v in mancano.items() if k not in out}
    for k in mancano:
        print(f"   Traduttore: {k} non riuscito, questa lingua salta")
    return out


def _traduci(chiave, dati, lingue):
    prompt = ("Translate every string value of this JSON into each target language. Keep keys and list lengths "
              "IDENTICAL. Sound native and viral on Shorts/TikTok for that country, not literal. Keep proper names "
              "(NASA, SpaceX, place and species names as locals say them), numbers and units converted only if "
              "locals use other units. Every sentence must be entirely in the target language: never leave one in "
              "English. Localize hashtags. Keep each string about as short as the original "
              "(subtitles must fit on screen). EXCEPTION: \"frasi_lunghe\" is the long TikTok cut, it must last over "
              "one minute: translate it in FULL, never shorter than the original, keep every number and detail.\n"
              "Target languages: " + ", ".join(f'"{k}" = {v}' for k, v in lingue.items()) + note_lingue(lingue) +
              '\nReply JSON only: {"<code>": <translated JSON>, ...}\n\n' + json.dumps(dati, ensure_ascii=False))
    return gemini(chiave, prompt, 0.4)
