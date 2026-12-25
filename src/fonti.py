# ==== AGENT SCOUT: trova clip reali con licenza libera (NASA pubblico dominio, Pixabay, Pexels) ====
import json, os, re, shutil, subprocess, urllib.parse, urllib.request

UA = {"User-Agent": "planet-off-scale-regista"}
SOSPETTI = ("©", "copyright", "courtesy of", "used with permission", "all rights reserved")


def _get_json(url, headers=None):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        dettaglio = e.read().decode("utf-8", "ignore")[:150].replace("\n", " ")
        raise RuntimeError(f"HTTP {e.code}: {dettaglio}")


def url_pulito(url):
    """Spazi, a capo e lettere accentate/apostrofi tipografici negli URL (capita su SVS) -> URL valido."""
    return urllib.parse.quote(str(url).strip(), safe=":/?&=%~#+,;@!$'()*[]")


def scarica(url, dest, max_mb=200):
    req = urllib.request.Request(url_pulito(url), headers=UA)
    with urllib.request.urlopen(req, timeout=300) as r:
        size = int(r.headers.get("Content-Length") or 0)
        if size and size > max_mb * 1024 * 1024:
            raise RuntimeError(f"file troppo grande ({size // 1048576} MB)")
        with open(dest, "wb") as f:
            shutil.copyfileobj(r, f)


def pexels(query, usati, chiave):
    """Cerca video verticali su Pexels. Licenza Pexels: uso gratuito, attribuzione gradita."""
    if not chiave:
        return None
    url = "https://api.pexels.com/videos/search?" + urllib.parse.urlencode(
        {"query": query, "orientation": "portrait", "size": "medium", "per_page": 15})
    dati = _get_json(url, {"Authorization": chiave})
    for v in dati.get("videos", []):
        vid = "pexels:" + str(v["id"])
        if vid in usati or v.get("duration", 0) < 4:
            continue
        files = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4"
                 and f.get("width") and f.get("height") and f["height"] >= f["width"]]
        if not files:
            continue
        # il piu' vicino a 1080 di larghezza, senza esagerare col peso
        files.sort(key=lambda f: abs(f["width"] - 1080))
        autore = (v.get("user") or {}).get("name", "Pexels")
        return {"id": vid, "src": files[0]["link"], "credito": "Pexels",
                "fonte": f"Video by {autore} on Pexels: {v.get('url', '')}"}
    return None


def pixabay(query, usati, chiave):
    """Pixabay video: Content License, uso gratuito anche commerciale, attribuzione gradita."""
    if not chiave:
        return None
    url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
        {"key": chiave, "q": query[:100], "per_page": 20, "safesearch": "true"})
    for v in _get_json(url).get("hits", []):
        vid = "pixabay:" + str(v["id"])
        if vid in usati or v.get("duration", 0) < 4:
            continue
        versioni = [x for x in (v.get("videos") or {}).values() if x.get("url")]
        if not versioni:
            continue
        versioni.sort(key=lambda x: abs((x.get("height") or 0) - 1080))
        return {"id": vid, "src": versioni[0]["url"], "credito": "Pixabay",
                "fonte": f"Video by {v.get('user', 'Pixabay')} on Pixabay: {v.get('pageURL', '')}"}
    return None


def nasa(query, usati):
    """NASA Image and Video Library: in genere pubblico dominio; scarta materiale di terzi."""
    url = "https://images-api.nasa.gov/search?" + urllib.parse.urlencode(
        {"q": query, "media_type": "video"})
    items = _get_json(url).get("collection", {}).get("items", [])
    for it in items[:25]:
        d = it["data"][0]
        nid = "nasa:" + d["nasa_id"]
        testo = " ".join(str(d.get(k, "")) for k in
                         ("title", "description", "secondary_creator", "photographer")).lower()
        if nid in usati or any(p in testo for p in SOSPETTI):
            continue
        try:
            assets = _get_json(it["href"])
        except Exception:
            continue
        mp4 = [a for a in assets if isinstance(a, str) and a.lower().endswith(".mp4")]
        # 1080p (veloce) o originale: 720p e meno, ritagliati in 9:16, si vedono sgranati. Prima ~orig rendeva
        # un run da 3 video piu' lungo di 90 minuti (file da 200 MB e fotogrammi 4K da estrarre)
        alt = [a.replace("http://", "https://") for pref in ("~large.mp4", "~orig.mp4")
               for a in mp4 if a.lower().endswith(pref)]
        if alt:
            return {"id": nid, "src": alt[0], "alt": alt, "credito": "NASA",
                    "fonte": f"NASA, {d.get('title', '')}: https://images.nasa.gov/details/"
                             + urllib.parse.quote(d["nasa_id"])}
    return None


AUDIO = (".mp3", ".m4a", ".wav")


PAROLE_VUOTE = {"a", "an", "the", "of", "on", "in", "at", "to", "from", "and", "its", "it", "s", "inside", "near",
                "what", "like", "sounds", "sound", "sounding", "recorded", "real", "nasa", "space"}
