"""==== FORMAT "VIAGGIO LO-FI" (Fra 25/12): un'ora 16:9 per YouTube, da tenere in sottofondo ====
La navicella resta al centro, le stelle le corrono incontro e una dopo l'altra passano le tappe vere di viaggio.json
(pianeti, lune, stelle, nebulose, buchi neri, galassie): vicino a ognuna esce il suo nome. Musica lo-fi nostra (lofi.py).
Le immagini si calcolano una volta sola; cambiano fra le lingue solo i pezzi con una scritta.
Esce come il video lungo (lungo.py): mp4, miniatura e descrizione coi capitoli nella Release "lunghi" + Telegram; su
YouTube si carica a mano. Lavora a pezzi su piu' macchine: workflow "Viaggio lo-fi".
Uso: python src/viaggio.py risorse | pezzi --parte 0 --parti 12 | musica | unisci | consegna     (prova: --secondi 0-30,300-330)"""
import argparse, os, subprocess, sys, time, urllib.parse
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import comune
from comune import CONFIG, RADICE, carica

LAVORO = os.environ.get("VIAGGIO_LAVORO") or os.path.join(RADICE, "lavoro", "viaggio")
RIS = os.path.join(LAVORO, "risorse")
PEZZI = os.path.join(LAVORO, "pezzi")
NAVE = os.path.join(RADICE, "assets", "navicella3d")
UA = {"User-Agent": "planet-off-scale-regista"}
USGS = "https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/"
W, H, FPS = 1920, 1080, 30
NOME_PRIMA, NOME_DOPO = 17.0, 3.5     # la scritta esce quando il corpo e' ben visibile e se ne va quando passa
INTRO = (1.0, 9.0)
FINE = 22.0                           # ultimi secondi: saluto, con spazio per la schermata finale di YouTube
PEZZO_MAX = 20.0
PESO_MAX = 2.1e9                      # un file di Release GitHub sta sotto i 2 GiB: per questo la velocita' massima in CODIFICA
CODIFICA = ["-c:v", "libx264", "-preset", "medium", "-crf", "22", "-maxrate", "3800k", "-bufsize", "5000k", "-aq-mode", "3",
            "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]


def piano():
    d = carica(os.path.join(RADICE, "viaggio.json"), {})
    n = len(d["tappe"])
    for k, p in enumerate(d["tappe"]):
        p["centro"] = d["prima_tappa"] + (d["ultima_tappa"] - d["prima_tappa"]) * k / (n - 1)
        p["lato"] = 1 if k % 2 else -1
    return d


def numero(x, lingua):
    """4200000 -> '4,2 milioni di' nella lingua giusta; i numeri piccoli restano in cifre."""
    s = carica(os.path.join(RADICE, "viaggio.json"), {})["testi"]["sotto"]

    def cifre(v):
        t = f"{v:,.1f}".rstrip("0").rstrip(".") if v < 100 and v != int(v) else f"{int(round(v)):,}"
        return t if lingua in ("en", "hi") else t.replace(",", "·").replace(".", ",").replace("·", ".")
    if lingua == "hi":
        for soglia, nome in ((1e9, "अरब"), (1e7, "करोड़"), (1e5, "लाख")):
            if x >= soglia:
                return f"{cifre(round(x / soglia, 1))} {nome}"
        return cifre(x)
    if x >= 1e9:
        if lingua == "es":
            return s["miliardi"][lingua].format(cifre(round(x / 1e9, 1))) if (x / 1e9) == int(x / 1e9) else s["milioni"][lingua].format(cifre(x / 1e6))
        return s["miliardi"][lingua].format(cifre(round(x / 1e9, 1)))
    if x >= 1e6:
        return s["milioni"][lingua].format(cifre(round(x / 1e6, 1)))
    return cifre(x)


def sottotitolo(p, lingua, testi):
    s = p.get("sotto") or {}
    if "testo" in s:
        return s["testo"][lingua]
    if "luna" in s:
        return testi["sotto"]["luna"][lingua].format(testi["pianeti"][s["luna"]][lingua])
    if "tra" in s:
        return testi["sotto"]["tra"][lingua].format(*(testi["pianeti"][x][lingua] for x in s["tra"]))
    if "sole" in s:
        v = s["sole"] / 10 if lingua == "hi" else s["sole"]          # in hindi si conta in crore (10 milioni)
        return testi["sotto"]["sole"][lingua].format(numero(v, lingua))
    if "al" in s:
        return testi["sotto"]["al"][lingua].format(numero(s["al"], lingua))
    if "km" in s:
        return testi["sotto"]["km"][lingua].format(numero(s["km"], lingua))
    return ""


# ---------- risorse: mappe e foto vere ----------
def _scarica(url, dest, tentativi=8):
    import requests
    for k in range(tentativi):
        try:
            with requests.get(url, headers=UA, timeout=180, stream=True) as r:
                if r.status_code == 200:
                    with open(dest, "wb") as f:
                        for c in r.iter_content(1 << 20):
                            f.write(c)
                    return dest
                print("  ", r.status_code, url[-80:])
                if r.status_code in (400, 403, 404):
                    break
                time.sleep(min(300, int(r.headers.get("retry-after") or 15 * (k + 1))))
        except requests.RequestException as e:
            print("  ", str(e)[:120])
            time.sleep(10 * (k + 1))
    raise RuntimeError("non scaricato: " + url)


def _commons(nome, largo=0):
    return "https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(nome) + (f"?width={largo}" if largo else "")


def _nasa(pia):
    import requests
    j = requests.get(f"https://images-api.nasa.gov/asset/{pia}", headers=UA, timeout=60).json()["collection"]["items"]
    u = [x["href"] for x in j if x["href"].lower().endswith((".jpg", ".png", ".tif"))]
    return ([x for x in u if "~orig" in x] or u)[0].replace("http:", "https:").replace(" ", "%20")


def _mappa(src, dest, r):
    """Mappa di una luna pronta per la sfera: 4096x2048, buchi (zone mai fotografate) riempiti coi colori vicini."""
    import cv2
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(src).convert("RGB")
    a = np.asarray(im.resize((4096, 2048), Image.BOX if im.width > 4096 else Image.LANCZOS)).astype(np.float32)
    g = a.mean(2)
    vivo = g > 3
    lo, hi = np.percentile(g[vivo], (1, 99.5))
    a = np.clip((a - lo * 0.6) / (hi - lo * 0.6), 0, 1)
    if (~vivo).mean() > 0.0005:
        piccola = cv2.resize((a * 255).astype(np.uint8), (1024, 512), interpolation=cv2.INTER_AREA)
        m = cv2.dilate((cv2.resize(vivo.astype(np.uint8), (1024, 512), interpolation=cv2.INTER_NEAREST) == 0).astype(np.uint8), np.ones((5, 5)))
        pieno = cv2.resize(cv2.inpaint(piccola, m, 5, cv2.INPAINT_TELEA), (4096, 2048), interpolation=cv2.INTER_CUBIC) / 255
        mm = cv2.GaussianBlur(cv2.dilate((~vivo).astype(np.uint8), np.ones((9, 9))).astype(np.float32), (0, 0), 6)[..., None]
        grana = np.asarray(cv2.resize(np.random.default_rng(1).normal(1, 0.10, (512, 1024)).astype(np.float32), (4096, 2048), interpolation=cv2.INTER_CUBIC))
        a = a * (1 - mm) + pieno * grana[..., None] * mm
    if r.get("tinta"):
        a = a ** 1.05 * np.array(r["tinta"], np.float32)
    if r.get("colore"):                                 # mappe a colori esagerati: si torna verso il colore vero
        a = a.mean(2, keepdims=True) * (1 - r["colore"]) + a * r["colore"]
    Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(dest, quality=91)


def risorse(solo=None):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    os.makedirs(RIS, exist_ok=True)
    for r in piano()["risorse"]:
        dest = os.path.join(RIS, r["nome"] + (".png" if r["nome"] == "anelli" else ".jpg"))
        if os.path.exists(dest) or (solo and r["nome"] not in solo):
            continue
        tmp = os.path.join(RIS, "_scarico")
        url = USGS + r["usgs"] if "usgs" in r else _nasa(r["nasa"]) if "nasa" in r else _commons(r["commons"], r.get("largo", 0))
        _scarica(url, tmp)
        if r["nome"] == "anelli":
            os.replace(tmp, dest)
        elif "usgs" in r or "colore" in r:
            _mappa(tmp, dest, r)
        elif r.get("nuvole"):                           # Terra: le nuvole vere sopra la mappa
            _scarica(_commons(r["nuvole"]), tmp + "2")
            a = np.asarray(Image.open(tmp).convert("RGB").resize((4096, 2048), Image.LANCZOS)).astype(np.float32) / 255
            n = np.asarray(Image.open(tmp + "2").convert("L").resize((4096, 2048), Image.LANCZOS)).astype(np.float32)[..., None] / 255
            Image.fromarray(((a * (1 - n) + n) * 255).astype(np.uint8)).save(dest, quality=92)
            os.remove(tmp + "2")
        elif r["nome"] == "cielo_fuori":                # migliaia di galassie vere tutto intorno (Hubble), specchiate ai bordi
            a = np.asarray(Image.open(tmp).convert("RGB").resize((2000, 2000), Image.LANCZOS))
            Image.fromarray(np.concatenate([a, a[:, ::-1]], 1)).save(dest, quality=92)
        else:
            im = Image.open(tmp).convert("RGB")
            if im.width > 6000:
                im.thumbnail((6000, 6000), Image.LANCZOS)
            im.save(dest, quality=93)
        if os.path.exists(tmp):
            os.remove(tmp)
        print("risorsa", r["nome"], os.path.getsize(dest) >> 10, "KB", flush=True)
        time.sleep(1.5)


# ---------- scritte ----------
def _font(lingua, px, leggero=False):
    from PIL import ImageFont
    f = comune.file_font(comune.font_lingua(lingua))
    try:
        return ImageFont.truetype(f, px, layout_engine=ImageFont.Layout.RAQM)
    except Exception:
        return ImageFont.truetype(f, px)


def _riga(d, y, testo, font, colore, spazio=0):
    """Testo centrato; spazio = aria fra le lettere (solo alfabeto latino: la devanagari ha le lettere unite)."""
    if not spazio:
        d.text((W / 2, y), testo, font=font, fill=colore, anchor="ms")
        return
    largo = sum(d.textlength(c, font=font) for c in testo) + spazio * (len(testo) - 1)
    x = W / 2 - largo / 2
    for c in testo:
        d.text((x, y), c, font=font, fill=colore, anchor="ls")
        x += d.textlength(c, font=font) + spazio


def cartello(sopra, sotto, lingua, grande=46, y=942):
    """Scritta in basso al centro, sotto la navicella: nome e riga piccola, con un'ombra morbida. RGBA float (alfa a parte)."""
    from PIL import Image, ImageDraw, ImageFilter
    import editor
    editor.LINGUA = lingua
    col = editor.colori()[0]
    latino = lingua != "hi"
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    _riga(d, y, sopra.upper() if latino else sopra, _font(lingua, grande if latino else int(grande * 1.22)), (255, 255, 255, 255), grande * 0.20 if latino else 0)
    d.rounded_rectangle([W / 2 - 26, y + 20, W / 2 + 26, y + 23], 2, fill=col)
    if sotto:
        _riga(d, y + 62, sotto, _font(lingua, 25 if latino else 30), (214, 222, 236, 255), 1.5 if latino else 0)
    ombra = Image.new("RGBA", (W, H), (0, 0, 8, 0))
    ombra.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(9)).point(lambda v: min(200, int(v * 1.5))))
    return Image.alpha_composite(ombra, im)


