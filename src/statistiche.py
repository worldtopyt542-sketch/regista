# ==== ANALISTA DELLE VIEWS: cosa funziona davvero col pubblico ====
# Ogni notte (prima di produrre) legge i video pubblicati (pubblica.json -> log), ne prende le views/like/commenti
# (YouTube Data API e metriche dei post Buffer), li unisce al "come e' fatto" il video (formato, palette, musica,
# barra, voce, titolo, ora, punteggio del revisore) e scrive statistiche.json:
#   - "post": un record per post pubblicato (le views si aggiornano per 30 giorni)
#   - "confronti": per ogni scelta, views mediane (es. titolo con numero vs senza)
#   - "lezioni": regole brevi in inglese che leggono lo sceneggiatore (comune.regole_prompt) e il revisore
#   - "stile": palette/musiche preferite dalle views, usate da fatti.variante insieme ai vostri 👍/👎
# Una volta a settimana manda il resoconto su Telegram a tutti e due.
import datetime as dt, json, os, re, statistics, sys
import requests

sys.path.insert(0, os.path.dirname(__file__))
import comune
from comune import CONFIG, RADICE, carica, salva

STATISTICHE = os.path.join(RADICE, "statistiche.json")
YT_ID = re.compile(r"(?:shorts/|watch\?v=|youtu\.be/)([\w-]{11})")
GIORNI_AGGIORNA = 30  # dopo un mese le views di uno Short non cambiano piu' molto
ETA_MINIMA_ORE = 48   # un post piu' giovane non entra nei confronti (non ha ancora avuto il suo giro)
MINIMO = 3            # post per lato perche' un confronto conti


def carica_stato():
    s = carica(STATISTICHE, {}) or {}
    s.setdefault("post", {})
    return s


def caratteristiche(titolo):
    t = titolo or ""
    return {"titolo_numero": bool(re.search(r"\d", t)),
            "titolo_domanda": t.strip().endswith("?"),
            "titolo_corto": len(t) <= 45,
            "titolo_top": bool(re.search(r"\btop\b|\b5\b", t, re.I))}


def nuovi_post(st_pub, tutti, stat):
    """Aggiunge a stat['post'] i post riusciti del log non ancora visti, con i dati del video (pronte/ dura 21 giorni)."""
    n = 0
    for x in st_pub.get("log") or []:
        if x.get("esito") != "ok" or not x.get("gruppo"):
            continue
        k = f"{x['gruppo']}|{x['lingua']}|{x['data'][:16]}"
        if k in stat["post"]:
            continue
        g = tutti.get(x["gruppo"]) or {}
        v = (g.get("versioni") or {}).get(x["lingua"]) or {}
        var = g.get("variante") or {}
        stat["post"][k] = {"gruppo": x["gruppo"], "lingua": x["lingua"], "data": x["data"],
                           "formato": x.get("formato") or g.get("formato"), "titolo": v.get("titolo") or g.get("titolo", ""),
                           "titolo_en": g.get("titolo", ""), "scaletta": g.get("scaletta"),
                           "palette": var.get("palette"), "musica": var.get("musica"), "testa": var.get("testa"),
                           "avatar": var.get("avatar"), "voce": (var.get("voci") or {}).get(x["lingua"]),
                           "revisore": (g.get("revisione") or {}).get("punteggio"),
                           "auto": bool((g.get("revisione") or {}).get("auto")),
                           "yt": list(x.get("yt") or []), "buffer": list(x.get("buffer") or []), "metriche": {}}
        n += 1
    return n


def metriche_youtube(ids, chiave):
    """{id: {"views", "like", "commenti"}} dalla YouTube Data API (50 id per chiamata)."""
    out = {}
    for i in range(0, len(ids), 50):
        r = requests.get("https://www.googleapis.com/youtube/v3/videos", timeout=60,
                         params={"part": "statistics", "id": ",".join(ids[i:i + 50]), "key": chiave}).json()
        for it in r.get("items", []):
            s = it.get("statistics") or {}
            out[it["id"]] = {"views": int(s.get("viewCount", 0)), "like": int(s.get("likeCount", 0)),
                             "commenti": int(s.get("commentCount", 0))}
    return out


