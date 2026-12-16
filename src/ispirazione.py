# ==== ISPIRAZIONE: /linka su Telegram -> analisi del video di un altro canale -> spunti per i video futuri ====
# Il bot (pubblica.py) mette in coda il link (Reel, Short, TikTok) o il video inoltrato: pubblica.json -> ispirazioni.
# Qui Gemini lo guarda e ne ricava COSA funziona (gancio, ritmo, grafica, engagement), adattato al nostro canale:
#  - "spunti": regole brevi per lo sceneggiatore -> comune.regole_prompt (tutti i video nuovi e le Modifiche)
#  - "idee": video nostri ispirati a quello (solo spazio) -> fatti.prossime li fa prima della scaletta
#  - "da_sviluppare": migliorie grafiche che servono codice -> proposta su Telegram, il ✅ apre la Issue
# Mai copia e incolla: niente titoli, testi, filmati o grafica di altri; si prende il "perche' funziona".
# Scrive solo ispirazioni.json (stato): la coda la legge da pubblica.json senza toccarla.
# Uso: python src/ispirazione.py            (analizza i link nuovi, al massimo 3 per giro)
#      python src/ispirazione.py --da-fare  (exit 0 se c'e' qualcosa da analizzare: il workflow installa yt-dlp)
import datetime as dt, json, os, re, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(__file__))
import comune, scrittore
from comune import ISPIRAZIONI, RADICE, carica, salva

FORMATI_IDEE = ("top5", "storia", "whatif")  # "suoni" e "scala" vogliono materiale preparato a mano

PROMPT = """You are the creative director of "{brand}", a faceless Shorts/TikTok/Reels channel about {nicchia}.
The owner liked this video from ANOTHER creator ({piattaforma}) and sent it as inspiration.{nota}
{cosa}
Find out WHY it is engaging (hook in the first 2 seconds, pacing, on-screen text, graphics, sound, ending, comment bait)
and turn it into lessons for OUR channel. Never copy: no titles, sentences, footage, characters or graphics of theirs;
take the mechanism, not the content. Our fixed rules (keep them): only licensed footage (NASA public domain, ESA/ESO
CC BY, Pixabay, Pexels, CC BY YouTube), AI voice, real numbers from NASA/ESA only, one "SOURCE" box, no graphics outside
the safe zone (top 228 px, bottom 420 px, right 140 px from y=700 on 1080x1920), covers never spoil the answer.
Our formats: top5 (countdown #5->#1), storia (one subject in 5 beats), whatif (a hypothetical chain of 5 real consequences).
Return ONLY JSON:
{{"titolo": "short description of the reference video", "nicchia": "...",
 "cosa_funziona": ["in Italian, concrete: what makes it work"],
 "spunti": ["max 5 short imperative rules in English for our scriptwriter/editor, generic enough to apply to any space topic"],
 "da_sviluppare": ["max 4 graphic/editing upgrades in Italian that need code in our generator, concrete (positions, timings), compatible with our rules"],
 "idee": [{{"titolo": "our own English title, space only", "categoria": "...", "formato": "top5 | storia | whatif",
           "gancio": "hook sentence", "voci": ["exactly 5 real subjects or beats"]}}],
 "riassunto": "3-4 lines in Italian for the owner: what you took and how the next videos will change"}}
Give 1-3 "idee", ONLY about {nicchia} (no animals, nature, people), with real verifiable subjects."""


def chiave_di(v):
    return v.get("url") or v.get("file_id") or ""


def piattaforma(url):
    u = (url or "").lower()
    for nome, segno in (("YouTube", "youtu"), ("Instagram", "instagram."), ("TikTok", "tiktok."), ("Facebook", "facebook."),
                        ("X", "x.com"), ("X", "twitter.")):
        if segno in u:
            return nome
    return "video" if not url else "web"


def da_fare(pub=None, isp=None):
    pub = carica(os.path.join(RADICE, "pubblica.json"), {}) if pub is None else pub
    isp = comune.ispirazioni() if isp is None else isp
    fatti = set(isp.get("analizzati") or [])
    return [v for v in pub.get("ispirazioni") or [] if chiave_di(v) and chiave_di(v) not in fatti]


