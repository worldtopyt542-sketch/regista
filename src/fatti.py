# ==== FORMAT "OFF SCALE FACTS": 5 fatti fuori scala, voce narrante, filmati NASA (pubblico dominio) / Pixabay ====
# Sceneggiatore (Gemini) -> Scout (NASA, Pixabay, Pexels) -> Voce (Edge TTS) -> Editor -> Critic -> Telegram (gruppo)
# Non dipende da YouTube: e' il format piu' autonomo (nessun video di terzi da verificare).
import datetime, os, random, re, shutil, sys, traceback

sys.path.insert(0, os.path.dirname(__file__))
import comune, editor, fonti, foto_vere, lingua_voce, revisore, scrittore, telegram, tendenze
from comune import ARCHIVIO, CONFIG, RADICE, carica, didascalia, lingue, salva


def segmenti(s):
    def f(x):  # vecchi valori "pexels"/"gameplay" -> stock
        return "nasa" if x == "nasa" else "stock"
    out = [{"label": "", "testo": s["hook"], "query": s["hook_query"], "fonte": f(s.get("hook_fonte"))}]
    out += [{"label": (it["label"] + " " + it.get("nome", "")).strip() if it.get("label") else "", "testo": it["testo"], "query": it["query"],
             "soggetto": (it.get("soggetto") or "").strip(), "scienziato": (it.get("scienziato") or "").strip(), "extra": it.get("extra") or "",
             "foto_obbligatoria": bool(it.get("foto_obbligatoria")),
             "fonte": f(it.get("fonte"))} for it in s["items"]]
    out.append({"label": "", "testo": s["finale"], "query": s.get("finale_query") or s["hook_query"],
                "fonte": f(s.get("finale_fonte") or s.get("hook_fonte"))})
    return out


WHAT_IF = {"en": "WHAT IF?", "it": "E SE?", "es": "¿Y SI?", "hi": "क्या हो अगर?"}  # timbro del gancio di What If
SUONO_VERO = {"en": "REAL SOUND", "it": "SUONO VERO", "es": "SONIDO REAL", "hi": "असली आवाज़"}  # timbro sulle voci di Space Sounds
ORGANIZZAZIONI = ("NASA", "ESA/Hubble", "ESA/Webb", "ESO")  # fonti che compaiono nel riquadro "Source" a schermo


def ordina_storia(s, voce):
    """Le storie vanno nell'ordine della scaletta e senza etichette. Lo sceneggiatore a volte le scrive al contrario
    come un conto alla rovescia ("Beat 5" ... "Beat 1", n120 del 22/12): si rimettono dritte prima di girarle."""
    if (voce or {}).get("formato") not in ("storia", "whatif"):
        return s
    parole = lambda t: {p for p in re.findall(r"\w+", t.lower()) if len(p) > 3 or p.isdigit()}
    tappe = [parole(v) for v in voce["voci"] if isinstance(v, str)]
    testi = [parole(f"{it.get('nome') or ''} {it.get('testo') or ''} {it.get('soggetto') or ''}") for it in s["items"]]
    uguali = lambda t: sum(len(a & b) for a, b in zip(tappe, t))
    if uguali(testi[::-1]) > uguali(testi):
        print("   storia scritta al contrario: la rimetto nell'ordine della scaletta")
        s["items"].reverse()
    for it in s["items"]:
        it["label"] = ""
    return s


def soggetti_scaletta(s, voce):
    """I soggetti scritti nella scaletta, "(set soggetto to Moon)", valgono anche se lo sceneggiatore li lascia vuoti
    (lo fa per lune e pianeti): la loro foto vera diventa obbligatoria, senza il video non esce da solo."""
    for it, v in zip(s.get("items") or [], (voce or {}).get("voci") or []):
        m = re.search(r"\(set soggetto to (.+)\)\s*$", v) if isinstance(v, str) else None
        if m:
            it["soggetto"], it["foto_obbligatoria"] = m.group(1), True
    return s


def foto_copertina(segs, soggetti, titolo):
    """La foto vera per la copertina (jpg, info), None = come sempre la clip del #1. Prima chi da' il nome al video (Laika),
    poi nei Top 5 la foto piu' in alto in classifica ma mai il #1 (attirare senza svelare), poi quella del finale."""
    ultimo = len(segs) - 2
    for n in sorted(soggetti):
        if foto_vere.nominato(segs[n].get("soggetto"), titolo):
            return soggetti[n]
    if segs[ultimo]["label"].startswith("#1"):
        altre = [n for n in soggetti if n < ultimo]
        return soggetti[max(altre)] if altre else None
    return soggetti[ultimo] if ultimo in soggetti else None


def variante(cfg, k, testo=""):
    """Look del video numero k: palette, musica, voce per lingua, avatar. Ruotano, cosi' ogni video e' diverso
    e su Telegram si confrontano le combinazioni. Tutto da config.json -> fatti."""
    import musica
    fcfg = cfg.get("fatti") or {}
    pal = fcfg.get("palette") or list(editor.PALETTE)
    temi = fcfg.get("musiche") or list(musica.TEMI)
    voci = {cod: (fcfg.get("voci_prova") or {}).get(cod) or [lg["voce"]] for cod, lg in lingue(cfg).items()}
    ogni = int(fcfg.get("avatar_ogni") or 0)
    stile = comune.stile_unito()  # imparato dai 👍/👎 e dai vocali del team, poi dalle views vere

    def filtra(opzioni, evitare, preferite=()):
        resto = [o for o in opzioni if o not in (evitare or [])] or opzioni
        pref = [o for o in resto if o in (preferite or [])]
        return pref + resto if pref else resto  # le preferite escono piu' spesso
    pal = filtra(pal, stile.get("palette_evitare"), stile.get("palette_preferite"))
    temi = filtra(temi, stile.get("musiche_evitare"), stile.get("musiche_preferite"))
    # solo voci di quella lingua, mai quelle "Multilingual" (Fra 22/12: cambiano lingua a meta' video)
    base = {cod: lg["voce"] for cod, lg in lingue(cfg).items()}
    voci = {cod: [x for x in v if comune.voce_ammessa(x, base[cod])] or [base[cod]] for cod, v in voci.items()}
    voci = {cod: filtra(v, stile.get("voci_evitare")) for cod, v in voci.items()}
    if solo_maschili(testo, fcfg):  # feedback del team 29/12 (Issue #252): galassie e James Webb mai con voce femminile
        voci = {cod: [x for x in v if not voce_femminile(x, fcfg)] or [base[cod]] for cod, v in voci.items()}
    avatar = bool(ogni) and k % ogni == ogni - 1
    if isinstance(stile.get("avatar"), bool):
        avatar = stile["avatar"]
    testa = "razzo" if k % 2 else "stella"  # testa della barra: un video la stellina, quello dopo il razzo
    if stile.get("testa_barra") in ("razzo", "stella"):
        testa = stile["testa_barra"]
    return {"palette": pal[k % len(pal)], "musica": temi[k % len(temi)], "testa": testa,
            "voci": {cod: v[k % len(v)] for cod, v in voci.items()}, "avatar": avatar}