# un video NASA si usa per il suono solo se e' una registrazione o sonificazione (mai narrazione o musica)
VIDEO_SUONO = ("sonification", "sonified", "sounds of", "sound of", "hear ", "audio", "radio emissions",
               "plasma wave", "chorus", "whistler")


def query_suono(query):
    """Le ricerche da provare per un suono, dalla piu' precisa alla piu' larga. La NASA Image Library cerca tutte le
    parole, quindi "Saturn's radio emissions" o "a pulsar's beat" non trovavano niente (n098, 12/12)."""
    parole = [w for w in re.findall(r"[a-z0-9]+", query.lower().replace("'s ", " ")) if w not in PAROLE_VUOTE]
    prove = [query, " ".join(parole)]
    if parole:
        prove += [" ".join(parole[:2]) + " sonification", " ".join(parole[:2]) + " sound",
                  parole[0] + " sonification", parole[0] + " sound", parole[0]]
    visti, fuori = set(), []
    for q in prove:
        if q.strip() and q not in visti:
            visti.add(q)
            fuori.append(q)
    return fuori


# podcast e puntate parlate: NON sono suoni dello spazio (n098 16/12: "HWHAP Ep432 ISS Stem Cells" come Giove)
PODCAST = re.compile(r"\bep\.?\s?\d+|\bepisode\b|podcast|hwhap|houston,? we have|small steps,? giant leaps"
                     r"|gravity assist|\binterview\b|\bpanel\b|news conference|briefing")


def soggetto_suono(query):
    """La parola chiave del soggetto (saturn, jupiter, perseus, pulsar...): deve stare nel titolo del suono."""
    parole = [w for w in re.findall(r"[a-z0-9]+", query.lower().replace("'s ", " ")) if w not in PAROLE_VUOTE]
    return parole[0] if parole else ""


def pertinente(d, soggetto):
    """Un suono vale solo se il titolo (o le parole chiave) nomina il soggetto e non e' un podcast."""
    titolo = str(d.get("title", "")).lower()
    testo = titolo + " " + str(d.get("description", "")).lower()
    if PODCAST.search(testo):
        return False
    chiavi = " ".join(str(k) for k in (d.get("keywords") or [])).lower()
    return not soggetto or soggetto in titolo.replace("_", " ") or soggetto in chiavi


def _suono_da(items, usati, dest, secondi, video, soggetto=""):
    for it in items[:15]:
        d = it["data"][0]
        nid = "nasa:" + d["nasa_id"]
        testo = " ".join(str(d.get(k, "")) for k in ("title", "description", "secondary_creator")).lower()
        if nid in usati or any(p in testo for p in SOSPETTI) or not pertinente(d, soggetto):
            continue
        if video and not any(p in testo for p in VIDEO_SUONO):
            continue
        try:
            assets = [a.replace("http://", "https://") for a in _get_json(it["href"]) if isinstance(a, str)]
        except Exception:
            continue
        if video:  # il file piu' leggero basta: serve solo l'audio
            assets = [a for pref in ("~small.mp4", "~mobile.mp4", "~preview.mp4", "~medium.mp4", "~large.mp4")
                      for a in assets if a.lower().endswith(pref)]
        else:
            assets = [a for a in assets if a.lower().endswith(AUDIO)]
        if not assets:
            continue
        grezzo = dest + ".src" + os.path.splitext(assets[0])[1]
        try:
            scarica(assets[0], grezzo, max_mb=60)
            taglia_suono(grezzo, dest, secondi)
        except Exception as e:
            print("   suono non usabile:", str(e)[:120])
            continue
        usati.add(nid)
        return dest, {"id": nid, "credito": "NASA",
                      "fonte": f"NASA (sound), {d.get('title', '')}: https://images.nasa.gov/details/"
                               + urllib.parse.quote(d["nasa_id"])}
    return None, None


def nasa_suono(query, usati, dest, secondi=3.5):
    """Space Sounds: un suono VERO della NASA Image and Video Library (pubblico dominio: sonificazioni, emissioni
    radio, onde di plasma). Prova ricerche via via piu' larghe (query_suono), prima tra gli audio e poi tra i video
    che sono sonificazioni. Ritaglia `secondi` dal punto piu' forte, con dissolvenze.
    Ritorna (percorso wav, info credito) oppure (None, None)."""
    for video in (False, True):
        for q in query_suono(query):
            url = "https://images-api.nasa.gov/search?" + urllib.parse.urlencode(
                {"q": q, "media_type": "video" if video else "audio"})
            try:
                items = _get_json(url).get("collection", {}).get("items", [])
            except Exception as e:
                print("   suoni NASA:", str(e)[:120])
                continue
            wav, info = _suono_da(items, usati, dest, secondi, video, soggetto_suono(query))
            if wav:
                if q != query or video:
                    print(f"   suono trovato con '{q}'" + (" (da un video)" if video else ""))
                return wav, info
    return svs_suono(query, usati, dest, secondi)


