# ==== ANALISTA DEI FEEDBACK: 👍/👎 e vocali del team -> regole per i video del giorno dopo ====
# Gira all'inizio del workflow "Off Scale Facts", prima di produrre. Legge pubblica.json -> feedback (lo scrive il bot),
# ascolta i vocali con Gemini e aggiorna linee_guida.json: regole per lo sceneggiatore + stile (palette, musiche, voci).
# Le richieste grafiche che servono codice finiscono in una Issue per gli sviluppatori.
import datetime as dt, json, os, sys, tempfile
import requests

sys.path.insert(0, os.path.dirname(__file__))
import comune, scrittore
from comune import LINEE_GUIDA, RADICE, carica, salva

TG = "https://api.telegram.org/bot{t}/{m}"

PROMPT = """You are the creative director of "{brand}", a viral Shorts/TikTok/Reels channel ({nicchia}).
The two owners reviewed yesterday's test videos on Telegram: thumbs up/down and voice or text notes (often in Italian).
Turn their feedback into concrete, durable rules for the next videos.

CURRENT RULES (keep the ones still valid, merge duplicates, drop ones contradicted by new feedback):
{regole}

VIDEOS AND FEEDBACK (voice notes are attached as audio, in the same order, labelled with their id):
{righe}

STYLE OPTIONS used by the generator: palette {palette}; music {musiche}; voices {voci}; avatar on/off.

Return ONLY JSON:
{{"trascrizioni": {{"<audio id>": "transcription of the voice note"}},
 "regole": ["max 15 short imperative rules in English for the scriptwriter/editor, e.g. 'Open with the most shocking number'"],
 "stile": {{"palette_evitare": [], "palette_preferite": [], "musiche_evitare": [], "musiche_preferite": [],
           "voci_evitare": [], "avatar": null}},
 "da_sviluppare": ["visual/editing changes the generator cannot do by itself (code needed), in Italian, concrete"],
 "riassunto": "3-5 lines in Italian for the owners: what you understood and what changes tomorrow"}}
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


def apri_issue(testo):
    repo, tok = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GITHUB_TOKEN")
    if not (repo and tok):
        return None
    try:
        r = requests.post(f"https://api.github.com/repos/{repo}/issues", timeout=60,
                          headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"},
                          json={"title": f"Feedback del team {dt.date.today():%d/%m}: modifiche ai video",
                                "body": testo + "\n\n_Generata da src/feedback.py dai vocali/👍👎 su Telegram._",
                                "labels": ["feedback"]})
        return r.json().get("html_url")
    except Exception as e:
        print("Issue non creata:", e)
        return None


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
    with tempfile.TemporaryDirectory() as cartella:
        for gid, lista in per_video.items():
            su = sum(1 for f in lista if f.get("voto") == "su")
            giu = sum(1 for f in lista if f.get("voto") == "giu")
            righe.append(f"\n* {descrivi_gruppo(tutti.get(gid))}  👍{su} 👎{giu}")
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
                               righe="\n".join(righe), palette=fcfg.get("palette"), musiche=fcfg.get("musiche"),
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
    salva(LINEE_GUIDA, lg)
    print(json.dumps(out, ensure_ascii=False, indent=1))

    testo = "🧠 Ho analizzato i vostri feedback (" + str(len(nuovi)) + ")\n\n" + out.get("riassunto", "")
    dev = out.get("da_sviluppare") or []
    if dev:
        url = apri_issue("\n".join(f"- [ ] {d}" for d in dev))
        testo += "\n\n🛠 Da sviluppare (serve codice):\n" + "\n".join(f"• {d}" for d in dev) + (f"\n{url}" if url else "")
    for c in comune.destinatari():
        try:
            requests.post(TG.format(t=token, m="sendMessage"), json={"chat_id": c, "text": testo[:4000]}, timeout=60)
        except Exception as e:
            print("Telegram:", e)


if __name__ == "__main__":
    main()