def scritte(d):
    """[(inizio, fine, {lingua: (nome, riga sotto)}, grandezza)] di tutto il video."""
    t = d["testi"]
    out = [(INTRO[0], INTRO[1], t["schermo"], 60)]
    for p in d["tappe"]:
        a, b = p["centro"] - NOME_PRIMA, p["centro"] + NOME_DOPO
        if p["tipo"] == "cintura":
            b += 8
        out.append((max(a, INTRO[1] + 1.5), min(b, d["durata"] - FINE - 1), {l: (p["nome"][l], sottotitolo(p, l, t)) for l in d["lingue"]}, 46))
    out.append((d["durata"] - FINE, d["durata"] - 3.0, t["fine"], 54))
    return out


def tagli(d):
    """Il video in pezzetti da massimo 20 secondi: [(fotogramma inizio, fine, indice della scritta o None)]."""
    out, qui = [], 0
    tot = int(d["durata"] * FPS)

    def aggiungi(a, b, k):
        n = max(1, int(np.ceil((b - a) / (PEZZO_MAX * FPS))))
        e = np.linspace(a, b, n + 1).round().astype(int)
        out.extend((int(x), int(y), k) for x, y in zip(e[:-1], e[1:]) if y > x)
    for k, (a, b, _, _) in enumerate(scritte(d)):
        a, b = int(a * FPS), int(b * FPS)
        aggiungi(qui, a, None)
        aggiungi(a, b, k)
        qui = b
    aggiungi(qui, tot, None)
    return out