def svs_suono(query, usati, dest, secondi=3.5):
    """Riserva per Space Sounds: sonificazioni del NASA Scientific Visualization Studio (pubblico dominio). Solo pagine
    che sono sonificazioni/registrazioni (VIDEO_SUONO) e nominano il soggetto; prima un file audio, poi il filmato
    piu' leggero con l'audio. (n098 16/12: nella Image Library nessun suono per Saturno, Giove, Perseus, pulsar)"""
    soggetto = soggetto_suono(query)
    for q in [f"{soggetto} sonification", f"{soggetto} sound"] if soggetto else []:
        try:
            risultati = svs_cerca(q)
        except Exception as e:
            print("   suoni SVS:", str(e)[:120])
            continue
        for r in risultati:
            sid = f"svs:{r.get('id')}"
            d = {"title": r.get("title", ""), "description": r.get("description", "")}
            testo = f"{d['title']} {d['description']}".lower()
            if (sid in usati or not r.get("link") or any(p in testo for p in SOSPETTI) or not any(p in testo for p in VIDEO_SUONO)
                    or not pertinente(d, soggetto)):
                continue
            try:
                pagina = svs_pagina(r["link"])
            except Exception:
                continue
            audio, film = [], []
            for g in pagina.get("media_groups") or []:
                for it in g.get("items") or []:
                    ins = it.get("instance") or it.get("media") or {}
                    url = str(ins.get("url") or "").replace("http://", "https://")
                    if url.lower().endswith(AUDIO):
                        audio.append(url)
                    elif url.lower().endswith(".mp4") and not any(x in url.lower() for x in SVS_ESCLUSI):
                        film.append(((ins.get("width") or 0) * (ins.get("height") or 0), url))
            for src in audio + [u for _, u in sorted(film)][:2]:
                grezzo = dest + ".src" + os.path.splitext(src)[1]
                try:
                    scarica(src, grezzo, max_mb=150)
                    taglia_suono(grezzo, dest, secondi)  # un filmato senza audio fallisce qui e si passa oltre
                except Exception as e:
                    print("   suono SVS non usabile:", str(e)[:120])
                    continue
                usati.add(sid)
                print(f"   suono trovato su SVS con '{q}'")
                return dest, {"id": sid, "credito": "NASA",
                              "fonte": f"NASA's Scientific Visualization Studio (sound), {d['title']}: {r['link']}"}
    return None, None


def punto_forte(path, finestra=0.5):
    """Secondo in cui il suono e' piu' forte (cosi' il pezzo scelto non e' il silenzio iniziale)."""
    out = subprocess.run(["ffmpeg", "-i", path, "-af", f"aresample=44100,asetnsamples=n={int(44100 * finestra)},astats=metadata=1:reset=1,"
                          "ametadata=print:key=lavfi.astats.Overall.RMS_level", "-f", "null", "-"],
                         capture_output=True, text=True, errors="replace").stderr
    livelli = [-200.0 if x == "-inf" else float(x) for x in re.findall(r"RMS_level=(-?[\d.]+|-inf)", out)]
    if not livelli:
        return 0.0
    return max(range(len(livelli)), key=lambda i: livelli[i]) * finestra


def taglia_suono(src, dest, secondi=3.5):
    inizio = max(0.0, punto_forte(src) - secondi / 2)
    subprocess.run(["ffmpeg", "-y", "-ss", f"{inizio:.2f}", "-i", src, "-t", f"{secondi:.2f}",
                    "-af", f"afade=t=in:d=0.15,afade=t=out:st={secondi - 0.4:.2f}:d=0.4,loudnorm=I=-16:TP=-1.5",
                    "-ac", "2", "-ar", "44100", dest], check=True, capture_output=True)
    if os.path.getsize(dest) < 10000:
        raise RuntimeError("suono troppo corto")


# Archivi ESA/Hubble, ESA/Webb ed ESO: video e animazioni spaziali con licenza CC BY 4.0 (credito obbligatorio)
ARCHIVI_ESA = (("ESA/Hubble", "https://esahubble.org"), ("ESA/Webb", "https://esawebb.org"),
               ("ESO", "https://www.eso.org/public"))
MP4_PREFERITI = ("hd_1080p25_screen", "hd_and_apple", "large_qt", "medium_podcast", "medium_flash")
NAV_ESA = {"search", "feed", "viewall", "archive", "page", "list", "category", "rss"}  # link di menu, non video
EPISODI = ("hubblecast", "webbcast", "esocast", "cs0", "chilecast")  # puntate con presentatori e titoli
MP4_ESCLUSI = ("dome", "4k", "ultra_hd", "8k", "uhd")


