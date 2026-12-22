# ==== CANALE DI PUNTA (Fra 12/12: Hindi) ====
# I contenuti migliori passano PRIMA da questo canale:
# - scelta(): quali video della scaletta fare per primi nella lingua di punta. Prima quelli con piu' views vere
#   (statistiche.json, tutte le lingue), poi le classifiche estreme (piu' caldi, mortali, freddi, veloci), poi i Top 5.
#   Workflow "Off Scale Facts" con numero=ammiraglia e lingue=hi: fa solo la versione Hindi (le altre lingue sono gia'
#   uscite) e la catena prosegue da sola fino a config pubblica.ammiraglia.massimo.
# - ordina_lingue() / dopo(): nei gruppi con tutte le lingue la lingua di punta va in programma per prima e le altre
#   non escono prima di lei (pubblica.programma_gruppo).
import os, re, statistics, sys

sys.path.insert(0, os.path.dirname(__file__))
import comune
from comune import CONFIG, RADICE, carica

SCALETTA = os.path.join(RADICE, "scaletta.json")
STATISTICHE = os.path.join(RADICE, "statistiche.json")


def conf(cfg=None):
    cfg = carica(CONFIG, {}) if cfg is None else cfg
    return (cfg.get("pubblica") or {}).get("ammiraglia") or {}


def views_per_numero(stat=None):
    """{numero scaletta: views mediane dei suoi post} dei video gia' pubblicati (tutte le lingue, YouTube + Buffer);
    un video pubblicato senza views lette vale 0."""
    stat = carica(STATISTICHE, {}) if stat is None else stat
    per_n = {}
    for p in (stat or {}).get("post", {}).values():
        v = p.get("views") or (p.get("metriche") or {}).get("views")
        if p.get("scaletta"):
            per_n.setdefault(int(p["scaletta"]), []).append(v if isinstance(v, (int, float)) else 0)
    return {n: statistics.median(v) for n, v in per_n.items()}


def punteggio(voce, views, a):
    """Fra 12/12: prima i video GIA' USCITI in IT/EN/ES (quelli che hanno fatto piu' views della mediana davanti),
    poi i mai pubblicati; a parita' le classifiche estreme, poi i Top 5, poi l'ordine della scaletta."""
    mediana = statistics.median(views.values()) if views else 0
    v = views.get(voce["n"])
    fascia = 0 if v is None else 2 if v > mediana else 1
    t = (voce.get("titolo") or "").lower()
    forti = [w for w in a.get("parole_forti") or [] if re.search(r"\b" + re.escape(w) + r"\b", t)]
    top = [w for w in a.get("parole_top") or [] if re.search(r"\b" + re.escape(w) + r"\b", t)]
    return (fascia, v or 0, 2 * bool(top) + bool(forti), voce.get("formato", "top5") == "top5", -voce["n"])


def fatte(arch, lingua):
    return set(((arch or {}).get("fatte_lingua") or {}).get(lingua) or [])


def conf_spinta(cfg=None):
    """Spinta (Fra 17/12): un canale che va meglio degli altri riceve video in piu', solo su certi social.
    config pubblica.spinta = {"lingua": "it", "servizi": ["youtube"], "quanti": 2, "massimo": 40, "orari": {...}}."""
    cfg = carica(CONFIG, {}) if cfg is None else cfg
    return (cfg.get("pubblica") or {}).get("spinta") or {}


def scelta(arch, quanti, cfg=None, stat=None, voci=None, spinta=False):
    """Le prossime voci della scaletta da fare nella lingua di punta, dalla migliore. Mai oltre 'massimo'.
    spinta=True: per la lingua di pubblica.spinta, solo soggetti MAI fatti in nessuna lingua (cosi' quel canale non
    ripete un video che ha gia'), contati nel suo 'massimo' a parte (spinta_fatte)."""
    a = conf(cfg)
    lingua = a.get("lingua")
    if spinta:
        sp = conf_spinta(cfg)
        coda = (carica(os.path.join(RADICE, "pubblica.json"), {}).get("yt_coda") or {}).get(sp.get("lingua")) or []
        if len(coda) >= int(sp.get("coda_massima", 10)):
            print(f"Spinta: {len(coda)} video gia' in coda per YouTube, niente video in piu' oggi")
            return []
        a = dict(a, massimo=sp.get("massimo", 40))
        lingua = sp.get("lingua")
    if not lingua:
        return []
    voci = (carica(SCALETTA, {}).get("video") or []) if voci is None else voci
    gia = fatte(arch, lingua)
    if spinta:
        gia |= set((arch or {}).get("scaletta_fatte") or [])
        resto = max(0, int(a["massimo"]) - len(set((arch or {}).get("spinta_fatte") or [])))
    else:
        resto = max(0, int(a.get("massimo") or 30) - len(gia))
    views = views_per_numero(stat)
    formati = ("top5", "storia", "scala") if spinta else ("top5", "storia", "suoni", "scala")  # Space Sounds fermo (#93)
    candidati = [v for v in voci if v["n"] not in gia and v.get("formato", "top5") in formati]
    candidati.sort(key=lambda v: punteggio(v, views, a), reverse=True)
    return candidati[:min(quanti, resto)]


def ordina_lingue(codici, cfg=None):
    """La lingua di punta per prima, le altre nell'ordine di prima."""
    lingua = conf(cfg).get("lingua")
    codici = list(codici)
    return ([lingua] if lingua in codici else []) + [c for c in codici if c != lingua]


if __name__ == "__main__":
    arch = carica(os.path.join(RADICE, "archivio.json"), {})
    for v in scelta(arch, int(sys.argv[1]) if len(sys.argv) > 1 else 10):
        print(v["n"], v.get("formato"), v["titolo"])
