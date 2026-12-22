# ==== Buffer API (GraphQL): diagnosi della struttura e dei canali collegati ====
import datetime as dt, hashlib, json, os, sys, time
import requests

API = "https://api.buffer.com"
CHIAVE = None  # chiave dell'account Buffer in uso (un account gratuito per lingua: 3 canali ciascuno)


def chiave_lingua(lingua):
    """BUFFER_API_KEY_IT / _ES / _EN se esiste (account dedicato a quella lingua), altrimenti None."""
    return (os.environ.get(f"BUFFER_API_KEY_{lingua.upper()}") or "").strip() or None


class LimiteBuffer(RuntimeError):
    """Troppe richieste a Buffer (piano gratuito: 150 in 15 minuti, 600 al giorno, 3.000 in 30 giorni per account).
    attesa: secondi prima di poter riprovare; finestra: "15m", "24h" o "30d"."""

    def __init__(self, testo, attesa=900, finestra=""):
        super().__init__(testo)
        self.attesa, self.finestra = attesa, finestra


LIMITI = {}  # ultimo stato delle richieste letto dalle intestazioni: {chiave: "15m"; r=...}


def gql(query, variabili=None):
    r = requests.post(API, json={"query": query, "variables": variabili or {}}, timeout=120,
                      headers={"Authorization": "Bearer " + (CHIAVE or os.environ["BUFFER_API_KEY"]).strip()})
    try:
        j = r.json()
    except Exception:
        raise RuntimeError(f"Buffer HTTP {r.status_code}: {r.text[:300]}")
    intestazioni = getattr(r, "headers", None) or {}
    if intestazioni.get("RateLimit"):
        LIMITI[CHIAVE or ""] = intestazioni["RateLimit"]
    limite = next((e["extensions"] for e in j.get("errors") or []
                   if (e.get("extensions") or {}).get("code") == "RATE_LIMIT_EXCEEDED"), None)
    if limite:
        finestra = str(limite.get("window") or "")
        riserva = {"24h": 6 * 3600, "30d": 24 * 3600}.get(finestra, 900)  # senza Retry-After si riprova piu' tardi
        try:
            attesa = int(intestazioni.get("Retry-After") or riserva)
        except ValueError:
            attesa = riserva
        raise LimiteBuffer(f"Buffer: troppe richieste (finestra {finestra or '?'}), si riprova tra {attesa} s", attesa, finestra)
    if j.get("errors"):
        raise RuntimeError("Buffer: " + json.dumps(j["errors"])[:600])
    return j["data"]


TIPO = "name kind ofType { name kind ofType { name kind ofType { name kind } } }"


def descrivi(nome):
    t = gql(f'{{ __type(name: "{nome}") {{ name kind inputFields {{ name type {{ {TIPO} }} }} '
            f'fields {{ name args {{ name type {{ {TIPO} }} }} type {{ {TIPO} }} }} enumValues {{ name }} possibleTypes {{ name }} }} }}')["__type"]
    return t


def nome_tipo(t):
    while t and not t.get("name"):
        t = t.get("ofType")
    return t.get("name") if t else None


def diagnosi():
    s = gql("{ __schema { queryType { name } mutationType { name } } }")["__schema"]
    visti, coda = set(), [s["queryType"]["name"], s["mutationType"]["name"]]
    interessanti = ("post", "channel", "asset", "upload", "organization", "account", "media", "video", "schedul")
    while coda:
        n = coda.pop(0)
        if not n or n in visti or n.startswith("__") or n in ("String", "Int", "Boolean", "ID", "Float"):
            continue
        visti.add(n)
        t = descrivi(n)
        if not t:
            continue
        righe = []
        for f in (t.get("fields") or []) + (t.get("inputFields") or []):
            tn = nome_tipo(f["type"])
            args = ", ".join(f"{a['name']}:{nome_tipo(a['type'])}" for a in f.get("args") or [])
            righe.append(f"  {f['name']}({args}) -> {tn}")
            if n in (s["queryType"]["name"], s["mutationType"]["name"]) and not any(k in f["name"].lower() for k in interessanti):
                continue
            coda.append(tn)
            coda += [nome_tipo(a["type"]) for a in f.get("args") or []]
        if t.get("enumValues"):
            righe.append("  enum: " + ", ".join(e["name"] for e in t["enumValues"]))
        print(f"{t['kind']} {n}\n" + "\n".join(righe))
        if len(visti) > 60:
            break


CREA = """mutation($i: CreatePostInput!) { createPost(input: $i) { __typename
  ... on PostActionSuccess { post { id status externalLink } }
  ... on LimitReachedError { message } ... on InvalidInputError { message } } }"""