VOCI_FEMMINILI = ("isabella", "elsa", "fiamma", "palmira", "pierina", "elvira", "dalia", "ximena", "estrella", "irene",
                  "jenny", "aria", "ava", "emma", "michelle", "sonia", "libby", "natasha", "swara", "neerja", "ananya")
SOLO_MASCHILI = ("galass", "galax", "galáx", "webb", "jwst", "गैलेक्सी", "आकाशगंगा")


def voce_femminile(voce, fcfg=None):
    """True se la voce edge-tts e' femminile (nome dopo la lingua, es. it-IT-IsabellaNeural). Lista: fatti.voci_femminili."""
    nome = voce.split("-")[-1].lower()
    return any(nome.startswith(f) for f in ((fcfg or {}).get("voci_femminili") or VOCI_FEMMINILI))


def solo_maschili(testo, fcfg=None):
    """Video su galassie o sul telescopio James Webb: solo voci maschili (Issue #252). Parole: fatti.solo_voci_maschili."""
    testo = (testo or "").lower()
    return any(p in testo for p in ((fcfg or {}).get("solo_voci_maschili") or SOLO_MASCHILI))


def attendi_orario(fcfg):
    """Il giro parte presto (GitHub lo avvia spesso in ritardo): i video escono tutti insieme all'orario fissato."""
    ora = os.environ.get("ORA_INVIO", fcfg.get("ora_invio", "")) if os.environ.get("GITHUB_EVENT_NAME") == "schedule" else ""
    if not ora:
        return
    import time
    from zoneinfo import ZoneInfo
    adesso = datetime.datetime.now(ZoneInfo(fcfg.get("fuso", "Europe/Rome")))
    h, m = map(int, ora.split(":"))
    obiettivo = adesso.replace(hour=h, minute=m, second=0, microsecond=0)
    attesa = (obiettivo - adesso).total_seconds()
    if 0 < attesa < 5 * 3600:
        print(f"Video pronti: aspetto le {ora} per inviarli ({int(attesa // 60)} min)")
        time.sleep(attesa)