TIPI_VISTI = set()  # tipi di metrica restituiti da Buffer in questo giro (diagnosi)


LETTI = {}  # lingua -> {id: post} letti in questo giro (una richiesta ogni 100 post, mai una per post)


def leggi_buffer(lingua, pagine=1):
    import buffer
    if lingua not in LETTI:
        buffer.CHIAVE = buffer.chiave_lingua(lingua)
        LETTI[lingua] = {}
        try:
            LETTI[lingua] = buffer.post_recenti(pagine)
        except Exception as e:
            print("   Buffer: metriche non lette", lingua, str(e)[:120])
    return LETTI[lingua]


def metriche_buffer(pid, lingua, pagine=5):
    """(metriche, link) di un post Buffer. Le metriche esistono solo se l'API le espone per quel social."""
    d = leggi_buffer(lingua, pagine).get(pid) or {}
    m = {}
    TIPI_VISTI.update((x.get("type") or "?") for x in d.get("metrics") or [])
    for x in d.get("metrics") or []:
        tipo = (x.get("type") or "").lower()
        chiave = {"views": "views", "plays": "views", "impressions": "views", "likes": "like", "reactions": "like",
                  "comments": "commenti", "shares": "condivisioni", "saves": "salvataggi"}.get(tipo)
        if chiave:
            m[chiave] = max(m.get(chiave, 0), int(x.get("value") or 0))
    servizio = (d.get("channelService") or "").lower()
    return ({servizio or "buffer": m} if m else {}), d.get("externalLink")


def servizio_da_link(link):
    link = link or ""
    return ("youtube" if YT_ID.search(link) or "youtu" in link else "instagram" if "instagram" in link
            else "tiktok" if "tiktok" in link else "")


def canali_youtube(ids, chiave):
    """{nome canale: {"iscritti", "views", "video"}} dei canali che hanno pubblicato quei video."""
    canali = set()
    for i in range(0, len(ids), 50):
        r = requests.get("https://www.googleapis.com/youtube/v3/videos", timeout=60,
                         params={"part": "snippet", "id": ",".join(ids[i:i + 50]), "key": chiave}).json()
        canali |= {it["snippet"]["channelId"] for it in r.get("items", [])}
    if not canali:
        return {}
    r = requests.get("https://www.googleapis.com/youtube/v3/channels", timeout=60,
                     params={"part": "snippet,statistics", "id": ",".join(sorted(canali)), "key": chiave}).json()
    return {it["snippet"]["title"]: {"iscritti": int(it["statistics"].get("subscriberCount", 0)),
                                     "views": int(it["statistics"].get("viewCount", 0)),
                                     "video": int(it["statistics"].get("videoCount", 0))} for it in r.get("items", [])}


def insight(stat, canali=None, fuso="Europe/Rome"):
    """Testo per i log: ogni post (ora italiana, lingua, formato, views per social) e i totali per lingua x social,
    formato e fascia oraria. Serve all'analisi dei canali (Fra 12/12)."""
    from zoneinfo import ZoneInfo
    tz = ZoneInfo(fuso)
    righe = ["==== INSIGHT POST (ora italiana) ===="]
    posts = sorted(stat["post"].values(), key=lambda p: p["data"])
    tot = {}
    for p in posts:
        ora = dt.datetime.fromisoformat(p["data"]).astimezone(tz)
        social = " | ".join(f"{k} {m.get('views', 0)}v {m.get('like', 0)}l {m.get('commenti', 0)}c"
                            for k, m in sorted((p.get("metriche") or {}).items())) or "nessuna metrica"
        righe.append(f"{ora:%d/%m %H:%M} {p['lingua'].upper()} {p.get('formato') or '?':7} {p.get('titolo', '')[:50]:50} "
                     f"{social} {' '.join(sorted((p.get('link') or {}).values()))}")
        for k, m in (p.get("metriche") or {}).items():
            for chiave in ((p["lingua"], k), ("formato", p.get("formato") or "?"), ("ora", f"{ora:%H}")):
                t = tot.setdefault(chiave, [0, 0])
                t[0] += m.get("views", 0)
                t[1] += 1
    righe.append("==== TOTALI (views, post) ====")
    for k, (v, n) in sorted(tot.items(), key=lambda x: (x[0][0], -x[1][0])):
        righe.append(f"{k[0]:8} {k[1]:10} {v:7} views in {n} post (media {v // max(n, 1)})")
    for nome, c in (canali or {}).items():
        righe.append(f"YouTube canale {nome}: {c['iscritti']} iscritti, {c['views']} views, {c['video']} video")
    return "\n".join(righe)


