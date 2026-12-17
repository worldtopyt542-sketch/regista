# ==== Pubblicatore nostro, senza Buffer (Issue #71, PERCORSO Target 6) ====
# Buffer non fa magie: e' un'app approvata da YouTube, Meta e TikTok che chiama le loro API ufficiali per noi.
# Il calendario (orari, slot, coda, ✅) lo facciamo gia' noi in pubblica.py: Buffer serve solo per l'ultimo passo,
# il caricamento. Qui quel passo lo facciamo da soli, una piattaforma alla volta, con le stesse API ufficiali.
# config pubblica.diretto = ["youtube", "instagram", "tiktok"]: i social pubblicati senza Buffer quando hanno i secret.
# I token che scadono e si rinnovano da soli (Instagram 60 giorni, TikTok 24 ore + refresh di 365) vivono nello stato
# cifrato (pubblica.json -> token_diretti), cosi' il rinnovo non chiede mai mani umane.
import importlib

PREFISSO = ""  # canali di un altro brand nello stesso repo: config pubblica.prefisso_account (es. "CUCINA_")
STATO = {}  # pubblica.main ci mette st["token_diretti"]: si salva con il resto dello stato
MODULI = {"youtube": "youtube_diretto", "instagram": "instagram_diretto", "tiktok": "tiktok_diretto"}


def suffisso(lingua):
    """Nome del canale nei secret: IG_TOKEN_IT, oppure IG_TOKEN_CUCINA_IT per un canale di un altro tema."""
    return (PREFISSO + lingua).upper()


def modulo(srv):
    return importlib.import_module(MODULI[srv]) if srv in MODULI else None


def attivi(lingua, cfg, servizi=None):
    """I social di quella lingua che escono senza Buffer: in config pubblica.diretto e con i secret della lingua."""
    global PREFISSO
    PREFISSO = cfg.get("prefisso_account", "") or ""
    out = []
    for srv in cfg.get("diretto", []):
        if servizi is not None and srv not in servizi:
            continue
        m = modulo(srv)
        try:
            if m and m.attivo(lingua):
                out.append(srv)
        except Exception as e:
            print(f"   diretto {srv} {lingua}: {e}")
    return out


def pubblica(srv, percorso, titolo, testo, tags, lingua, privato=False, cfg=None):
    """Un video su un social, senza Buffer. Ritorna l'esito nello stesso formato di buffer.pubblica."""
    try:
        if srv == "youtube":  # firma storica di youtube_diretto.carica
            vid = modulo(srv).carica(percorso, titolo, testo, tags, lingua, "private" if privato else "public")
        else:
            vid = modulo(srv).carica(percorso, titolo, testo, tags, lingua, privato=privato, cfg=cfg or {})
        return {"servizio": srv, "ok": True, "id": vid, "diretto": True}
    except Exception as e:
        return {"servizio": srv, "ok": False, "errore": str(e)[:500], "diretto": True}


def salva_token(chiave, dati):
    STATO[(PREFISSO + chiave).lower()] = dati


def token_salvato(chiave):
    return STATO.get((PREFISSO + chiave).lower()) or {}
