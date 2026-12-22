# ==== Instagram senza Buffer: Instagram API con login Instagram (graph.instagram.com) ====
# Cosa ci da' in piu' di Buffer: la COPERTINA vera del Reel (cover_url), la scelta feed/Reels (share_to_feed),
# i Trial Reels (solo a chi non ci segue), i caroselli fino a 10 foto e gli insight per post (views, reach, salvataggi).
# Limite di Meta: 100 post ogni 24 ore per account. App in modalita' sviluppo: funziona per gli account che hanno un
# ruolo nell'app (i nostri), senza revisione. Account Instagram professionale (Business o Creator).
# Secret: IG_TOKEN_<LINGUA> = token "lungo" (60 giorni) di quell'account. Si rinnova da solo ogni 20 giorni e il nuovo
# resta nello stato cifrato (diretto.STATO), quindi il secret serve solo la prima volta.
import datetime as dt, os, time
import requests
import diretto

API = "https://graph.instagram.com/v23.0"
RINNOVA_OGNI = dt.timedelta(days=20)


def token(lingua):
    s = diretto.token_salvato(f"ig_{lingua}")
    return s.get("token") or (os.environ.get(f"IG_TOKEN_{diretto.suffisso(lingua)}") or "").strip()


def attivo(lingua):
    return bool(token(lingua))


def _chiama(metodo, percorso, **dati):
    r = requests.request(metodo, f"{API}/{percorso}", timeout=120,
                         **({"params": dati} if metodo == "GET" else {"data": dati}))
    try:
        j = r.json()
    except Exception:
        raise RuntimeError(f"Instagram HTTP {r.status_code}: {r.text[:300]}")
    if r.status_code >= 300 or "error" in j:
        raise RuntimeError("Instagram: " + str(j.get("error", j))[:400])
    return j


def rinnova(lingua, adesso=None):
    """Il token lungo scade dopo 60 giorni: ogni 20 giorni ne chiedo uno nuovo e lo salvo nello stato."""
    adesso = adesso or dt.datetime.now(dt.timezone.utc)
    s = diretto.token_salvato(f"ig_{lingua}")
    quando = s.get("rinnovato")
    if quando and adesso - dt.datetime.fromisoformat(quando) < RINNOVA_OGNI:
        return False
    j = _chiama("GET", "refresh_access_token", grant_type="ig_refresh_token", access_token=token(lingua))
    diretto.salva_token(f"ig_{lingua}", {"token": j["access_token"], "rinnovato": adesso.isoformat()})
    return True


def utente(lingua):
    return _chiama("GET", "me", fields="user_id,username", access_token=token(lingua))["user_id"]


def aspetta(contenitore, tok, massimo=600):
    """Instagram scarica e converte il video da solo: aspetto che il contenitore sia FINISHED."""
    fine = time.time() + massimo
    while time.time() < fine:
        s = _chiama("GET", contenitore, fields="status_code,status", access_token=tok)
        if s.get("status_code") == "FINISHED":
            return
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram: contenitore {s.get('status_code')} {s.get('status', '')}"[:300])
        time.sleep(10)
    raise RuntimeError("Instagram: video non pronto dopo 10 minuti")


def parametri_reel(url_video, testo, url_copertina=None, cfg=None):
    cfg = cfg or {}
    p = {"media_type": "REELS", "video_url": url_video, "caption": (testo or "")[:2200],
         "share_to_feed": "true" if cfg.get("instagram_nel_feed", True) else "false"}
    if url_copertina:
        p["cover_url"] = url_copertina  # copertina vera, non il primo fotogramma
    else:
        p["thumb_offset"] = "0"  # la nostra copertina e' nei primi fotogrammi (pubblica.con_copertina)
    if cfg.get("instagram_trial"):
        p["trial_params"] = '{"graduation_strategy":"SS_PERFORMANCE"}'
    return p


def carica(percorso, titolo, testo, tags, lingua, privato=False, cfg=None, url_copertina=None):
    """Pubblica il Reel. Instagram vuole un link pubblico al file: lo metto nella Release come gia' per Buffer."""
    if privato:
        raise RuntimeError("Instagram non ha post privati: in prova non pubblico")
    import pubblica
    try:
        rinnova(lingua)
    except Exception as e:
        print("   token Instagram non rinnovato:", str(e)[:200])
    tok, uid = token(lingua), utente(lingua)
    url = percorso if percorso.startswith("http") else pubblica.url_pubblico(
        percorso, f"{dt.datetime.now():%Y%m%d%H%M%S}_{lingua}_instagram_diretto.mp4")
    c = _chiama("POST", f"{uid}/media", access_token=tok, **parametri_reel(url, testo, url_copertina, cfg))["id"]
    aspetta(c, tok)
    return _chiama("POST", f"{uid}/media_publish", creation_id=c, access_token=tok)["id"]


def carosello(url_immagini, testo, lingua, alt=None):
    """Post a slide (2-10 foto, l'ordine e' quello delle slide). alt: testo alternativo di ogni foto."""
    alt = alt if alt and len(alt) == len(url_immagini) else [""] * len(url_immagini)
    tok, uid = token(lingua), utente(lingua)
    figli = [_chiama("POST", f"{uid}/media", image_url=u, is_carousel_item="true", access_token=tok,
                     **({"alt_text": a[:1000]} if a else {}))["id"] for u, a in list(zip(url_immagini, alt))[:10]]
    c = _chiama("POST", f"{uid}/media", media_type="CAROUSEL", children=",".join(figli),
                caption=(testo or "")[:2200], access_token=tok)["id"]
    aspetta(c, tok)
    return _chiama("POST", f"{uid}/media_publish", creation_id=c, access_token=tok)["id"]


def insight(media_id, lingua):
    """Numeri veri del post: views, reach, salvataggi, condivisioni, like, commenti."""
    j = _chiama("GET", f"{media_id}/insights", metric="views,reach,saved,shares,likes,comments",
                access_token=token(lingua))
    return {m["name"]: (m.get("values") or [{}])[0].get("value", 0) for m in j.get("data", [])}