def produci(s, cfg, usati, chiavi, cartella, nome, var=None):
    """Clip trovate una volta, poi voce + montaggio per ogni lingua. Ritorna ({cod: (testi, video, ok)}, crediti).
    var: variante() del video (palette, musica, voci, avatar)."""
    var = var or {}
    fcfg = cfg.get("fatti") or {}
    editor.LOOK = var.get("palette")
    editor.TESTA_BARRA = var.get("testa") or "stella"
    editor.VELOCITA = fcfg.get("velocita_voce") or "+0%"
    os.makedirs(cartella, exist_ok=True)
    editor.WORK = cartella
    fonti.PIANETI_NEL_VIDEO.clear()
    segs, clip, crediti, impronte = segmenti(s), [], [], []
    reali = fcfg.get("foto_vere", True)
    crediti_schede = []
    if s.get("scala"):  # Scale Check: le clip sono i confronti animati, disegnati da noi (uguali in ogni lingua)
        import scala
        ultimo = len(s["scala"]) - 1
        for n, seg in enumerate(segs):
            gancio, finale = n == 0, n == len(segs) - 1
            i = ultimo if gancio or finale else n - 1
            c = os.path.join(cartella, f"scala{n}.mp4")
            # gancio: dal primo al gigante (assaggio); voci: dal precedente al nuovo; finale: tutti insieme
            info = scala.clip_confronto(c, s["scala"], i, da_i=0 if gancio else ultimo if finale else None)
            print(f"  [{n + 1}/{len(segs)}] confronto: {info['id']}")
            clip.append(c)
            crediti.append(info)
    soggetti, ritratti, mancanti = foto_vere.del_video(segs, chiavi.get("gemini"), cartella) if reali else ({}, {}, [])
    s["foto_mancanti"] = foto_vere.senza_foto(segs, soggetti, mancanti, s["titolo"]) if reali else []
    for n, seg in enumerate([] if s.get("scala") else segs):
        print(f"  [{n + 1}/{len(segs)}] {seg['label'] or 'gancio/finale'}: {seg['query']}")
        if n in soggetti:  # Fra 22/12: si nomina Laika -> si vede Laika
            c, info = foto_vere.clip(*soggetti[n], cartella, n, numero=bool(seg["label"]))
            impronte.append(fonti.impronta(c))
            clip.append(c)
            crediti.append(info)
            continue
        tema = f"{seg['label']} {seg['testo']}".strip()
        if seg.get("soggetto"):  # la sua foto non c'e': mai un sosia (un cane qualsiasi, un attore) al suo posto
            tema += (f" [{seg['soggetto']}: a look-alike animal or an actor in its place is NOT clean; "
                     "the place, the rocket, the spacecraft or space are fine]")
        for prova in range(3):  # mai la stessa immagine due volte nello stesso video
            c, info = fonti.trova_clip(seg["query"], seg["fonte"], usati, chiavi, cartella, n + 10 * prova,
                                       riserva=s.get("hook_query"), testo=tema)
            usati.add(info["id"])
            imp = fonti.impronta(c)
            if not fonti.doppione(imp, impronte):
                break
            print("   immagine gia' usata in questo video: ne cerco un'altra")
        impronte.append(imp)
        clip.append(c)
        crediti.append(info)
    schede = {}  # voce -> cartellino con il ritratto dello scienziato (Fra 22/12), uguale in tutte le lingue
    for n, seg in enumerate(segs):
        if n not in ritratti:
            continue
        jpg, info = ritratti[n]
        try:
            schede[n] = foto_vere.scheda(jpg, seg["scienziato"].split("(")[0].strip(), os.path.join(cartella, f"scheda{n}.png"),
                                         info["viso"], editor.colori()[0])
            crediti_schede.append(info)
        except Exception as e:
            print(f"   ritratto di {seg['scienziato']} non riuscito: {str(e)[:150]}")
    suoni = {}  # Space Sounds: per ogni voce un suono vero della NASA, uguale in tutte le lingue
    for n, q in enumerate(s.get("suoni") or []):
        k = n + 1  # segmento 0 = gancio
        if k < len(segs) - 1:
            wav, info = fonti.nasa_suono(q, usati, os.path.join(cartella, f"suono{k}.wav"),
                                         fcfg.get("secondi_suono", 3.5))
            print(f"  suono {k}: {q} -> {info['fonte'] if info else 'nessuno'}")
            if wav:
                suoni[k] = wav
                crediti.append(info)
    crediti += crediti_schede  # in coda: i primi crediti sono uno per scena
    minimo = fcfg.get("suoni_minimi", 3)
    if s.get("suoni") and len(suoni) < minimo:  # n098 16/12: un Space Sounds senza suoni non va su Telegram
        raise RuntimeError(f"Space Sounds: solo {len(suoni)} suoni NASA veri trovati (minimo {minimo}), video saltato")
    base = {"titolo": s["titolo"], "descrizione": s.get("descrizione", ""), "hashtags": s.get("hashtags") or [],
            "frasi": [seg["testo"] for seg in segs], "etichette": [seg["label"] for seg in segs]}
    lunghe = scrittore.frasi_lunghe(s) if fcfg.get("tiktok_lungo", True) else None
    if lunghe:  # versione lunga solo per TikTok (paga solo i video da 60 s in su): stesse clip, testo piu' ricco
        base["frasi_lunghe"] = lunghe
    L = lingue(cfg)
    trad = scrittore.traduci(chiavi["gemini"], base, {k: v["nome"] for k, v in L.items() if k != "en"})
    if not trad and set(L) - {"en"}:  # nessuna traduzione (quota finita): il numero si rifa' al giro dopo, intero
        raise RuntimeError(f"traduzione non riuscita: {scrittore.ERRORE_TRADUZIONE or 'testi non nella lingua giusta'}")
    trad["en"] = base
    out, lunghi = {}, {}
    brevi_lingue = fcfg.get("breve_lingue") or []  # versione da ~30 s (Fra 13/12: alternata alle lunghe in ogni canale)
    foto_cop = foto_copertina(segs, soggetti, s["titolo"])
    for cod, lg in L.items():
        t = trad.get(cod)
        if not t:
            continue
        editor.LINGUA = cod
        print(f"  Lingua {cod}")
        etichette = [(t.get("etichette") or [])[n:n + 1] or [seg["label"]] for n, seg in enumerate(segs)]
        etichette = [e[0] if seg["label"].split(" ")[0] == e[0].split(" ")[0] else seg["label"]  # "#3" non si traduce
                     for e, seg in zip(etichette, segs)]
        classifica = classifica_top5(etichette) if fcfg.get("classifica_laterale", True) else None
        fine = None
        if fcfg.get("chiusura", True):  # schermata finale animata: foto profilo, like e follow, canali
            try:
                import chiusura
                b = comune.brand(cfg)
                fine = chiusura.crea_animata(os.path.join(cartella, f"chiusura_{cod}.mov"), editor.logo_copertina(),
                                             editor.colori()[0], cod, b.get("handle", ""), b.get("chiusura"),
                                             b.get("chiusura_pulsanti"), editor.foto_profilo(cod), b.get("nome", ""))
            except Exception as e:
                print("   chiusura non riuscita:", str(e)[:200])

        def monta(frasi, video):
            pezzi = []
            editor.CONTA_NUMERI = bool(fcfg.get("numeri_animati", True))  # Issue #250: le cifre dette contano fino al valore
            dissolvi = float(fcfg.get("dissolvenza", 0) or 0)  # Issue #217: dissolvenza fra le clip al posto del lampo bianco
            if dissolvi:
                editor.DISSOLVI_SCRITTE = dissolvi  # le scritte di ogni segmento entrano a dissolvenza finita
            for n, (seg, c, info) in enumerate(zip(segs, clip, crediti)):
                mp3 = os.path.join(cartella, f"voce{n}.mp3")
                parole = lingua_voce.parla(frasi[n], (var.get("voci") or {}).get(cod, lg["voce"]), lg["voce"], mp3, cod)
                da_suono = None
                if n in suoni:  # la voce annuncia, poi si sente il suono vero (col timbro "REAL SOUND")
                    da_suono = editor.durata(mp3) + 0.25
                    mp3 = editor.voce_e_suono(mp3, suoni[n], os.path.join(cartella, f"voce{n}_suono.m4a"))
                pz = os.path.join(cartella, f"seg{n}.mp4")
                ultimo = n == len(segs) - 1
                editor.monta_segmento(c, mp3, parole, frasi[n], etichette[n], ("Footage: " + info["credito"]) if fcfg.get("credito_a_schermo") else "",
                                      pz, n, font=lg.get("font"), testata=t["titolo"], stacco=(("suono" if dissolvi else True) if n > 0 else False), centro=info.get("centro_x", 0.5),
                                      fonte=info["credito"] if info.get("credito") in ORGANIZZAZIONI else "", lingua=cod,
                                      avatar=var.get("avatar") and n not in suoni,
                                      cta=comune.cta(cod, cfg) if ultimo and fcfg.get("cta_finale") else "",
                                      chiusura=fine if ultimo else None,
                                      classifica=classifica, attuale=-2 if n == 0 else -1 if ultimo else n - 1,
                                      timbro="TOP 5" if classifica and n == 0 else WHAT_IF.get(cod, "WHAT IF?") if s.get("whatif") and n == 0 else SUONO_VERO.get(cod, "REAL SOUND") if n in suoni else "",
                                      timbro_da=da_suono, particelle=n == 0,
                                      scheda=schede.get(n), scheda_nome=segs[n].get("scienziato", ""))
                pezzi.append(pz)
            os.makedirs(os.path.dirname(video), exist_ok=True)
            editor.unisci(pezzi, video, musica=(var.get("musica") or True) if fcfg.get("musica", True) and not suoni else False,
                          dissolvi=dissolvi)
            editor.marchia(video, video + ".m.mp4", 3.2 if fine else 0); os.replace(video + ".m.mp4", video)

        video = os.path.join(RADICE, "output", nome.replace(".mp4", f"_{cod}.mp4"))
        frasi_l = t.get("frasi_lunghe")
        # What If (Fra 12/12): 60-90 s su tutti i social, il testo lungo e' il video (niente versione TikTok a parte)
        intero = bool(s.get("whatif") and lunghe and len(frasi_l or []) == len(segs))
        try:
            monta(frasi_l if intero else t["frasi"], video)
        except lingua_voce.LinguaSbagliata as e:  # meglio un video in meno che uno con la voce sbagliata
            print(f"   {cod} salta: {e}")
            continue
        try:  # copertina dalla clip del #1 (senza scritte), nei colori del video
            import copertina
            copertina.crea(clip[-2] if len(clip) > 2 else clip[0], t["titolo"], video.replace(".mp4", ".jpg"),
                           var.get("palette"), cartella=cartella, pulita=True, secondo=1.0, foto=foto_cop)
            for soc in ("tiktok", "youtube"):  # una copertina per social, anche queste dalla clip pulita (Fra 12/12)
                copertina.crea(clip[-2] if len(clip) > 2 else clip[0], t["titolo"],
                               video.replace(".mp4", f"_cop_{soc}.jpg"), var.get("palette"), cartella=cartella,
                               pulita=True, secondo=1.0, piattaforma=soc, foto=foto_cop)
        except Exception as e:
            print("   copertina non riuscita:", str(e)[:200])
        out[cod] = (t, video, editor.critic(video, max_sec=100 if intero else cfg.get("durata_max", 45)))
        if lunghe and not intero and len(frasi_l or []) == len(segs):
            try:
                lungo = video.replace(".mp4", "_tiktok.mp4")
                print(f"  Lingua {cod}: versione lunga per TikTok")
                monta(frasi_l, lungo)
                if os.path.exists(video.replace(".mp4", ".jpg")):
                    shutil.copy(video.replace(".mp4", ".jpg"), lungo.replace(".mp4", ".jpg"))
                for soc in ("tiktok", "youtube"):
                    if os.path.exists(video.replace(".mp4", f"_cop_{soc}.jpg")):
                        shutil.copy(video.replace(".mp4", f"_cop_{soc}.jpg"), lungo.replace(".mp4", f"_cop_{soc}.jpg"))
                minimo, massimo = fcfg.get("tiktok_secondi") or [61, 100]
                if editor.durata(lungo) < minimo and editor.VELOCITA != "+0%":
                    # la traduzione e' uscita corta: stessa voce a ritmo normale (circa +10% di durata)
                    print(f"   versione lunga {cod} sotto i {minimo} s: la rifaccio con la voce a ritmo normale")
                    veloce, editor.VELOCITA = editor.VELOCITA, "+0%"
                    try:
                        monta(frasi_l, lungo)
                    finally:
                        editor.VELOCITA = veloce
                if editor.critic(lungo, max_sec=massimo, min_sec=minimo):
                    lunghi[cod] = lungo
                else:  # sotto il minuto TikTok non paga: meglio la versione corta
                    print(f"   versione lunga {cod} scartata: su TikTok va la corta")
            except Exception as e:
                print(f"   versione lunga {cod} non riuscita:", str(e)[:200])
        brevi = scrittore.frasi_brevi(t["frasi"]) if cod in brevi_lingue and not intero else None
        if brevi and len(brevi) == len(segs):  # anche la versione da ~30 s, esce alternata (Fra 13/12)
            try:
                breve = video.replace(".mp4", "_breve.mp4")
                print(f"  Lingua {cod}: versione corta (~30 s)")
                monta(brevi, breve)
                for suf in [".jpg"] + [f"_cop_{soc}.jpg" for soc in ("tiktok", "youtube")]:
                    if os.path.exists(video.replace(".mp4", suf)):
                        shutil.copy(video.replace(".mp4", suf), breve.replace(".mp4", suf))
                minimo, massimo = fcfg.get("breve_secondi") or [12, 36]
                if editor.critic(breve, max_sec=massimo, min_sec=minimo):
                    lunghi[f"{cod}:breve"] = breve
                else:
                    print(f"   versione corta {cod} scartata ({editor.durata(breve):.0f} s)")
            except Exception as e:
                print(f"   versione corta {cod} non riuscita:", str(e)[:200])
    editor.LOOK = None
    editor.TESTA_BARRA = "stella"
    if not out:
        raise RuntimeError("nessuna lingua pronta: voce non disponibile, o testi e voce nella lingua sbagliata")
    return out, crediti, lunghi


