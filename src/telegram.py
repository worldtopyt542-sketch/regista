# ==== INVIO SU TELEGRAM: i video arrivano al proprietario del bot per l'approvazione ====
import json
import requests

API = "https://api.telegram.org/bot{token}/{metodo}"


def _attesa(j):
    """Secondi da aspettare se Telegram risponde 429 (troppe richieste), altrimenti None."""
    if j.get("error_code") == 429:
        return int((j.get("parameters") or {}).get("retry_after") or 5) + 1
    return None


def rete(fai, tentativi=4):
    """La rete fra GitHub e Telegram a volte chiude la connessione ('Connection reset'): riprova invece di fermarsi."""
    import time
    for t in range(tentativi):
        try:
            return fai()
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            if t == tentativi - 1:
                raise
            print("   rete: riprovo", str(e)[:80])
            time.sleep(3 * (t + 1))


def _chiama(token, metodo, _tentativi=4, **dati):
    import time
    for _ in range(_tentativi):
        j = rete(lambda: requests.post(API.format(token=token, metodo=metodo), data=dati, timeout=60)).json()
        if not _attesa(j):
            break
        time.sleep(_attesa(j))
    if not j.get("ok"):
        raise RuntimeError(f"Telegram {metodo}: {j.get('description')}")
    return j["result"]


def trova_chat_id(token):
    """Legge l'ultimo messaggio inviato al bot (serve aver premuto Avvia)."""
    r = requests.get(API.format(token=token, metodo="getUpdates"), timeout=60).json()
    for u in reversed(r.get("result", [])):
        msg = u.get("message") or u.get("my_chat_member") or {}
        chat = msg.get("chat")
        if chat and chat.get("type") == "private":
            return chat["id"]
    return None


def messaggio(token, chat_id, testo, bottoni=None):
    r = None
    for i in range(0, len(testo), 3900):  # limite Telegram 4096 caratteri
        extra = {"reply_markup": json.dumps({"inline_keyboard": bottoni})} if bottoni and i + 3900 >= len(testo) else {}
        r = _chiama(token, "sendMessage", chat_id=chat_id, text=testo[i:i + 3900],
                    disable_web_page_preview="true", **extra)
    return r


def video(token, chat_id, percorso, didascalia, bottoni=None, silenzioso=True, tentativi=3):
    """Ritorna il messaggio inviato (serve il file_id del video per pubblicarlo dopo)."""
    for t in range(tentativi):  # l'upload su Telegram a volte va in timeout: riprova
        try:
            return _video(token, chat_id, percorso, didascalia, bottoni, silenzioso)
        except requests.exceptions.RequestException as e:
            if t == tentativi - 1:
                raise
            print("   Telegram: invio fallito, riprovo", e)


def _video(token, chat_id, percorso, didascalia, bottoni=None, silenzioso=True, copertina=True, attese=4):
    """Se accanto al video c'e' la sua copertina (.jpg) la manda come cover del video."""
    import os
    cop = os.path.splitext(percorso)[0] + ".jpg"
    con_cop = copertina and os.path.exists(cop)
    with open(percorso, "rb") as f, open(cop if con_cop else percorso, "rb") as c:
        r = requests.post(API.format(token=token, metodo="sendVideo"),
                          data={"chat_id": chat_id, "caption": didascalia[:1000],
                                "supports_streaming": "true", "width": 1080, "height": 1920,
                                "disable_notification": "true" if silenzioso else "false",
                                **({"cover": "attach://cover"} if con_cop else {}),
                                **({"reply_markup": json.dumps({"inline_keyboard": bottoni})} if bottoni else {})},
                          files={"video": f, **({"cover": c} if con_cop else {})}, timeout=300)
    j = r.json()
    if _attesa(j) and attese:  # 429: Telegram chiede di aspettare qualche secondo, poi riprova
        import time
        time.sleep(_attesa(j))
        return _video(token, chat_id, percorso, didascalia, bottoni, silenzioso, copertina, attese - 1)
    if not j.get("ok"):
        if con_cop:  # una versione vecchia dell'API senza 'cover': manda il video senza
            return _video(token, chat_id, percorso, didascalia, bottoni, silenzioso, copertina=False)
        raise RuntimeError(f"Telegram sendVideo: {j.get('description')}")
    return j["result"]


def bottoni_gruppo(gid, lingue):
    etichetta = "✅ Pubblica " + " ".join(l.upper() for l in lingue)
    return [[{"text": etichetta, "callback_data": f"ok:{gid}"}, {"text": "❌ Scarta", "callback_data": f"no:{gid}"}],
            [{"text": "👍 Mi piace", "callback_data": f"su:{gid}"}, {"text": "👎 Non mi piace", "callback_data": f"giu:{gid}"}]]


