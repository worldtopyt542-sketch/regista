"""Musiche di sottofondo sintetizzate qui (nessuna registrazione di terzi). I temi si ispirano a brani storici
dello spazio e del cielo GIA' IN PUBBLICO DOMINIO come composizioni (Strauss 1896, Holst 1916, Satie 1888,
melodia popolare di "Twinkle Twinkle"): l'arrangiamento e il suono sono nostri. Mai melodie protette
(Space Oddity, Rocket Man, Interstellar, Star Wars...)."""
import subprocess
import numpy as np

SR = 44100
TEMI = ("alba", "marte", "stelle", "gimnopedia", "vuoto", "lofi", "orbita", "deriva", "nebbia")
ISPIRAZIONE = {"lofi": "lo-fi chill originale (accordi e melodia nostri)", "orbita": "synth pop chill originale (arpeggi nostri)",
               "alba": "Strauss, Also sprach Zarathustra (1896)", "marte": "Holst, The Planets: Mars (1916)",
               "stelle": "Twinkle Twinkle Little Star (trad.), in minore", "gimnopedia": "Satie, Gymnopedie n.1 (1888)",
               "vuoto": "drone originale", "deriva": "ambient d'organo originale (accordi e motivo nostri)",
               "nebbia": "ambient a pad e campanelle originale"}


def nota(nome):
    """'C4' / 'F#5' / 'Eb3' -> Hz."""
    idx = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[nome[0]]
    resto = nome[1:]
    if resto[0] in "#b":
        idx += 1 if resto[0] == "#" else -1
        resto = resto[1:]
    return 440.0 * 2 ** ((idx + 12 * (int(resto) + 1) - 69) / 12)


def _t(sec):
    return np.arange(int(sec * SR)) / SR


def inviluppo(n, a, r):
    e = np.ones(n, np.float32)
    na, nr = min(n, int(a * SR)), min(n, int(r * SR))
    if na:
        e[:na] = np.linspace(0, 1, na)
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def pad(f, sec, a=1.5, r=2.0):
    t = _t(sec)
    s = sum(np.sin(2 * np.pi * f * d * t + k) for k, d in enumerate((1, 1.003, 0.997, 2.001)))
    s += 0.3 * np.sin(2 * np.pi * f * 0.5 * t)
    return (s / 4.5 * inviluppo(len(t), a, r)).astype(np.float32)


def ottone(f, sec, a=0.25, r=0.8):
    t = _t(sec)
    s = sum(np.sin(2 * np.pi * f * k * t) / k ** 1.3 for k in range(1, 9))
    vib = 1 + 0.004 * np.sin(2 * np.pi * 5 * t)
    s = s * vib
    return (s / 2.2 * inviluppo(len(t), a, r)).astype(np.float32)


def campana(f, sec):
    t = _t(sec)
    s = (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 3)
         + 0.2 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t * 6))
    return (s * np.exp(-t * 1.6) * inviluppo(len(t), 0.005, 0.05) * 0.6).astype(np.float32)


def corda(f, sec):
    t = _t(sec)
    s = sum(np.sin(2 * np.pi * f * k * t) / k for k in range(1, 6))
    return (s * np.exp(-t * 7) * inviluppo(len(t), 0.004, 0.03) * 0.5).astype(np.float32)


def timpano(f, sec=1.6):
    t = _t(sec)
    s = np.sin(2 * np.pi * f * t * (1 + 0.15 * np.exp(-t * 8))) * np.exp(-t * 2.5)
    rum = np.random.default_rng(1).standard_normal(len(t)) * np.exp(-t * 25) * 0.15
    return ((s + rum) * 0.9).astype(np.float32)


def piano(f, sec):
    t = _t(sec)
    s = sum(np.sin(2 * np.pi * f * k * t) * np.exp(-t * (1.2 + k)) / k for k in range(1, 6))
    return (s * inviluppo(len(t), 0.003, 0.3) * 0.7).astype(np.float32)


class Tela:
    def __init__(self, sec):
        self.a = np.zeros(int(sec * SR) + SR * 4, np.float32)

    def metti(self, t0, suono, vol=1.0):
        i = int(t0 * SR)
        n = min(len(suono), len(self.a) - i)
        if n > 0:
            self.a[i:i + n] += suono[:n] * vol


def riverbero(x, sec=3.0, mix=0.35):
    rng = np.random.default_rng(7)
    n = int(sec * SR)
    ir = rng.standard_normal(n).astype(np.float32) * np.exp(-np.linspace(0, 7, n)).astype(np.float32)
    ir /= np.sqrt((ir ** 2).sum())
    m = 1 << int(np.ceil(np.log2(len(x) + n)))
    wet = np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)[:len(x)].astype(np.float32)
    return x * (1 - mix) + wet * mix