def _testo(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def esa_video_ids(html):
    """Id dei video in una pagina di ricerca degli archivi ESA/ESO (in ordine, senza doppioni)."""
    import re
    ids = re.findall(r'href="(?:[^"]*?)/videos/([a-z0-9-]+)/"', html)
    return list(dict.fromkeys(i for i in ids if i not in NAV_ESA and not i.isdigit()))


def esa_mp4(html):
    """Link mp4 di una pagina video, dal formato 1080p al piu' leggero; niente fulldome o 4K (troppo pesanti)."""
    import re
    tutti = list(dict.fromkeys(re.findall(r'(https?://[^"\'\s]+?\.mp4)', html)))
    tutti = [u for u in tutti if not any(x in u.lower() for x in MP4_ESCLUSI)]
    scelti = [u for pref in MP4_PREFERITI for u in tutti if f"/{pref}/" in u]
    # poi tutti gli altri formati: se il 1080p e' troppo pesante il download prova il successivo
    return [u.replace("http://", "https://") for u in scelti + [u for u in tutti if u not in scelti]]


def esa(query, usati):
    """Video ESA/Hubble, ESA/Webb ed ESO (CC BY 4.0): nebulose, galassie, buchi neri, animazioni."""
    for nome, base in ARCHIVI_ESA:
        try:
            ids = esa_video_ids(_testo(f"{base}/videos/?" + urllib.parse.urlencode({"search": query})))
        except Exception as e:
            print(f"   {nome}: ricerca non riuscita ({e})")
            continue
        ids = [v for v in ids if not v.startswith(EPISODI)]
        print(f"   {nome}: {len(ids)} video trovati per '{query}'")
        for vid in ids[:6]:
            eid = f"esa:{vid}"
            if eid in usati or vid.startswith(EPISODI):
                continue
            pagina = f"{base}/videos/{vid}/"
            try:
                alt = esa_mp4(_testo(pagina))
            except Exception as e:
                print(f"   {nome}: pagina {vid} non letta ({e})")
                continue
            if not alt:
                print(f"   {nome}: nessun mp4 in {vid}")
            if alt:
                return {"id": eid, "src": alt[0], "alt": alt, "credito": nome,
                        "fonte": f"{nome} ({vid}), CC BY 4.0, modified: {pagina}"}
    return None


# NASA Scientific Visualization Studio: animazioni scientifiche fino a 4K/8K, pubblico dominio salvo diversa indicazione.
# Da dicembre 2026 SVS vive su science.nasa.gov (svs.gsfc.nasa.gov/api risponde 301 -> pagina HTML, "Expecting value"):
# si cerca con l'API WordPress del sito, categoria SVS, e i file si leggono dalla pagina (assets.science.nasa.gov).
SVS = "https://science.nasa.gov/svs"
SVS_WP = "https://science.nasa.gov/wp-json/wp/v2/posts"
SVS_CATEGORIA = 26209  # "Scientific Visualization Studio (SVS)"
SVS_NO = ("interview", "live shot", "b-roll", "talking head")  # persone che parlano, non visualizzazioni
SVS_FILE = re.compile(r'https://assets\.science\.nasa\.gov/content/dam/science/cds/svs/[^"\'\s<>]+?\.(?:mp4|mov|webm|mp3|wav|m4a|ogg)',
                      re.I)
SVS_ESCLUSI = ("caption", "print", "_frames", "thumb", "preview", "searchweb", "dome", "8k", "4320")


def _get_text(url):
    req = urllib.request.Request(url, headers={**UA, "Accept": "text/html"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}")


def _senza_html(t):
    import html
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(t or "")))).strip()


def svs_cerca(query, quanti=15):
    """Pagine SVS su science.nasa.gov che rispondono alla ricerca: [{id, title, description, link}]."""
    url = SVS_WP + "?" + urllib.parse.urlencode({"categories": SVS_CATEGORIA, "search": query, "orderby": "relevance", "per_page": quanti,
                                                 "_fields": "id,link,title,excerpt"})
    risultati = _get_json(url)
    if not isinstance(risultati, list):
        raise RuntimeError("SVS: risposta inattesa dalla ricerca")
    return [{"id": r.get("id"), "link": r.get("link") or "", "title": _senza_html((r.get("title") or {}).get("rendered")),
             "description": _senza_html((r.get("excerpt") or {}).get("rendered"))} for r in risultati]


def svs_pagina(link):
    """I file di una pagina SVS, nella forma della vecchia API ({"media_groups": [{"items": [{"instance": ...}]}]}):
    url, media_type (Movie/Audio) e, se la pagina la scrive ("nome.mp4 (Original) MP4 1920 × 1080"), la risoluzione."""
    pagina = _get_text(link)
    testo = _senza_html(pagina)
    misure = {}
    for nome, w, h in re.findall(r"([\w.-]+\.(?:mp4|mov|webm))(?: \([^)]*\))? [A-Z0-9]+ (\d+) [×x] (\d+)", testo, re.I):
        misure.setdefault(nome, (int(w), int(h)))
    items = []
    for url in dict.fromkeys(m.group(0) for m in SVS_FILE.finditer(pagina)):
        nome = url.rsplit("/", 1)[-1]
        video = nome.lower().endswith((".mp4", ".mov", ".webm"))
        w, h = misure.get(nome, (0, 0))
        items.append({"instance": {"url": url, "media_type": "Movie" if video else "Audio", "width": w, "height": h}})
    return {"media_groups": [{"items": items}]}


