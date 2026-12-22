# ==== AGENT REVISORE: occhio critico su ogni video prima che arrivi a voi ====
# Per ogni gruppo prodotto (tutte le lingue) legge titolo, descrizione e hashtag, li confronta con le regole del canale,
# con i vostri feedback (linee_guida.json) e con le views vere (statistiche.json), li riscrive se suonano generati da
# un'AI o poco virali e da' un punteggio 0-100. Sopra la soglia (config revisore.auto_pubblica_sopra) il video va in
# programma da solo, dopo una finestra in cui un vostro 👎 lo ferma (revisore.attesa_ore, la applica il Pubblicatore).
# Gira: dentro fatti/clipper prima dell'invio su Telegram (applica) e da solo sui video gia' pronti (main).
import datetime as dt, json, os, re, sys

sys.path.insert(0, os.path.dirname(__file__))
import comune
from comune import CONFIG, RADICE, carica

VERSIONE = 1  # alzala se cambiano i criteri: i video in sospeso vengono rivisti di nuovo
FONTI_SEP = "\n\n📚"  # da qui in giu' la descrizione ha le fonti (fatti.con_fonti): non si tocca

# Parole e giri di frase che fanno "testo da AI": il revisore li toglie, il controllo li conta.
FRASI_AI = {
    "en": ["delve", "unveil", "testament to", "tapestry", "realm", "embark", "journey through", "buckle up",
           "get ready to", "prepare to be", "you won't believe", "mind-blowing", "mind blowing", "fascinating world",
           "in this video", "let's explore", "dive into", "awe-inspiring", "captivating", "intriguing", "unravel",
           "mysteries of the cosmos", "cosmic journey", "stay tuned", "ever wondered"],
    "it": ["immergiti", "scopri con noi", "affascinante viaggio", "viaggio affascinante", "preparati a",
           "non crederai", "in questo video", "tuffati", "esploriamo insieme", "mondo affascinante", "incredibile viaggio",
           "lasciati stupire", "misteri del cosmo", "rimani sintonizzato", "ti sei mai chiesto"],
    "es": ["sumérgete", "adéntrate", "descubre con nosotros", "fascinante viaje", "viaje fascinante", "prepárate para",
           "no vas a creer", "en este video", "exploremos juntos", "mundo fascinante", "misterios del cosmos",
           "déjate sorprender", "alguna vez te has preguntado"],
    "hi": ["इस वीडियो में", "आइए जानते हैं", "तैयार हो जाइए", "अद्भुत यात्रा", "रहस्यमयी दुनिया", "आपको यकीन नहीं होगा",
           "गोता लगाइए", "बने रहिए", "क्या आपने कभी सोचा है"],
}
TEMI_OK = re.compile(r"space|universe|galax|star|planet|moon|sun|black hole|nebula|comet|asteroid|rocket|nasa|esa|webb|"
                     r"hubble|orbit|mars|jupiter|saturn|venus|mercury|neptune|uranus|pluto|cosm|astro|launch|mission|"
                     r"spazi|univers|galass|stell|pianet|luna|sole|buco nero|razzo|missione|espacio|estrell|planeta|"
                     r"agujero negro|cohete|misión|sol\b|luna\b|"
                     r"अंतरिक्ष|ब्रह्मांड|तारा|तारे|ग्रह|चंद्रमा|चाँद|सूरज|सूर्य|आकाशगंगा|ब्लैक होल|रॉकेट|नासा|इसरो", re.I)
PESI = {"gancio": 0.30, "naturalezza": 0.25, "chiarezza": 0.15, "seo": 0.15, "pertinenza": 0.15}