# ---------- immagini ----------
def _codificatore(dest):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                             "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", *CODIFICA, "-threads", "2", "-video_track_timescale", "15360",
                             dest], stdin=subprocess.PIPE)


_S = None


def _scena(d):
    global _S
    if _S is None:
        import viaggio_motore
        _S = viaggio_motore.Scena(RIS, NAVE, d["tappe"], d["durata"])
    return _S


def _logo():
    from PIL import Image
    import editor
    im = Image.open(editor.logo_icona()).convert("RGBA")
    im.thumbnail((92, 92), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    return a[..., :3], a[..., 3:] / 255 * 0.80


def pezzo(arg):
    """Disegna e codifica un pezzetto (uno per lingua se c'e' una scritta)."""
    n, a, b, k, d = arg
    lingue = d["lingue"] if k is not None else ["tutte"]
    dest = {l: os.path.join(PEZZI, f"p{n:04d}_{l}.mp4") for l in lingue}
    if all(os.path.exists(p) for p in dest.values()):
        return n
    t0 = time.time()
    s = _scena(d)
    cart = {}
    if k is not None:
        ini, fin, testi, px = scritte(d)[k]
        for l in lingue:
            im = cartello(*testi[l], l, px)
            box = im.getbbox()
            x = np.asarray(im.crop(box)).astype(np.float32)
            cart[l] = (box, x[..., :3], x[..., 3:] / 255)
    lc, la = _logo()
    enc = {l: _codificatore(p + ".tmp.mp4") for l, p in dest.items()}
    tot = d["durata"]
    for i in range(a, b):
        f = s.fotogramma(i)
        t = i / FPS
        z = f[34:34 + lc.shape[0], 40:40 + lc.shape[1]]
        z[:] = (z * (1 - la) + lc * la + 0.5).astype(np.uint8)
        nero = min(1.0, t / 1.5, max(0.0, (tot - 0.4 - t) / 3.0))
        if nero < 1:
            f = (f * nero).astype(np.uint8)
        for l in lingue:
            g = f
            if k is not None:
                (x0, y0, x1, y1), c, al = cart[l]
                q = min(1.0, (t - ini) / 1.4, (fin - t) / 1.4)
                q = max(0.0, q * q * (3 - 2 * q))
                g = f.copy()
                z = g[y0:y1, x0:x1]
                z[:] = (z * (1 - al * q) + c * al * q + 0.5).astype(np.uint8)
            enc[l].stdin.write(g.tobytes())
    for l, e in enc.items():
        e.stdin.close()
        if e.wait():
            raise RuntimeError(f"ffmpeg non ha codificato il pezzo {n} {l}")
        os.replace(dest[l] + ".tmp.mp4", dest[l])
    print(f"pezzo {n}: {b - a} fotogrammi, {(time.time() - t0) / (b - a):.2f} s l'uno", flush=True)
    return n


def quali(d, secondi=None):
    """I pezzetti da fare: tutti, o solo quelli che toccano gli intervalli chiesti ('da-a,da-a')."""
    tt = list(enumerate(tagli(d)))
    if secondi:
        iv = [tuple(float(x) for x in s.split("-")) for s in secondi.split(",")]
        tt = [(n, t) for n, t in tt if any(t[0] / FPS < b and t[1] / FPS > a for a, b in iv)]
    return tt


def pezzi(parte, parti, secondi=None, processi=None):
    from concurrent.futures import ProcessPoolExecutor
    d = piano()
    os.makedirs(PEZZI, exist_ok=True)
    tt = quali(d, secondi)
    costo = np.cumsum([(t[1] - t[0]) * (1.5 if t[2] is not None else 1.0) for _, t in tt])   # parti con lo stesso lavoro
    miei = [x for x, c in zip(tt, costo) if min(parti - 1, int((c - 1) / costo[-1] * parti)) == parte]
    print(f"parte {parte + 1}/{parti}: {len(miei)} pezzi su {len(tt)}")
    with ProcessPoolExecutor(processi or os.cpu_count()) as p:
        list(p.map(pezzo, [(n, a, b, k, d) for n, (a, b, k) in miei]))


# ---------- musica, unione, consegna ----------
def musica(secondi=None):
    import lofi
    d = piano()
    dur = d["durata"] if not secondi else sum((b - a) for _, (a, b, _) in quali(d, secondi)) / FPS
    x, inizi = lofi.genera(dur, d["seme_musica"])
    lofi.scrivi(x, os.path.join(LAVORO, "musica.wav"))
    print(f"musica: {dur:.0f} s, {len(inizi)} brani")


def durata(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                                capture_output=True, text=True, check=True).stdout)


