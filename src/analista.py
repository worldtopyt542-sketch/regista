# ==== ANALISTA: i numeri VERI di ogni canale, social per social e lingua per lingua (Fra 18/12, PERCORSO Target 5) ====
# Buffer da' poche metriche e solo per alcuni social: qui le leggiamo dalla fonte, con le API ufficiali e gli stessi
# collegamenti del pubblicatore nostro (src/diretto.py, src/collega.py). Per ogni canale (lingua x social) salva in
# numeri.json (stato tutto suo, cosi' il giro orario non tocca statistiche.json ne' la coda di "fatti") -> "canali":
#   - "conto": iscritti/follower e totali del canale
#   - "giorni": views, minuti guardati, iscritti guadagnati per giorno (YouTube Analytics)
#   - "video": ogni video/Reel/TikTok con i numeri di adesso ("ultimo") e la sua curva ("serie": 1h, 6h, 24h, 3g, 7g, 30g)
#   - "pubblico": paesi, eta', fonti di traffico, ore in cui i follower sono online (Instagram)
# Poi le analisi: orari migliori per lingua e social dalle views a 24 ore (ora del pubblico), velocita' di partenza,
# riassunto per il resoconto settimanale. Senza collegamenti legge comunque YouTube pubblico con YOUTUBE_API_KEY.
# Token: chi li rinnova e' uno solo. Se un social sta in config pubblica.diretto li possiede il Pubblicatore e qui si
# leggono soltanto (TikTok: solo col token d'accesso ancora valido, perche' dal 05/11/2026 il refresh ruota a ogni uso);
# altrimenti li possiede l'analista e li salva in numeri.json -> "_token_diretti" (stato cifrato).
import datetime as dt, os, statistics, sys
import requests

sys.path.insert(0, os.path.dirname(__file__))
import comune, diretto

NUMERI = os.path.join(comune.RADICE, "numeri.json")
SERIE = [("1h", 1), ("6h", 6), ("24h", 24), ("3g", 72), ("7g", 168), ("30g", 720)]
GIORNI_VIDEO = 35       # oltre, un video non si rilegge piu' (la curva e' finita)
GIORNI_STORICO = 400    # quanti giorni di "giorni" tenere
MINIMO = 3              # video per orario perche' l'orario conti
YT_API = "https://www.googleapis.com/youtube/v3"
YT_ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"


def _adesso(adesso=None):
    return adesso or dt.datetime.now(dt.timezone.utc)


def _data(s):
    t = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def canale(stat, lingua, social):
    return stat.setdefault("canali", {}).setdefault(lingua, {}).setdefault(
        social, {"conto": {}, "giorni": {}, "video": {}, "pubblico": {}})


# ---------- la curva di ogni video ----------
def punto(video, numeri, adesso=None):
    """Aggiorna i numeri di adesso e, se il video ha appena passato un'eta' della serie, la fissa. Un'eta' si fissa solo
    se la lettura e' vicina (entro +25% +1 ora): una lettura a 30 ore non diventa il dato "a 1 ora"."""
    adesso = _adesso(adesso)
    eta = (adesso - _data(video["pubblicato"])).total_seconds() / 3600
    video["ultimo"] = dict(numeri, eta_ore=round(eta, 1), letto=adesso.isoformat())
    serie = video.setdefault("serie", {})
    for nome, ore in SERIE:
        if nome not in serie and ore <= eta <= ore * 1.25 + 1:
            serie[nome] = dict(numeri, eta_ore=round(eta, 1))
    return video


def metti_video(stat, lingua, social, vid, pubblicato, titolo, numeri, adesso=None, **altro):
    v = canale(stat, lingua, social)["video"].setdefault(str(vid), {"pubblicato": _data(pubblicato).isoformat()})
    v["titolo"] = (titolo or v.get("titolo") or "")[:120]
    v.update({k: x for k, x in altro.items() if x is not None})
    return punto(v, numeri, adesso)


