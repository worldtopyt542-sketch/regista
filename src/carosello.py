# ==== CAROSELLO DI VOTO SU TELEGRAM: un video alla volta, stile app di incontri ====
# Ogni membro del bot ha UN solo messaggio-video. 👍 o 👎 (obbligatori) fanno passare al video dopo
# modificando lo stesso messaggio: la chat resta pulita e nessun video resta senza voto.
# Bottoni: lingua (EN/IT/ES dello stesso video), ✅/❌ (valgono anche come 👍/👎), ↩️ per tornare indietro.
# Stato in pubblica.json -> carosello: {chat: {msg, coda, storia, visti, lingua, mostrato}}.
import hashlib, json
import requests

TG = "https://api.telegram.org/bot{t}/{m}"
BANDIERE = {"en": "🇬🇧", "it": "🇮🇹", "es": "🇪🇸", "hi": "🇮🇳", "pcm": "🇳🇬"}


def _tg(token, metodo, **dati):
    from telegram import rete
    j = rete(lambda: requests.post(TG.format(t=token, m=metodo), json=dati, timeout=60)).json()
    if not j.get("ok") and "message is not modified" in str(j.get("description")):
        return {}  # niente da cambiare: non e' un errore
    if not j.get("ok"):
        raise RuntimeError(f"Telegram {metodo}: {j.get('description')}")
    return j["result"]


def stato_di(st, chat):
    return st.setdefault("carosello", {}).setdefault(str(chat), {"msg": None, "coda": [], "storia": [], "visti": [],
                                                                  "lingua": None, "mostrato": None})


def voti_di(st, gid):
    return {str(f.get("chat") or f["chi"]): f for f in st.get("feedback", []) if f.get("gruppo") == gid and f.get("voto")}


def votabile(g):
    import comune
    return any(v.get("file_id") for v in (g or {}).get("versioni", {}).values()) and comune.look_ok(g)


def _storico():
    """Lo storico dei Facts (archivio.json, ramo stato): titolo del video -> numero della scaletta."""
    import os
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "archivio.json")
    try:
        with open(p) as f:
            return json.load(f).get("storico") or []
    except Exception:
        return []


def sostituiti(tutti, storico=None):
    """Video rifatti: se lo stesso numero della scaletta ha una versione piu' nuova, la vecchia non si propone piu'
    (ogni video si vota una volta sola, sempre nella versione aggiornata)."""
    storico = _storico() if storico is None else storico
    num = {(v.get("titolo") or "").strip().lower(): v["scaletta"] for v in storico if v.get("scaletta")}
    ultimo, vecchi = {}, set()
    for gid in sorted(tutti):
        g = tutti[gid] or {}
        n = g.get("scaletta") or g.get("base") or num.get((g.get("titolo") or "").strip().lower())
        if not n:
            continue
        if n in ultimo:
            vecchi.add(ultimo[n])
        ultimo[n] = gid
    return vecchi


def sincronizza(st, tutti, membri, anche_vecchi=None, storico=None):
    """Mette in coda a ogni membro i video nuovi del carosello (e, con anche_vecchi=chat, quelli mai votati da lui).
    Le versioni vecchie dei video rifatti non entrano (e se erano in coda escono)."""
    vecchi = sostituiti(tutti, storico)
    for c in membri:
        s = stato_di(st, c)
        visti = set(s["visti"])
        for gid, g in sorted(tutti.items()):
            if gid in visti or gid in vecchi or not votabile(g):
                continue
            if g.get("carosello") or str(c) == str(anche_vecchi):
                visti.add(gid)
                if str(c) not in voti_di(st, gid) and gid not in s["coda"]:
                    s["coda"].append(gid)
        s["visti"] = [x for x in s["visti"] + sorted(visti - set(s["visti"])) if x in tutti]
        s["coda"] = [x for x in s["coda"] if x in tutti and x not in vecchi and votabile(tutti[x])]
        s["storia"] = [x for x in s["storia"] if x in tutti][-30:]