def classifica_top5(etichette):
    """[(numero, nome)] dei Top 5 (dal #5 al #1) per la lista laterale; None se il video non e' un conto alla rovescia."""
    voci = [e.partition(" ") for e in etichette[1:-1]]
    if len(voci) != 5 or not all(num.startswith("#") for num, _, _ in voci):
        return None
    return [(num, nome) for num, _, nome in voci]


FONTI_DETTE = {"en": "Sources", "it": "Fonti", "es": "Fuentes", "hi": "स्रोत"}


def con_fonti(descrizione, verifiche, cod):
    """Aggiunge alla descrizione del post i siti che confermano i dati (dati veri, fonti citate)."""
    import urllib.parse
    siti = list(dict.fromkeys(urllib.parse.urlparse(u).netloc.replace("www.", "") for u in verifiche
                              if isinstance(u, str) and u.startswith("http")))
    if not siti:
        return descrizione
    return f"{descrizione}\n\n📚 {FONTI_DETTE.get(cod, 'Sources')}: " + ", ".join(siti[:5])


def crediti_testo(crediti):
    righe = ["🎥 Footage:"] + [f"- {f}" for f in dict.fromkeys(c["fonte"] for c in crediti)]
    if any(c["credito"] == "NASA" for c in crediti):
        righe.append("NASA footage is public domain. NASA does not endorse this channel.")
    return "\n".join(righe)


SCALETTA = os.path.join(RADICE, "scaletta.json")


