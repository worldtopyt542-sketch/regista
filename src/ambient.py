# ==== FORMAT "COSMIC DRIFT" (ambient): viaggio lento e contemplativo nello spazio, musica chill, zero o poco testo ====
# Ogni video = 4 inquadrature lente (galassia, nebulosa, pianeta, foto NASA) unite in dissolvenza, ~40 s, loop.
# Tutto o e' generato da noi (nessuna licenza di terzi) o e' una foto NASA (pubblico dominio).
# Le inquadrature generate sono animazioni artistiche: la descrizione del post lo dice sempre.
import datetime, os, shutil, subprocess, sys, traceback
import numpy as np
from PIL import Image, ImageChops

sys.path.insert(0, os.path.dirname(__file__))
import animazione, comune
from comune import ARCHIVIO, CONFIG, RADICE, carica, salva

W, H, FPS = 1080, 1920, 30
SS = 2  # supercampionamento: ogni fotogramma si disegna a 2160x3840 e si riduce (stelle nitide, niente sfarfallio)
DISSOLVENZA = 1.5

TESTI = {  # titolo e descrizione del post (il video non ha voce: cambia solo la scritta piccola)
    "en": ("Drift through the cosmos 🌌", "Relax and drift through space. No words, just the universe."),
    "it": ("Alla deriva nel cosmo 🌌", "Rilassati e lasciati trasportare nello spazio. Niente parole, solo l'universo."),
    "es": ("A la deriva por el cosmos 🌌", "Relájate y déjate llevar por el espacio. Sin palabras, solo el universo."),
}
NEBULOSA = {"en": "Nebula", "it": "Nebulosa", "es": "Nebulosa"}  # scritta quando la foto vera manca
ARTISTICA = {"en": "Includes original artistic animations (not real photos).",
             "it": "Contiene animazioni artistiche originali (non foto reali).",
             "es": "Incluye animaciones artísticas originales (no son fotos reales)."}


def ease(x):
    """0-1 -> 0-1 con partenza e arrivo morbidi (niente scatti della camera)."""
    return x * x * (3 - 2 * x)


def _encoder(dest, w=W, h=H, fps=FPS):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                             "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                             "-pix_fmt", "yuv420p", dest], stdin=subprocess.PIPE)


def _scrivi(dest, fotogrammi):
    p = _encoder(dest)
    try:
        for f in fotogrammi:
            p.stdin.write(np.asarray(f.convert("RGB"), np.uint8).tobytes())
    finally:
        p.stdin.close()
        p.wait()
    if p.returncode:
        raise RuntimeError("ffmpeg non ha scritto l'inquadratura " + dest)
    return dest


def camera(img, n, z=(1.0, 1.25), c0=(0.5, 0.5), c1=(0.5, 0.5), rot=(0.0, 0.0), w=W, h=H):
    """Camera lenta su un'immagine grande: zoom z0->z1 (1 = l'immagine riempie il 9:16), centro c0->c1 (0-1),
    rotazione in gradi. Movimento sub-pixel (trasformazione affine bicubica) e supercampionato."""
    iw, ih = img.size
    base = max(w / iw, h / ih)  # scala per riempire il 9:16
    for k in range(n):
        e = ease(k / max(n - 1, 1))
        zz = (z[0] + (z[1] - z[0]) * e) * base
        cx = (c0[0] + (c1[0] - c0[0]) * e) * iw
        cy = (c0[1] + (c1[1] - c0[1]) * e) * ih
        a = np.radians(rot[0] + (rot[1] - rot[0]) * e)
        # pixel d'uscita (x, y) -> pixel sorgente: centro + R(-a) * ((x, y) - meta') / zoom
        ca, sa = np.cos(a) / zz, np.sin(a) / zz
        W2, H2 = w * SS, h * SS
        ca2, sa2 = ca / SS, sa / SS
        coeff = (ca2, sa2, cx - ca2 * W2 / 2 - sa2 * H2 / 2, -sa2, ca2, cy + sa2 * W2 / 2 - ca2 * H2 / 2)
        f = img.transform((W2, H2), Image.AFFINE, coeff, resample=Image.BILINEAR)  # il 2x poi ridotto basta
        yield f.resize((w, h), Image.LANCZOS)


