# ==== TikTok senza Buffer: Content Posting API, "Direct Post" (open.tiktokapis.com) ====
# Cosa ci da' in piu' di Buffer: la copertina scelta al millisecondo (video_cover_timestamp_ms), l'etichetta AI,
# commenti/duetti/stitch, e niente limite di 3 canali o 10 post in coda.
# LIMITE DI TIKTOK: finche' l'app non passa l'audit, i post escono solo "privati" (SELF_ONLY) e solo su account privati.
# Per questo config pubblica.tiktok_auditato resta false e TikTok resta su Buffer finche' TikTok non approva l'app.
# Secret: TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET (un'app per tutti i canali) e TIKTOK_REFRESH_TOKEN_<LINGUA>
# (365 giorni, si rinnova da solo nello stato cifrato). Il primo si ottiene con: python src/tiktok_diretto.py autorizza
import datetime as dt, os, sys, time
import requests
import diretto

API = "https://open.tiktokapis.com/v2"
CHUNK_MAX = 64 * 1024 * 1024


def refresh_token(lingua):
    return diretto.token_salvato(f"tt_{lingua}").get("refresh") or \
        (os.environ.get(f"TIKTOK_REFRESH_TOKEN_{diretto.suffisso(lingua)}") or "").strip()


def attivo(lingua):
    return bool(os.environ.get("TIKTOK_CLIENT_KEY") and os.environ.get("TIKTOK_CLIENT_SECRET") and refresh_token(lingua))


SCOPE = "user.info.basic,user.info.stats,video.list,video.publish,video.upload"  # stats e list: src/analista.py


def accesso_salvato(lingua, adesso=None):
    """Il token d'accesso ancora valido (24 ore) salvato dall'ultimo rinnovo, o "" se non c'e'. Serve all'analista:
    dal 05/11/2026 TikTok cambia il refresh token a ogni rinnovo, quindi chi non lo possiede non deve rinnovarlo."""
    adesso = adesso or dt.datetime.now(dt.timezone.utc)
    s = diretto.token_salvato(f"tt_{lingua}")
    if s.get("accesso") and s.get("scade") and dt.datetime.fromisoformat(s["scade"]) > adesso + dt.timedelta(minutes=10):
        return s["accesso"]
    return ""


def accesso(lingua):
    """Token d'accesso (24 ore) dal refresh token; TikTok da' un refresh nuovo a ogni rinnovo: lo salvo nello stato."""
    if accesso_salvato(lingua):
        return accesso_salvato(lingua)
    r = requests.post(f"{API}/oauth/token/", timeout=60, headers={"Content-Type": "application/x-www-form-urlencoded"},
                      data={"client_key": os.environ["TIKTOK_CLIENT_KEY"], "client_secret": os.environ["TIKTOK_CLIENT_SECRET"],
                            "grant_type": "refresh_token", "refresh_token": refresh_token(lingua)})
    j = r.json()
    if "access_token" not in j:
        raise RuntimeError(f"TikTok token: {str(j)[:300]}")
    adesso = dt.datetime.now(dt.timezone.utc)
    vecchio = diretto.token_salvato(f"tt_{lingua}")
    diretto.salva_token(f"tt_{lingua}", {"refresh": j.get("refresh_token") or vecchio.get("refresh") or refresh_token(lingua),
                                         "rinnovato": adesso.isoformat(), "accesso": j["access_token"],
                                         "scade": (adesso + dt.timedelta(seconds=int(j.get("expires_in", 86400)))).isoformat()})
    return j["access_token"]