def svs_mp4(pagina):
    """Filmati mp4 di una pagina SVS abbastanza nitidi per il 9:16, dal piu' leggero (1080p) al 4K; niente 8K/fulldome."""
    film = []
    for g in pagina.get("media_groups") or []:
        for it in g.get("items") or []:
            ins = it.get("instance") or it.get("media") or {}
            url, w, h = str(ins.get("url") or ""), ins.get("width") or 0, ins.get("height") or 0
            if (ins.get("media_type") != "Movie" or not url.lower().endswith(".mp4")
                    or any(x in url.lower() for x in SVS_ESCLUSI) or w > 4096 or h > 4096):
                continue
            if altezza_utile(w, h) >= MIN_VIDEO:
                film.append((w * h, url.replace("http://", "https://")))
    return list(dict.fromkeys(u for _, u in sorted(film)))


def svs(query, usati):
    """Visualizzazioni NASA SVS (pubblico dominio): pianeti, Sole, Terra, Luna, buchi neri in 1080p-4K."""
    for r in svs_cerca(query):
        sid = f"svs:{r.get('id')}"
        testo = f"{r.get('title', '')} {r.get('description', '')}".lower()
        if sid in usati or not r.get("link") or any(p in testo for p in SOSPETTI + SVS_NO):
            continue
        try:
            alt = svs_mp4(svs_pagina(r["link"]))
        except Exception:
            continue
        if alt:
            return {"id": sid, "src": alt[0], "alt": alt[:3], "credito": "NASA",
                    "fonte": f"NASA's Scientific Visualization Studio, {r.get('title', '')}: {r['link']}"}
    return None


NO_FOTO = ("infographic", "chart", "diagram", "graph", "logo", "portrait", "conference", "briefing", "poster",
           "patch", "insignia", "headshot", "award", "ceremony", "meeting", "illustration of text")


def nasa_foto(query, usati):
    """Foto NASA ad alta risoluzione (Hubble, Webb, sonde): pubblico dominio. Diventano clip con zoom lento."""
    url = "https://images-api.nasa.gov/search?" + urllib.parse.urlencode({"q": query, "media_type": "image"})
    items = _get_json(url).get("collection", {}).get("items", [])
    for it in items[:30]:
        d = it["data"][0]
        nid = "nasafoto:" + d["nasa_id"]
        testo = " ".join(str(d.get(k, "")) for k in
                         ("title", "description", "secondary_creator", "photographer", "keywords")).lower()
        if nid in usati or any(p in testo for p in SOSPETTI + NO_FOTO):
            continue
        try:
            assets = _get_json(it["href"])
        except Exception:
            continue
        jpg = [a for a in assets if isinstance(a, str) and a.lower().endswith((".jpg", ".jpeg", ".png", ".tif"))]
        alt = [a.replace("http://", "https://") for pref in ("~large.jpg", "~orig.jpg", "~orig.png", "~medium.jpg")
               for a in jpg if a.lower().endswith(pref)]
        if alt:
            return {"id": nid, "src": alt[0], "alt": alt, "credito": "NASA", "foto": True,
                    "fonte": f"NASA, {d.get('title', '')}: https://images.nasa.gov/details/"
                             + urllib.parse.quote(d["nasa_id"])}
    return None


def altezza_utile(w, h):
    """Altezza in pixel del ritaglio 9:16 piu' grande che sta nel fotogramma: e' quella che finisce a 1920."""
    return h if w * 16 >= h * 9 else w * 16 // 9


MIN_VIDEO = 1080  # sotto, il ritaglio 9:16 viene ingrandito troppo e si vede sgranato (720p -> x2,7)
MIN_FOTO = 1600   # le foto hanno anche lo zoom lento: serve margine


def dimensioni(path):
    import editor
    try:
        w, h = editor.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=width,height", "-of", "csv=p=0:s=x", path]).strip().split("x")[:2]
        return int(w), int(h)
    except Exception:
        return 0, 0


def nitida(path, minimo=MIN_VIDEO):
    return altezza_utile(*dimensioni(path)) >= minimo


def foto_in_clip(img, dest, secondi=10, minimo=MIN_FOTO):
    """Foto -> clip alta 1920 (o larga 1080) senza tagliarla: il taglio 9:16 lo fa il montaggio intorno al
    soggetto, e anche lo zoom lento. Scarta le foto troppo piccole."""
    import editor
    if not nitida(img, minimo):
        return False
    editor.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", img, "-t", str(secondi), "-r", "30",
                "-vf", "scale='if(gt(a,9/16),-2,1080)':'if(gt(a,9/16),1920,-2)',crop='trunc(iw/2)*2':'trunc(ih/2)*2',"
                "format=yuv420p",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", dest])
    return True