# ---------- YouTube ----------
def yt_get(percorso, **params):
    r = requests.get(f"{YT_API}/{percorso}", params=params, timeout=60)
    j = r.json()
    if "error" in j:
        raise RuntimeError(f"YouTube {percorso}: {str(j['error'].get('message', j['error']))[:200]}")
    return j


def canali_youtube(stat, chiave, cfg):
    """{lingua: channelId}: da config analista.youtube (id "UC..." o "@handle") o dai video pubblicati dal bot."""
    out = {}
    for lingua, x in ((cfg.get("analista") or {}).get("youtube") or {}).items():
        if str(x).startswith("UC"):
            out[lingua] = x
        elif x:
            it = yt_get("channels", part="id", forHandle=str(x).lstrip("@"), key=chiave).get("items") or []
            if it:
                out[lingua] = it[0]["id"]
    ultimo = {}
    for p in sorted((stat.get("post") or {}).values(), key=lambda p: p.get("data", "")):
        if p.get("yt") and p.get("lingua") not in out:
            ultimo[p["lingua"]] = p["yt"][0]
    if ultimo:
        it = yt_get("videos", part="snippet", id=",".join(ultimo.values()), key=chiave).get("items") or []
        canale_di = {v["id"]: v["snippet"]["channelId"] for v in it}
        out.update({l: canale_di[v] for l, v in ultimo.items() if v in canale_di})
    return out


def leggi_youtube_pubblico(stat, lingua, canale_id, chiave, adesso=None, massimo=150):
    """Senza login: iscritti e views di TUTTI i video del canale (anche quelli caricati a mano), dalla Data API."""
    c = canale(stat, lingua, "youtube")
    info = (yt_get("channels", part="statistics,contentDetails", id=canale_id, key=chiave).get("items") or [{}])[0]
    s = info.get("statistics") or {}
    c["conto"].update({"id": canale_id, "iscritti": int(s.get("subscriberCount", 0)),
                       "views": int(s.get("viewCount", 0)), "video": int(s.get("videoCount", 0))})
    uploads = ((info.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
    ids, pagina = [], None
    while uploads and len(ids) < massimo:
        j = yt_get("playlistItems", part="contentDetails", playlistId=uploads, maxResults=50, key=chiave,
                   **({"pageToken": pagina} if pagina else {}))
        ids += [x["contentDetails"]["videoId"] for x in j.get("items") or []]
        pagina = j.get("nextPageToken")
        if not pagina:
            break
    limite = _adesso(adesso) - dt.timedelta(days=GIORNI_VIDEO)
    for i in range(0, len(ids), 50):
        for v in yt_get("videos", part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50]),
                        key=chiave).get("items") or []:
            if _data(v["snippet"]["publishedAt"]) < limite and v["id"] in c["video"]:
                continue  # curva finita: non serve rileggerlo
            st = v.get("statistics") or {}
            metti_video(stat, lingua, "youtube", v["id"], v["snippet"]["publishedAt"], v["snippet"]["title"],
                        {"views": int(st.get("viewCount", 0)), "like": int(st.get("likeCount", 0)),
                         "commenti": int(st.get("commentCount", 0))}, adesso,
                        durata=(v.get("contentDetails") or {}).get("duration"))
    return len(ids)


def yt_report(tok, **params):
    r = requests.get(YT_ANALYTICS, params=dict(ids="channel==MINE", **params), timeout=60,
                     headers={"Authorization": "Bearer " + tok})
    j = r.json()
    if "error" in j:
        raise RuntimeError(f"YouTube Analytics: {str(j['error'].get('message', j['error']))[:200]}")
    nomi = [h["name"] for h in j.get("columnHeaders") or []]
    return [dict(zip(nomi, riga)) for riga in j.get("rows") or []]