def tema_scaletta(v):
    """La voce della scaletta diventa la consegna per lo sceneggiatore, secondo il suo formato."""
    if v.get("formato", "top5") == "top5":
        return (f"{v['titolo']}. Use exactly these 5 subjects, from #5 to #1: {'; '.join(v['voci'])}. "
                f"Hook idea: {v['gancio']}")
    if v.get("formato") == "scala":
        import scala
        cat = scala.catalogo()
        ogg = [cat[k] for k in v["voci"]]
        elenco = "; ".join(f"{o['nome']['en']} (diameter about {o['km']:,} km)" for o in ogg)
        return (f"{v['titolo']}. FORMAT SCALE CHECK (size comparison, not a countdown): exactly these 5 objects, from "
                f"the smallest to the biggest, in this order: {elenco}. Use ONLY these diameters (rounded is fine, say "
                f"'about' for stars). Each \"testo\" compares the object with the one before (\"you could line up 11 "
                f"Earths across Jupiter\"). For every item set \"label\" to \"\" and \"nome\" to the object's name. "
                f"Hook idea: {v['gancio']}")
    if v.get("formato") == "suoni":
        forma = ("countdown, from #5 to #1" if v["titolo"][:1].isdigit() else
                 "a story in 5 beats, not a countdown: set every \"label\" to \"\" and \"nome\" to a 1-3 word keyword")
        return (f"{v['titolo']}. FORMAT SPACE SOUNDS ({forma}): exactly these 5 subjects, in this order: "
                f"{'; '.join(v['voci'])}. After each item the viewer HEARS a real NASA recording or sonification "
                f"of it, so every \"testo\" (8-12 words) must set up the sound and end on a cue like \"Listen.\" or "
                f"\"This is what it sounds like.\". Hook idea: {v['gancio']}")
    if v.get("formato") == "whatif":  # Fra 12/12: scenario "e se...", catena di conseguenze vere
        return (f"{v['titolo']}. FORMAT WHAT IF (a hypothetical scenario, not a countdown): the chain of consequences "
                f"in exactly 5 beats, in this order: {'; '.join(v['voci'])}. Real physics only: every number from "
                f"NASA/ESA or textbooks, say \"scientists estimate\" for models, never invent. Each \"query\" must find "
                f"REAL footage or photos of the real objects involved (e.g. Saturn's rings, Earth from orbit), never "
                f"fake renders of the scenario. The hook is the question itself; the last beat answers it with a twist. "
                f"For every item set \"label\" to \"\" and \"nome\" to a 1-3 word on-screen keyword of that beat. "
                f"Hook idea: {v['gancio']}")
    return (f"{v['titolo']}. FORMAT STORY (not a countdown): ONE single subject told as a story in exactly 5 beats, "
            f"in this order: {'; '.join(v['voci'])}. For every item set \"label\" to \"\" and \"nome\" to a 1-3 word "
            f"on-screen keyword of that beat. The title must keep the meaning of the one given here: do not add claims "
            f"that are not in the beats (\"secret\", \"untold\"). Hook idea: {v['gancio']}")


def prossime(arch, quanti, formato=None, numero=None):
    """Le prossime voci della scaletta non ancora fatte (facoltativo: solo un formato, o un numero preciso)."""
    voci = carica(SCALETTA, {}).get("video") or []
    idee = comune.idee_ispirate()  # video nati dai link /linka: prima della scaletta (Fra 16/12)
    voci = idee + voci
    if numero:  # "12", "39,40,41" o "39-48": rifa' quei video (anche gia' fatti) col format di oggi
        scelti = []
        for pezzo in str(numero).replace(" ", "").split(","):
            a, _, b = pezzo.partition("-")
            if a.isdigit():
                scelti += list(range(int(a), int(b) + 1)) if b.isdigit() else [int(a)]
        per_n = {v["n"]: v for v in voci}
        return [per_n[n] for n in dict.fromkeys(scelti) if n in per_n]
    fatte = set(arch.get("scaletta_fatte") or [])
    resto = [v for v in voci if v["n"] not in fatte and (not formato or v.get("formato") == formato)]
    # Andrea 01/01: le voci "prima" (classifiche di estremi, i video che fanno piu' views in ogni lingua) passano
    # davanti alle altre; l'ordine della scaletta resta dentro ciascun gruppo (le idee da /linka sono comunque in testa)
    resto.sort(key=lambda v: 0 if v["n"] >= 10001 else 1 if v.get("prima") else 2)
    return resto[:quanti]


def ispirate_in_pausa(arch, cfg):
    """Con la pausa sui video nuovi escono lo stesso le idee nate da /linka (config ispirazioni), N al giro."""
    icfg = cfg.get("ispirazioni") or {}
    if not icfg.get("anche_in_pausa", True):
        return []
    fatte = set(arch.get("scaletta_fatte") or [])
    scelte = [v for v in comune.idee_ispirate() if v["n"] not in fatte][:int(icfg.get("al_giorno", 1))]
    if scelte:
        print("Pausa sui nuovi, ma escono le idee da /linka:", ", ".join(v["titolo"] for v in scelte))
    return scelte


def rifiniture(arch, tutti, feedback, voci, massimo=3, storico=None):
    """Video da rifinire: almeno un 👍 e dei commenti con correzioni non ancora applicate. Il video piace, va solo
    rifatto meglio: nuova versione 'Modifica N' (N cresce a ogni giro di feedback), con tutte le correzioni ricevute
    finora su quel video. Solo l'ultima versione di ogni video (le vecchie sono gia' state sostituite)."""
    import carosello
    gestiti = set(arch.get("feedback_rifiniti") or [])
    vecchi = carosello.sostituiti(tutti, storico)
    per_n = {v["n"]: v for v in voci}
    out = []
    for gid in sorted(tutti):
        g = tutti[gid] or {}
        if gid in vecchi or g.get("formato") != "facts":
            continue
        del_video = [f for f in feedback if f.get("gruppo") == gid]
        if not any(f.get("voto") == "su" or f.get("modifica") for f in del_video):  # 👍 + commento, o pulsante ⚙️
            continue
        nuovi = [f for f in del_video if (f.get("testo") or "").strip() and chiave_fb(f) not in gestiti]
        if not nuovi:
            continue
        out.append({"gid": gid, "gruppo": g, "voce": per_n.get(g.get("scaletta")),
                    "modifica": (g.get("modifica") or 0) + 1, "base": g.get("base") or gid,
                    "correzioni": (g.get("correzioni") or []) + [f["testo"].strip() for f in nuovi],
                    "chiavi_fb": [chiave_fb(f) for f in nuovi]})
    return out[:massimo]


