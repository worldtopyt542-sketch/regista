# ==== ANALISTA DEI FEEDBACK: 👍/👎 e vocali del team -> regole per i video del giorno dopo ====
# Gira all'inizio del workflow "Off Scale Facts", prima di produrre. Legge pubblica.json -> feedback (lo scrive il bot),
# ascolta i vocali con Gemini e aggiorna linee_guida.json: regole per lo sceneggiatore + stile (palette, musiche, voci).
# Conta il CONSENSO: il format ottimale e' quello che piace a ENTRAMBI i proprietari (poi si replica in massa).
# Le modifiche che servono codice vengono proposte su Telegram a tutti e due: basta il ✅ di uno -> Issue per entrambi.
import datetime as dt, json, os, sys, tempfile, time
import requests

sys.path.insert(0, os.path.dirname(__file__))
import comune, scrittore
from comune import LINEE_GUIDA, RADICE, carica, salva

TG = "https://api.telegram.org/bot{t}/{m}"

PROMPT = """You are the creative director of "{brand}", a viral Shorts/TikTok/Reels channel ({nicchia}).
The owners ({persone}) reviewed the test videos on Telegram: thumbs up/down and voice or text notes (often in Italian).
Goal: find the OPTIMAL format that ALL of them like, to replicate it at scale with other content.
- Analyse each person's feedback separately, then look for consensus.
- TEAM RULE: a missing vote counts as a LIKE (silence = approval). A video is liked by everyone unless someone voted down.
- Videos liked by everyone are the reference: extract what they have in common (hook, pacing, visuals, music, voice) as rules.
- Rules supported by everyone are firm. If they disagree, do NOT make a firm rule: report the disagreement in "riassunto"
  and propose a compromise to test tomorrow (put it in "da_provare").

CURRENT RULES (keep the ones still valid, merge duplicates, drop ones contradicted by new feedback):
{regole}

VIDEOS AND FEEDBACK, per person (voice notes are attached as audio, in the same order, labelled with their id):
{righe}

STYLE OPTIONS used by the generator: palette {palette}; music {musiche}; voices {voci}; avatar on/off.

Return ONLY JSON:
{{"trascrizioni": {{"<audio id>": "transcription of the voice note"}},
 "regole": ["max 15 short imperative rules in English for the scriptwriter/editor, e.g. 'Open with the most shocking number'"],
 "stile": {{"palette_evitare": [], "palette_preferite": [], "musiche_evitare": [], "musiche_preferite": [],
           "voci_evitare": [], "avatar": null}},
 "piace_a_tutti": ["titles of the videos everyone liked"],
 "disaccordi": ["in Italian: what one liked and the other did not"],
 "da_provare": ["in Italian: compromises to test in tomorrow's videos"],
 "da_sviluppare": ["visual/editing changes the generator cannot do by itself (code needed), in Italian, concrete"],
 "riassunto": "3-5 lines in Italian for the owners: what you both agreed on, where you differ, what changes tomorrow"}}
Use only option names from the STYLE OPTIONS lists. avatar: true/false only if the feedback is clear, otherwise null."""


def scarica_audio(token, file_id, cartella):
    f = requests.get(TG.format(t=token, m="getFile"), params={"file_id": file_id}, timeout=60).json()["result"]
    dati = requests.get(f"https://api.telegram.org/file/bot{token}/{f['file_path']}", timeout=120).content
    est = os.path.splitext(f["file_path"])[1].lower() or ".ogg"
    mime = {".ogg": "audio/ogg", ".oga": "audio/ogg", ".mp3": "audio/mp3", ".m4a": "audio/aac",
            ".wav": "audio/wav", ".mp4": "video/mp4"}.get(est, "audio/ogg")
    path = os.path.join(cartella, file_id[-12:] + est)
    open(path, "wb").write(dati)
    return path, mime


def descrivi_gruppo(g):
    if not g:
        return "(general feedback, not about a specific video)"
    v = g.get("variante") or {}
    stile = ", ".join(f"{k}={v[k]}" for k in ("palette", "musica", "voci", "avatar") if k in v)
    return f"[{g.get('formato', '?')}] \"{g.get('titolo', '')}\"" + (f" — style: {stile}" if stile else "")