def iscritti_per_lingua(stat, chiave):
    """{lingua: {"nome", "iscritti", "views", "video"}}: il canale YouTube di ogni lingua, dai video pubblicati."""
    per_lingua = {}
    for p in sorted(stat["post"].values(), key=lambda p: p["data"], reverse=True):
        if p.get("yt") and p["lingua"] not in per_lingua:
            per_lingua[p["lingua"]] = p["yt"][0]
    if not per_lingua:
        return {}
    r = requests.get("https://www.googleapis.com/youtube/v3/videos", timeout=60,
                     params={"part": "snippet", "id": ",".join(per_lingua.values()), "key": chiave}).json()
    canale = {it["id"]: it["snippet"]["channelId"] for it in r.get("items", [])}
    ids = sorted(set(canale.values()))
    if not ids:
        return {}
    r = requests.get("https://www.googleapis.com/youtube/v3/channels", timeout=60,
                     params={"part": "snippet,statistics", "id": ",".join(ids), "key": chiave}).json()
    info = {it["id"]: {"nome": it["snippet"]["title"], "iscritti": int(it["statistics"].get("subscriberCount", 0)),
                       "views": int(it["statistics"].get("viewCount", 0)),
                       "video": int(it["statistics"].get("videoCount", 0))} for it in r.get("items", [])}
    return {l: info[canale[v]] for l, v in per_lingua.items() if canale.get(v) in info}


SOGLIE = {  # Piano di monetizzazione 12/12 (regole verificate il 12/12/2026); config.json -> soglie le sovrascrive
    "tiktok": {"views_30": 100000, "follower": 10000},
    "youtube": {"iscritti_base": 500, "shorts_90_base": 3000000, "iscritti": 1000, "shorts_90": 20000000, "ore": 8000},
    "instagram": {"follower": 500},
}
NOMI = {"tiktok": "TikTok", "youtube": "YouTube", "instagram": "Instagram"}


def _n(x):
    return f"{int(x):,}".replace(",", ".")


def views_social(stat, lingua, social, giorni, adesso):
    """Views (lette ora) dei post di quella lingua usciti su quel social negli ultimi `giorni`."""
    limite = (adesso - dt.timedelta(days=giorni)).isoformat()
    return sum(((p.get("metriche") or {}).get(social) or {}).get("views", 0)
               for p in stat["post"].values() if p["lingua"] == lingua and p["data"] >= limite)


def post_social(stat, lingua, social, giorni, adesso):
    """Quanti post di quella lingua hanno metriche lette su quel social negli ultimi `giorni`."""
    limite = (adesso - dt.timedelta(days=giorni)).isoformat()
    return sum(1 for p in stat["post"].values()
               if p["lingua"] == lingua and p["data"] >= limite and social in (p.get("metriche") or {}))


def _quando(manca, ritmo):
    if manca <= 0:
        return "raggiunta ✅"
    if ritmo <= 0:
        return "al ritmo attuale: mai"
    giorni = manca / ritmo
    return f"al ritmo attuale tra ~{int(giorni)} giorni" if giorni < 730 else "al ritmo attuale: oltre 2 anni"