def trascrivi_modifiche(lista, chiavi, gestiti):
    """Modifiche chieste col pulsante ⚙️ con un vocale: Gemini le trascrive, cosi' entrano nella 'Modifica N'."""
    import tempfile
    import feedback as fb
    for f in lista:
        if not (f.get("modifica") and f.get("audio") and not (f.get("testo") or "").strip()) or chiave_fb(f) in gestiti:
            continue
        try:
            with tempfile.TemporaryDirectory() as cartella:
                path, mime = fb.scarica_audio(chiavi["telegram"], f["audio"], cartella)
                out = scrittore.gemini(chiavi["gemini"], "Transcribe this voice note (usually Italian): the owner says what to "
                                       'change in a video. Return ONLY JSON {"testo": "<transcription>"}', 0.1,
                                       audio=[("Voice note", path, mime)])
            f["testo"] = str(out.get("testo") or "").strip()
            print("  Vocale trascritto:", f["testo"][:120])
        except Exception as e:
            print("  Vocale non trascritto:", e)


def chiave_fb(f):
    return f"{f.get('gruppo')}|{f.get('data')}|{f.get('chat') or f.get('chi')}"


def tema_rifinitura(r):
    """Consegna per lo sceneggiatore: stesso video di prima, con le correzioni del team."""
    base = tema_scaletta(r["voce"]) if r["voce"] else r["gruppo"].get("titolo", "")
    return (f"{base}\nThis is an improved version (edit {r['modifica']}) of a video the team LIKED: keep subject and "
            f"structure, apply ALL these team corrections (written in Italian): "
            + " | ".join(r["correzioni"]))


def salva_subito(gruppo):
    """Su Actions salva subito il gruppo sul ramo stato: il carosello lo mostra appena e' pronto, senza aspettare
    la fine del giro (che con tanti video dura ore)."""
    script = os.path.join(RADICE, ".github", "salva-stato.sh")
    if os.environ.get("GITHUB_ACTIONS") != "true" or not os.path.exists(script):
        return
    import subprocess
    try:
        subprocess.run([script, f"Video pronto: {gruppo.get('titolo', '')[:60]}", "pronte"], cwd=RADICE, timeout=180)
    except Exception as e:
        print("   salvataggio immediato non riuscito (si salva a fine giro):", e)


def invia(chiavi, chat_id, da_inviare):
    """Manda su Telegram (a tutti i membri) i gruppi pronti e li salva per il Pubblicatore. Svuota la lista."""
    while da_inviare:
        gruppo, video, extra, *resto = da_inviare.pop(0)
        try:
            video, extra = revisore.applica_e_didascalie(gruppo, chiavi.get("gemini"), video, extra)
            telegram.invia_gruppo(chiavi["telegram"], chat_id, gruppo, video, extra)
            if resto and resto[0]:  # versioni lunghe solo per TikTok: caricate, non votate
                telegram.carica_lunghe(chiavi["telegram"], chat_id, gruppo, resto[0])
            comune.salva_gruppo(gruppo)
            salva_subito(gruppo)
        except Exception as e:
            traceback.print_exc()
            try:
                telegram.messaggio(chiavi["telegram"], chat_id, f"❌ Invio non riuscito ({gruppo['titolo']}): {e}")
            except Exception:
                pass


def rimasti(lavori, scaletta, da):
    """Numeri della scaletta non ancora iniziati quando il giro finisce il tempo (li riprende il giro dopo)."""
    if not scaletta:
        return []
    return [scaletta[lav]["n"] for tipo, lav in lavori[da:] if tipo == "new"]


def quota_finita(e):
    """True se lo Sceneggiatore e' fallito solo per quota Gemini esaurita (HTTP 429/404 su tutti i modelli)."""
    testo = str(e)
    if "nessun modello ha funzionato" not in testo:
        return False
    problemi = [p.strip() for p in testo.split(". ", 1)[-1].split("|")]
    return "HTTP 429" in testo and all(p.endswith(("HTTP 429", "HTTP 404")) for p in problemi)