def main():
    cfg = carica(comune.CONFIG, {})
    lg = comune.linee_guida()
    pub = carica(os.path.join(RADICE, "pubblica.json"), {})
    dal = lg.get("analizzati_fino", "")
    nuovi = [f for f in pub.get("feedback") or [] if f.get("data", "") > dal]
    if not nuovi:
        print("Nessun feedback nuovo.")
        return
    chiave, token = os.environ.get("GEMINI_API_KEY"), os.environ.get("TELEGRAM_BOT_TOKEN")
    if not (chiave and token):
        sys.exit("Servono GEMINI_API_KEY e TELEGRAM_BOT_TOKEN")
    tutti = comune.gruppi()
    per_video = {}
    for f in nuovi:
        per_video.setdefault(f.get("gruppo"), []).append(f)
    righe, audio = [], []
    # video arrivati nel periodo senza nessun feedback: per la regola del team piacciono a tutti
    muti = [g for gid, g in sorted(tutti.items()) if gid not in per_video and (g.get("creato") or "") > dal[:19]][-15:]
    if muti:
        righe.append("\n* Videos with NO feedback from anyone (= liked by everyone, use them as positive examples):")
        righe += [f"  - {descrivi_gruppo(g)}" for g in muti]
    with tempfile.TemporaryDirectory() as cartella:
        for gid, lista in per_video.items():
            voti = ", ".join(f"{f['chi']} {'👍' if f['voto'] == 'su' else '👎'}" for f in lista if f.get("voto"))
            righe.append(f"\n* {descrivi_gruppo(tutti.get(gid))}  votes: {voti or 'none'}")
            for f in lista:
                if f.get("testo"):
                    righe.append(f"  - {f['chi']} wrote: {f['testo']}")
                if f.get("audio") and len(audio) < 15:
                    try:
                        path, mime = scarica_audio(token, f["audio"], cartella)
                        aid = f"audio{len(audio) + 1}"
                        audio.append((f"Voice note {aid} by {f['chi']} about: {descrivi_gruppo(tutti.get(gid))}", path, mime))
                        righe.append(f"  - {f['chi']} sent voice note {aid}")
                    except Exception as e:
                        print("Vocale non scaricato:", e)
        fcfg = cfg.get("fatti") or {}
        brand = comune.brand(cfg)
        prompt = PROMPT.format(brand=brand.get("nome", ""), nicchia=brand.get("nicchia", ""),
                               regole="\n".join(f"- {r}" for r in lg.get("regole") or []) or "(none yet)",
                               righe="\n".join(righe), persone=", ".join(sorted({f["chi"] for f in nuovi})), palette=fcfg.get("palette"), musiche=fcfg.get("musiche"),
                               voci=json.dumps(fcfg.get("voci_prova") or {}))
        out = scrittore.gemini(chiave, prompt, 0.3, audio=audio)
    lg["regole"] = [str(r) for r in out.get("regole") or lg.get("regole") or []][:15]
    lg["stile"] = out.get("stile") or lg.get("stile") or {}
    lg["analizzati_fino"] = max(f["data"] for f in nuovi)
    lg["aggiornato"] = dt.datetime.now(dt.timezone.utc).isoformat()
    lg["storico"] = (lg.get("storico") or []) + [{"data": lg["aggiornato"], "feedback": len(nuovi),
                                                  "trascrizioni": out.get("trascrizioni") or {},
                                                  "riassunto": out.get("riassunto", "")}]
    lg["storico"] = lg["storico"][-60:]
    lg["da_provare"] = out.get("da_provare") or []
    print(json.dumps(out, ensure_ascii=False, indent=1))

    testo = "🧠 Ho analizzato i feedback di entrambi (" + str(len(nuovi)) + ")\n\n" + out.get("riassunto", "")
    for etichetta, k in (("💚 Piaciuti a tutti e due", "piace_a_tutti"), ("⚖️ Dove la pensate diversamente", "disaccordi"),
                         ("🧪 Domani provo", "da_provare")):
        if out.get(k):
            testo += f"\n\n{etichetta}:\n" + "\n".join(f"• {x}" for x in out[k])
    chats = comune.destinatari()
    manda(token, chats, testo)
    # modifiche che servono codice: proposta a tutti e due, basta il ✅ di uno (lo gestisce il Pubblicatore)
    dev = out.get("da_sviluppare") or []
    if dev:
        pid = dt.datetime.now(dt.timezone.utc).strftime("%y%m%d%H%M")
        proposta = {"titolo": f"Feedback del team {dt.date.today():%d/%m}: modifiche ai video",
                    "testo": "\n".join(f"- [ ] {d}" for d in dev), "msg": []}
        for c in chats:
            m = manda(token, [c], "🛠 Modifiche che servono codice (diventano una Issue su GitHub per tutti e due):\n"
                      + "\n".join(f"• {d}" for d in dev) + "\n\nBasta il ✅ di uno dei due.",
                      [[{"text": "✅ Apri la Issue", "callback_data": f"dev:{pid}"},
                        {"text": "❌ Lascia stare", "callback_data": f"nodev:{pid}"}]])
            if m:
                proposta["msg"].append(f"{c}:{m['message_id']}")
        lg.setdefault("proposte", {})[pid] = proposta
        lg["proposte"] = dict(list(lg["proposte"].items())[-30:])
    salva(LINEE_GUIDA, lg)


def manda(token, chats, testo, bottoni=None):
    m = None
    for c in chats:
        for tentativo in range(3):  # la rete di GitHub a volte chiude la connessione: riprova
            try:
                j = requests.post(TG.format(t=token, m="sendMessage"), timeout=60, json={
                    "chat_id": c, "text": testo[:4000], **({"reply_markup": {"inline_keyboard": bottoni}} if bottoni else {})}).json()
                m = j.get("result") or m
                break
            except Exception as e:
                print("Telegram:", e)
                time.sleep(5 * (tentativo + 1))
    return m


if __name__ == "__main__":
    main()