def soglie(stat, cfg=None, adesso=None):
    """/soglie e resoconto: quanto manca a ogni soglia di monetizzazione, per lingua e social.
    Le views sono quelle lette dai post (Buffer/YouTube API); follower TikTok/Instagram e ore di visione
    non sono leggibili dalle API che usiamo: si guardano in app."""
    adesso = adesso or dt.datetime.now(dt.timezone.utc)
    s = {k: dict(v, **((cfg or {}).get(k) or {})) for k, v in SOGLIE.items()}
    lingue = sorted({p["lingua"] for p in stat["post"].values()})
    if not lingue:
        return "🎯 Soglie: nessun post pubblicato con views lette."
    righe = ["🎯 SOGLIE DI MONETIZZAZIONE (views dei nostri post)"]
    for l in lingue:
        righe.append(f"\n{l.upper()}")
        t30 = views_social(stat, l, "tiktok", 30, adesso)
        t7 = views_social(stat, l, "tiktok", 7, adesso)
        righe.append(f"• TikTok: {_n(t30)} / {_n(s['tiktok']['views_30'])} views in 30 gg "
                     f"({100 * t30 // s['tiktok']['views_30']}%) · follower: in app, ne servono {_n(s['tiktok']['follower'])}. "
                     "Pagano solo i video oltre 1 minuto")
        y90 = views_social(stat, l, "youtube", 90, adesso)
        y7 = views_social(stat, l, "youtube", 7, adesso)
        ritmo = y7 / 7 * 90  # views in 90 gg se si resta al ritmo dell'ultima settimana
        yt = (stat.get("canali_yt") or {}).get(l) or {}
        isc = f"iscritti {_n(yt['iscritti'])} / {_n(s['youtube']['iscritti_base'])} (base) e {_n(s['youtube']['iscritti'])} (YPP)" \
            if yt else "iscritti: manca YOUTUBE_API_KEY o nessun video"
        righe.append(f"• YouTube: {_n(y90)} views Shorts in 90 gg · base {_n(s['youtube']['shorts_90_base'])} "
                     f"({100 * y90 // s['youtube']['shorts_90_base']}%), YPP {_n(s['youtube']['shorts_90'])} · "
                     f"ritmo 7 gg: {_n(ritmo)} ogni 90 gg · {isc} · ore di visione dei video lunghi: in Studio, "
                     f"ne servono {_n(s['youtube']['ore'])}")
        i30 = views_social(stat, l, "instagram", 30, adesso)
        righe.append(f"• Instagram: {_n(i30)} views in 30 gg · regali a {_n(s['instagram']['follower'])} follower (in app)")
        if t7:
            righe.append(f"  TikTok 100.000 in 30 gg: {_quando(s['tiktok']['views_30'] - t30, t7 / 7)}")
        for social in ("tiktok", "youtube", "instagram"):  # canale muto: post usciti ma zero views (account da controllare)
            n = post_social(stat, l, social, 7, adesso)
            if n >= 3 and not views_social(stat, l, social, 7, adesso):
                righe.append(f"  ⚠️ {NOMI[social]} {l.upper()}: {n} post in 7 giorni e 0 views: controlla l'account in app "
                             "(restrizioni, account nuovo in prova, video privati)")
    return "\n".join(righe)[:4000]