PROMPT = """You are the toughest editor of "{brand}", a Shorts/TikTok/Reels channel: {nicchia}.
Goal: every post must look written by a passionate human creator, not by an AI, and be built to go viral.
Review this video's post texts (one per language) and REWRITE them where they can be better.

Rules for titles (max {max_titolo} characters, native in each language):
- Main keyword first, a striking REAL number or comparison if the video has one, curiosity gap, no clickbait lies.
- No generic AI words ({frasi_ai}), no "!!!", no more than one emoji, no ALL CAPS words except names like NASA.
Rules for descriptions (2-3 short sentences, before the sources):
- First sentence = searchable keywords said like a person talks. Keep every real number already there, never invent data.
- Plain, concrete, a bit of personality; vary sentence length; no "In this video", no lists of adjectives.
- End with ONE real question that people want to answer in the comments (with "?").
Hashtags: 4-7 per language, specific + broad mix, localized, always keep the fixed ones: {fissi}.
Keep the language of each version. Translations must sound native, not literal.

What worked with real viewers so far (views and team feedback; follow it):
{lezioni}

VIDEO: format "{formato}", subject "{titolo}"{scaletta}
{testi}

Score each criterion 0-100 for the FINAL texts (after your rewrite):
gancio (would someone stop scrolling?), naturalezza (sounds human, not AI), chiarezza (clear what the video is),
seo (findable), pertinenza (on topic: universe and deep space only).
Return ONLY JSON:
{{"versioni": {{"<lang>": {{"titolo": "...", "descrizione": "...", "hashtags": ["#..."]}}}},
 "voti": {{"gancio": 0, "naturalezza": 0, "chiarezza": 0, "seo": 0, "pertinenza": 0}},
 "problemi": ["in Italian, short: what was wrong before"],
 "migliorie": ["in Italian, short: what you changed"],
 "consigli_video": ["in Italian, short: ideas for the NEXT videos (hook, topic angle) if any"]}}"""


GIUDICE = """You are a harsh judge for "{brand}", a Shorts/TikTok/Reels space channel. You did NOT write these posts.
Score the post texts below as a real viewer scrolling a feed full of space videos would react.
Calibration (be strict, most posts are average):
- 50-65 = typical decent post; 66-79 = good; 80-89 = would clearly stop the scroll and get comments;
  90+ = top 5% of space Shorts, very rare. Never give 90+ to a post that just follows a formula.
- Penalize: generic or vague wording, AI-sounding phrasing, clickbait without a concrete payoff, emoji spam,
  the same title pattern as the channel's recent titles (sameness kills reach), questions nobody would answer.
- Reward: one concrete, surprising real number or comparison, a clear subject, a natural human voice.
Channel's recent titles (do not reward repeating their pattern): {recenti}
Titles that got the MOST real views so far (the bar to beat): {migliori}

VIDEO: format "{formato}"
{testi}

Return ONLY JSON:
{{"voti": {{"gancio": 0, "naturalezza": 0, "chiarezza": 0, "seo": 0, "pertinenza": 0}},
 "motivo": "in Italian, one short line: the main weakness or why it is strong"}}"""


def contesto_giudice(g):
    """(titoli recenti del canale, titoli con piu' views) per il giudice."""
    try:
        recenti = [x.get("titolo", "") for gid, x in sorted(comune.gruppi().items(), reverse=True) if gid != g.get("id")][:12]
    except Exception:
        recenti = []
    try:
        import statistiche
        migliori = statistiche.migliori_titoli(5)
    except Exception:
        migliori = []
    return "; ".join(recenti) or "none", "; ".join(migliori) or "no data yet"