def _post(tok, percorso, corpo):
    r = requests.post(f"{API}/{percorso}", json=corpo, timeout=120,
                      headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json; charset=UTF-8"})
    j = r.json()
    if (j.get("error") or {}).get("code", "ok") != "ok":
        raise RuntimeError(f"TikTok {percorso}: {j['error'].get('code')} {j['error'].get('message', '')}"[:300])
    return j.get("data") or {}


def privacy(opzioni, privato, auditato):
    """Pubblico solo se l'app ha passato l'audit e il profilo lo permette; altrimenti 'solo io'."""
    if not privato and auditato and "PUBLIC_TO_EVERYONE" in opzioni:
        return "PUBLIC_TO_EVERYONE"
    return "SELF_ONLY"


def pezzi(dim):
    """TikTok vuole pezzi da 5 a 64 MB (l'ultimo puo' essere piu' grande); sotto 64 MB un pezzo solo."""
    if dim <= CHUNK_MAX:
        return dim, 1
    return CHUNK_MAX, dim // CHUNK_MAX


def carica(percorso, titolo, testo, tags, lingua, privato=False, cfg=None):
    cfg = cfg or {}
    tok = accesso(lingua)
    info = _post(tok, "post/publish/creator_info/query/", {})
    dim = os.path.getsize(percorso)
    chunk, n = pezzi(dim)
    init = _post(tok, "post/publish/video/init/", {
        "post_info": {"title": (testo or titolo or "")[:2200],
                      "privacy_level": privacy(info.get("privacy_level_options", []), privato, cfg.get("tiktok_auditato")),
                      "video_cover_timestamp_ms": int(cfg.get("tiktok_copertina_ms", 0)),  # la copertina e' in testa
                      "disable_duet": False, "disable_stitch": False, "disable_comment": False,
                      "is_aigc": bool(cfg.get("tiktok_aigc", False))},
        "source_info": {"source": "FILE_UPLOAD", "video_size": dim, "chunk_size": chunk, "total_chunk_count": n}})
    with open(percorso, "rb") as f:
        for i in range(n):
            inizio = i * chunk
            fine = dim - 1 if i == n - 1 else inizio + chunk - 1
            f.seek(inizio)
            dati = f.read(fine - inizio + 1)
            up = requests.put(init["upload_url"], data=dati, timeout=900, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(dati)),
                "Content-Range": f"bytes {inizio}-{fine}/{dim}"})
            if up.status_code >= 300:
                raise RuntimeError(f"TikTok upload HTTP {up.status_code}: {up.text[:200]}")
    pid = init["publish_id"]
    for _ in range(60):  # TikTok elabora il video: aspetto l'esito
        s = _post(tok, "post/publish/status/fetch/", {"publish_id": pid})
        if s.get("status") == "PUBLISH_COMPLETE":
            return (s.get("publicaly_available_post_id") or [pid])[0]
        if s.get("status") == "FAILED":
            raise RuntimeError(f"TikTok: pubblicazione fallita ({s.get('fail_reason')})")
        time.sleep(10)
    return pid  # ancora in elaborazione: TikTok la finisce da solo


def autorizza(porta=8766, stampa=True):
    """Sul PC, una volta per account: login TikTok e stampa il refresh token da mettere nei secret."""
    import http.server, urllib.parse, webbrowser
    chiave, segreto = os.environ["TIKTOK_CLIENT_KEY"], os.environ["TIKTOK_CLIENT_SECRET"]
    redirect = os.environ.get("TIKTOK_REDIRECT", f"http://localhost:{porta}/")
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
        "client_key": chiave, "scope": SCOPE, "response_type": "code",
        "redirect_uri": redirect, "state": "regista"})
    codice = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            codice.update(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query))
            self.send_response(200); self.end_headers()
            self.wfile.write("Fatto, puoi chiudere questa pagina.".encode())

        def log_message(self, *a):
            pass

    print("Accedi con l'account TikTok giusto (EN, IT, ES o HI):\n" + url)
    webbrowser.open(url)
    srv = http.server.HTTPServer(("localhost", porta), H)
    while "code" not in codice and "error" not in codice:
        srv.handle_request()
    if "error" in codice:
        sys.exit("TikTok ha rifiutato: " + codice["error"][0])
    j = requests.post(f"{API}/oauth/token/", timeout=60, data={
        "client_key": chiave, "client_secret": segreto, "code": codice["code"][0],
        "grant_type": "authorization_code", "redirect_uri": redirect}).json()
    if "refresh_token" not in j:
        sys.exit("Nessun refresh token: " + str({k: j.get(k) for k in ("error", "error_description", "message")})[:300])
    if stampa:  # collega.py passa stampa=False: il token va solo nel secret, mai a schermo
        print("\nRefresh token (secret TIKTOK_REFRESH_TOKEN_<LINGUA> su GitHub):\n" + j["refresh_token"])
    return j["refresh_token"]


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "autorizza":
        autorizza()
    else:
        sys.exit("Uso: TIKTOK_CLIENT_KEY=... TIKTOK_CLIENT_SECRET=... python src/tiktok_diretto.py autorizza")