def varianti(query, riserva=None):
    """La query originale, poi versioni piu' semplici, poi una ricerca generica di riserva."""
    parole = [p for p in query.replace("'", "").split() if len(p) > 2]
    out = [query]
    if len(parole) > 2:
        out.append(" ".join(parole[-2:]))
    if len(parole) > 1:
        out.append(parole[-1])
    if riserva:
        out.append(riserva)
    return list(dict.fromkeys(q for q in out if q))


RISERVE = ("galaxy", "stars night sky", "earth from space", "nature")
PIANETI_NEL_VIDEO = {}  # pianeta 3D -> volte gia' usato nel video in corso (fatti.py lo azzera a ogni video)


def impronta(path, sec=None):
    """Miniatura 24x24 in grigi del fotogramma centrale: serve a scoprire la stessa immagine due volte nel video."""
    import editor, numpy as np
    try:
        t = sec if sec is not None else min(editor.durata(path) / 2, 4)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1",
                              "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,scale=24:24",
                              "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, timeout=120).stdout
        return np.frombuffer(raw, np.uint8).astype(np.float32) if len(raw) == 576 else None
    except Exception:
        return None


def doppione(a, viste, soglia=10.0):
    """True se l'impronta 'a' e' quasi uguale a una gia' vista (differenza media sotto soglia, su 255)."""
    import numpy as np
    return a is not None and any(b is not None and float(np.mean(np.abs(a - b))) < soglia for b in viste)


def trova_clip(query, fonte_preferita, usati, chiavi, cartella, n, riserva=None, testo=""):
    """Prova la query e le sue varianti piu' semplici su tutte le fonti, poi ricerche generiche:
    un segmento senza clip non deve far perdere l'intero video. 'testo' = cio' che dice la voce: Gemini scarta le
    clip che non lo mostrano (solo per la query e le sue varianti; le ricerche generiche di riserva no)."""
    mirate = varianti(query, riserva)
    for q in mirate + [r for r in RISERVE if r not in (query, riserva)]:
        if fonte_preferita == "nasa" and q not in mirate:
            # spazio senza un filmato nitido e pertinente: meglio una nebulosa generata da noi che un filmato a caso
            import animazione, pianeti, zlib
            dest = os.path.join(cartella, f"clip{n}.mp4")
            seme = zlib.crc32(f"{query}{n}".encode()) % 100000
            pianeta = pianeti.riconosci(query)
            if pianeta:  # un pianeta 3D fatto da noi e' piu' pertinente di una nebulosa
                vista = PIANETI_NEL_VIDEO.get(pianeta, 0)
                PIANETI_NEL_VIDEO[pianeta] = vista + 1
                print(f"   nessun filmato nitido per '{query}': uso un {pianeta} 3D generato (inquadratura {vista})")
                return dest, pianeti.clip_pianeta(dest, pianeta, seme, vista=vista)
            print(f"   nessun filmato nitido per '{query}': uso uno sfondo generato")
            return dest, animazione.clip_generata(dest, seme)
        tema = f"{query} ({testo})" if testo and q in mirate else ""
        try:
            return _trova_clip(q, fonte_preferita, usati, chiavi, cartella, n, tema)
        except RuntimeError as e:
            print(f"   nessuna clip per '{q}' ({str(e)[:150]}), provo una ricerca piu' semplice")
    raise RuntimeError(f"Nessuna clip trovata per '{query}' (anche con ricerche semplificate)")


SPENTE = set()  # fonti con chiave rifiutata o sito giu': non si riprovano per tutta l'esecuzione
GUASTI = {}  # fonte -> errori 503 di fila (sito sovraccarico)


CONTROLLO = """These are {n} frames, in time order, from a video clip we may use as background footage in a
cinematic space/nature Short. For EACH frame decide if it is CLEAN: real or rendered imagery (space, planets, stars,
Earth from orbit, rockets, spacecraft, nature, animals) that fills the frame. NOT clean: titles, captions, slides,
credits or any readable text; logos or watermarks; ANY person facing or talking to the camera (astronauts on the
station included), interviews, press conferences, studio or office shots; people in protective suits; spacecraft or
hardware on the ground; factories, clean rooms, labs, hangars, control rooms, station interiors full of cables;
charts and diagrams; black, white or
blank screens; heavy blur, out of focus, grainy, pixelated or low-resolution images, visible compression
blocks. Also NOT clean if it shows a DIFFERENT subject than the one the narration is about
(e.g. the Moon when the narration talks about Venus, a rocket when it talks about a quasar). Narration: {tema}
Also give, for each frame, the horizontal position of the main subject (planet, rocket, animal, astronaut...)
from 0.0 (left edge) to 1.0 (right edge), 0.5 if centred or if there is no single subject: the clip will be cropped
to a vertical 9:16 window around it.
Reply JSON only: {{"pulito": [true, false, ...], "centro_x": [0.5, ...]}} with exactly {n} values each."""