def bottoni_voto(gid):
    return [[{"text": "👍 Mi piace", "callback_data": f"su:{gid}"}, {"text": "👎 Non mi piace", "callback_data": f"giu:{gid}"}]]


def invia_gruppo(token, chat_id, gruppo, video_per_lingua, extra=""):
    """Manda tutte le versioni (una per lingua) e UN solo messaggio coi bottoni che approva tutto il gruppo,
    a TUTTI i membri del bot (proprietario + autorizzati): il primo ✅ vale per tutti.
    video_per_lingua: {cod: (percorso, didascalia)}. Riempie gruppo['versioni'][cod]['file_id'/'msg'/'copie']."""
    import comune
    chats = chat_id if isinstance(chat_id, list) else comune.destinatari(chat_id)
    if (comune.carica(comune.CONFIG, {}).get("pubblica") or {}).get("carosello", True):
        return invia_al_carosello(token, chats[0], gruppo, video_per_lingua, extra)
    for n, c in enumerate(chats):
        for cod, (percorso, cap) in video_per_lingua.items():
            v = gruppo["versioni"][cod]
            try:
                if n == 0:
                    m = video(token, c, percorso, cap)
                    v["file_id"], v["msg"] = m["video"]["file_id"], f"{c}:{m['message_id']}"
                else:  # agli altri membri lo stesso file, senza ricaricarlo
                    m = _chiama(token, "sendVideo", chat_id=c, video=v["file_id"], caption=cap[:1000],
                                disable_notification="true")
                    v.setdefault("copie", []).append(f"{c}:{m['message_id']}")
            except Exception as e:
                if n == 0:
                    raise
                print("   Telegram: non riesco a mandarlo al membro", c, e)
        stato = ("🤖 Auto-approvata: va in programma da sola" if gruppo.get("auto") else "Approva una volta sola per tutte le lingue")
        stato += "\n🎙 Rispondi al video con un vocale o un testo per dire cosa cambiare."
        try:
            m = messaggio(token, c, f"🎬 {gruppo['titolo']}\n{extra}\n{stato}",
                          bottoni=bottoni_voto(gruppo["id"]) if gruppo.get("auto") else bottoni_gruppo(gruppo["id"], list(video_per_lingua)))
        except Exception as e:
            if n == 0:
                raise
            print("   Telegram: bottoni non inviati al membro", c, e)
            continue
        gruppo.setdefault("msg_tutti", []).append(f"{c}:{m['message_id']}")
        if n == 0:
            gruppo["msg_bottoni"] = f"{c}:{m['message_id']}"
    return gruppo


def carica_lunghe(token, chat_id, gruppo, lunghi):
    """Versioni lunghe solo per TikTok ({cod: percorso}): caricate su Telegram per avere il file_id e cancellate
    subito. Non si votano: il ✅ del video corto vale anche per loro. Riempie versioni[cod]['file_id_tiktok']."""
    import carosello, comune
    chat = (chat_id if isinstance(chat_id, list) else comune.destinatari(chat_id))[0]
    for chiave, percorso in (lunghi or {}).items():
        cod, _, tipo = chiave.partition(":")  # "hi:breve" = versione corta del canale di punta (Fra 13/12)
        if cod not in gruppo.get("versioni", {}):
            continue
        try:
            m = carosello.carica_e_cancella(token, chat, percorso, f"{'Corta' if tipo else 'TikTok'} {cod.upper()}", video)
            gruppo["versioni"][cod]["file_id_breve" if tipo == "breve" else "file_id_tiktok"] = m["video"]["file_id"]
        except Exception as e:
            print(f"   Telegram: versione lunga {cod} non caricata (su TikTok va la corta):", e)
    return gruppo


def invia_al_carosello(token, chat_id, gruppo, video_per_lingua, extra=""):
    """Carosello (config pubblica.carosello): i video si caricano e si cancellano subito, la chat resta pulita.
    Il Pubblicatore li fa vedere a ogni membro uno alla volta (src/carosello.py) e passa al prossimo solo dopo 👍/👎."""
    import carosello
    for cod, (percorso, cap) in video_per_lingua.items():
        m = carosello.carica_e_cancella(token, chat_id, percorso, cap, video)
        gruppo["versioni"][cod]["file_id"] = m["video"]["file_id"]
    gruppo["carosello"] = True
    gruppo["nota"] = (extra or "").strip()[:500]
    return gruppo