def aggiorna_metriche(stat, adesso=None):
    adesso = adesso or dt.datetime.now(dt.timezone.utc)
    limite = (adesso - dt.timedelta(days=GIORNI_AGGIORNA)).isoformat()
    vivi = [p for p in stat["post"].values() if p["data"] >= limite]
    if os.environ.get("BUFFER_API_KEY") or any(os.environ.get(f"BUFFER_API_KEY_{l.upper()}") for l in comune.lingue(comune.carica(CONFIG, {}))):
        # Buffer gratuito: 3.000 richieste in 30 giorni per account. Una lettura al giorno per lingua (gli ultimi 100
        # post), tutti i post del mese una volta a settimana.
        lette, oggi = stat.setdefault("_buffer_letto", {}), adesso.date().isoformat()
        pagine = 5 if adesso.weekday() == 0 else 1
        da_leggere = {p["lingua"] for p in vivi if p.get("buffer") and lette.get(p["lingua"]) != oggi}
        for p in vivi:
            for pid in (p.get("buffer") or []) if p["lingua"] in da_leggere else []:
                m, link = metriche_buffer(pid, p["lingua"], pagine)
                p["metriche"].update(m)
                if link:  # per l'insight: dove e' uscito davvero (youtube/instagram/tiktok)
                    p.setdefault("link", {})[servizio_da_link(link) or next(iter(m), "buffer")] = link
                for yid in YT_ID.findall(link or ""):
                    if yid not in p["yt"]:
                        p["yt"].append(yid)
        lette.update({l: oggi for l in da_leggere if LETTI.get(l)})
    chiave = os.environ.get("YOUTUBE_API_KEY")
    ids = sorted({i for p in vivi for i in p.get("yt") or []})
    if chiave and ids:
        try:
            yt = metriche_youtube(ids, chiave)
            for p in vivi:
                tot = [yt[i] for i in p.get("yt") or [] if i in yt]
                if tot:
                    p["metriche"]["youtube"] = {k: sum(t[k] for t in tot) for k in ("views", "like", "commenti")}
        except Exception as e:
            print("   YouTube: statistiche non lette", str(e)[:120])
    for p in vivi:
        p["views"] = sum((m or {}).get("views", 0) for m in p["metriche"].values())
        p["like"] = sum((m or {}).get("like", 0) for m in p["metriche"].values())
        p["commenti"] = sum((m or {}).get("commenti", 0) for m in p["metriche"].values())
        p["aggiornato"] = adesso.isoformat()


def maturi(stat, adesso=None):
    adesso = adesso or dt.datetime.now(dt.timezone.utc)
    limite = (adesso - dt.timedelta(hours=ETA_MINIMA_ORE)).isoformat()
    return [p for p in stat["post"].values() if p["data"] <= limite and p.get("aggiornato")]


def confronti(posts):
    """[(dimensione, valore, mediana views, n, mediana di tutti)] ordinati dal piu' sopra la media."""
    if len(posts) < 2 * MINIMO:
        return []
    tutti = statistics.median(p.get("views", 0) for p in posts) or 1
    out = []
    dimensioni = ("formato", "lingua", "palette", "musica", "testa", "avatar", "auto")
    for d in dimensioni + ("titolo_numero", "titolo_domanda", "titolo_corto", "titolo_top", "fascia"):
        gruppi = {}
        for p in posts:
            if d in dimensioni:
                v = p.get(d)
            elif d == "fascia":
                v = p["data"][11:13] + "h UTC"
            else:
                v = caratteristiche(p.get("titolo"))[d]
            if v is not None:
                gruppi.setdefault(str(v), []).append(p.get("views", 0))
        if len(gruppi) < 2:
            continue
        for v, lista in gruppi.items():
            if len(lista) >= MINIMO:
                out.append({"dimensione": d, "valore": v, "mediana": statistics.median(lista), "n": len(lista),
                            "rapporto": round(statistics.median(lista) / tutti, 2)})
    return sorted(out, key=lambda c: -c["rapporto"])


MINIMO_ORARI = 30  # post maturi di una lingua prima di spostare i suoi orari