def stelle_rgba(seme, w, h, quante=900):
    """Strato di stelle sparse su nero (per la parallasse: si muove piu' veloce dello sfondo)."""
    rng = np.random.default_rng(seme)
    a = np.zeros((h, w, 3), np.float32)
    for _ in range(quante):
        y, x, r = rng.integers(8, h - 8), rng.integers(8, w - 8), rng.uniform(0.6, 2.4)
        lum = rng.uniform(0.35, 1.0) * np.array(((1, 0.95, 0.9), (0.85, 0.92, 1), (1, 0.85, 0.7))[rng.integers(3)])
        rr = int(4 * r) + 1
        yy, xx = np.mgrid[-rr:rr + 1, -rr:rr + 1]
        a[y - rr:y + rr + 1, x - rr:x + rr + 1] += np.exp(-(yy ** 2 + xx ** 2) / (r * r))[..., None] * lum
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def galassia(seme, lato=2400):
    """Galassia a spirale vista di faccia (bracci logaritmici, polveri, regioni rosa di formazione stellare)."""
    rng = np.random.default_rng(seme)
    yy, xx = (np.mgrid[0:lato, 0:lato].astype(np.float32) - lato / 2) / (lato / 2)
    r = np.sqrt(xx * xx + yy * yy) + 1e-4
    th = np.arctan2(yy, xx)
    bracci = int(rng.choice((2, 2, 3)))
    avvolg = rng.uniform(2.6, 3.6)
    fase = th - avvolg * np.log(r)
    rum = animazione.rumore(rng, lato, lato, ottave=7, base=4) - 0.5
    braccio = ((1 + np.cos(bracci * fase + rum * 1.2)) / 2) ** 4
    polvere = ((1 + np.cos(bracci * fase + 0.35 + rum * 1.6)) / 2) ** 10  # corsia scura sul bordo interno
    disco = np.exp(-r / 0.26) * np.clip((1.0 - r) / 0.25, 0, 1)
    nucleo = np.exp(-(r / 0.06) ** 2) * 1.5 + np.exp(-r / 0.1) * 0.6
    grana = animazione.rumore(rng, lato, lato, ottave=5, base=40) ** 2 * 2  # ammassi di stelle: niente "fumo" liscio
    stelle = disco * (0.18 + 1.6 * braccio * (0.35 + grana)) * (1 - 0.75 * polvere * (r > 0.08))
    blu = np.array((0.55, 0.7, 1.0), np.float32)
    oro = np.array((1.0, 0.82, 0.55), np.float32)
    mix = np.clip(r / 0.3, 0, 1)[..., None]
    img = stelle[..., None] * (oro * (1 - mix) + blu * mix) * 1.4 + nucleo[..., None] * oro
    # stelle risolte: piu' fitte dove la galassia e' densa
    dens = (disco * (0.2 + braccio)).ravel()
    idx = rng.choice(dens.size, 9000, p=dens / dens.sum())
    img.reshape(-1, 3)[idx] += rng.uniform(0.3, 1.0, (idx.size, 1)) * np.array((0.9, 0.95, 1.0), np.float32)
    # regioni rosa di formazione stellare sul filo dei bracci
    for _ in range(220):
        rr = rng.uniform(0.15, 0.9)
        t0 = 2 * np.pi * rng.integers(bracci) / bracci + avvolg * np.log(rr) + rng.normal(0, 0.06)
        cx, cy = int((rr * np.cos(t0) + 1) * lato / 2), int((rr * np.sin(t0) + 1) * lato / 2)
        sg = rng.uniform(1.5, 4.5)
        k = int(4 * sg)
        if k < cx < lato - k and k < cy < lato - k:
            gy, gx = np.mgrid[-k:k + 1, -k:k + 1]
            img[cy - k:cy + k + 1, cx - k:cx + k + 1] += (np.exp(-(gx * gx + gy * gy) / (sg * sg)) * 0.7)[..., None] \
                * np.array((1.0, 0.4, 0.65), np.float32)
    return Image.fromarray((np.clip(img, 0, 1) ** 0.85 * 255).astype(np.uint8))


