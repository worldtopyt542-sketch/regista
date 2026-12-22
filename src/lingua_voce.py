# ==== AGENT CONTROLLO VOCE: ogni frase e' letta nella lingua del canale (Fra 22/12) ====
# parla(): controlla il testo, fa parlare Edge TTS, poi Whisper ascolta l'audio pulito (prima di musica e montaggio).
# Se si sente un'altra lingua riprova con la voce di riserva; se resta sbagliata ferma quella lingua.
import comune, editor


class LinguaSbagliata(RuntimeError):
    pass


SICUREZZA = 0.6  # quota minima dell'altra lingua, tra quelle che pubblichiamo (prova 22/12: frasi giuste >= .95 nella loro)
MIN_PAROLE = 6   # frasi piu' corte ("TON 618. Ascolta.") sono quasi solo nomi: Whisper da solo non basta a fermarle
_MODELLO = None  # None = da caricare, False = non disponibile


def _modello():
    global _MODELLO
    if _MODELLO is None:
        nome = (comune.carica(comune.CONFIG, {}).get("fatti") or {}).get("controllo_voce")
        try:
            if not nome:
                raise RuntimeError("spento in config")
            from faster_whisper import WhisperModel
            _MODELLO = WhisperModel(nome, device="cpu", compute_type="int8")
        except Exception as e:
            print("   Controllo voce non disponibile, resta il controllo dei testi:", str(e)[:120])
            _MODELLO = False
    return _MODELLO


def quote(probabilita, lingue):
    """{cod: quota 0-1} solo tra le lingue date. L'urdu parlato e' quasi uguale all'hindi: conta come hindi."""
    p = dict(probabilita)
    p["hi"] = p.get("hi", 0) + p.get("ur", 0)
    tot = sum(p.get(c, 0) for c in lingue) or 1
    return {c: p.get(c, 0) / tot for c in lingue}


def sentita(audio):
    """{cod: quota} della lingua che si sente nell'audio, {} se Whisper non c'e'."""
    m = _modello()
    if not m:
        return {}
    try:
        import subprocess
        import numpy as np  # decodifica con ffmpeg: quella di faster-whisper si rompe con le versioni nuove di PyAV
        pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", audio, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                             capture_output=True, check=True).stdout
        _, _, tutte = m.detect_language(np.frombuffer(pcm, np.int16).astype(np.float32) / 32768)
        return quote(tutte, list(comune.PAROLE_FRASE) + ["hi"])
    except Exception as e:
        print("   ascolto della voce non riuscito:", str(e)[:120])
        return {}


def altra_lingua(q, cod):
    """La lingua sbagliata che si sente con sicurezza, None se va bene o non si puo' dire."""
    if not q or cod not in q:
        return None
    top = max(q, key=q.get)
    return top if top != cod and q[top] >= SICUREZZA else None


def parla(testo, voce, riserva, mp3, cod):
    """Audio della frase in mp3, ritorna i tempi delle parole. LinguaSbagliata se testo o voce non sono in cod."""
    if not comune.frase_ok(testo, cod) and not _modello():  # con Whisper decide l'ascolto, piu' sicuro delle parole
        raise LinguaSbagliata(f"testo non in {cod}: {testo[:80]}")
    if not comune.voce_ammessa(voce, riserva):
        voce = riserva
    altra = None
    for v in dict.fromkeys([voce, riserva]):
        try:
            parole = editor.voce_ai(testo, v, mp3)
        except Exception as e:
            if v == riserva:
                raise
            print(f"   voce {v} non disponibile ({str(e)[:80]}), uso {riserva}")
            continue
        altra = altra_lingua(sentita(mp3), cod)
        if not altra:
            return parole
        print(f"   voce {v}: si sente {altra} invece di {cod}: {testo[:60]}")
    if len(testo.split()) >= MIN_PAROLE:
        raise LinguaSbagliata(f"la voce suona {altra} invece di {cod}: {testo[:80]}")
    return parole  # frase corta di soli nomi: testo giusto e voce di una lingua sola