def _alba(sec):
    c = Tela(sec)
    giro = 18.0
    for k in range(int(sec // giro) + 1):
        t0 = k * giro
        c.metti(t0, pad(nota("C2"), giro + 1, 2, 3), 0.5)
        for i, (n, d) in enumerate((("C4", 2.0), ("G4", 2.0), ("C5", 3.0))):
            c.metti(t0 + 1 + i * 2.2, ottone(nota(n), d), 0.35)
        for j, acc in enumerate((("C4", "E4", "G4"), ("C4", "Eb4", "G4"))):  # maggiore poi minore
            for n in acc:
                c.metti(t0 + 8.5 + j * 3.5, ottone(nota(n), 3.2, 0.4, 1.5), 0.18)
        for j in range(6):
            c.metti(t0 + 15 + j * 0.35, timpano(nota("C2") if j % 2 == 0 else nota("G1")), 0.35)
    return c.a


def _marte(sec):
    c = Tela(sec)
    batt = 60 / 150
    ritmo = (1 / 3, 1 / 3, 1 / 3, 1, 1, 0.5, 0.5, 1)  # 5/4, l'ostinato col legno
    t, misura = 0.0, 0
    while t < sec:
        for d in ritmo:
            c.metti(t, corda(nota("G2"), 0.4), 0.55)
            t += d * batt
        if misura % 2 == 0:
            c.metti(t - 5 * batt, pad(nota("G2"), 5 * batt * 2, 1.0, 1.5), 0.25)
            c.metti(t - 5 * batt, pad(nota("Db3"), 5 * batt * 2, 1.0, 1.5), 0.15)  # tritono: tensione
        misura += 1
    return c.a


def _stelle(sec):
    c = Tela(sec)
    mel = "C C G G Ab Ab G - F F Eb Eb D D C - G G F F Eb Eb D - G G F F Eb Eb D -".split()
    batt = 60 / 66
    t = 0.0
    while t < sec:
        c.metti(t, pad(nota("C3"), 8 * batt * 2, 2, 3), 0.25)
        c.metti(t + 16 * batt, pad(nota("Ab2"), 16 * batt, 2, 3), 0.25)
        for n in mel:
            if n != "-":
                c.metti(t, campana(nota(n + "5"), 3), 0.45)
            t += batt
    return c.a


def _gimnopedia(sec):
    c = Tela(sec)
    batt = 60 / 72
    accordi = ((("G2",), ("B3", "D4", "F#4")), (("D2",), ("A3", "C#4", "F#4")))
    mel = ((0, "F#5", 1), (1, "A5", 1), (2, "G5", 1), (3, "F#5", 1), (4, "C#5", 1), (5, "B4", 1), (6, "C#5", 1),
           (7, "D5", 1), (8, "A4", 3))  # in battute di 3/4: indice = battuta
    t, b = 0.0, 0
    while t < sec:
        basso, sopra = accordi[b % 2]
        c.metti(t, piano(nota(basso[0]), 3 * batt), 0.5)
        for n in sopra:
            c.metti(t + batt, piano(nota(n), 2 * batt), 0.22)
        if b >= 4:
            for (bb, n, d) in mel:
                if (b - 4) % 12 == bb:
                    c.metti(t, piano(nota(n), 3 * batt * d), 0.35)
        t += 3 * batt
        b += 1
    return c.a


def _vuoto(sec):
    c = Tela(sec)
    c.metti(0, pad(nota("A1"), sec, 3, 3), 0.6)
    c.metti(0, pad(nota("E2"), sec, 5, 3), 0.3)
    return c.a


def cassa(sec=0.35):
    t = _t(sec)
    return (np.sin(2 * np.pi * 55 * t * (1 + 1.5 * np.exp(-t * 30))) * np.exp(-t * 9)).astype(np.float32)


def charleston(sec=0.08, seme=3):
    t = _t(sec)
    rum = np.random.default_rng(seme).standard_normal(len(t)).astype(np.float32)
    rum = np.diff(rum, prepend=0)  # passa-alto grezzo: suono "tsk"
    return (rum * np.exp(-t * 60) * 0.25).astype(np.float32)


def _lofi(sec):
    """Lo-fi chill (accordi maj7/min7, piano morbido, cassa e charleston leggeri): non cupo, mai invadente."""
    c = Tela(sec)
    batt = 60 / 80
    accordi = (("F3", "A3", "C4", "E4"), ("E3", "G3", "B3", "D4"), ("D3", "F3", "A3", "C4"), ("C3", "E3", "G3", "B3"))
    mel = (("E5", 0), ("G5", 1.5), ("A5", 2.5), ("G5", 4), ("E5", 5.5), ("D5", 8), ("E5", 9.5), ("C5", 10.5),
           ("D5", 12), ("B4", 13.5), ("C5", 14.5))
    t, giro = 0.0, 0
    while t < sec:
        for k, acc in enumerate(accordi):
            t0 = t + k * 4 * batt
            for n in acc:
                c.metti(t0, piano(nota(n), 4 * batt), 0.16)
            c.metti(t0, pad(nota(acc[0]) / 2, 4 * batt, 0.4, 0.8), 0.18)
            for b in range(4):
                c.metti(t0 + b * batt, cassa(), 0.45 if b in (0, 2) else 0.0)
                for h in (0, 0.5):
                    c.metti(t0 + (b + h + 0.04 * (h > 0)) * batt, charleston(seme=b), 0.5)
        if giro % 2 == 1:
            for n, b in mel:
                c.metti(t + b * batt, campana(nota(n), 2.0), 0.22)
        t += 16 * batt
        giro += 1
    return c.a


def _orbita(sec):
    """Synth pop chill e luminoso (do maggiore, arpeggi in ottavi): coinvolgente ma rilassato."""
    c = Tela(sec)
    batt = 60 / 100
    accordi = (("C4", "E4", "G4"), ("G3", "B3", "D4"), ("A3", "C4", "E4"), ("F3", "A3", "C4"))
    t = 0.0
    while t < sec:
        for k, acc in enumerate(accordi):
            t0 = t + k * 4 * batt
            c.metti(t0, pad(nota(acc[0]) / 2, 4 * batt + 0.5, 0.3, 1.0), 0.22)
            arp = [acc[0], acc[1], acc[2], acc[1]] * 2
            for i, n in enumerate(arp):
                ott = n[:-1] + str(int(n[-1]) + 1)
                c.metti(t0 + i * batt / 2, corda(nota(ott), 0.5), 0.22)
            for b in range(4):
                c.metti(t0 + b * batt, cassa(), 0.4 if b % 2 == 0 else 0.15)
                c.metti(t0 + (b + 0.5) * batt, charleston(seme=k), 0.45)
        t += 16 * batt
    return c.a


def organo(f, sec, a=2.5, r=3.0):
    """Organo morbido a canne (armoniche pari e dispari che si spengono piano), attacco lento."""
    t = _t(sec)
    s = sum(np.sin(2 * np.pi * f * k * t + k) / k ** 1.6 for k in (1, 2, 3, 4, 6, 8))
    s *= 1 + 0.08 * np.sin(2 * np.pi * 0.2 * t)  # respiro lento
    return (s / 2.0 * inviluppo(len(t), a, r)).astype(np.float32)


def _deriva(sec):
    """Ambient contemplativo d'organo: 4 accordi lenti (la min add9, fa maj7, do/sol, mi min7), basso profondo e
    un motivo di piano rado scritto da noi. Nessuna melodia di colonne sonore."""
    c = Tela(sec)
    passo = 6.0
    accordi = (("A2", "E3", "B3", "C4"), ("F2", "C3", "E3", "A3"), ("G2", "C3", "E3", "G3"), ("E2", "B2", "D3", "G3"))
    motivo = ((0.5, "E5"), (2.0, "B4"), (6.5, "C5"), (8.0, "A4"), (12.5, "G4"), (14.0, "E5"), (18.5, "D5"), (20.5, "B4"))
    t, giro = 0.0, 0
    while t < sec:
        for k, acc in enumerate(accordi):
            t0 = t + k * passo
            for n in acc:
                c.metti(t0, organo(nota(n), passo + 2.5), 0.16)
            c.metti(t0, pad(nota(acc[0]) / 2, passo + 2, 2.0, 2.5), 0.3)
        if giro >= 1 or sec < 4 * passo * 1.5:
            for b, n in motivo:
                c.metti(t + b, piano(nota(n), 4.0), 0.2)
        t += 4 * passo
        giro += 1
    return c.a


def _nebbia(sec):
    """Pad caldi che si aprono piano + campanelle lontane a caso (in scala pentatonica): ambient luminoso."""
    c = Tela(sec)
    rng = np.random.default_rng(11)
    passo = 8.0
    accordi = (("D3", "A3", "E4", "F#4"), ("B2", "F#3", "D4", "A4"), ("G2", "D3", "B3", "F#4"), ("A2", "E3", "C#4", "E4"))
    scala = ("D5", "E5", "F#5", "A5", "B5", "D6")
    t = 0.0
    while t < sec:
        for k, acc in enumerate(accordi):
            t0 = t + k * passo
            for n in acc:
                c.metti(t0, pad(nota(n), passo + 3, 3.0, 3.0), 0.14)
            for _ in range(3):
                c.metti(t0 + rng.uniform(0.5, passo), campana(nota(scala[rng.integers(len(scala))]), 3.0), 0.12)
        t += 4 * passo
    return c.a


def genera(tema, sec, out):
    """Scrive un wav stereo di 'sec' secondi con il tema scelto, con riverbero e dissolvenze."""
    x = globals()["_" + tema](sec + 1)[:int(sec * SR)]
    x = riverbero(x, {"marte": 2.0, "lofi": 1.2, "orbita": 1.6, "deriva": 5.0, "nebbia": 5.0}.get(tema, 3.5), 0.35 if tema not in ("lofi", "orbita") else 0.2)
    x *= inviluppo(len(x), 1.0, 2.0)
    x = x / (np.abs(x).max() or 1) * 0.5
    st = np.stack([x, np.roll(x, int(0.012 * SR))], 1).astype(np.float32)  # un filo di stereo
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-ar", "44100", out], input=st.tobytes(), check=True)
    return out