def scarica(url, cartella):
    """Il video del link (Instagram, TikTok...) con yt-dlp, rimpicciolito per Gemini. None se non si puo'."""
    out = os.path.join(cartella, "rif.mp4")
    try:
        subprocess.run(["yt-dlp", "--no-warnings", "--no-playlist", "-f", "b[filesize<60M]/b/bv*+ba", "--merge-output-format",
                        "mp4", "-o", out, url], capture_output=True, text=True, timeout=180, check=True)
    except Exception as e:
        print("   yt-dlp:", (getattr(e, "stderr", "") or str(e)).strip()[-300:])
        return None
    return piccolo(out, cartella)


def piccolo(path, cartella):
    """Max 90 s a 480p: resta sotto il limite delle richieste inline di Gemini (~20 MB)."""
    out = os.path.join(cartella, "rif_480.mp4")
    try:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", path, "-t", "90", "-vf", "scale=-2:480", "-r", "24",
                        "-c:v", "libx264", "-crf", "30", "-preset", "veryfast", "-c:a", "aac", "-b:a", "64k", out],
                       check=True, timeout=300)
        path = out
    except Exception as e:
        print("   ffmpeg:", e)
    return path if os.path.getsize(path) < 14_000_000 else None


def scarica_da_tg(token, file_id, cartella):
    import requests
    f = requests.get(f"https://api.telegram.org/bot{token}/getFile", params={"file_id": file_id}, timeout=60).json()["result"]
    path = os.path.join(cartella, "tg" + (os.path.splitext(f["file_path"])[1] or ".mp4"))
    open(path, "wb").write(requests.get(f"https://api.telegram.org/file/bot{token}/{f['file_path']}", timeout=180).content)
    return piccolo(path, cartella)


def pagina(url):
    """Ultima spiaggia: titolo e descrizione pubblici della pagina (og:title / og:description)."""
    import html, requests
    try:
        t = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0 (compatible; bot)"}).text
    except Exception:
        return ""
    meta = re.findall(r'<meta[^>]+(?:property|name)="(og:title|og:description|description)"[^>]+content="([^"]*)"', t)
    return "\n".join(f"{k}: {html.unescape(v)}" for k, v in meta)[:1500]


def analizza(chiave, voce, token, cfg):
    b = comune.brand(cfg)
    url = voce.get("url")
    nota = f'\nWhat the owner likes about it: "{voce["nota"]}"' if voce.get("nota") else ""
    base = dict(brand=b.get("nome", ""), nicchia=b.get("nicchia", ""), piattaforma=piattaforma(url), nota=nota)
    yt = re.search(r"(?:v=|youtu\.be/|shorts/|live/)([\w-]{11})", url or "")
    if yt:  # YouTube: Gemini legge il link da solo (YouTube blocca i server di GitHub)
        import riferimenti
        link = f"https://www.youtube.com/watch?v={yt.group(1)}"
        out, _ = riferimenti.gemini_video(chiave, link, PROMPT.format(cosa="Watch the attached video second by second.", **base))
        return out, "video"
    with tempfile.TemporaryDirectory() as cartella:
        video = scarica_da_tg(token, voce["file_id"], cartella) if voce.get("file_id") else scarica(url, cartella)
        if video:
            return scrittore.gemini(chiave, PROMPT.format(cosa="Watch the attached video second by second.", **base), 0.3,
                                    audio=[("Reference video:", video, "video/mp4")]), "video"
    testo = pagina(url) if url else ""
    if not testo:
        return None, None
    return scrittore.gemini(chiave, PROMPT.format(cosa="The video could not be downloaded: work from its public page "
                                                  "text only and say so in riassunto.\n" + testo, **base), 0.3), "pagina"


def idee_valide(idee, prossimo):
    out = []
    for i in idee or []:
        voci = [str(x) for x in i.get("voci") or [] if str(x).strip()]
        if not i.get("titolo") or len(voci) != 5:
            continue
        out.append({"n": prossimo + len(out), "categoria": i.get("categoria") or "Space", "titolo": str(i["titolo"])[:90],
                    "gancio": str(i.get("gancio") or ""), "voci": voci,
                    "formato": i.get("formato") if i.get("formato") in FORMATI_IDEE else "storia", "ispirazione": True})
    return out[:3]