def unisci(secondi=None, lingua=None):
    d = piano()
    os.makedirs(os.path.join(LAVORO, "uscita"), exist_ok=True)
    tt = quali(d, secondi)
    fot = sum(b - a for _, (a, b, _) in tt)
    for l in [lingua] if lingua else d["lingue"]:
        lista = os.path.join(LAVORO, f"lista_{l}.txt")
        with open(lista, "w") as f:
            for n, (_, _, k) in tt:
                p = os.path.join(PEZZI, f"p{n:04d}_{l if k is not None else 'tutte'}.mp4")
                if not os.path.exists(p):
                    raise SystemExit("manca il pezzo " + p)
                f.write(f"file '{os.path.abspath(p)}'\n")
        out = os.path.join(LAVORO, "uscita", f"viaggio_{l}.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lista, "-i", os.path.join(LAVORO, "musica.wav"),
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{fot / FPS:.3f}",
                        "-movflags", "+faststart", out], check=True)
        n = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries", "stream=nb_read_packets",
                                "-of", "csv=p=0", out], capture_output=True, text=True, check=True).stdout.strip().strip(","))
        print(f"{l}: {durata(out):.1f} s, {n} fotogrammi su {fot}, {os.path.getsize(out) / 1e6:.0f} MB")
        if abs(n - fot) > 2 or abs(durata(out) - fot / FPS) > 0.5:
            raise SystemExit("il video unito non ha la durata giusta")
        if os.path.getsize(out) > PESO_MAX:
            raise SystemExit("il video pesa troppo per la Release: abbassa maxrate in CODIFICA")