CATEGORIA_YT = "28"  # Scienza e tecnologia (era 20 = Gaming, rimasta dai tempi di GTA: trovata il 22/12)


def metadati(servizio, titolo, privacy="public"):
    if servizio == "youtube":
        return {"youtube": {"title": titolo[:100], "privacy": privacy, "type": "short", "categoryId": CATEGORIA_YT,
                            "madeForKids": False, "notifySubscribers": True}}
    if servizio == "instagram":
        return {"instagram": {"type": "reel", "shouldShareToFeed": True}}
    if servizio == "tiktok":
        return {"tiktok": {"title": titolo[:90]}}
    return {}


def pubblica(url_video, titolo, testo, servizi=("tiktok", "instagram", "youtube"), ammessi=None, privacy="public"):
    """Pubblica subito il video (link pubblico) sui canali Buffer dei servizi scelti.
    ammessi: lista di id canale (una lingua = le sue pagine); None = tutti i canali.
    testo: lo stesso per tutti, oppure {servizio: (titolo, testo)} su misura (src/testi_post.py)."""
    esiti = []
    for c in canali():
        if c["service"] not in servizi or c["isDisconnected"]:
            continue
        if ammessi is not None and c["id"] not in ammessi:
            continue
        t_titolo, t_testo = testo.get(c["service"], (titolo, "")) if isinstance(testo, dict) else (titolo, testo)
        inp = {"channelId": c["id"], "text": t_testo, "mode": "shareNow", "schedulingType": "automatic",
               "assets": [{"video": {"url": url_video, "metadata": {"title": t_titolo[:100], "thumbnailOffset": 0}}}],  # 0 = la copertina
               "metadata": metadati(c["service"], t_titolo, privacy)}
        try:
            r = gql(CREA, {"i": inp})["createPost"]
            if r["__typename"] == "PostActionSuccess":
                esiti.append({"servizio": c["service"], "ok": True, "id": r["post"]["id"]})
            else:
                esiti.append({"servizio": c["service"], "ok": False, "errore": f"{r['__typename']}: {r.get('message', '')}"})
        except LimiteBuffer as e:
            esiti.append({"servizio": c["service"], "ok": False, "errore": str(e), "attesa": e.attesa})
        except Exception as e:
            CANALI.pop(_impronta(), None)  # canale scollegato o cambiato? al prossimo post si rileggono
            esiti.append({"servizio": c["service"], "ok": False, "errore": str(e)[:500]})
    if not esiti:
        raise RuntimeError("nessun canale Buffer collegato")
    return esiti


ALT_FOTO = ("instagram",)  # social dove Buffer accetta il testo alternativo delle foto


def pubblica_carosello(url_immagini, titolo, testo, servizi=("instagram", "tiktok"), ammessi=None, alt=None):
    """Carosello di foto (Instagram post a slide, TikTok foto): l'ordine della lista e' l'ordine delle slide.
    alt: testo alternativo di ogni foto (solo Instagram: Buffer non lo prevede per TikTok)."""
    esiti = []
    for c in canali():
        if c["service"] not in servizi or c["isDisconnected"]:
            continue
        if ammessi is not None and c["id"] not in ammessi:
            continue
        meta = {"instagram": {"instagram": {"type": "post", "shouldShareToFeed": True}},
                "tiktok": {"tiktok": {"title": titolo[:90]}}}.get(c["service"], {})
        foto = [{"image": {"url": u}} for u in url_immagini[:10]]
        if alt and len(alt) == len(url_immagini) and c["service"] in ALT_FOTO:
            for f, a in zip(foto, alt):
                f["image"]["metadata"] = {"altText": a}
        inp = {"channelId": c["id"], "text": testo, "mode": "shareNow", "schedulingType": "automatic",
               "assets": foto, "metadata": meta}
        try:
            try:
                r = gql(CREA, {"i": inp})["createPost"]
                rifiuto = r["__typename"] == "InvalidInputError"
            except RuntimeError as e:
                if "altText" not in str(e):
                    raise
                rifiuto = True
            if rifiuto and any("metadata" in f["image"] for f in foto):  # non creato: meglio senza alt che perso
                print("   Buffer rifiuta il testo alternativo, il carosello esce senza")
                inp["assets"] = [{"image": {"url": f["image"]["url"]}} for f in foto]
                r = gql(CREA, {"i": inp})["createPost"]
            ok = r["__typename"] == "PostActionSuccess"
            esiti.append({"servizio": c["service"], "ok": ok, **({"id": r["post"]["id"]} if ok else
                                                                {"errore": f"{r['__typename']}: {r.get('message', '')}"})})
        except LimiteBuffer as e:
            esiti.append({"servizio": c["service"], "ok": False, "errore": str(e), "attesa": e.attesa})
        except Exception as e:
            esiti.append({"servizio": c["service"], "ok": False, "errore": str(e)[:500]})
    return esiti