FINESTRA = 40


def pulisci_clip(path, chiave, quadri=10, tema=""):
    """Gemini guarda {quadri} fotogrammi: la clip si accorcia al tratto pulito piu' lungo, o si scarta.
    Ritorna None se va scartata, altrimenti la posizione orizzontale del soggetto (0-1) per il taglio 9:16."""
    import editor, scrittore
    dur = editor.durata(path)
    if dur < 1.5:
        return None
    if dur > FINESTRA + 5:  # clip lunghe (pacchetti NASA di minuti): si guarda fitto una finestra di 40 s
        inizio = dur * 0.15
        tmp = path + ".finestra.mp4"
        editor.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{inizio:.2f}", "-t", str(FINESTRA), "-i", path, "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", tmp])
        os.replace(tmp, path)
        dur = editor.durata(path)
    tempi = [dur * (k + 0.5) / quadri for k in range(quadri)]
    foto = []
    for k, t in enumerate(tempi):
        jpg = path + f".{k}.jpg"
        editor.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1",
                    "-vf", "scale=384:-2", jpg])
        foto.append((f"Frame {k + 1} (t={t:.0f}s)", jpg))
    try:
        risposta = scrittore.gemini(chiave, CONTROLLO.format(n=quadri, tema=tema or "space or nature"), 0.1, foto)
        esito, centri = risposta.get("pulito") or [], risposta.get("centro_x") or []
    except Exception as e:
        print(f"   controllo clip non riuscito ({str(e)[:80]}), la uso com'e'")
        return 0.5
    finally:
        for _, jpg in foto:
            try:
                os.remove(jpg)
            except OSError:
                pass
    esito = [bool(x) for x in esito][:quadri] + [False] * (quadri - len(esito))
    migliore, inizio = (0, 0), None  # (lunghezza, primo indice) del tratto pulito piu' lungo
    for k, ok in enumerate(esito + [False]):
        if ok and inizio is None:
            inizio = k
        elif not ok and inizio is not None:
            migliore = max(migliore, (k - inizio, inizio))
            inizio = None
    lung, primo = migliore
    print(f"   controllo clip: {''.join('v' if x else 'x' for x in esito)}")
    if lung < min(2, quadri):
        return None
    validi = []
    for x in centri[primo:primo + lung]:
        try:
            validi.append(min(max(float(x), 0.0), 1.0))
        except (TypeError, ValueError):
            pass
    centro = round(sum(validi) / len(validi), 3) if validi else 0.5
    print(f"   soggetto a {centro:.2f} della larghezza")
    if quadri > 2:  # si tiene solo cio' che sta FRA fotogrammi controllati, mai i bordi non visti
        a, b = tempi[primo], tempi[primo + lung - 1]
        if b - a < 2.5:
            print("   tratto pulito troppo corto")
            return None
    else:
        a, b = 0, dur
    if a > 0.5 or b < dur - 0.5:  # tiene solo il tratto pulito
        tmp = path + ".taglio.mp4"
        editor.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.2f}", "-to", f"{b:.2f}", "-i", path, "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", tmp])
        os.replace(tmp, path)
    return centro


def tratti_neri(log):
    """[(inizio, fine)] dei tratti neri dall'output di ffmpeg blackdetect."""
    import re
    return [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)]


def tratto_pulito(neri, dur):
    """Il tratto piu' lungo senza fotogrammi neri: (inizio, fine)."""
    tagli, t, migliore = sorted(neri), 0.0, (0.0, 0.0)
    for a, b in tagli + [(dur, dur)]:
        if a - t > migliore[1] - migliore[0]:
            migliore = (t, a)
        t = max(t, b)
    return migliore


def togli_neri(path):
    """Feedback: niente fotogrammi neri nei video. Toglie i tratti neri (dissolvenze al nero, schermate vuote) e tiene
    il tratto pulito piu' lungo. False se ne resta troppo poco."""
    import subprocess, editor
    try:
        dur = editor.durata(path)
    except Exception:
        return True  # non analizzabile qui: la clip resta com'e'
    r = subprocess.run(["ffmpeg", "-v", "info", "-i", path, "-an", "-vf", "blackdetect=d=0.08:pic_th=0.94:pix_th=0.08",
                        "-f", "null", "-"], capture_output=True, text=True, errors="replace")
    neri = tratti_neri(r.stderr)
    if not neri:
        return True
    a, b = tratto_pulito(neri, dur)
    if b - a < 2.0:
        return False
    a, b = a + 0.1, b - 0.1  # un margine: niente mezzo fotogramma scuro sul bordo del taglio
    tmp = path + ".senzaneri.mp4"
    editor.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.2f}", "-to", f"{b:.2f}", "-i", path, "-an",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", tmp])
    os.replace(tmp, path)
    print(f"   tolti i fotogrammi neri: tengo {a:.1f}-{b:.1f} s")
    return True


