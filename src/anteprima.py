# ==== ANTEPRIMA DEL FORMAT, in locale e senza chiavi ====
# Monta una clip finta (o un tuo video) con il brand kit attuale, in tutte le lingue, e salva un PNG per lingua.
# Serve a ritoccare grafica/brand dal proprio PC senza aspettare il giro notturno su GitHub Actions.
#   python src/anteprima.py                      -> sorgente sintetica, output in anteprima/
#   python src/anteprima.py mio_video.mp4 12     -> 12 s del tuo video
#   python src/anteprima.py facts                -> prova del format Off Scale Facts
#   python src/anteprima.py facts hi             -> la stessa prova in un'altra lingua (font, colore e chiusura del canale)
import os, subprocess, sys

sys.path.insert(0, os.path.dirname(__file__))
import comune, editor
from clipper import monta

TESTI = {
    "en": ("THIS STAR IS OFF SCALE", ["THIS", "STAR", "COULD", "SWALLOW", "OUR", "WHOLE", "SOLAR", "SYSTEM"]),
    "it": ("QUESTA STELLA E' FUORI SCALA", ["QUESTA STELLA POTREBBE INGOIARE", "IL NOSTRO SISTEMA SOLARE"]),
    "es": ("ESTA ESTRELLA ES DESCOMUNAL", ["ESTA ESTRELLA PODRÍA TRAGARSE", "TODO NUESTRO SISTEMA SOLAR"]),
    "hi": ("यह तारा पैमाने से बाहर है", ["यह तारा निगल सकता है", "हमारा पूरा सौरमंडल"]),
}


def sorgente(dest, dur):
    """Video 16:9 sintetico (frattale animato + tono) per provare il template senza scaricare niente."""
    editor.run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"mandelbrot=s=1280x720:rate=30,format=yuv420p",
                "-f", "lavfi", "-i", f"sine=frequency=220:sample_rate=44100", "-t", str(dur),
                "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", "-shortest", dest])
    return dest


FACTS = [("", "THESE ARE THE 5 SCARIEST THINGS EVER FOUND IN SPACE"),
         ("#3 BOOTES VOID", "A HOLE 330 MILLION LIGHT YEARS WIDE WITH ALMOST NOTHING INSIDE"),
         ("#1 TON 618", "A BLACK HOLE WITH THE MASS OF 66 BILLION SUNS")]
# n001 "5 Biggest Black Holes Ever Found" in hindi: prova del font devanagari senza chiavi
FACTS_LINGUA = {"hi": ("अब तक मिले 5 सबसे बड़े ब्लैक होल", [
    ("", "अगर नंबर एक आपको नहीं डराता, तो कुछ भी नहीं डराएगा"),
    ("#3 होल्मबर्ग 15A", "सूरज से 40 अरब गुना भारी ब्लैक होल"),
    ("#1 फ़ीनिक्स A", "सौ अरब सूरज जितना भारी, शायद सबसे बड़ा")])}


def facts(out_dir, lingua="en"):
    """Prova del format Facts (testata fissa, numero + nome, karaoke, lampo + whoosh, tappeto): voce muta."""
    editor.LINGUA = lingua if lingua != "en" else None
    testata, righe = FACTS_LINGUA.get(lingua) or ("5 Scariest Things Found in Space", FACTS)
    coda = "" if lingua == "en" else f"_{lingua}"
    pezzi = []
    for n, (etichetta, frase) in enumerate(righe):
        dur = 4.0
        mp3 = os.path.join(out_dir, f"muto{n}.m4a")
        editor.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", str(dur), mp3])
        w = frase.split()
        passo = (dur - 0.3) / len(w)
        parole = [(i * passo, (i + 1) * passo, x) for i, x in enumerate(w)]
        pz = os.path.join(out_dir, f"facts_seg{n}.mp4")
        editor.monta_segmento(sorgente(os.path.join(out_dir, "sorgente.mp4"), 6), mp3, parole, frase, etichetta,
                              "", pz, n, testata=testata, stacco=n > 0, lingua=lingua,
                              fonte="NASA")
        pezzi.append(pz)
    out = os.path.join(out_dir, f"anteprima_facts{coda}.mp4")
    editor.unisci(pezzi, out, musica=True)
    for nome, t in (("gancio", 2.0), ("voce", 6.5), ("numero1", 10.5)):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", out, "-frames:v", "1",
                        "-vf", "scale=540:-2", os.path.join(out_dir, f"anteprima_facts{coda}_{nome}.png")], check=True)
    print("->", out)


def main():
    out_dir = os.path.join(comune.RADICE, "anteprima")
    os.makedirs(out_dir, exist_ok=True)
    editor.WORK = out_dir
    if sys.argv[1:2] == ["facts"]:
        return facts(out_dir, *sys.argv[2:3])
    dur = float(sys.argv[2]) if len(sys.argv) > 2 else 10.0
    src = sys.argv[1] if len(sys.argv) > 1 else sorgente(os.path.join(out_dir, "sorgente.mp4"), dur)
    cfg = comune.carica(comune.CONFIG, {})
    for cod, lg in comune.lingue(cfg).items():
        editor.LINGUA = cod
        hook, parole = TESTI.get(cod, TESTI["en"])
        passo = (dur - 0.5) / len(parole)
        if cod == "en":  # karaoke parola per parola
            gruppi = editor.gruppi_parole([(i * passo, (i + 1) * passo, w) for i, w in enumerate(parole)], "", dur)
        else:  # frase intera
            gruppi = [[(i * passo, (i + 1) * passo, f)] for i, f in enumerate(parole)]
        out = os.path.join(out_dir, f"anteprima_{cod}.mp4")
        monta(src, dur, gruppi, hook, "Clip: NASA Goddard (CC BY)", out, out_dir, lg.get("font"),
              84 if cod == "en" else 64, comune.cta(cod, cfg))
        print("Critic:", "OK" if editor.critic(out, max_sec=60) else "da correggere")
        for nome, t in (("inizio", 1.0), ("fine", dur - 1.0)):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", out, "-frames:v", "1",
                            "-vf", "scale=540:-2", os.path.join(out_dir, f"anteprima_{cod}_{nome}.png")], check=True)
        print("->", out)


if __name__ == "__main__":
    main()