def giudica(g, chiave, cfg, gemini):
    """Secondo parere, separato dalla riscrittura: chi riscrive tende a promuoversi da solo. None se non riesce."""
    brand = comune.brand(cfg)
    recenti, migliori = contesto_giudice(g)
    testi = "\n".join(f"[{c}] title: {v.get('titolo', '')}\n[{c}] description: {corpo_e_fonti(v.get('descrizione'))[0]}"
                      for c, v in (g.get("versioni") or {}).items())
    try:
        out = gemini(chiave, GIUDICE.format(brand=brand.get("nome", ""), recenti=recenti, migliori=migliori,
                                            formato=g.get("formato", "?"), testi=testi), 0.2) or {}
    except Exception as e:
        print("   Revisore: giudice non disponibile:", str(e)[:120])
        return None
    voti = out.get("voti") or {}
    if not all(k in voti for k in PESI):
        return None
    return {"voti": {k: max(0, min(100, int(voti[k] or 0))) for k in PESI}, "motivo": str(out.get("motivo") or "")[:200]}


def cfg_revisore(cfg=None):
    cfg = carica(CONFIG, {}) if cfg is None else cfg
    return {"attivo": True, "auto_pubblica_sopra": 80, "attesa_ore": 3, "max_auto_al_giorno": 6,
            "max_per_giro": 25, "max_titolo": 70, **(cfg.get("revisore") or {})}


def corpo_e_fonti(desc):
    i = (desc or "").find(FONTI_SEP)
    return (desc, "") if i < 0 else (desc[:i], desc[i:])


def frasi_ai(testo, cod):
    t = (testo or "").lower()
    return [f for f in FRASI_AI.get(cod, []) + (FRASI_AI["en"] if cod != "en" else []) if f in t]


def controlli(v, cod, fissi=("#shorts",), max_titolo=70):
    """Controlli senza AI su una versione: lista di problemi (in italiano). Vuota = ok."""
    p = []
    titolo, (corpo, _) = v.get("titolo") or "", corpo_e_fonti(v.get("descrizione"))
    if not titolo.strip():
        p.append("titolo vuoto")
    if len(titolo) > max_titolo:
        p.append(f"titolo lungo ({len(titolo)} caratteri)")
    if re.search(r"[!?]{2,}", titolo):
        p.append("punteggiatura urlata nel titolo")
    maiuscole = [w for w in re.findall(r"[A-Za-zÀ-ÿ]{4,}", titolo) if w.isupper() and w not in ("NASA", "TOP")]
    if len(maiuscole) > 1:
        p.append("troppe parole in maiuscolo")
    if sum(1 for ch in titolo if ord(ch) > 0x2600) > 1:
        p.append("troppe emoji nel titolo")
    ai = frasi_ai(titolo + " " + corpo, cod)
    if ai:
        p.append("frasi da AI: " + ", ".join(ai[:4]))
    if corpo.count("—") > 1:
        p.append("troppi trattini lunghi (tipici dei testi AI)")
    if "?" not in corpo:
        p.append("la descrizione non chiude con una domanda")
    tags = v.get("hashtags") or []
    if not 3 <= len(tags) <= 8:
        p.append(f"{len(tags)} hashtag (meglio 4-7)")
    if any(f.lower() not in [t.lower() for t in tags] for f in fissi):
        p.append("manca un hashtag fisso del brand")
    if not TEMI_OK.search(titolo + " " + corpo + " " + " ".join(tags)):
        p.append("non sembra un video di spazio")
    return p


def non_tradotte(versioni):
    """Lingue con lo stesso titolo dell'inglese: la traduzione e' fallita (scrittore.traduci usa l'inglese)."""
    en = (versioni.get("en") or {}).get("titolo", "").strip().lower()
    return [c for c, v in versioni.items() if c != "en" and en and v.get("titolo", "").strip().lower() == en]


def voti_contrari(gid, feedback=None):
    if feedback is None:
        feedback = carica(os.path.join(RADICE, "pubblica.json"), {}).get("feedback") or []
    return [f["chi"] for f in feedback if f.get("gruppo") == gid and f.get("voto") == "giu"]


def lezioni_testo():
    """Regole da seguire: views vere (statistiche.json) + feedback del team (linee_guida.json)."""
    import statistiche
    righe = list(statistiche.lezioni())[:8] + [r for r in (comune.linee_guida().get("regole") or [])][:8]
    return "\n".join(f"- {r}" for r in righe) or "- (no data yet: use the rules above)"