def orari_migliori(posts, cfg, adesso=None):
    """Planning che impara (Fra 13/12): per ogni lingua con abbastanza post, gli orari (ora locale del pubblico) con
    le views mediane piu' alte. Solo fra gli orari provati (min 3 post l'uno), e un orario nuovo entra solo se batte
    del 20% il peggiore di quelli in uso. {lingua: ["19:30", ...]}"""
    from zoneinfo import ZoneInfo
    adesso = adesso or dt.datetime.now(dt.timezone.utc)
    limite = (adesso - dt.timedelta(hours=ETA_MINIMA_ORE)).isoformat()
    orari = (cfg.get("pubblica") or {}).get("orari") or {}
    out = {}
    for lingua, o in orari.items():
        lista = [p for p in (posts.values() if isinstance(posts, dict) else posts)
                 if p.get("lingua") == lingua and p.get("data", "9") <= limite and p.get("aggiornato")]
        if len(lista) < MINIMO_ORARI or not o.get("tz"):
            continue
        per_ora = {}
        for p in lista:
            t = dt.datetime.fromisoformat(p["data"]).astimezone(ZoneInfo(o["tz"]))
            per_ora.setdefault(f"{t:%H}", []).append(p.get("views", 0))
        mediane = {h: statistics.median(v) for h, v in per_ora.items() if len(v) >= MINIMO}
        in_uso = {hm[:2]: hm for hm in o.get("ore") or []}
        if not mediane or not in_uso:
            continue
        peggiore = min((mediane.get(h, 0) for h in in_uso), default=0)
        scelte = sorted(mediane, key=lambda h: -mediane[h])
        ore = [in_uso.get(h, f"{h}:30") for h in scelte if h in in_uso or mediane[h] >= 1.2 * peggiore]
        if ore:
            out[lingua] = ore[:max(len(in_uso), 1)]
    return out


SPIEGA = {"titolo_numero": ("Titles WITH a number", "Titles WITHOUT a number"),
          "titolo_domanda": ("Titles ending with a question", "Titles that are statements"),
          "titolo_corto": ("Short titles (<=45 chars)", "Longer titles (>45 chars)"),
          "titolo_top": ("'Top 5' titles", "Non-countdown titles")}


def scrivi_lezioni(conf):
    """Regole in inglese (le leggono gli agent): solo differenze nette (>= 1.3x o <= 0.75x della mediana)."""
    righe = []
    for c in conf:
        if 0.75 < c["rapporto"] < 1.3:
            continue
        verso = "get" if c["rapporto"] >= 1 else "only get"
        if c["dimensione"] in SPIEGA:
            chi = SPIEGA[c["dimensione"]][0 if c["valore"] == "True" else 1]
        elif c["dimensione"] in ("formato", "lingua", "fascia"):
            chi = f"{c['dimensione'].capitalize()} '{c['valore']}' videos"
        elif c["dimensione"] in ("avatar", "auto"):
            continue
        else:
            chi = f"Videos with {c['dimensione']} '{c['valore']}'"
        righe.append(f"{chi} {verso} {c['rapporto']}x the median views ({c['n']} posts)")
    return righe[:10]


def stile_da_views(conf):
    pref = {"palette": [], "musica": []}
    evita = {"palette": [], "musica": []}
    for c in conf:
        if c["dimensione"] in pref:
            if c["rapporto"] >= 1.3:
                pref[c["dimensione"]].append(c["valore"])
            elif c["rapporto"] <= 0.6:
                evita[c["dimensione"]].append(c["valore"])
    return {"palette_preferite": pref["palette"], "musiche_preferite": pref["musica"],
            "palette_evitare": evita["palette"], "musiche_evitare": evita["musica"]}


def lezioni():
    """Le regole imparate dalle views (per prompt e revisore)."""
    return lezioni_from(carica(STATISTICHE, {}) or {})


def migliori_titoli(n=5):
    """I titoli dei post con piu' views (almeno 1), per il giudice del revisore."""
    post = [p for p in (carica(STATISTICHE, {}) or {}).get("post", {}).values() if p.get("views")]
    return [f"{p.get('titolo', '')} ({p['views']} views)" for p in sorted(post, key=lambda p: -p["views"])[:n]]