def leggi_youtube_analytics(stat, lingua, adesso=None, giorni=90):
    """Con il login del canale (YT_REFRESH_TOKEN_<LINGUA>): i numeri che solo il proprietario vede."""
    import youtube_diretto
    tok = youtube_diretto.accesso(lingua)
    c = canale(stat, lingua, "youtube")
    oggi = _adesso(adesso).date()
    periodo = {"startDate": (oggi - dt.timedelta(days=giorni)).isoformat(), "endDate": oggi.isoformat()}
    base = "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,subscribersLost,likes,shares"
    try:
        righe = yt_report(tok, metrics="engagedViews," + base, dimensions="day", **periodo)
    except RuntimeError:  # metrica non disponibile per questo canale
        righe = yt_report(tok, metrics=base, dimensions="day", **periodo)
    for r in righe:
        c["giorni"][r.pop("day")] = r
    for r in yt_report(tok, metrics="views,averageViewDuration,averageViewPercentage,likes,shares,subscribersGained",
                       dimensions="video", sort="-views", maxResults=200, **periodo):
        v = c["video"].get(r.pop("video"))
        if v is not None:
            v["analytics"] = r  # % guardata, durata media, condivisioni, iscritti portati
    pub = c["pubblico"]
    for nome, dim, extra in (("eta_genere", "ageGroup,gender", {"metrics": "viewerPercentage"}),
                             ("paesi", "country", {"metrics": "views", "sort": "-views", "maxResults": 10}),
                             ("traffico", "insightTrafficSourceType", {"metrics": "views", "sort": "-views"})):
        try:
            pub[nome] = yt_report(tok, dimensions=dim, **extra, **periodo)
        except RuntimeError as e:
            print(f"   YouTube {lingua} {nome}: {e}")
    return len(righe)


# ---------- Instagram ----------
def leggi_instagram(stat, lingua, adesso=None, rinnova=False):
    import instagram_diretto as ig
    if rinnova:
        ig.rinnova(lingua, adesso)
    tok = ig.token(lingua)
    uid = ig.utente(lingua)
    c = canale(stat, lingua, "instagram")
    info = ig._chiama("GET", uid, fields="username,followers_count,media_count", access_token=tok)
    c["conto"].update({"nome": info.get("username"), "follower": info.get("followers_count", 0),
                       "post": info.get("media_count", 0)})
    limite = _adesso(adesso) - dt.timedelta(days=GIORNI_VIDEO)
    media = ig._chiama("GET", f"{uid}/media", limit=50, access_token=tok,
                       fields="id,caption,media_type,media_product_type,timestamp,permalink,like_count,comments_count")
    n = 0
    for m in media.get("data") or []:
        if _data(m["timestamp"]) < limite:
            continue
        reel = m.get("media_product_type") == "REELS"
        metriche = "views,reach,saved,shares,total_interactions" + (",ig_reels_avg_watch_time" if reel else "")
        try:
            j = ig._chiama("GET", f"{m['id']}/insights", metric=metriche, access_token=tok)
            ins = {x["name"]: (x.get("values") or [{}])[0].get("value", 0) for x in j.get("data") or []}
        except RuntimeError as e:
            print(f"   Instagram {lingua} insight {m['id']}: {e}")
            ins = {}
        numeri = {"views": ins.get("views", 0), "like": m.get("like_count", 0), "commenti": m.get("comments_count", 0),
                  "reach": ins.get("reach", 0), "salvataggi": ins.get("saved", 0), "condivisioni": ins.get("shares", 0)}
        if reel:
            numeri["visione_media_ms"] = ins.get("ig_reels_avg_watch_time", 0)
        metti_video(stat, lingua, "instagram", m["id"], m["timestamp"], (m.get("caption") or "").split("\n")[0],
                    numeri, adesso, link=m.get("permalink"), tipo=m.get("media_product_type"))
        n += 1
    pub = c["pubblico"]
    try:  # follower online per ora (gli ultimi giorni disponibili)
        j = ig._chiama("GET", f"{uid}/insights", metric="online_followers", period="lifetime", access_token=tok)
        valori = [v.get("value") for x in j.get("data") or [] for v in x.get("values") or [] if v.get("value")]
        if valori:
            pub["online"] = {"ore": valori[-1], "letto": _adesso(adesso).isoformat(),
                             "nota": "ore nel fuso del Pacifico (America/Los_Angeles), come le da' Meta"}
    except RuntimeError as e:
        print(f"   Instagram {lingua} online_followers: {e}")
    for nome, rottura in (("paesi", "country"), ("eta_genere", "age,gender"), ("citta", "city")):
        try:
            j = ig._chiama("GET", f"{uid}/insights", metric="follower_demographics", period="lifetime",
                           metric_type="total_value", breakdown=rottura, access_token=tok)
            pub[nome] = [{"chiave": r.get("dimension_values"), "valore": r.get("value")}
                         for x in j.get("data") or [] for b in (x.get("total_value") or {}).get("breakdowns") or []
                         for r in b.get("results") or []]
        except RuntimeError as e:
            print(f"   Instagram {lingua} {nome}: {e}")
    return n