def vista(st, chat, tutti, membri):
    """Cosa deve mostrare il messaggio del carosello: (gid, lingua, didascalia, tastiera)."""
    s = stato_di(st, chat)
    if not s["coda"]:
        tast = [[{"text": "↩️ Rivedi l'ultimo", "callback_data": "car:indietro"}]] if s["storia"] else []
        return None, None, "🎉 Hai votato tutti i video. I prossimi arrivano qui, uno alla volta.", tast
    gid = s["coda"][0]
    g = tutti[gid]
    lingue = [cod for cod, v in g["versioni"].items() if v.get("file_id")]
    lingua = s["lingua"] if s["lingua"] in lingue else lingue[0]
    v = g["versioni"][lingua]
    voti = voti_di(st, gid)
    fermato = any(f.get("voto") == "giu" for f in voti.values())  # un 👎 ferma l'auto-pubblicazione
    fatti = st.get("gruppi_fatti", [])
    righe = [f"🎬 {len(s['storia']) + 1}/{len(s['storia']) + len(s['coda'])} · {lingua.upper()}",
             v.get("titolo") or g["titolo"]]
    if g.get("modifica"):  # versione migliorata di un video gia' piaciuto
        righe.insert(1, f"✏️ Modifica {g['modifica']}: " + " · ".join(g.get("correzioni") or [])[-300:])
    mio = (voti.get(str(chat)) or {}).get("voto")
    if mio:
        righe.append(f"Il tuo voto: {'👍' if mio == 'su' else '👎'} (votalo di nuovo per cambiarlo)")
    altri = [f"{'👍' if f['voto'] == 'su' else '👎'} {f['chi']}" for k, f in voti.items() if k != str(chat)]
    if altri:
        righe.append("Gli altri: " + " · ".join(altri))
    if gid in fatti:
        righe.append("📌 Gia' deciso (approvato o scartato): il tuo voto serve a migliorare i prossimi")
    elif g.get("auto") and not fermato:
        righe.append("🤖 Auto-approvato: va in programma da solo (un 👎 lo ferma)")
    elif g.get("auto"):
        righe.append("✋ Auto-approvazione fermata da un 👎: serve il ✅")
    if g.get("nota"):
        righe.append("\n" + g["nota"])
    righe.append("\n👍/👎 per passare al prossimo · ⚙️ Modifiche per dire cosa cambiare (solo qui o in tutti i video)")
    testo = "\n".join(righe)
    if len(testo) > 1020:
        testo = testo[:1017] + "..."
    tast = [[{"text": "👎 No", "callback_data": f"car:giu:{gid}"}, {"text": "👍 Si'", "callback_data": f"car:su:{gid}"}]]
    if gid not in fatti and (not g.get("auto") or fermato):
        tast.append([{"text": "✅ Pubblica " + " ".join(l.upper() for l in g["versioni"]), "callback_data": f"car:ok:{gid}"},
                     {"text": "❌ Scarta", "callback_data": f"car:no:{gid}"}])
    tast.append([{"text": "⚙️ Modifiche", "callback_data": f"car:mod:{gid}"}])
    if len(lingue) > 1:
        tast.append([{"text": ("• " if cod == lingua else "") + BANDIERE.get(cod, "") + " " + cod.upper(),
                      "callback_data": f"car:l:{cod}"} for cod in lingue])
    if s["storia"]:
        tast.append([{"text": "↩️ Indietro", "callback_data": "car:indietro"}])
    return gid, lingua, testo, tast