def miniatura(d, lingua, dest):
    """1280x720: la navicella davanti a Saturno, testo corto a sinistra col colore del canale."""
    import viaggio_motore
    from PIL import Image, ImageDraw
    import editor, lungo
    base = os.path.join(LAVORO, "miniatura.png")
    if not os.path.exists(base):
        p = dict(next(x for x in d["tappe"] if x.get("anelli")), centro=60.0, lato=1, dx=1.55, dy=-0.62, vicino=4.0, ritmo=0.08)
        s = viaggio_motore.Scena(RIS, NAVE, [p], 80)
        Image.fromarray(s.fotogramma(int(59.0 * FPS))).save(base)
    im = Image.open(base).convert("RGB")
    im = im.crop((40, 40, 1640, 940)).resize((1280, 720), Image.LANCZOS).convert("RGBA")
    buio = Image.new("L", (1280, 720))
    db = ImageDraw.Draw(buio)
    for x in range(1280):
        db.line([(x, 0), (x, 720)], fill=int(190 * max(0.0, min(1.0, (620 - x) / 420))))
    im = Image.composite(Image.new("RGBA", im.size, (6, 10, 28, 255)), im, buio)
    dr = ImageDraw.Draw(im)
    lungo._LINGUA = lingua
    editor.LINGUA = lingua
    col, y = editor.colori()[0], 250
    for k, riga in enumerate(d["testi"]["miniatura"][lingua]):
        px = 132 if k < 2 else 74
        f = lungo.font(px)
        while dr.textlength(riga, font=f) > (470 if k < 2 else 480):
            px -= 4
            f = lungo.font(px)
        dr.text((56, y), riga, font=f, fill=col if k == 1 else "white", stroke_width=max(4, px // 16), stroke_fill=(4, 7, 22), anchor="ls")
        y += 138 if k == 0 else 104
    logo = Image.open(editor.logo_icona()).convert("RGBA")
    logo.thumbnail((104, 104))
    im.alpha_composite(logo, (48, 30))
    im.convert("RGB").save(dest, quality=93)
    return dest


def descrizione(d, lingua):
    """Testo di YouTube: presentazione, capitoli con i nomi, crediti di mappe e foto (CC BY sempre con licenza e link)."""
    import lungo
    t = d["testi"]
    capitoli, prima = [], -99
    for i, p in enumerate(d["tappe"]):
        q = 0 if i == 0 else p["centro"] - NOME_PRIMA
        if q - prima >= 10:
            capitoli.append(f"{lungo.mmss(q)} {p['nome'][lingua]}")
            prima = q
    ccby, liberi = [], []
    for r in d["risorse"]:
        (ccby if "CC BY" in r["credito"] else liberi).append(r["credito"])
    crediti = ["- " + c for c in dict.fromkeys(ccby)] + ["- " + "; ".join(dict.fromkeys(liberi)) + " (public domain)"]
    cta = (comune.brand().get("cta") or {}).get(lingua, "")
    out = "\n".join([t["descrizione"][lingua], "", *capitoli, "", cta, "", t["nota"][lingua], "", "🗺️ 📷", *crediti,
                     lungo.NASA_PD[lingua], "", t["hashtag"][lingua]])
    if len(out.encode()) > lungo.MAX_DESCRIZIONE:
        raise SystemExit(f"descrizione {lingua} troppo lunga: {len(out.encode())} byte")
    return out


def carica_file(percorso, nome, tipo):
    """(link, rifatto): mette il file nella Release; se c'e' gia' un file con quel nome lo sostituisce (stesso link),
    e toglie il vecchio solo quando il nuovo e' arrivato."""
    import requests
    import lungo
    api, h = lungo.repo_api(), lungo.intestazioni()

    def presenti():
        r = requests.get(f"{api}/releases/tags/lunghi", headers=h, timeout=60)
        if r.status_code == 404:
            return {}
        r.raise_for_status()
        tutti = {}
        for pag in range(1, 11):                               # GitHub ne tiene al massimo 1000
            a = requests.get(f"{api}/releases/{r.json()['id']}/assets", params={"per_page": 100, "page": pag}, headers=h, timeout=60)
            a.raise_for_status()
            tutti.update({x["name"]: x["id"] for x in a.json()})
            if len(a.json()) < 100:
                break
        return tutti

    def togli(numero_file):
        requests.delete(f"{api}/releases/assets/{numero_file}", headers=h, timeout=60).raise_for_status()

    vecchi, nuovo = presenti(), "nuovo-" + nome
    if nome not in vecchi:
        return lungo.carica_release(percorso, nome, tipo), False
    if nuovo in vecchi:                                        # resto di un giro interrotto
        togli(vecchi[nuovo])
    lungo.carica_release(percorso, nuovo, tipo)
    arrivato = presenti()[nuovo]
    togli(vecchi[nome])
    r = requests.patch(f"{api}/releases/assets/{arrivato}", json={"name": nome}, headers=h, timeout=60)
    r.raise_for_status()
    return r.json()["browser_download_url"], True


def consegna(prova=False, lingua=None):
    import datetime
    d = piano()
    base = datetime.date.today().isoformat() + ("_prova-viaggio" if prova else "_viaggio-lofi")
    link = {}
    for l in [lingua] if lingua else d["lingue"]:
        v = os.path.join(LAVORO, "uscita", f"viaggio_{l}.mp4")
        m = miniatura(d, l, os.path.join(LAVORO, "uscita", f"viaggio_{l}.jpg"))
        desc = descrizione(d, l)
        with open(os.path.join(LAVORO, "uscita", f"viaggio_{l}.txt"), "w", encoding="utf-8") as f:
            f.write(d["testi"]["titolo"][l] + "\n\n" + desc + "\n")
        fatti = [carica_file(p, f"{base}_{l}{os.path.splitext(p)[1]}", tipo) for p, tipo in
                   ((v, "video/mp4"), (m, "image/jpeg"), (os.path.join(LAVORO, "uscita", f"viaggio_{l}.txt"), "text/plain"))]
        if fatti[0][1]:                                        # rifatto lo stesso giorno: il link e' quello gia' mandato
            print(l, "sostituito", *[x for x, _ in fatti], sep="\n  ", flush=True)
            continue
        link[l] = [x for x, _ in fatti]
        print(l, *link[l], sep="\n  ", flush=True)
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if prova or not token:
        return
    import feedback
    for l in link:
        feedback.manda(token, comune.destinatari(), f"🚀 VIAGGIO LO-FI {l.upper()} per YouTube (1 ora, 16:9)\n\nVideo: {link[l][0]}\nMiniatura: {link[l][1]}\n"
                       f"Titolo e descrizione coi capitoli: {link[l][2]}\n\nCaricalo su YouTube come video normale sul canale di questa lingua "
                       "(oltre i 15 minuti il canale deve avere il numero di telefono verificato).")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cosa", choices=["risorse", "pezzi", "musica", "unisci", "consegna"])
    ap.add_argument("--parte", type=int, default=0)
    ap.add_argument("--parti", type=int, default=1)
    ap.add_argument("--processi", type=int, default=None)
    ap.add_argument("--secondi", default=os.environ.get("SECONDI") or None, help="solo questi intervalli, es. 0-30,300-330")
    ap.add_argument("--lingua", default=None)
    a = ap.parse_args()
    if a.cosa == "risorse":
        risorse()
    elif a.cosa == "pezzi":
        pezzi(a.parte, a.parti, a.secondi, a.processi)
    elif a.cosa == "musica":
        musica(a.secondi)
    elif a.cosa == "unisci":
        unisci(a.secondi, a.lingua)
    else:
        consegna(bool(a.secondi), a.lingua)