# ---------- TikTok ----------
def leggi_tiktok(stat, lingua, tok, adesso=None, pagine=5):
    import tiktok_diretto as tt
    c = canale(stat, lingua, "tiktok")
    h = {"Authorization": "Bearer " + tok, "Content-Type": "application/json"}
    u = requests.get(f"{tt.API}/user/info/", headers=h, timeout=60,
                     params={"fields": "display_name,follower_count,likes_count,video_count"}).json()
    user = (u.get("data") or {}).get("user") or {}
    c["conto"].update({"nome": user.get("display_name"), "follower": user.get("follower_count", 0),
                       "like": user.get("likes_count", 0), "video": user.get("video_count", 0)})
    campi = "id,title,video_description,create_time,view_count,like_count,comment_count,share_count,duration,share_url"
    limite = _adesso(adesso) - dt.timedelta(days=GIORNI_VIDEO)
    cursore, n = None, 0
    for _ in range(pagine):
        j = requests.post(f"{tt.API}/video/list/", params={"fields": campi}, headers=h, timeout=60,
                          json={"max_count": 20, **({"cursor": cursore} if cursore else {})}).json()
        if (j.get("error") or {}).get("code", "ok") != "ok":
            raise RuntimeError(f"TikTok video/list: {j['error'].get('message', '')[:200]}")
        d = j.get("data") or {}
        vecchi = False
        for v in d.get("videos") or []:
            quando = dt.datetime.fromtimestamp(int(v["create_time"]), dt.timezone.utc)
            if quando < limite:
                vecchi = True
                continue
            metti_video(stat, lingua, "tiktok", v["id"], quando.isoformat(), v.get("title") or v.get("video_description"),
                        {"views": v.get("view_count", 0), "like": v.get("like_count", 0),
                         "commenti": v.get("comment_count", 0), "condivisioni": v.get("share_count", 0)},
                        adesso, link=v.get("share_url"), durata=v.get("duration"))
            n += 1
        if vecchi or not d.get("has_more"):
            break
        cursore = d.get("cursor")
    return n


# ---------- chi possiede i token ----------
def prepara_token(stat, pub, srv, cfg_pub):
    """True se l'analista puo' rinnovare i token di quel social (nessun altro li usa), e mette in diretto.STATO
    la copia giusta: quella del Pubblicatore (sola lettura) o la nostra in statistiche.json."""
    diretto.PREFISSO = cfg_pub.get("prefisso_account", "") or ""
    if srv in (cfg_pub.get("diretto") or []):
        diretto.STATO = dict((pub or {}).get("token_diretti") or {})
        return False
    diretto.STATO = stat.setdefault("_token_diretti", {})
    return True