def orizzontale(path):
    import editor
    try:
        w, h = editor.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                           "-of", "csv=p=0:s=x", path]).strip().split("x")[:2]
        return int(w) > int(h)
    except Exception:
        return False


SPAZIO = ("nasa", "esa", "svs", "nasafoto")  # (poi "commons": foto libere di Wikimedia Commons, foto_vere.py)
# NASA video, ESA/Hubble/Webb/ESO, NASA SVS, foto NASA
STOCK = ("pexels", "pixabay")


def ordine_fonti(fonte_preferita, n):
    """Le fonti ruotano scena per scena (n = numero del segmento): non tutto il video da NASA. Si parte da una fonte
    diversa a ogni scena e, se non trova niente di buono, si passa alle altre."""
    def ruota(lista):
        k = n % len(lista)
        return list(lista[k:] + lista[:k])
    commons = ["commons"]  # prima di arrendersi a un'immagine generata: una foto libera che nomina il soggetto
    return ruota(SPAZIO) + commons + ruota(STOCK) if fonte_preferita == "nasa" else ruota(STOCK) + commons + ruota(SPAZIO)


def _trova_clip(query, fonte_preferita, usati, chiavi, cartella, n, tema=""):
    """'nasa' = spazio (pubblico dominio); altrimenti stock (Pixabay/Pexels: licenze d'uso gratuito).
    Le clip NASA (spesso con titoli, loghi, conferenze stampa) passano dal controllo di Gemini: fino a 4 candidate."""
    ordine = ordine_fonti(fonte_preferita, n)
    for f in ordine:
        for _ in range(4 if f == "nasa" and chiavi.get("gemini") else 3 if f in ("nasafoto", "esa", "svs") else 2 if f == "commons" else 1):
            if f in SPENTE:
                break
            try:
                if f == "nasa":
                    info = nasa(query, usati)
                elif f == "esa":
                    info = esa(query, usati)
                elif f == "svs":
                    info = svs(query, usati)
                elif f == "nasafoto":
                    info = nasa_foto(query, usati)
                elif f == "commons":
                    import foto_vere
                    info = foto_vere.generica(query, usati)
                elif f == "pexels":
                    info = pexels(query, usati, chiavi.get("pexels"))
                else:
                    info = pixabay(query, usati, chiavi.get("pixabay"))
            except Exception as e:
                print(f"   {f}: errore ricerca ({e})")
                if "api key" in str(e).lower() or "HTTP 401" in str(e) or "HTTP 403" in str(e):
                    SPENTE.add(f)
                    print(f"   {f}: chiave rifiutata, la salto fino alla fine (controlla il secret)")
                elif "503" in str(e) or "timed out" in str(e):
                    GUASTI[f] = GUASTI.get(f, 0) + 1
                    if GUASTI[f] >= 3:  # sito giu': inutile perdere tempo a ogni scena
                        SPENTE.add(f)
                        print(f"   {f}: non risponde da 3 ricerche, la salto fino alla fine")
                break
            GUASTI[f] = 0
            if not info:
                break
            dest = os.path.join(cartella, f"clip{n}.mp4")
            scaricata = None
            for src in info.get("alt") or [info["src"]]:
                try:
                    if info.get("foto"):
                        img = os.path.join(cartella, f"foto{n}" + os.path.splitext(src)[1].lower())
                        scarica(src, img, max_mb=60)
                        if not foto_in_clip(img, dest):
                            raise RuntimeError("foto troppo piccola per il 9:16")
                    else:
                        scarica(src, dest, max_mb=400 if f == "svs" else 200)
                        if not nitida(dest):
                            raise RuntimeError("risoluzione troppo bassa (%sx%s)" % dimensioni(dest))
                    scaricata = src
                    break
                except Exception as e:
                    print(f"   {f}: download fallito ({e})")
            usati.add(info["id"])
            if not scaricata:
                continue
            centro = 0.5
            if chiavi.get("gemini"):  # anche le verticali: una foto verticale di una camera bianca passava senza controllo
                centro = pulisci_clip(dest, chiavi["gemini"], 10 if f in ("nasa", "esa", "svs") else 2 if info.get("foto") else 5,
                                      tema or "space, Earth or nature")
                if centro is None:
                    print(f"   {f}: clip scartata (testo, loghi o persone che parlano): {info['id']}")
                    continue
            if not info.get("foto") and not togli_neri(dest):
                print(f"   {f}: clip scartata (quasi tutta nera): {info['id']}")
                continue
            return dest, {**info, "src": scaricata, "centro_x": centro}
    raise RuntimeError(f"Nessuna clip trovata per '{query}'")