def scena_galassia(dest, seme, secondi):
    """Galassia che ruota piano, inclinata, su un campo di stelle; la camera si avvicina."""
    n = int(secondi * FPS)
    gal = galassia(seme)
    cielo = stelle_rgba(seme + 1, W * SS, H * SS, quante=1400)
    incl = np.random.default_rng(seme).uniform(0.42, 0.6)  # schiacciamento: la vediamo di sbieco
    tilt = np.random.default_rng(seme + 2).uniform(-30, 30)
    giro = 9.0  # gradi di rotazione della galassia nell'inquadratura

    W2, H2 = W * SS, H * SS
    cx, cy = W2 / 2, H2 * 0.47  # centro della galassia sullo schermo
    g0 = gal.size[0] / 2

    def fotogrammi():
        for k in range(n):
            e = ease(k / max(n - 1, 1))
            s = W2 * (1.7 + 0.45 * e) / gal.size[0]  # pixel schermo per pixel della galassia
            # schermo -> galassia: togli l'inclinazione del disco, allarga l'asse schiacciato, ruota, scala
            t, sp = np.radians(tilt), np.radians(giro * k / n)
            R1 = np.array(((np.cos(t), np.sin(t)), (-np.sin(t), np.cos(t))))
            S = np.diag((1.0, 1.0 / incl))
            R2 = np.array(((np.cos(sp), -np.sin(sp)), (np.sin(sp), np.cos(sp))))
            M = R2 @ S @ R1 / s
            off = np.array((g0, g0)) - M @ np.array((cx, cy))
            g = gal.transform((W2, H2), Image.AFFINE, (M[0, 0], M[0, 1], off[0], M[1, 0], M[1, 1], off[1]),
                              resample=Image.BILINEAR, fillcolor=(0, 0, 0))
            yield ImageChops.add(cielo, g).resize((W, H), Image.LANCZOS)
    return _scrivi(dest, fotogrammi())


def scena_nebulosa(dest, seme, secondi):
    """Volo dentro una nebulosa generata: lo sfondo si avvicina piano, le stelle davanti piu' in fretta (parallasse)."""
    n = int(secondi * FPS)
    neb = Image.fromarray(animazione.immagine(seme))
    vicine = stelle_rgba(seme + 5, int(W * SS * 1.1), int(H * SS * 1.1), quante=500)
    rng = np.random.default_rng(seme)
    c1 = (rng.uniform(0.4, 0.6), rng.uniform(0.4, 0.6))
    fondo = camera(neb, n, z=(1.05, 1.35), c0=(0.5, 0.5), c1=c1, rot=(0, rng.uniform(-4, 4)))
    davanti = camera(vicine, n, z=(1.0, 1.9))

    def fotogrammi():
        for a, b in zip(fondo, davanti):
            yield ImageChops.add(a, b)
    return _scrivi(dest, fotogrammi())


def scena_foto(dest, img_path, secondi, seme=0):
    """Foto NASA grande: panoramica lenta che la attraversa (se e' larga) o lento avvicinamento (se e' alta)."""
    n = int(secondi * FPS)
    img = Image.open(img_path).convert("RGB")
    lim = 5200  # le foto Webb arrivano a 14000 px: oltre non serve
    if max(img.size) > lim:
        img.thumbnail((lim, lim), Image.LANCZOS)
    iw, ih = img.size
    if iw * 16 > ih * 9 * 1.3:  # piu' larga del 9:16: si scorre di lato
        quota = (ih * 9 / 16) / iw / 2  # mezza finestra in frazione della larghezza
        a, b = sorted((quota + 0.02, 1 - quota - 0.02))
        if seme % 2:
            a, b = b, a
        mov = dict(z=(1.0, 1.08), c0=(a, 0.5), c1=(b, 0.5))
    else:
        mov = dict(z=(1.0, 1.3), c0=(0.5, 0.5), c1=(0.5, 0.48))
    return _scrivi(dest, camera(img, n, **mov))