def aggiorna(stat, pub=None, cfg=None, adesso=None, post=None):
    """Legge tutti i canali che si possono leggere. stat = numeri.json; post = statistiche.json -> "post" (per trovare
    i canali YouTube dai video del bot). Ritorna {"<lingua> <social>": esito} per i log."""
    cfg = cfg if cfg is not None else comune.carica(comune.CONFIG, {})
    cfg_pub = cfg.get("pubblica") or {}
    esiti = {}
    lingue = comune.lingue(cfg)
    chiave = (os.environ.get("YOUTUBE_API_KEY") or "").strip()
    if chiave:
        try:
            for lingua, cid in canali_youtube({"post": post or {}}, chiave, cfg).items():
                esiti[f"{lingua} youtube"] = f"{leggi_youtube_pubblico(stat, lingua, cid, chiave, adesso)} video"
        except Exception as e:
            esiti["youtube pubblico"] = f"errore: {str(e)[:150]}"
    import instagram_diretto, tiktok_diretto, youtube_diretto
    for lingua in lingue:
        prepara_token(stat, pub, "youtube", cfg_pub)
        if youtube_diretto.attivo(lingua):
            try:
                esiti[f"{lingua} youtube analytics"] = f"{leggi_youtube_analytics(stat, lingua, adesso)} giorni"
            except Exception as e:
                esiti[f"{lingua} youtube analytics"] = f"errore: {str(e)[:150]}"
        mio = prepara_token(stat, pub, "instagram", cfg_pub)
        if instagram_diretto.attivo(lingua):
            try:
                esiti[f"{lingua} instagram"] = f"{leggi_instagram(stat, lingua, adesso, rinnova=mio)} post"
            except Exception as e:
                esiti[f"{lingua} instagram"] = f"errore: {str(e)[:150]}"
        mio = prepara_token(stat, pub, "tiktok", cfg_pub)
        if tiktok_diretto.attivo(lingua):
            try:
                tok = tiktok_diretto.accesso(lingua) if mio else tiktok_diretto.accesso_salvato(lingua, adesso)
                esiti[f"{lingua} tiktok"] = (f"{leggi_tiktok(stat, lingua, tok, adesso)} video" if tok
                                             else "in attesa del prossimo rinnovo del Pubblicatore")
            except Exception as e:
                esiti[f"{lingua} tiktok"] = f"errore: {str(e)[:150]}"
    limite = (_adesso(adesso).date() - dt.timedelta(days=GIORNI_STORICO)).isoformat()
    for social in (stat.get("canali") or {}).values():
        for c in social.values():
            for g in [g for g in c["giorni"] if g < limite]:
                c["giorni"].pop(g)
    stat["analisi"] = analisi(stat, cfg, adesso)
    return esiti


# ---------- analisi ----------
def orari(c, tz, eta="24h"):
    """[(ora locale "HH", views mediane a 24 ore, quanti video)] dei video del canale, dal migliore. Solo ore con
    almeno MINIMO video: e' la prova vera di quale orario rende di piu' per quel pubblico."""
    from zoneinfo import ZoneInfo
    per_ora = {}
    for v in c["video"].values():
        s = (v.get("serie") or {}).get(eta)
        if s:
            ora = _data(v["pubblicato"]).astimezone(ZoneInfo(tz)).strftime("%H")
            per_ora.setdefault(ora, []).append(s.get("views", 0))
    out = [(h, statistics.median(x), len(x)) for h, x in per_ora.items() if len(x) >= MINIMO]
    return sorted(out, key=lambda r: -r[1])


def ore_online(c, tz, quante=3):
    """Le ore (fuso del pubblico) con piu' follower online, da Instagram (Meta le da' nel fuso del Pacifico)."""
    from zoneinfo import ZoneInfo
    ore = ((c.get("pubblico") or {}).get("online") or {}).get("ore") or {}
    if not ore:
        return []
    oggi = dt.datetime.now(ZoneInfo("America/Los_Angeles")).replace(minute=0, second=0, microsecond=0)
    conv = {oggi.replace(hour=int(h)).astimezone(ZoneInfo(tz)).strftime("%H"): n for h, n in ore.items()}
    return sorted(conv, key=lambda h: -conv[h])[:quante]


def partenza(c):
    """Quota delle views a 7 giorni gia' fatte nelle prime 24 ore (mediana): alta = l'algoritmo spinge subito."""
    q = [v["serie"]["24h"]["views"] / v["serie"]["7g"]["views"] for v in c["video"].values()
         if "24h" in (v.get("serie") or {}) and (v["serie"].get("7g") or {}).get("views")]
    return round(statistics.median(q), 2) if len(q) >= MINIMO else None