def minuti_al_reset(adesso=None):
    """Minuti alla mezzanotte del Pacifico, quando la quota gratuita di Gemini riparte (+5 min di margine)."""
    from zoneinfo import ZoneInfo
    pt = ZoneInfo("America/Los_Angeles")
    adesso = (adesso or datetime.datetime.now(datetime.timezone.utc)).astimezone(pt)
    domani = (adesso + datetime.timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
    return (domani - adesso).total_seconds() / 60


def main():
    inizio = datetime.datetime.now()
    limite = float(os.environ.get("TEMPO_MAX_MIN") or 0)  # oltre: niente video nuovi, il job non va in timeout
    if (os.environ.get("FORMATO") or "").strip() == "ambient":  # format Cosmic Drift: niente voce, solo spazio e musica
        import ambient
        return ambient.main()
    cfg = carica(CONFIG, {})
    solo = [c.strip() for c in (os.environ.get("LINGUE") or "").split(",") if c.strip() in lingue(cfg)]
    numero_in = (os.environ.get("NUMERO") or "").strip()
    if numero_in == "spinta" and not solo:  # Fra 17/12: video in piu' solo per il canale che va meglio (YouTube IT)
        import ammiraglia
        solo = [c for c in [ammiraglia.conf_spinta(cfg).get("lingua")] if c in lingue(cfg)]
    if solo:  # es. lingue=hi: solo il canale di punta (le altre lingue di quel numero sono gia' uscite)
        cfg["lingue"] = {c: lingue(cfg)[c] for c in solo}
        print("Solo le lingue:", ", ".join(solo))
    fcfg = cfg.get("fatti", {})
    arch = carica(ARCHIVIO, {"chat_id": None, "titoli": [], "clip_usate": [], "temi_recenti": [], "storico": []})
    chiavi = {"gemini": os.environ.get("GEMINI_API_KEY"), "pexels": os.environ.get("PEXELS_API_KEY"),
              "pixabay": os.environ.get("PIXABAY_API_KEY"), "telegram": os.environ.get("TELEGRAM_BOT_TOKEN"),
              "youtube": os.environ.get("YOUTUBE_API_KEY")}
    chiavi = {k: (v or "").strip() or None for k, v in chiavi.items()}  # spazi/a capo incollati nel secret
    mancanti = [k for k in ("gemini", "telegram") if not chiavi[k]]
    if mancanti:
        sys.exit(f"Mancano i secret: {mancanti}. Aggiungili in Settings > Secrets and variables > Actions.")
    if not (chiavi["pexels"] or chiavi["pixabay"]):
        print("Attenzione: nessuna chiave Pixabay/Pexels, uso solo NASA.")
    chat_id = arch.get("chat_id") or telegram.trova_chat_id(chiavi["telegram"])
    if not chat_id:
        sys.exit("Non trovo la chat Telegram: apri il bot sul telefono, premi Avvia e riesegui.")
    arch["chat_id"] = chat_id
    comune.pulisci_gruppi()
    brand = comune.brand(cfg)

    quanti = int(os.environ.get("QUANTI") or fcfg.get("al_giorno", 1))
    temi_tutti = fcfg.get("temi") or ["the scale of the universe"]
    temi = [t for t in temi_tutti if t not in arch["temi_recenti"][-len(temi_tutti) // 2:]] or temi_tutti
    random.shuffle(temi)
    spunti = {}
    pausa = fcfg.get("pausa_nuovi") and not (os.environ.get("NUMERO") or "").strip()
    if pausa:
        print("Pausa sui video nuovi (fatti.pausa_nuovi): solo Modifiche dei video votati")
        quanti = 0
    if numero_in == "spinta":
        import ammiraglia
        quanti = int(os.environ.get("QUANTI") or ammiraglia.conf_spinta(cfg).get("quanti", 2))
        scaletta = ammiraglia.scelta(arch, quanti, cfg, spinta=True)
        print("Spinta", ",".join(solo), ": i migliori mai fatti ->", ", ".join(str(v["n"]) for v in scaletta) or "nessuno")
    elif numero_in == "ammiraglia":  # i migliori, prima sul canale di punta
        import ammiraglia
        scaletta = ammiraglia.scelta(arch, quanti, cfg)
        print("Canale di punta: i migliori ancora da fare ->", ", ".join(str(v["n"]) for v in scaletta) or "nessuno")
    else:
        scaletta = ispirate_in_pausa(arch, cfg) if pausa else prossime(arch, quanti, os.environ.get("FORMATO") or None,
                                                                         os.environ.get("NUMERO") or None)
    da_rifinire = []
    if fcfg.get("rifiniture_max", 3) and numero_in != "spinta":  # le Modifiche escono in tutte le lingue, non nel giro IT
        try:
            pub = carica(os.path.join(RADICE, "pubblica.json"), {})
            trascrivi_modifiche(pub.get("feedback") or [], chiavi, set(arch.get("feedback_rifiniti") or []))
            da_rifinire = rifiniture(arch, comune.gruppi(), pub.get("feedback") or [],
                                     carica(SCALETTA, {}).get("video") or [], fcfg.get("rifiniture_max", 3),
                                     arch.get("storico"))
        except Exception as e:
            print("Rifiniture non calcolate:", e)
    if da_rifinire:
        print("Da rifinire (👍 + correzioni):", ", ".join(f"{r['gruppo'].get('titolo')} -> Modifica {r['modifica']}"
                                                         for r in da_rifinire))
    if scaletta:  # la scaletta ha la precedenza sui temi a caso
        print("Scaletta:", ", ".join(f"#{v['n']} {v['titolo']} ({v.get('formato', 'top5')})" for v in scaletta))
        quanti = len(scaletta)
    elif chiavi["youtube"] and fcfg.get("trend_scout", True) and not pausa:
        print("Trend Scout: cerco i temi piu' caldi delle ultime 48 ore...")
        classifica = tendenze.classifica(chiavi["youtube"], temi)
        temi = [c["tema"] for c in classifica]
        spunti = {c["tema"]: c["spunti"] for c in classifica}
    usati = set(arch["clip_usate"])
    oggi = datetime.date.today().isoformat()
    fatti = 0
    soglia_auto = fcfg.get("auto_se_critic_ok", False)

    differito = bool(fcfg.get("ora_invio")) and os.environ.get("GITHUB_EVENT_NAME") == "schedule"
    da_inviare, cartelle = [], []
    lavori = [("rif", r) for r in da_rifinire] + [("new", i) for i in range(quanti)]
    quanti = len(lavori)
    for i, (tipo, lav) in enumerate(lavori):
        if limite and (datetime.datetime.now() - inizio).total_seconds() > limite * 60:
            resto = rimasti(lavori, scaletta, i)
            print(f"Tempo del giro finito ({int(limite)} min): rimandati al giro dopo {resto}")
            os.makedirs(os.path.join(RADICE, "output"), exist_ok=True)
            with open(os.path.join(RADICE, "output", "rimasti.txt"), "w") as f:
                f.write(",".join(map(str, resto)))
            break
        rif = lav if tipo == "rif" else None
        voce = rif["voce"] if rif else (scaletta[lav] if scaletta else None)
        tema = tema_rifinitura(rif) if rif else tema_scaletta(voce) if voce else temi[lav % len(temi)]
        print(f"\n=== Facts {i + 1}/{quanti} - tema: {tema}")
        cartella = os.path.join(RADICE, "lavoro", str(i))
        cartelle.append(cartella)
        try:
            # solo il canale di punta (lingue=hi): e' lo stesso video gia' uscito nelle altre lingue, il titolo si ripete
            s = scrittore.scrivi(chiavi["gemini"], tema, [] if solo and numero_in != "spinta" else arch["titoli"], cfg.get("modello_gemini", "auto"),
                                 spunti=spunti.get(tema), brand=brand, regole=comune.regole_prompt(),
                                 lungo=fcfg.get("tiktok_lungo", True))
            print("  Titolo:", s["titolo"])
            soggetti_scaletta(ordina_storia(s, voce), voce)
            if voce and voce.get("formato") == "scala":
                s["scala"] = list(voce["voci"])
            if voce and voce.get("formato") == "suoni":
                s["suoni"] = list(voce["voci"])
            if voce and voce.get("formato") == "whatif":
                s["whatif"] = True
            var = variante(cfg, voce["n"] if voce else len(arch["storico"]) + i,
                           testo=" ".join([tema or "", s.get("titolo", "")] + [it.get("soggetto") or "" for it in s.get("items", [])]))
            import musica
            prova = (f"🎨 {var['palette']} · 🎵 {musica.ISPIRAZIONE.get(var['musica'], var['musica'])} · 🗣 "
                     + ", ".join(var["voci"].values()) + (" · 🤖 avatar" if var["avatar"] else "") + (" · 🚀 razzo" if var.get("testa") == "razzo" else ""))
            print("  Variante:", prova)
            versioni, crediti, lunghi = produci(s, cfg, usati, chiavi, cartella, f"{oggi}_" + (f"n{voce['n']:03d}" if voce else f"facts{i + 1}") + (f"_m{rif['modifica']}" if rif else "") + ".mp4", var)
            credito = ", ".join(dict.fromkeys(c["credito"] for c in crediti))[:200]
            tutti_ok = all(v[2] for v in versioni.values())
            gruppo = {"id": comune.nuovo_gruppo(), "creato": datetime.datetime.utcnow().isoformat(), "formato": "facts", "scaletta": voce and voce["n"],
                      "titolo": s["titolo"], "punteggio": 0, "critic_ok": tutti_ok, "auto": bool(soglia_auto and tutti_ok),
                      "fonte": None, "crediti": crediti_testo(crediti), "variante": var, "spinta": numero_in == "spinta",
                      "verifica": [it.get("verifica", "") for it in s["items"]],
                      "foto_mancanti": s.get("foto_mancanti") or [],  # blocco del revisore: non esce da solo
                      "versioni": {cod: {"titolo": t["titolo"],
                                         "descrizione": con_fonti(t.get("descrizione", ""),
                                                                  [it.get("verifica") for it in s["items"]], cod),
                                         "hashtags": comune.hashtag(t, cfg, cod),
                                         "copertina": os.path.basename(v).replace(".mp4", ".jpg")}  # nella Release anteprime
                                   for cod, (t, v, _) in versioni.items()}}
            if rif:
                gruppo.update({"modifica": rif["modifica"], "base": rif["base"], "correzioni": rif["correzioni"],
                               "scaletta": (rif["gruppo"].get("scaletta") or (voce and voce["n"]))})
            saltate = [c.upper() for c in lingue(cfg) if c not in versioni]
            controlli = "\n".join(f"{it.get('label')}: {it.get('verifica', '-')}" for it in s["items"])
            da_inviare.append((gruppo, {cod: (v, didascalia(t, cod, credito, (f"MODIFICA {rif['modifica']}" if rif else "FACTS") + ("" if ok else " · critic ⚠️")))
                                        for cod, (t, v, ok) in versioni.items()},
                               (f"✏️ Modifica {rif['modifica']} di \"{rif['gruppo'].get('titolo')}\". Correzioni applicate:\n"
                                + "\n".join(f"• {c}" for c in rif["correzioni"]) + "\n\n" if rif else "")
                               + (f"⚠️ Senza {', '.join(saltate)}: traduzione o voce non riuscita, da rifare\n\n" if saltate else "")
                               + "🔎 Fonti da controllare prima di approvare:\n" + controlli + "\n\nVariante di prova: " + prova
                               + (f"\n📱 TikTok: versione lunga ({', '.join(c.upper() for c in lunghi if ':' not in c)}), oltre 60 s" if any(':' not in c for c in lunghi) else "")
                               + (f"\n⏱️ Versione corta da ~30 s ({', '.join(c.split(':')[0].upper() for c in lunghi if c.endswith(':breve'))}), esce alternata" if any(c.endswith(':breve') for c in lunghi) else ""),
                               lunghi))
            cartella = None  # i file servono fino all'invio
            if not differito:
                invia(chiavi, chat_id, da_inviare)
            arch["titoli"] = (arch["titoli"] + [s["titolo"]])[-300:]  # (anche le Modifiche)
            if rif:
                arch["feedback_rifiniti"] = (arch.get("feedback_rifiniti") or []) + rif["chiavi_fb"]
            elif voce:
                arch["scaletta_fatte"] = sorted(set(arch.get("scaletta_fatte") or []) | {voce["n"]})
                if numero_in == "spinta":
                    arch["spinta_fatte"] = sorted(set(arch.get("spinta_fatte") or []) | {voce["n"]})
            if voce and not rif:  # per lingua: il canale di punta sa quali numeri ha gia' (ammiraglia.scelta)
                fl = arch.setdefault("fatte_lingua", {})
                for cod in versioni:
                    fl[cod] = sorted(set(fl.get(cod) or []) | {voce["n"]})
            else:
                arch["temi_recenti"] = (arch["temi_recenti"] + [tema])[-50:]
            arch["clip_usate"] = sorted(usati)[-3000:]
            arch["storico"] = (arch["storico"] + [{"data": oggi, "titolo": s["titolo"], "tema": voce["titolo"] if voce else tema, "scaletta": voce and voce["n"],
                                                   "critic_ok": tutti_ok, "clip": [c["id"] for c in crediti]}])[-300:]
            fatti += 1
        except Exception as e:
            traceback.print_exc()
            if quota_finita(e) and tipo == "new":
                # quota Gemini finita: si aspetta la mezzanotte del Pacifico se c'e' tempo nel giro (e si riprova
                # questo numero), altrimenti i numeri non fatti passano al giro dopo invece di andare persi
                import time
                attesa = minuti_al_reset()
                avanzo = (limite * 60 - (datetime.datetime.now() - inizio).total_seconds()) / 60 if limite else 0
                if 0 < attesa < avanzo - 40:
                    print(f"Quota Gemini finita: aspetto {int(attesa)} min che riparta")
                    time.sleep(attesa * 60)
                    lavori.insert(i + 1, (tipo, lav))
                    continue
                resto = rimasti(lavori, scaletta, i)
                print(f"Quota Gemini finita: rimandati al giro dopo {resto}")
                if avanzo > 10:
                    time.sleep(min(attesa, avanzo - 10) * 60)  # niente giri a vuoto ogni 2 minuti fino al reset
                os.makedirs(os.path.join(RADICE, "output"), exist_ok=True)
                with open(os.path.join(RADICE, "output", "rimasti.txt"), "w") as f:
                    f.write(",".join(map(str, resto)))
                break
            try:
                telegram.messaggio(chiavi["telegram"], chat_id, f"❌ Facts {i + 1} non riuscito ({tema}): {e}")
            except Exception:
                pass
        finally:
            if cartella:
                shutil.rmtree(cartella, ignore_errors=True)
        salva(ARCHIVIO, arch)
    if da_inviare:
        attendi_orario(fcfg)
        invia(chiavi, chat_id, da_inviare)
    for c in cartelle:
        shutil.rmtree(c, ignore_errors=True)
    if (os.environ.get("NUMERO") or "").strip() == "ammiraglia" and fatti:
        import ammiraglia  # ne restano altri da fare: la catena del workflow rilancia numero=ammiraglia
        if ammiraglia.scelta(arch, 1, cfg):
            os.makedirs(os.path.join(RADICE, "output"), exist_ok=True)
            with open(os.path.join(RADICE, "output", "ammiraglia.txt"), "w") as f:
                f.write("altri")
    if fatti == 0 and lavori and not os.path.exists(os.path.join(RADICE, "output", "rimasti.txt")):
        sys.exit(1)  # con rimasti.txt la catena continua col giro dopo


if __name__ == "__main__":
    main()
