import sys, time; sys.path.insert(0, "src")
import comune, editor, lingua_voce as lv
editor.VELOCITA = "+12%"
F = {
 "it": ["Questi cinque pianeti simili alla Terra potrebbero nascondere vita aliena. Aspetta il primo!", "Kepler-452b è il 60% più grande della Terra e orbita attorno alla sua stella in 385 giorni.", "TRAPPIST-1e ha il 92% delle dimensioni della Terra e potrebbe avere oceani globali.", "Miss Baker è sopravvissuta a 16 G nel 1959.", "Iscriviti per altri segreti del cosmo!", "Numero 1: TON 618.", "Il Falcon Heavy ha lanciato una Tesla nello spazio nel 2018.", "Super veloce: 28.000 km/h, un record totale.", "Ham, lo scimpanzé, ha pilotato la capsula Mercury nel 1961."],
 "es": ["Estos son los 5 lugares más fríos del universo. ¡Espera al número uno!", "TON 618 pesa 66 mil millones de veces más que el Sol.", "Kepler-452b es un 60% más grande que la Tierra.", "El Falcon Heavy lanzó un Tesla al espacio en 2018.", "¡Dale like y síguenos para más!", "Número 1: Phoenix A."],
 "en": ["These are the 5 coldest places in the universe. Wait for number one!", "TON 618 weighs 66 billion times more than the Sun.", "Kepler-452b orbits its star every 385 days.", "Like and follow for more!", "Number 1: Oumuamua."],
 "hi": ["ब्रह्मांड की 5 सबसे ठंडी जगहें। नंबर वन का इंतज़ार करो!", "TON 618 सूरज से 66 अरब गुना भारी है।", "NASA का James Webb टेलीस्कोप 15 लाख किलोमीटर दूर है।", "लाइक और फॉलो करो!"],
}
EN = ["The orange external tank held over 500,000 gallons of freezing liquid propellants.", "Over 24,000 unique silica tiles protected the spacecraft.", "Like and follow for more daily space stories.", "Pure engineering genius."]
cfg = comune.carica(comune.CONFIG, {}); L = cfg["lingue"]; V = cfg["fatti"]["voci_prova"]
def wav():
    import subprocess, numpy as np
    return np.frombuffer(subprocess.run("ffmpeg -v error -i p.mp3 -ac 1 -ar 16000 -f s16le -".split(), capture_output=True).stdout, np.int16).astype(np.float32) / 32768
def prova(tipo, cod, voce, f):
    t = time.time(); editor.voce_ai(f, voce, "p.mp3"); q = lv.sentita("p.mp3")
    seg, _ = lv._modello().transcribe(wav(), language=None, beam_size=1); testo = " ".join(s.text for s in seg)
    print(f"{tipo}|{cod}|{voce}|sbagliata={lv.altra_lingua(q, cod)}|{ {k: round(float(x), 2) for k, x in q.items()} }|{time.time()-t:.1f}s|{f[:60]} => {testo[:110]}", flush=True)
for cod in F:
    for v in V.get(cod, [L[cod]["voce"]]):
        for f in F[cod]: prova("GIUSTA", cod, v, f)
for f in F["it"]: prova("MULTI", "it", "it-IT-GiuseppeMultilingualNeural", f)
for cod in ("it", "es", "hi"):
    for f in EN: prova("INGLESE", cod, L[cod]["voce"], f)