def views_giorni(c, giorni, adesso=None):
    """Views degli ultimi N giorni: dai dati giornalieri (YouTube Analytics) o, se mancano, dai video usciti in quei giorni."""
    da = (_adesso(adesso).date() - dt.timedelta(days=giorni)).isoformat()
    g = [r.get("views", 0) for d, r in c["giorni"].items() if d > da]
    if g:
        return int(sum(g))
    limite = _adesso(adesso) - dt.timedelta(days=giorni)
    return int(sum((v.get("ultimo") or {}).get("views", 0) for v in c["video"].values() if _data(v["pubblicato"]) >= limite))


def analisi(stat, cfg, adesso=None):
    """{lingua: {social: {...}}}: il quadro che leggono il resoconto, il planning (Fase 3) e /stats."""
    tz_lingua = {l: o.get("tz") for l, o in ((cfg.get("pubblica") or {}).get("orari") or {}).items()}
    out = {}
    for lingua, social in (stat.get("canali") or {}).items():
        tz = tz_lingua.get(lingua) or "Europe/Rome"
        for nome, c in social.items():
            video = list(c["video"].values())
            v24 = [v["serie"]["24h"]["views"] for v in video if "24h" in (v.get("serie") or {})]
            migliore = max(video, key=lambda v: (v.get("ultimo") or {}).get("views", 0), default=None)
            out.setdefault(lingua, {})[nome] = {
                "follower": c["conto"].get("iscritti", c["conto"].get("follower")),
                "views_7g": views_giorni(c, 7, adesso), "views_28g": views_giorni(c, 28, adesso),
                "video": len(video), "mediana_24h": statistics.median(v24) if v24 else None,
                "partenza_24h_su_7g": partenza(c), "orari": orari(c, tz)[:3], "ore_online": ore_online(c, tz),
                "migliore": {"titolo": migliore.get("titolo"), "views": migliore["ultimo"].get("views", 0)}
                if migliore and migliore.get("ultimo") else None}
    return out


def _k(n):
    return "—" if n is None else f"{n / 1000:.1f}k" if n >= 1000 else str(int(n))


def riassunto(stat):
    """Testo corto per Telegram e log: ogni canale con i numeri veri della settimana."""
    righe = ["📈 Numeri veri dei canali (ultimi 7 giorni)"]
    for lingua, social in sorted((stat.get("analisi") or {}).items()):
        for nome, a in sorted(social.items()):
            r = f"{lingua.upper()} {nome}: {_k(a['views_7g'])} views, {_k(a['follower'])} follower"
            if a.get("mediana_24h") is not None:
                r += f", mediana {_k(a['mediana_24h'])} a 24h"
            if a.get("orari"):
                r += ", ore migliori " + " ".join(f"{h}:00" for h, _, _ in a["orari"])
            elif a.get("ore_online"):
                r += ", follower online alle " + " ".join(f"{h}:00" for h in a["ore_online"])
            righe.append(r)
    return "\n".join(righe) if len(righe) > 1 else ""


def carica():
    return comune.carica(NUMERI, {}) or {}


def main():
    """Giro di ogni ora (workflow "Numeri veri dei canali"): legge i canali e salva numeri.json.
    pubblica.json e statistiche.json si leggono soltanto."""
    import json
    stat = carica()
    post = (comune.carica(os.path.join(comune.RADICE, "statistiche.json"), {}) or {}).get("post") or {}
    pub = comune.carica(os.path.join(comune.RADICE, "pubblica.json"), {}) or {}
    print("Numeri veri:", json.dumps(aggiorna(stat, pub, post=post), ensure_ascii=False, indent=1))
    print(riassunto(stat) or "Nessun canale letto: servono YOUTUBE_API_KEY o i collegamenti di src/collega.py")
    comune.salva(NUMERI, stat)


if __name__ == "__main__":
    main()
