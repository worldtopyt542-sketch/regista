# ==== YouTube senza Buffer: caricamento diretto con la YouTube Data API (100 video al giorno gratis, pubblici) ====
# Dal 02/11/2026 anche i progetti Google senza audit caricano video pubblici (developers.google.com/youtube/v3/revision_history).
# Secret: YT_CLIENT_ID, YT_CLIENT_SECRET (un progetto Google per tutti i canali) e YT_REFRESH_TOKEN_EN / _IT / _ES
# (uno per canale). Il refresh token si ottiene una volta sul PC: python src/youtube_diretto.py autorizza client.json
import json, os, sys
import requests
import buffer, diretto

TOKEN = "https://oauth2.googleapis.com/token"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
# upload + sola lettura dei numeri veri (src/analista.py: YouTube Analytics). Un canale collegato prima del 18/12
# va ricollegato una volta con collega.py per avere anche i permessi di lettura.
SCOPE = " ".join("https://www.googleapis.com/auth/" + s for s in ("youtube.upload", "youtube.readonly", "yt-analytics.readonly"))


def refresh_token(lingua):
    return (os.environ.get(f"YT_REFRESH_TOKEN_{diretto.suffisso(lingua)}") or "").strip()


def attivo(lingua):
    """True se il canale YouTube di quella lingua si puo' usare senza Buffer."""
    if diretto.token_salvato(f"youtube_privato_{lingua}"):  # un caricamento e' rimasto privato: si torna a Buffer
        return False
    return bool(os.environ.get("YT_CLIENT_ID") and os.environ.get("YT_CLIENT_SECRET") and refresh_token(lingua))


def accesso(lingua):
    r = requests.post(TOKEN, timeout=60, data={
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": refresh_token(lingua), "grant_type": "refresh_token"})
    if r.status_code >= 300:
        raise RuntimeError(f"YouTube token HTTP {r.status_code}: {r.text[:300]}")
    return r.json()["access_token"]


def metadati(titolo, descrizione, tags, privacy="public", lingua="en"):
    titolo = (titolo or "").replace("<", "").replace(">", "")[:100]  # YouTube rifiuta < > e oltre 100 caratteri
    if "#shorts" not in (titolo + descrizione).lower():
        descrizione = (descrizione + "\n\n#Shorts").strip()
    return {"snippet": {"title": titolo, "description": descrizione[:4900].replace("<", "").replace(">", ""),
                        "tags": [t.lstrip("#") for t in (tags or [])][:15], "categoryId": buffer.CATEGORIA_YT,
                        "defaultLanguage": lingua, "defaultAudioLanguage": lingua},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}


def carica(percorso, titolo, descrizione, tags, lingua, privacy="public"):
    """Carica lo Short sul canale della lingua. Ritorna l'id del video."""
    h = {"Authorization": "Bearer " + accesso(lingua)}
    dim = os.path.getsize(percorso)
    r = requests.post(UPLOAD, timeout=120, json=metadati(titolo, descrizione, tags, privacy, lingua),
                      headers={**h, "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(dim)})
    if r.status_code >= 300 or "Location" not in r.headers:
        raise RuntimeError(f"YouTube upload HTTP {r.status_code}: {r.text[:300]}")
    with open(percorso, "rb") as f:
        up = requests.put(r.headers["Location"], data=f, timeout=900,
                          headers={**h, "Content-Type": "video/mp4", "Content-Length": str(dim)})
    if up.status_code >= 300:
        raise RuntimeError(f"YouTube upload HTTP {up.status_code}: {up.text[:300]}")
    video = up.json()
    if privacy == "public" and (video.get("status") or {}).get("privacyStatus") == "private":
        diretto.salva_token(f"youtube_privato_{lingua}", {"video": video["id"]})
        raise RuntimeError(f"YouTube ha tenuto privato il video {video['id']}: controlla le impostazioni di caricamento "
                           "del canale. Intanto YouTube torna su Buffer")
    return video["id"]


def nome_canale(token):
    """Il canale YouTube di quel login: con piu' canali sullo stesso Google e' facile scegliere quello sbagliato."""
    r = requests.get("https://www.googleapis.com/youtube/v3/channels", timeout=60, params={"part": "snippet", "mine": "true"},
                     headers={"Authorization": "Bearer " + token})
    voci = r.json().get("items") or [] if r.status_code < 300 else []
    return voci[0]["snippet"]["title"] if voci else ""


def autorizza(client_json, porta=8765, stampa=True):
    """Da lanciare sul PC, una volta per canale: apre il login Google e stampa il refresh token da mettere nei secret."""
    import http.server, urllib.parse, webbrowser
    c = json.load(open(client_json))
    c = c.get("installed") or c.get("web") or c
    redirect = f"http://localhost:{porta}"
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": c["client_id"], "redirect_uri": redirect, "response_type": "code", "scope": SCOPE,
        "access_type": "offline", "prompt": "consent select_account"})
    codice = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            codice.update(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query))
            self.send_response(200); self.end_headers()
            self.wfile.write("Fatto, puoi chiudere questa pagina.".encode())

        def log_message(self, *a):
            pass

    print("Scegli il canale YouTube giusto (EN, IT, ES o HI) nella pagina che si apre:\n" + url)
    webbrowser.open(url)
    srv = http.server.HTTPServer(("localhost", porta), H)
    while "code" not in codice and "error" not in codice:
        srv.handle_request()
    if "error" in codice:
        sys.exit("Google ha rifiutato: " + codice["error"][0])
    r = requests.post(TOKEN, timeout=60, data={
        "client_id": c["client_id"], "client_secret": c["client_secret"], "code": codice["code"][0],
        "redirect_uri": redirect, "grant_type": "authorization_code"}).json()
    if "refresh_token" not in r:
        sys.exit("Nessun refresh token: " + str({k: r.get(k) for k in ("error", "error_description", "message")})[:300])
    if stampa:  # collega.py passa stampa=False: i valori vanno solo nei secret, mai a schermo
        print("\nRefresh token (mettilo nel secret YT_REFRESH_TOKEN_<LINGUA> su GitHub):\n" + r["refresh_token"])
        print(f"\nYT_CLIENT_ID = {c['client_id']}\nYT_CLIENT_SECRET = {c['client_secret']}")
    return {"YT_CLIENT_ID": c["client_id"], "YT_CLIENT_SECRET": c["client_secret"], "refresh": r["refresh_token"],
            "canale": nome_canale(r.get("access_token", ""))}


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "autorizza":
        autorizza(sys.argv[2])
    else:
        sys.exit("Uso: python src/youtube_diretto.py autorizza client.json")