def punteggio(voti, problemi_dopo, n_versioni):
    base = sum(PESI[k] * max(0, min(100, int((voti or {}).get(k) or 0))) for k in PESI)
    return max(0, round(base - 6 * problemi_dopo / max(1, n_versioni)))


def nuova_versione(vecchia, proposta, cod, fissi, max_titolo):
    """Applica la riscrittura solo se migliora: stessi o meno problemi, fonti intatte, numeri non inventati."""
    if not isinstance(proposta, dict) or not proposta.get("titolo"):
        return vecchia
    corpo, fonti = corpo_e_fonti(vecchia.get("descrizione"))
    nuova_desc = corpo_e_fonti(str(proposta.get("descrizione") or corpo))[0].strip()
    numeri_prima = set(re.findall(r"\d[\d.,]*", vecchia.get("titolo", "") + " " + corpo))
    numeri_dopo = set(re.findall(r"\d[\d.,]*", proposta["titolo"] + " " + nuova_desc))
    if numeri_dopo - numeri_prima - {"1", "2", "3", "4", "5"}:  # dati inventati: si tiene il testo vecchio
        return vecchia
    tags = list(dict.fromkeys("#" + str(h).lstrip("#").replace(" ", "") for h in proposta.get("hashtags") or []
                              if str(h).strip("# ")))
    propri = comune.hashtag_lingua(cod)  # hashtag fissi del canale-lingua (Hindi): il revisore non li toglie
    tags = list(dict.fromkeys(tags[:8 - len(fissi) - len(propri)] + propri + list(fissi)))[:8] if tags else vecchia.get("hashtags")
    n = {**vecchia, "titolo": str(proposta["titolo"]).strip()[:max_titolo], "descrizione": nuova_desc + fonti,
         "hashtags": tags}
    if len(controlli(n, cod, fissi, max_titolo)) > len(controlli(vecchia, cod, fissi, max_titolo)):
        return vecchia
    return n