def diagnosi(stat, adesso=None):
    """Quanti post hanno davvero le views e da dove: dice subito se manca una fonte (riga nei log + resoconto)."""
    adesso = adesso or dt.datetime.now(dt.timezone.utc)
    post = list(stat["post"].values())
    fonti = {}
    for p in post:
        for s, m in (p.get("metriche") or {}).items():
            if (m or {}).get("views"):
                fonti[s] = fonti.get(s, 0) + 1
    d = {"post": len(post), "con_id_youtube": sum(bool(p.get("yt")) for p in post),
         "con_id_buffer": sum(bool(p.get("buffer")) for p in post),
         "con_metriche": sum(bool(p.get("metriche")) for p in post),
         "con_views": sum(bool(p.get("views")) for p in post), "views_per_fonte": fonti,
         "maturi": len(maturi(stat, adesso)), "tipi_buffer": sorted(stat.get("_tipi_buffer") or [])[:20],
         "youtube_api": bool(os.environ.get("YOUTUBE_API_KEY"))}
    problemi = []
    if d["post"] and not d["con_views"]:
        if not d["con_id_youtube"] and not d["con_metriche"]:
            problemi.append("nessun post ha un id YouTube ne' metriche Buffer: Buffer non restituisce link o views")
        elif d["con_id_youtube"] and not d["youtube_api"]:
            problemi.append("ci sono id YouTube ma manca YOUTUBE_API_KEY")
        else:
            problemi.append("metriche lette ma tutte a zero (post troppo giovani o social senza views nell'API)")
    if d["maturi"] < 2 * MINIMO:
        problemi.append(f"solo {d['maturi']} post con almeno {ETA_MINIMA_ORE} ore e views lette: per i confronti ne servono {2 * MINIMO}")
    d["problemi"] = problemi
    return d


def stile():
    return (carica(STATISTICHE, {}) or {}).get("stile") or {}


def lezioni_ai(posts, chiave):
    """Gemini confronta i titoli migliori e peggiori: 3-5 regole concrete. Solo con abbastanza dati."""
    if not chiave or len(posts) < 10:
        return [], ""
    import scrittore
    ordinati = sorted(posts, key=lambda p: -p.get("views", 0))
    riga = lambda p: f"- {p.get('views', 0)} views · {p['lingua']} · {p.get('formato')} · \"{p.get('titolo', '')}\""
    prompt = ("These are Shorts/TikTok/Reels of a space channel with their real views.\nTOP:\n"
              + "\n".join(riga(p) for p in ordinati[:8]) + "\nBOTTOM:\n" + "\n".join(riga(p) for p in ordinati[-8:])
              + "\nWhat do the top ones share that the bottom ones miss (topic, angle, title wording, number, length)? "
              'Return ONLY JSON: {"regole": ["3-5 short imperative rules in English for the scriptwriter, based only on this data"], '
              '"riassunto": "2 lines in Italian for the owners"}')
    try:
        out = scrittore.gemini(chiave, prompt, 0.3)
        return [str(r) for r in out.get("regole") or []][:5], str(out.get("riassunto") or "")
    except Exception as e:
        print("   Statistiche: analisi AI non riuscita", str(e)[:100])
        return [], ""


def resoconto(stat, posts):
    if not posts or not any(p.get("views") for p in posts):
        d = stat.get("diagnosi") or {}
        return ("📈 Statistiche: nessun video ancora con views lette.\n"
                f"Post salvati: {d.get('post', 0)} · con id YouTube: {d.get('con_id_youtube', 0)} · "
                f"con metriche Buffer: {d.get('con_metriche', 0)} · con views: {d.get('con_views', 0)}\n"
                + "\n".join(f"⚠️ {x}" for x in d.get("problemi") or []))
    tot = sum(p.get("views", 0) for p in posts)
    top = sorted(posts, key=lambda p: -p.get("views", 0))[:5]
    righe = [f"📈 STATISTICHE · {len(posts)} post con almeno 2 giorni · {tot:,} views".replace(",", "."),
             "\n🏆 I migliori:"] + [f"{i + 1}. {p.get('views', 0):,} · {p['lingua'].upper()} · {p.get('titolo', '')[:55]}".replace(",", ".")
                                    for i, p in enumerate(top)]
    conf = stat.get("confronti") or []
    sopra = [c for c in conf if c["rapporto"] >= 1.3][:4]
    sotto = [c for c in conf if c["rapporto"] <= 0.75][-3:]
    if sopra:
        righe.append("\n✅ Funziona:\n" + "\n".join(f"• {c['dimensione']} = {c['valore']}: {c['rapporto']}x ({c['n']})" for c in sopra))
    if sotto:
        righe.append("\n⚠️ Rende meno:\n" + "\n".join(f"• {c['dimensione']} = {c['valore']}: {c['rapporto']}x ({c['n']})" for c in sotto))
    auto = [p.get("views", 0) for p in posts if p.get("auto")]
    mano = [p.get("views", 0) for p in posts if not p.get("auto")]
    if len(auto) >= MINIMO and len(mano) >= MINIMO:
        righe.append(f"\n🤖 Usciti da soli (revisore): mediana {statistics.median(auto):,.0f} views · "
                     f"approvati a mano: {statistics.median(mano):,.0f}".replace(",", "."))
    if stat.get("riassunto_ai"):
        righe.append("\n🧠 " + stat["riassunto_ai"])
    righe.append("\nLe regole nuove valgono gia' per i video di stanotte.")
    return "\n".join(righe)