def visualizzazioni(post_ids):
    """Somma delle views dei post Buffer (se l'API le espone)."""
    try:
        letti = post_recenti()
    except Exception:
        return 0
    return int(sum(x["value"] or 0 for pid in set(post_ids) for x in (letti.get(pid) or {}).get("metrics") or []
                   if x["type"] == "views"))


POST = """query($i: PostsInput!, $n: Int, $dopo: String) { posts(input: $i, first: $n, after: $dopo) {
  edges { node { id status sentAt externalLink channelService error { message } metrics { type value } } }
  pageInfo { hasNextPage endCursor } } }"""


def post_recenti(pagine=1):
    """{id: post} usciti o falliti, dal piu' nuovo, 100 per richiesta. Mai una richiesta per post: il 21/12 le statistiche lette
    cosi' avevano finito le 3.000 richieste al mese del canale EN, che ha smesso di pubblicare."""
    out = {}
    for org in sorted({c["org"] for c in canali()}):
        dopo = None
        for _ in range(pagine):
            p = gql(POST, {"i": {"organizationId": org, "filter": {"status": ["sent", "error"]}},
                           "n": 100, "dopo": dopo})["posts"]
            out.update({e["node"]["id"]: e["node"] for e in p["edges"]})
            if not p["pageInfo"]["hasNextPage"]:
                break
            dopo = p["pageInfo"]["endCursor"]
    return out


def mostra(nomi):
    for n in nomi:
        t = descrivi(n)
        if not t:
            print("?", n); continue
        print(t["kind"], n)
        for f in (t.get("fields") or []) + (t.get("inputFields") or []):
            print(f"  {f['name']} -> {nome_tipo(f['type'])} ({f['type']['kind']})")
        if t.get("enumValues"):
            print("  enum:", ", ".join(e["name"] for e in t["enumValues"]))
        if t.get("possibleTypes"):
            print("  union:", ", ".join(e["name"] for e in t["possibleTypes"]))


CANALI = {}  # impronta della chiave -> [quando, canali]: cambiano di rado, non si richiedono a ogni post
CANALI_VALIDI = 7 * 86400  # secondi: il Pubblicatore li tiene nello stato, un errore di pubblicazione li fa rileggere


def _impronta():
    chiave = (CHIAVE or os.environ.get("BUFFER_API_KEY") or "").strip()
    return hashlib.sha256(chiave.encode()).hexdigest()[:12]  # nello stato mai la chiave vera


def canali():
    chiave = _impronta()
    quando, letti = CANALI.get(chiave, (0, None))
    if letti is not None and time.time() - quando < CANALI_VALIDI:
        return [dict(c) for c in letti]
    org = gql("{ account { organizations { id name } } }")["account"]["organizations"]
    out = []
    for o in org:
        for c in gql("query($i: ChannelsInput!){ channels(input: $i) { id name service isDisconnected } }",
                     {"i": {"organizationId": o["id"]}})["channels"]:
            out.append({**c, "org": o["id"]})
    CANALI[chiave] = [time.time(), [dict(c) for c in out]]
    return out


def stato_account():
    """Diagnosi: canali, richieste rimaste e post non usciti degli ultimi giorni (workflow 'Buffer - diagnosi')."""
    global CHIAVE
    for nome in ["BUFFER_API_KEY"] + [f"BUFFER_API_KEY_{l}" for l in ("EN", "IT", "ES", "HI")]:
        if not (os.environ.get(nome) or "").strip():
            continue
        CHIAVE = os.environ[nome].strip()
        print(f"CANALI dell'account {nome}:")
        try:
            for c in canali():
                print(f"  {c['id']}  {c['service']:<10} {c['name']}{'  (scollegato)' if c['isDisconnected'] else ''}")
            letti = post_recenti()
            conta = {}
            for p in letti.values():
                k = f"{p['channelService']} {p['status']}"
                conta[k] = conta.get(k, 0) + 1
            print("  ultimi 100 post:", json.dumps(conta, sort_keys=True))
            for p in sorted(letti.values(), key=lambda p: p.get("sentAt") or ""):
                if p["status"] == "error":
                    print(f"  NON USCITO {p['channelService']} {p.get('sentAt')} {((p.get('error') or {}).get('message') or '')[:160]}")
        except LimiteBuffer as e:
            riparte = dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=e.attesa)
            print(f"  FERMO: {e} (dalle {riparte:%d/%m %H:%M} UTC)")
        except Exception as e:
            print("  errore:", e)
        print("  richieste rimaste:", LIMITI.get(CHIAVE, "?"))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        mostra(sys.argv[1:])
        stato_account()
    else:
        diagnosi()