def rivedi(g, chiave, cfg=None, gemini=None):
    """Rivede il gruppo (lo modifica): testi migliorati + g['revisione']. Ritorna la revisione."""
    cfg = carica(CONFIG, {}) if cfg is None else cfg
    rc = cfg_revisore(cfg)
    brand = comune.brand(cfg)
    fissi = brand.get("hashtag_fissi") or []
    versioni = g.get("versioni") or {}
    prima = {c: controlli(v, c, fissi, rc["max_titolo"]) for c, v in versioni.items()}
    out = {}
    if chiave:
        import scrittore
        testi = "\n".join(f"[{c}] title: {v.get('titolo', '')}\n[{c}] description: {corpo_e_fonti(v.get('descrizione'))[0]}"
                          f"\n[{c}] hashtags: {' '.join(v.get('hashtags') or [])}\n[{c}] problems found: "
                          f"{'; '.join(prima[c]) or 'none'}" for c, v in versioni.items())
        prompt = PROMPT.format(brand=brand.get("nome", ""), nicchia=brand.get("nicchia", ""), max_titolo=rc["max_titolo"],
                               frasi_ai=", ".join(FRASI_AI["en"][:14]), fissi=" ".join(fissi), lezioni=lezioni_testo(),
                               formato=g.get("formato", "?"), titolo=g.get("titolo", ""), testi=testi,
                               scaletta=f" (episode {g['scaletta']})" if g.get("scaletta") else "")
        try:
            out = (gemini or scrittore.gemini)(chiave, prompt, 0.6) or {}
        except Exception as e:
            print("   Revisore: Gemini non disponibile, solo controlli:", str(e)[:120])
            out = {}
    proposte = out.get("versioni") or {}
    for c in list(versioni):
        versioni[c] = nuova_versione(versioni[c], proposte.get(c), c, fissi, rc["max_titolo"])
    dopo = {c: controlli(v, c, fissi, rc["max_titolo"]) for c, v in versioni.items()}
    voti_riscrittura = out.get("voti") or {}
    giudizio = None
    if out:
        import scrittore
        giudizio = giudica(g, chiave, cfg, gemini or scrittore.gemini)
    # il voto che conta e' quello del giudice; senza giudice si resta sotto la soglia dell'auto-pubblicazione
    voti = (giudizio or {}).get("voti") or {k: min(70, int(voti_riscrittura.get(k) or 70)) for k in PESI}
    blocchi = [f"{c.upper()} non tradotta" for c in non_tradotte(versioni)]
    if g.get("critic_ok") is False:
        blocchi.append("controllo tecnico del video non superato")
    if g.get("foto_mancanti"):  # Fra 22/12: si nomina qualcuno e non si vede: decide una persona
        blocchi.append("manca la foto vera di " + ", ".join(g["foto_mancanti"]))
    if any("spazio" in p for ps in dopo.values() for p in ps):
        blocchi.append("tema fuori dallo spazio")
    if not out:
        blocchi.append("revisione AI non riuscita")
    elif not giudizio:
        blocchi.append("giudizio AI non riuscito")
    n_dopo = sum(len(p) for p in dopo.values())
    rev = {"versione": VERSIONE, "data": dt.datetime.now(dt.timezone.utc).isoformat(),
           "punteggio": punteggio(voti, n_dopo, len(versioni)), "voti": voti,
           "voti_riscrittura": voti_riscrittura, "giudizio": (giudizio or {}).get("motivo", ""),
           "problemi": [str(x) for x in out.get("problemi") or []][:6] or sorted({p for ps in prima.values() for p in ps})[:6],
           "migliorie": [str(x) for x in out.get("migliorie") or []][:6],
           "consigli_video": [str(x) for x in out.get("consigli_video") or []][:3],
           "restano": {c: p for c, p in dopo.items() if p}, "blocchi": blocchi}
    if g.get("versioni", {}).get("en", {}).get("titolo"):
        g["titolo"] = g["versioni"]["en"]["titolo"]
    g["revisione"] = rev
    return rev


def auto_di_oggi(tutti, oggi=None):
    oggi = oggi or dt.date.today().isoformat()
    return sum(1 for g in tutti.values() if (g.get("revisione") or {}).get("auto") and
               (g["revisione"].get("data") or "").startswith(oggi))


def decidi_auto(g, cfg=None, tutti=None, feedback=None):
    """True se il gruppo puo' andare in programma da solo: punteggio sopra soglia, nessun blocco, nessun 👎,
    tetto giornaliero non superato. Lo scrive in g['auto'] e g['revisione']['auto']."""
    rc = cfg_revisore(cfg)
    rev = g.get("revisione") or {}
    soglia = rc.get("auto_pubblica_sopra")
    ok = bool(soglia) and not rev.get("blocchi") and rev.get("punteggio", 0) >= int(soglia) \
        and not voti_contrari(g.get("id"), feedback) and auto_di_oggi(tutti or {}) < int(rc["max_auto_al_giorno"])
    rev["auto"] = ok
    g["auto"] = bool(g.get("auto") or ok)
    return ok


def nota(rev):
    """Riga per Telegram/carosello: cosa ha fatto il revisore."""
    stato = "🤖 passa gli standard: esce da solo (un 👎 lo ferma)" if rev.get("auto") else \
        ("⛔ " + "; ".join(rev["blocchi"]) if rev.get("blocchi") else "✋ serve il vostro ✅")
    righe = [f"🧐 Revisore {rev.get('punteggio', 0)}/100 · {stato}"]
    if rev.get("giudizio"):
        righe.append("⚖️ " + rev["giudizio"])
    if rev.get("migliorie"):
        righe.append("✍️ " + " · ".join(rev["migliorie"][:3]))
    return "\n".join(righe)