def _firma(*parti):
    return hashlib.sha1(json.dumps(parti, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def disegna(token, st, chat, tutti, membri, in_fondo=False):
    """Aggiorna il messaggio del carosello solo se e' cambiato qualcosa. in_fondo: lo rimanda in fondo alla chat
    (con notifica), cancellando il vecchio, quando arrivano video nuovi dopo che avevi finito."""
    s = stato_di(st, chat)
    gid, lingua, testo, tast = vista(st, chat, tutti, membri)
    file_id = tutti[gid]["versioni"][lingua]["file_id"] if gid else None
    firma = _firma(gid, lingua, testo, tast)
    era_vuoto = not (s["mostrato"] or {}).get("gid")
    if gid and (era_vuoto or not s["msg"]):
        in_fondo = True  # video nuovi dopo una pausa: messaggio nuovo, cosi' ti arriva la notifica
    if not in_fondo and s["msg"] and (s["mostrato"] or {}).get("firma") == firma:
        return False
    if not gid and not s["msg"]:
        return False
    if s["msg"] and not in_fondo:
        try:
            if gid:
                _tg(token, "editMessageMedia", chat_id=chat, message_id=s["msg"], reply_markup={"inline_keyboard": tast},
                    media={"type": "video", "media": file_id, "caption": testo, "supports_streaming": True})
            else:
                _tg(token, "editMessageCaption", chat_id=chat, message_id=s["msg"], caption=testo,
                    reply_markup={"inline_keyboard": tast})
            s["mostrato"] = {"gid": gid, "firma": firma}
            return True
        except Exception as e:
            if "not modified" in str(e):
                s["mostrato"] = {"gid": gid, "firma": firma}
                return False
            print("   carosello: modifica non riuscita, rimando il messaggio", e)
    if s["msg"]:
        try:
            _tg(token, "deleteMessage", chat_id=chat, message_id=s["msg"])
        except Exception as e:  # dopo 48 ore Telegram non lo lascia cancellare: lo svuoto
            print("   carosello: vecchio messaggio non cancellato", e)
            try:
                _tg(token, "editMessageReplyMarkup", chat_id=chat, message_id=s["msg"], reply_markup={"inline_keyboard": []})
            except Exception:
                pass
        s["msg"] = None
    if not gid:
        s["mostrato"] = None
        return False
    m = _tg(token, "sendVideo", chat_id=chat, video=file_id, caption=testo, supports_streaming=True,
            reply_markup={"inline_keyboard": tast})
    s["msg"], s["mostrato"] = m["message_id"], {"gid": gid, "firma": firma}
    return True


def giro(token, st, tutti, membri):
    """A ogni giro del Pubblicatore: code aggiornate e messaggi ridisegnati se serve."""
    sincronizza(st, tutti, membri)
    for c in membri:
        try:
            disegna(token, st, c, tutti, membri)
        except Exception as e:
            print("   carosello:", c, e)


def avvia(token, st, chat, tutti, membri):
    """/vota: mette in coda anche i video vecchi mai votati e rimanda il carosello in fondo alla chat."""
    sincronizza(st, tutti, membri, anche_vecchi=chat)
    s = stato_di(st, chat)
    if not s["coda"]:
        _tg(token, "sendMessage", chat_id=chat, text="🎉 Nessun video da votare.")
        return
    disegna(token, st, chat, tutti, membri, in_fondo=True)


def revisiona(token, st, chat, tutti, membri, gids, testo=None):
    """/revisiona: nel carosello tutti i video ancora da decidere (anche quelli gia' votati), non pubblicati ne' scartati."""
    vecchi = sostituiti(tutti)
    s = stato_di(st, chat)
    s["coda"] = [g for g in gids if g in tutti and g not in vecchi and votabile(tutti[g])]
    s["storia"] = []
    if not s["coda"]:
        _tg(token, "sendMessage", chat_id=chat, text="🎉 Nessun video da revisionare: tutti pubblicati o scartati.")
        return 0
    _tg(token, "sendMessage", chat_id=chat, text=(testo or "🔎 {n} video da revisionare (non pubblicati ne' scartati), "
        "uno alla volta qui sotto.").format(n=len(s["coda"])))
    disegna(token, st, chat, tutti, membri, in_fondo=True)
    return len(s["coda"])


def gid_mostrato(st, chat, msg_id):
    """A quale video si riferisce un vocale/testo in risposta al messaggio del carosello."""
    s = (st.get("carosello") or {}).get(str(chat)) or {}
    if msg_id and s.get("msg") == msg_id:
        return (s.get("mostrato") or {}).get("gid")
    return None


def bottone(token, st, q, tutti, salva_voto):
    """Gestisce un bottone 'car:...'. Ritorna 'ok:<gid>'/'no:<gid>' quando va anche approvato/scartato il gruppo
    (lo fa il Pubblicatore come per i vecchi bottoni), altrimenti None."""
    chat = q["message"]["chat"]["id"]
    s = stato_di(st, chat)
    parti = q.get("data", "").split(":")
    azione, arg = parti[1], (parti[2] if len(parti) > 2 else "")
    risposta, segue = None, None
    if azione == "l":
        s["lingua"] = arg
    elif azione == "indietro":
        if s["storia"]:
            gid = s["storia"].pop()
            s["coda"] = [gid] + [x for x in s["coda"] if x != gid]
    elif azione == "mod":
        if not s["coda"] or s["coda"][0] != arg:
            risposta = "Video gia' votato"
        else:
            s["attesa_mod"] = {"gid": arg}
            titolo = ((tutti.get(arg) or {}).get("titolo") or "")[:60]
            _tg(token, "sendMessage", chat_id=chat, reply_markup={"force_reply": True, "input_field_placeholder": "Cosa cambio?"},
                text=f"⚙️ Cosa cambio in «{titolo}»? Scrivilo o manda un vocale.")
            risposta = "⚙️ Scrivimi cosa cambiare"
    elif azione == "amb":
        risposta = ambito(st, s, arg)
    elif azione in ("su", "giu", "ok", "no"):
        if not s["coda"] or s["coda"][0] != arg:
            risposta = "Video gia' votato"
        else:
            voto = {"ok": "su", "no": "giu"}.get(azione, azione)
            salva_voto(voto)
            s["coda"].pop(0)
            s["storia"] = (s["storia"] + [arg])[-30:]
            risposta = {"su": "👍 Salvato", "giu": "👎 Salvato", "ok": "✅ Approvato", "no": "❌ Scartato"}[azione]
            if azione in ("ok", "no"):
                segue = f"{azione}:{arg}"
    try:
        _tg(token, "answerCallbackQuery", callback_query_id=q["id"], **({"text": risposta} if risposta else {}))
    except Exception as e:
        print("   carosello: conferma scaduta", e)
    return segue


def modifica_salvata(token, st, chat, gid, voce):
    """Dopo il feedback del pulsante ⚙️: il video esce dalla coda (lo rifa' il prossimo giro come 'Modifica N')
    e si chiede se la modifica vale solo per lui o per tutti i prossimi video."""
    s = stato_di(st, chat)
    voce["modifica"] = True
    s["coda"] = [x for x in s["coda"] if x != gid]
    s["storia"] = (s["storia"] + [gid])[-30:]
    s["ultimo_mod"] = voce.get("data")
    _tg(token, "sendMessage", chat_id=chat,
        text="✏️ Salvato: rifaccio il video con questa modifica al prossimo giro (arriva qui come \"Modifica\").\nVale anche per gli altri video?",
        reply_markup={"inline_keyboard": [[{"text": "Solo questo video", "callback_data": "car:amb:solo"},
                                           {"text": "📌 Anche per tutti i prossimi", "callback_data": "car:amb:tutti"}]]})


def ambito(st, s, scelta):
    """'tutti': la modifica diventa un'impostazione di default (feedback generale: la notte entra nelle regole)."""
    data = s.pop("ultimo_mod", None)
    voce = next((f for f in reversed(st.get("feedback") or []) if data and f.get("data") == data), None)
    if not voce:
        return "Gia' scelto"
    if scelta != "tutti":
        return "Ok, solo questo video"
    voce["default"] = True
    generale = {k: v for k, v in voce.items() if k in ("data", "chi", "chat", "audio")}
    generale.update({"gruppo": None, "default": True,
                     "testo": "[DEFAULT FOR ALL NEXT VIDEOS, firm rule] " + (voce.get("testo") or "see the voice note")})
    st["feedback"].append(generale)
    return "📌 Vale per tutti i prossimi video"


def carica_e_cancella(token, chat, percorso, didascalia, invia_video):
    """Per il carosello: carica il video su Telegram solo per avere il file_id, poi cancella il messaggio."""
    m = invia_video(token, chat, percorso, didascalia)
    try:
        _tg(token, "deleteMessage", chat_id=chat, message_id=m["message_id"])
    except Exception as e:
        print("   carosello: messaggio di caricamento non cancellato", e)
    return m


def aggiorna_pronte():
    """Il Pubblicatore resta in ascolto ~50 min: ogni tanto riprende pronte/ dal ramo stato, cosi' i video prodotti
    alle 06:00 entrano nel carosello in pochi minuti (solo su GitHub Actions; il Pubblicatore non scrive mai pronte/)."""
    import os, subprocess
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    radice = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = subprocess.run([os.path.join(radice, ".github", "carica-stato.sh"), "pronte", "archivio.json"],  # decifra se serve
                       cwd=radice, capture_output=True, text=True, errors="replace")
    if r.returncode:
        print("   carosello: pronte/ non aggiornata", r.stderr[-200:])
