import sys, subprocess, numpy as np; sys.path.insert(0, "src")
import editor
from faster_whisper import WhisperModel
from concurrent.futures import ThreadPoolExecutor
editor.VELOCITA = "+12%"
F = {"it": ["Il Sole è solo una stella.", "Due stelle, una fine.", "Come è fatta la Luna?", "È la fine di una stella.", "Il mare ha più sale.", "Pure il ghiaccio brucia.", "Dove cade la luce?", "Le ore di buio sono sei.", "La base lunare è pronta.", "Era enorme.", "Numero due: le comete.", "Nessun rumore. Silenzio totale.", "Una cometa ogni 76 anni.", "La massa fa male i conti.", "Tempo zero.", "Una nube di gas.", "Un gigante di gas.", "Record assoluto."],
 "es": ["El Sol es una estrella.", "Once planetas sin luz.", "Son dos lunas.", "Come estrellas.", "Una nube de gas.", "Sale de la nada.", "Dice la NASA.", "El final.", "Es real.", "Un gigante de gas."]}
V = {"it": ["it-IT-DiegoNeural", "it-IT-IsabellaNeural", "it-IT-GiuseppeMultilingualNeural"], "es": ["es-MX-JorgeNeural", "es-ES-AlvaroNeural", "es-ES-ElviraNeural"]}
m = WhisperModel("base", device="cpu", compute_type="int8")
for cod in F:
    for i, f in enumerate(F[cod]):
        for v in V[cod]:
            editor.voce_ai(f, v, "p.mp3")
            a = np.frombuffer(subprocess.run("ffmpeg -v error -i p.mp3 -ac 1 -ar 16000 -f s16le -".split(), capture_output=True).stdout, np.int16).astype(np.float32) / 32768
            s, info = m.transcribe(a, beam_size=1)
            print(f"OMO|{v[6:14]}|{info.language} {info.language_probability:.2f}|{f} => {' '.join(x.text for x in s)}", flush=True)