def main():
    stat = carica_stato()
    pub = carica(os.path.join(RADICE, "pubblica.json"), {})
    n = nuovi_post(pub, comune.gruppi(), stat)
    print(f"Statistiche: {n} post nuovi, {len(stat['post'])} in tutto")
    aggiorna_metriche(stat)
    stat["_tipi_buffer"] = sorted(set(stat.get("_tipi_buffer") or []) | TIPI_VISTI)
    stat["diagnosi"] = diagnosi(stat)
    print("Diagnosi views:", json.dumps(stat["diagnosi"], ensure_ascii=False))
    posts = maturi(stat)
    stat["confronti"] = confronti(posts)
    stat["lezioni"] = scrivi_lezioni(stat["confronti"])
    stat["stile"] = stile_da_views(stat["confronti"])
    stat["orari_migliori"] = orari_migliori(stat["post"], carica(CONFIG, {}))
    if stat["orari_migliori"]:
        print("Orari migliori dalle views:", json.dumps(stat["orari_migliori"]))
    oggi = dt.date.today()
    settimanale = stat.get("ultimo_resoconto", "") <= (oggi - dt.timedelta(days=7)).isoformat()
    if settimanale:
        regole, riassunto = lezioni_ai(posts, (os.environ.get("GEMINI_API_KEY") or "").strip() or None)
        if regole:
            stat["lezioni_ai"], stat["riassunto_ai"] = regole, riassunto
    stat["aggiornato"] = dt.datetime.now(dt.timezone.utc).isoformat()
    print(json.dumps({"lezioni": lezioni_from(stat), "stile": stat["stile"]}, ensure_ascii=False, indent=1))
    try:
        ids = sorted({i for p in stat["post"].values() for i in p.get("yt") or []})
        chiave = os.environ.get("YOUTUBE_API_KEY")
        print(insight(stat, canali_youtube(ids, chiave) if chiave and ids else None))
        if chiave:
            stat["canali_yt"] = iscritti_per_lingua(stat, chiave)
        print(soglie(stat, carica(CONFIG, {}).get("soglie")))
    except Exception as e:
        print("   insight non riuscito:", str(e)[:200])
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if token and (settimanale or os.environ.get("RESOCONTO") == "1"):
        import feedback
        feedback.manda(token, comune.destinatari(), resoconto(stat, posts) + "\n\n" + riassunto_veri(stat) + soglie(stat, carica(CONFIG, {}).get("soglie")))
        stat["ultimo_resoconto"] = oggi.isoformat()
    vecchi = sorted(stat["post"], key=lambda k: stat["post"][k]["data"])[:-3000]  # tetto: 3000 post
    for k in vecchi:
        stat["post"].pop(k)
    salva(STATISTICHE, stat)


def riassunto_veri(stat):
    try:
        import analista  # i numeri veri li legge ogni ora il workflow "Numeri veri dei canali" (numeri.json)
        t = analista.riassunto(analista.carica())
        return t + "\n\n" if t else ""
    except Exception:
        return ""


def lezioni_from(stat):
    return list(stat.get("lezioni") or []) + list(stat.get("lezioni_ai") or [])


if __name__ == "__main__":
    main()