def main():
    cfg = carica(comune.CONFIG, {})
    isp = comune.ispirazioni()
    nuovi = da_fare(isp=isp)
    if "--da-fare" in sys.argv:
        sys.exit(0 if nuovi else 1)
    if not nuovi:
        print("Nessun link di ispirazione nuovo.")
        return
    chiave, token = os.environ.get("GEMINI_API_KEY"), os.environ.get("TELEGRAM_BOT_TOKEN")
    if not (chiave and token):
        sys.exit("Servono GEMINI_API_KEY e TELEGRAM_BOT_TOKEN")
    import feedback
    for voce in nuovi[:3]:
        k = chiave_di(voce)
        print("=== Ispirazione:", k)
        try:
            out, da = analizza(chiave, voce, token, cfg)
        except Exception as e:
            print("   analisi fallita:", e)
            out, da = None, None
        isp["analizzati"] = (isp.get("analizzati") or []) + [k]
        chat = voce.get("chat")
        if not out:
            feedback.manda(token, [chat], f"⚠️ Non riesco ad aprire questo link: {k}\nSpesso Instagram lo blocca: "
                           "scarica il video e mandamelo qui dopo /linka (anche inoltrato), lo guardo da quello.")
            continue
        print(json.dumps(out, ensure_ascii=False, indent=1))
        prossimo = max([10000] + [i["n"] for x in isp.get("lista") or [] for i in x.get("idee") or []]) + 1
        rec = {"data": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "url": voce.get("url"),
               "chi": voce.get("chi"), "nota": voce.get("nota", ""), "da": da, "titolo": out.get("titolo", ""),
               "cosa_funziona": out.get("cosa_funziona") or [], "spunti": [str(s) for s in out.get("spunti") or []][:5],
               "idee": idee_valide(out.get("idee"), prossimo), "riassunto": out.get("riassunto", "")}
        isp["lista"] = ((isp.get("lista") or []) + [rec])[-40:]
        testo = (f"💡 Ispirazione analizzata{' (solo dal testo della pagina)' if da == 'pagina' else ''}\n\n"
                 f"{rec['riassunto']}")
        if rec["cosa_funziona"]:
            testo += "\n\n✨ Cosa funziona:\n" + "\n".join(f"• {x}" for x in rec["cosa_funziona"][:5])
        if rec["idee"]:
            testo += "\n\n🎬 Video nostri che faccio prima della scaletta:\n" + "\n".join(
                f"• {i['titolo']} ({i['formato']})" for i in rec["idee"])
        testo += "\n\nDa ora i prossimi video ne tengono conto."
        feedback.manda(token, [chat], testo)
        dev = [str(d) for d in out.get("da_sviluppare") or []][:4]
        if dev:  # come le modifiche dei feedback: il ✅ di uno apre la Issue (pubblica.py, callback dev:)
            pid = "i" + dt.datetime.now(dt.timezone.utc).strftime("%y%m%d%H%M%S")
            prop = {"titolo": f"Ispirazione {dt.date.today():%d/%m}: grafica da {piattaforma(voce.get('url'))}",
                    "testo": (f"Video di riferimento: {k}\n\n" if voce.get("url") else "") + "\n".join(f"- [ ] {d}" for d in dev)
                    + "\n\nPrendere il meccanismo, non copiare grafica o testi di altri. Rispettare le regole del look in CLAUDE.md.",
                    "msg": []}
            m = feedback.manda(token, [chat], "🛠 Migliorie grafiche prese da questo video (servono codice):\n"
                               + "\n".join(f"• {d}" for d in dev),
                               [[{"text": "✅ Apri la Issue", "callback_data": f"dev:{pid}"},
                                 {"text": "❌ Lascia stare", "callback_data": f"nodev:{pid}"}]])
            if m:
                prop["msg"].append(f"{chat}:{m['message_id']}")
            isp["proposte"] = dict(list({**(isp.get("proposte") or {}), pid: prop}.items())[-30:])
    isp["analizzati"] = isp["analizzati"][-300:]
    salva(ISPIRAZIONI, isp)


if __name__ == "__main__":
    main()