def didascalia_rivista(cap, v):
    """Didascalia Telegram coi testi del revisore: titolo, descrizione e hashtag nuovi, stessa riga 🔥 finale."""
    if not v:
        return cap
    coda = cap[cap.rfind("\n\n🔥"):] if "\n\n🔥" in cap else ""
    return (f"{v['titolo']}\n\n{v.get('descrizione', '')}\n\n{' '.join(v.get('hashtags') or [])}{coda}")[:1000]


def applica_e_didascalie(g, chiave, video, extra=""):
    """Per i produttori: rivede il gruppo e ritorna (video con didascalie nuove, extra con la nota del revisore)."""
    n = applica(g, chiave)
    if not n:
        return video, extra
    return ({cod: (p, didascalia_rivista(cap, g["versioni"].get(cod))) for cod, (p, cap) in video.items()},
            n + ("\n" + extra if extra else ""))


def applica(g, chiave, cfg=None, tutti=None):
    """Da chiamare prima di mandare un gruppo nuovo su Telegram. Non blocca mai la produzione."""
    cfg = carica(CONFIG, {}) if cfg is None else cfg
    if not cfg_revisore(cfg).get("attivo"):
        return ""
    try:
        rev = rivedi(g, chiave, cfg)
        decidi_auto(g, cfg, comune.gruppi() if tutti is None else tutti)
        print(f"   Revisore: {rev['punteggio']}/100, auto={rev.get('auto')}, {'; '.join(rev.get('blocchi') or []) or 'nessun blocco'}"
              f" · giudice: {rev.get('giudizio', '-')}")
        return nota(rev)
    except Exception as e:
        print("   Revisore non riuscito (il video va avanti lo stesso):", e)
        return ""


def da_rivedere(tutti, pub):
    """Video in sospeso (mai approvati ne' scartati) non ancora rivisti con i criteri di adesso, dal piu' recente."""
    fatti = set(pub.get("gruppi_fatti") or []) | set(pub.get("in_attesa") or [])
    return [g for gid, g in sorted(tutti.items(), reverse=True) if gid not in fatti
            and (g.get("revisione") or {}).get("versione") != VERSIONE
            and any(v.get("file_id") for v in g.get("versioni", {}).values())]


def main():
    """Rivede i video gia' pronti (pronte/), salva i testi migliorati e manda un riepilogo su Telegram."""
    cfg = carica(CONFIG, {})
    rc = cfg_revisore(cfg)
    if not rc.get("attivo"):
        print("Revisore spento (config revisore.attivo)")
        return
    chiave = (os.environ.get("GEMINI_API_KEY") or "").strip() or None
    pub = carica(os.path.join(RADICE, "pubblica.json"), {})
    tutti = comune.gruppi()
    lista = da_rivedere(tutti, pub)[:int(os.environ.get("QUANTI_REVISIONI") or rc["max_per_giro"])]
    if not lista:
        print("Niente da rivedere.")
        return
    righe, auto = [], 0
    for g in lista:
        rev = rivedi(g, chiave, cfg)
        auto += decidi_auto(g, cfg, tutti, pub.get("feedback") or [])
        comune.salva_gruppo(g)
        righe.append(f"{'🤖' if rev.get('auto') else '✋'} {rev['punteggio']}/100 {g['titolo'][:60]}")
        print(righe[-1], "|", rev.get("giudizio", ""), "|", "; ".join(rev.get("migliorie") or []))
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if token:
        import feedback
        feedback.manda(token, comune.destinatari(), f"🧐 Revisore: ho rivisto {len(lista)} video gia' pronti (titoli, "
                       f"descrizioni, hashtag). {auto} passano gli standard ed escono da soli tra "
                       f"{rc['attesa_ore']} ore se nessuno mette 👎.\n\n" + "\n".join(righe[:30]))


if __name__ == "__main__":
    main()