def scena_pianeta(dest, nome, seme, secondi):
    import pianeti
    return pianeti.clip_pianeta(dest, nome, seme=seme, secondi=secondi, vista=seme % 2)


def foto_nasa(query, cartella, usati):
    """Scarica una foto NASA grande (pubblico dominio) per la query; None se non c'e' o e' piccola."""
    import fonti
    try:
        info = fonti.nasa_foto(query, usati)
    except Exception as e:
        print("   ricerca NASA non riuscita:", str(e)[:120])
        return None, None
    if not info:
        return None, None
    for url in info.get("alt") or [info["src"]]:
        dest = os.path.join(cartella, "foto_" + str(abs(hash(url)))[:8] + os.path.splitext(url)[1])
        try:
            fonti.scarica(url, dest)
            if fonti.nitida(dest, 1600):
                return dest, info
        except Exception as e:
            print("   foto non scaricata:", str(e)[:120])
    return None, None


def scritte_ass(path, etichette, font):
    """Una scritta piccola per inquadratura, in basso al centro, che compare e svanisce piano. etichette: [(da, a, testo)]."""
    righe = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "",
             "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
             "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
             "MarginR, MarginV, Encoding",
             f"Style: Nome,{font},44,&H00FFFFFF,&H00FFFFFF,&H64000000,&H00000000,0,0,0,0,100,100,6,0,1,0,2,2,80,80,470,1",
             "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    import editor
    for da, a, testo in etichette:
        if testo:
            righe.append(f"Dialogue: 0,{editor.t_ass(da)},{editor.t_ass(a)},Nome,,0,0,0,,{{\\fad(1200,1200)}}{testo.upper()}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(righe) + "\n")
    return path


def unisci(clip, secondi, out):
    """Inquadrature in dissolvenza incrociata, piu' dissolvenza dal nero all'inizio e al nero alla fine (loop)."""
    import editor
    ingressi, fc, prec, t = [], [], "[0:v]", secondi - DISSOLVENZA
    for c in clip:
        ingressi += ["-i", c]
    for k in range(1, len(clip)):
        fc.append(f"{prec}[{k}:v]xfade=transition=fade:duration={DISSOLVENZA}:offset={t:.2f}[x{k}]")
        prec, t = f"[x{k}]", t + secondi - DISSOLVENZA
    dur = t + DISSOLVENZA
    fc.append(f"{prec}fade=t=in:d=1.2,fade=t=out:st={dur - 2:.2f}:d=2,format=yuv420p[v]")
    editor.run(["ffmpeg", "-v", "error", "-y", *ingressi, "-filter_complex", ";".join(fc), "-map", "[v]",
                "-c:v", "libx264", "-preset", "medium", "-crf", "16", out])
    return dur


def finisci(base, dur, musica_wav, ass, out):
    """Logo piccolo e discreto in alto a sinistra, scritte (se ci sono), musica a -16 LUFS."""
    import editor
    filtro = f"[0:v]{editor.ass_filtro(ass) + ',' if ass else ''}null[b];" \
             f"[2:v]scale={editor.LOGO_LATO - 30}:-1,format=rgba,colorchannelmixer=aa=0.55[l];" \
             f"[b][l]overlay=x={editor.LOGO_X}:y={editor.LOGO_Y}:shortest=1,format=yuv420p[v];" \
             f"[1:a]loudnorm=I=-16:TP=-1.5:LRA=11,afade=t=in:d=1.5,afade=t=out:st={dur - 2.5:.2f}:d=2.5[a]"
    editor.run(["ffmpeg", "-v", "error", "-y", "-i", base, "-i", musica_wav, "-loop", "1", "-i", editor.logo_path(),
                "-filter_complex", filtro, "-map", "[v]", "-map", "[a]", "-t", f"{dur:.2f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-maxrate", "12M", "-bufsize", "24M",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])
    return out


def prossimo_viaggio(acfg, k):
    viaggi = acfg.get("viaggi") or []
    if not viaggi:
        raise SystemExit("config.json -> ambient.viaggi e' vuoto")
    return viaggi[k % len(viaggi)]


def produci(viaggio, acfg, cfg, cartella, nome, seme, usati=None):
    """Rende il viaggio: ritorna ({cod: percorso}, crediti, artistica). Le lingue cambiano solo per le scritte."""
    import editor, musica
    os.makedirs(cartella, exist_ok=True)
    editor.WORK = cartella
    secondi = float(acfg.get("secondi_scena") or 11)
    usati = usati if usati is not None else set()
    clip, crediti, nomi, artistica = [], [], [], False
    for i, sc in enumerate(viaggio["scene"]):
        dest = os.path.join(cartella, f"scena{i}.mp4")
        tipo, s = sc["tipo"], seme * 10 + i
        print(f"  [{i + 1}/{len(viaggio['scene'])}] {tipo} {sc.get('query') or sc.get('pianeta') or ''}")
        if tipo == "foto":
            img, info = foto_nasa(sc["query"], cartella, usati)
            if img:
                scena_foto(dest, img, secondi, s)
                usati.add(info["id"])
                crediti.append(info["fonte"])
            else:  # niente foto nitida (o rete bloccata): nebulosa generata
                print("   nessuna foto NASA nitida: uso la nebulosa generata")
                tipo, sc = "nebulosa", dict(sc, nome=NEBULOSA)
        if tipo == "nebulosa":
            scena_nebulosa(dest, s, secondi)
        elif tipo == "galassia":
            scena_galassia(dest, s, secondi)
        elif tipo == "pianeta":
            scena_pianeta(dest, sc["pianeta"], s, secondi)
        artistica |= tipo != "foto"
        clip.append(dest)
        nomi.append(sc.get("nome") or {})
    base = os.path.join(cartella, "base.mp4")
    dur = unisci(clip, secondi, base)
    wav = musica.genera(viaggio.get("musica") or acfg.get("musica") or "deriva", dur + 1, os.path.join(cartella, "musica.wav"))
    con_testo = (viaggio.get("testo") or acfg.get("testo", "poco")) != "zero"
    out = {}
    for cod, lg in comune.lingue(cfg).items():
        ass = None
        if con_testo:
            et = [(i * (secondi - DISSOLVENZA) + 1.8, (i + 1) * (secondi - DISSOLVENZA) - 0.6, (nm.get(cod) or nm.get("en", "")))
                  for i, nm in enumerate(nomi)]
            ass = scritte_ass(os.path.join(cartella, f"scritte_{cod}.ass"), et, lg.get("font") or editor.FONT)
        video = os.path.join(RADICE, "output", nome.replace(".mp4", f"_{cod}.mp4"))
        os.makedirs(os.path.dirname(video), exist_ok=True)
        if not con_testo and out:  # senza scritte il video e' lo stesso per tutte le lingue
            shutil.copy(next(iter(out.values())), video)
        else:
            finisci(base, dur, wav, ass, video)
        out[cod] = video
    return out, crediti, artistica


def testi_post(cod, viaggio, crediti, artistica):
    titolo, desc = TESTI.get(cod, TESTI["en"])
    titolo = (viaggio.get("titolo") or {}).get(cod) or titolo
    righe = [desc]
    if artistica:
        righe.append(ARTISTICA.get(cod, ARTISTICA["en"]))
    if crediti:
        righe.append("🎥 " + " · ".join(crediti) + "\nNASA images are public domain. NASA does not endorse this channel.")
    righe.append("🎵 Original music.")
    return {"titolo": titolo, "descrizione": "\n\n".join(righe),
            "hashtags": ["space", "relax", "ambient", "universe", "chill"]}


def main():
    import telegram
    cfg = carica(CONFIG, {})
    acfg = cfg.get("ambient") or {}
    arch = carica(ARCHIVIO, {"chat_id": None})
    token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    if not token:
        sys.exit("Manca il secret TELEGRAM_BOT_TOKEN.")
    chat_id = arch.get("chat_id") or telegram.trova_chat_id(token)
    if not chat_id:
        sys.exit("Non trovo la chat Telegram: apri il bot e premi Avvia.")
    arch["chat_id"] = chat_id
    quanti = int(os.environ.get("QUANTI") or acfg.get("al_giorno") or 1)
    numero = (os.environ.get("NUMERO") or "").strip()
    fatti, oggi, usati = 0, datetime.date.today().isoformat(), set(arch.get("clip_usate") or [])
    k0 = int(arch.get("ambient_fatti") or 0)
    for i in range(quanti):
        k = int(numero) - 1 + i if numero.isdigit() else k0 + i
        viaggio = prossimo_viaggio(acfg, k)
        nome = f"{oggi}_ambient{k + 1:03d}.mp4"
        cartella = os.path.join(RADICE, "lavoro", f"ambient{i}")
        print(f"\n=== Cosmic Drift {i + 1}/{quanti}: viaggio {k % len(acfg['viaggi']) + 1}")
        try:
            video, crediti, artistica = produci(viaggio, acfg, cfg, cartella, nome, k, usati)
            testi = {cod: testi_post(cod, viaggio, crediti, artistica) for cod in video}
            credito = "NASA + animazione originale" if crediti else "animazione originale"
            gruppo = {"id": comune.nuovo_gruppo(), "creato": datetime.datetime.utcnow().isoformat(), "formato": "ambient",
                      "titolo": testi["en"]["titolo"], "punteggio": 0, "critic_ok": True, "auto": False, "fonte": None,
                      "crediti": "\n".join(crediti) or "Original generated animation (no third-party footage)",
                      "variante": {"musica": viaggio.get("musica") or acfg.get("musica"), "testo": viaggio.get("testo") or acfg.get("testo")},
                      "versioni": {cod: {"titolo": t["titolo"], "descrizione": t["descrizione"],
                                         "hashtags": comune.hashtag(t, cfg)} for cod, t in testi.items()}}
            telegram.invia_gruppo(token, chat_id, gruppo,
                                  {cod: (v, comune.didascalia(testi[cod], cod, credito, "COSMIC DRIFT")) for cod, v in video.items()},
                                  "🌌 Format ambient di prova: musica " + str(gruppo["variante"]["musica"])
                                  + (", senza scritte" if gruppo["variante"]["testo"] == "zero" else ", scritte piccole"))
            comune.salva_gruppo(gruppo)
            if not numero:
                arch["ambient_fatti"] = k + 1
            fatti += 1
        except Exception as e:
            traceback.print_exc()
            try:
                telegram.messaggio(token, chat_id, f"❌ Cosmic Drift {i + 1} non riuscito: {e}")
            except Exception:
                pass
        finally:
            shutil.rmtree(cartella, ignore_errors=True)
    arch["clip_usate"] = sorted(usati)[-3000:]
    salva(ARCHIVIO, arch)
    if fatti == 0:
        sys.exit(1)


if __name__ == "__main__":  # prova locale senza Telegram: python src/ambient.py prova [numero viaggio]
    if len(sys.argv) > 1 and sys.argv[1] == "prova":
        cfg = carica(CONFIG, {})
        k = int(sys.argv[2]) - 1 if len(sys.argv) > 2 else 0
        v = prossimo_viaggio(cfg.get("ambient") or {}, k)
        out, cr, art = produci(v, cfg.get("ambient") or {}, cfg, os.path.join(RADICE, "lavoro", "ambient_prova"),
                               f"prova_ambient{k + 1:03d}.mp4", k)
        print("\n".join(out.values()))
    else:
        main()
