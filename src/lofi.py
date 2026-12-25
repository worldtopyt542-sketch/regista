"""Musica lo-fi originale (lofi.py), composta e suonata qui: accordi, melodie, batteria e fruscio nascono da numeri, nessun
campione e nessuna melodia di altri. Ogni brano ha tonalita', tempo, giro di accordi, strumenti e struttura suoi; il seme
decide tutto, quindi lo stesso seme da' sempre lo stesso brano.
Uso: python src/lofi.py uscita.wav 3600 [seme]"""
import subprocess, sys
import numpy as np

SR = 44100
# gradi della scala maggiore (semitoni dalla tonica) + accordo: giri tipici del genere, combinati e trasportati da noi
MAJ9, MIN9, DOM9, MIN7, MAJ7, SUS = (0, 4, 7, 11, 14), (0, 3, 7, 10, 14), (0, 4, 10, 14, 21), (0, 3, 7, 10), (0, 4, 7, 11), (0, 5, 10, 14)
GIRI = (
    ((5, MAJ9), (4, MIN7), (2, MIN9), (0, MAJ9)),
    ((2, MIN9), (7, DOM9), (0, MAJ9), (9, MIN9)),
    ((9, MIN9), (5, MAJ9), (0, MAJ7), (7, SUS)),
    ((0, MAJ9), (9, MIN9), (5, MAJ7), (7, DOM9)),
    ((5, MAJ7), (7, SUS), (4, MIN7), (9, MIN9)),
    ((2, MIN9), (4, MIN7), (5, MAJ9), (5, MAJ9)),
    ((9, MIN9), (2, MIN9), (7, DOM9), (0, MAJ9)),
    ((5, MAJ9), (0, MAJ9), (2, MIN9), (9, MIN7)),
)
PENTA = (0, 2, 4, 7, 9)


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def _t(sec):
    return np.arange(int(sec * SR), dtype=np.float32) / SR


def filtro(x, taglio, alto=False, ripido=2):
    """Passa-basso (o passa-alto) dolce nel dominio delle frequenze."""
    n = len(x) + SR // 4
    f = np.fft.rfftfreq(n, 1 / SR)
    r = (f / taglio) ** (2 * ripido)
    g = (r if alto else 1) / (1 + r)
    return np.fft.irfft(np.fft.rfft(x, n) * g, n)[:len(x)].astype(np.float32)


def rhodes(m, dur, forza=0.7):
    """Piano elettrico: modulazione di frequenza leggera, piu' brillante se si suona forte."""
    t = _t(dur + 0.9)
    f = hz(m)
    mod = np.sin(2 * np.pi * f * t) * (0.9 * forza) * np.exp(-t * 2.2)
    tine = np.sin(2 * np.pi * f * 14 * t) * 0.05 * forza * np.exp(-t * 14)
    s = np.sin(2 * np.pi * f * t + mod) + 0.25 * np.sin(4 * np.pi * f * t) * np.exp(-t * 3) + tine
    env = np.exp(-t * (0.55 + m / 160)) * np.minimum(1, t / 0.006)
    env *= np.clip((dur + 0.9 - t) / 0.9, 0, 1) ** 1.5
    return s * env * forza


def feltro(m, dur, forza=0.6):
    """Piano col feltro: poche armoniche, attacco morbido e un filo di martelletto."""
    t = _t(dur + 1.2)
    f = hz(m)
    s = sum(np.sin(2 * np.pi * f * k * (1 + 0.0004 * k * k) * t) * np.exp(-t * (0.9 + 0.8 * k)) / k ** 1.7 for k in range(1, 7))
    colpo = np.random.default_rng(int(m)).standard_normal(len(t)) * np.exp(-t * 90) * 0.05
    return (s + colpo) * np.minimum(1, t / 0.009) * np.clip((dur + 1.2 - t) / 1.0, 0, 1) * forza


def vibrafono(m, dur, forza=0.5):
    t = _t(dur + 1.6)
    f = hz(m)
    s = np.sin(2 * np.pi * f * t) + 0.28 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 5)
    return s * np.exp(-t * 1.5) * (1 + 0.22 * np.sin(2 * np.pi * 4.6 * t)) * np.minimum(1, t / 0.004) * forza


def flauto(m, dur, forza=0.5):
    """Synth morbido tipo flauto, col vibrato che arriva dopo."""
    t = _t(dur + 0.35)
    f = hz(m)
    fase = 2 * np.pi * f * t + 0.10 * np.sin(2 * np.pi * 4.8 * t) * np.clip(t - 0.25, 0, 1) * 3
    s = np.sin(fase) + 0.22 * np.sin(2 * fase) + 0.08 * np.sin(3 * fase)
    return s * np.clip(t / 0.07, 0, 1) * np.clip((dur + 0.35 - t) / 0.35, 0, 1) * forza * 0.8


def basso(m, dur, forza=0.8):
    t = _t(dur + 0.08)
    f = hz(m)
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) * np.exp(-t * 4) + 0.12 * np.sin(6 * np.pi * f * t) * np.exp(-t * 8)
    return np.tanh(s * 1.3) * np.minimum(1, t / 0.012) * np.clip((dur + 0.08 - t) / 0.08, 0, 1) * np.exp(-t * 0.5) * forza


def tappeto(note, dur):
    """Pad largo e scuro sotto agli accordi (stereo)."""
    t = _t(dur + 1.5)
    env = np.clip(t / 1.4, 0, 1) * np.clip((dur + 1.5 - t) / 1.5, 0, 1)
    out = []
    for lato in (-1, 1):
        s = np.zeros_like(t)
        for i, m in enumerate(note):
            for d in (-0.07, 0.05):
                f = hz(m + d * lato)
                s += np.sin(2 * np.pi * f * t + i + lato) + 0.33 * np.sin(4 * np.pi * f * t + lato) + 0.12 * np.sin(6 * np.pi * f * t)
        out.append(s * env / len(note))
    return np.stack(out, 1).astype(np.float32)


def cassa():
    t = _t(0.32)
    return np.tanh(1.6 * np.sin(2 * np.pi * (47 * t + 2.1 * (1 - np.exp(-t * 38)))) * np.exp(-t * 11)) * np.clip((0.32 - t) / 0.05, 0, 1)


def rullante(rng, tipo):
    t = _t(0.26)
    r = filtro(rng.standard_normal(len(t)).astype(np.float32), 5200 if tipo else 3600)
    corpo = np.sin(2 * np.pi * 185 * t) * np.exp(-t * 26) * 0.7
    if tipo == 2:   # bacchetta sul bordo
        return (np.sin(2 * np.pi * 1650 * t) * np.exp(-t * 95) + 0.5 * np.sin(2 * np.pi * 820 * t) * np.exp(-t * 60)) * 0.7
    return r * np.exp(-t * 17) * 1.1 + corpo


def piatto(rng, aperto=False):
    t = _t(0.24 if aperto else 0.07)
    r = filtro(rng.standard_normal(len(t)).astype(np.float32), 6500, alto=True)
    return filtro(r, 10500) * np.exp(-t * (15 if aperto else 62)) * np.clip((t[-1] - t) / 0.01, 0, 1)


class Nastro:
    """Traccia stereo su cui si appoggiano i suoni, coi volumi destra/sinistra."""
    def __init__(self, sec):
        self.a = np.zeros((int((sec + 6) * SR), 2), np.float32)

    def metti(self, t0, s, vol=1.0, pan=0.0):
        i = max(0, int(t0 * SR))
        n = min(len(s), len(self.a) - i)
        if n <= 0:
            return
        s = np.asarray(s[:n], np.float32)
        if s.ndim == 1:
            s = np.stack([s * np.cos((pan + 1) * np.pi / 4), s * np.sin((pan + 1) * np.pi / 4)], 1) * 1.414
        self.a[i:i + n] += s * vol


def eco(x, ritardo, ritorno=0.35, giri=4):
    """Eco ping-pong: ogni ripetizione passa dall'altro lato e si fa piu' piano."""
    y, d = x.copy(), int(ritardo * SR)
    for k in range(1, giri + 1):
        src = x[:-k * d] if k % 2 == 0 else x[:-k * d, ::-1]
        y[k * d:] += src * ritorno ** k
    return y


def riverbero(x, sec=2.6, mix=0.25, seme=5):
    rng = np.random.default_rng(seme)
    n = int(sec * SR)
    out = np.empty_like(x)
    m = 1 << int(np.ceil(np.log2(len(x) + n)))
    for c in range(2):
        ir = filtro((rng.standard_normal(n) * np.exp(-np.linspace(0, 7, n))).astype(np.float32), 3800)
        ir /= np.sqrt((ir ** 2).sum())
        out[:, c] = np.fft.irfft(np.fft.rfft(x[:, c], m) * np.fft.rfft(ir, m), m)[:len(x)]
    return x * (1 - mix) + out * mix


def nastro_vecchio(x, seme):
    """Il tremolio d'intonazione del nastro: si rilegge la traccia a velocita' appena irregolare."""
    n = len(x)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seme)
    a, b, c = rng.uniform(0, 6.28, 3)
    dev = 0.0011 * SR * (np.sin(2 * np.pi * 0.43 * t + a) + 0.5 * np.sin(2 * np.pi * 0.9 * t + b)) + 0.00005 * SR * np.sin(2 * np.pi * 5.7 * t + c)
    p = np.clip(np.arange(n) + dev, 0, n - 1)
    return np.stack([np.interp(p, np.arange(n), x[:, k]) for k in range(2)], 1).astype(np.float32)


def voci(nota_bassa, accordo):
    """Accordo in posizione stretta attorno al do centrale: le note si spostano di ottava, niente salti bruschi."""
    out = []
    for i in accordo:
        m = nota_bassa + i
        while m > 74:
            m -= 12
        while m < 55:
            m += 12
        out.append(m)
    return sorted(set(out))


def motivo(rng, battute=2):
    """Un'idea melodica breve: [(quarto, durata, passo sulla scala)]; torna uguale o variata, come in una canzone."""
    out, q, p = [], float(rng.choice((0, 0.5, 1))), int(rng.integers(3, 8))
    while q < battute * 4 - 0.5:
        d = float(rng.choice((0.5, 0.5, 1, 1, 1.5, 2)))
        if rng.random() < 0.74:
            out.append((q, d, p))
            p = int(np.clip(p + rng.choice((-2, -1, -1, 1, 1, 2)), 0, 11))
        q += d
    return out


def brano(seme, durata=None):
    """Un brano intero (stereo, float32). Struttura: intro, A, B, A', respiro, B', coda."""
    rng = np.random.default_rng(seme * 7919 + 13)
    bpm = float(rng.integers(66, 83))
    q = 60 / bpm
    tonica = int(rng.integers(0, 12))
    giro, giro_b = (GIRI[i] for i in rng.choice(len(GIRI), 2, replace=False))
    swing = rng.uniform(0.08, 0.17)
    tasti = (rhodes, feltro)[int(rng.integers(2))]
    voce = (vibrafono, flauto, feltro if tasti is rhodes else rhodes)[int(rng.integers(3))]
    tipo_rull = int(rng.integers(3))
    # batteria: colpi in ottavi su 2 battute
    casse = ((0, 5, 8, 13), (0, 3, 8, 11), (0, 7, 8, 10), (0, 5, 8, 11, 14))[int(rng.integers(4))]
    arpeggio = rng.random() < 0.45
    sezioni = [("intro", 4), ("A", 8), ("B", 8), ("A2", 8), ("respiro", 4), ("B2", 8), ("A3", 8), ("coda", 4)]
    if durata:   # si allunga o accorcia per arrivare vicino alla durata chiesta
        batt = durata / (4 * q)
        giri_n = max(3, round(batt / 4))
        nomi = ["intro", "A", "A", "B", "B", "A2", "A2", "respiro", "B2", "B2", "A3", "A3"]
        corpo = (nomi[1:] * 4)[:giri_n - 2]
        sezioni = [("intro", 4)] + [(n, 4) for n in corpo] + [("coda", 4)]
    tot = sum(n for _, n in sezioni) * 4 * q
    acc, mel, bas, bat, pad = (Nastro(tot) for _ in range(5))
    motivi = [motivo(rng) for _ in range(3)]
    scala = [60 + tonica % 12 + o * 12 + s for o in range(3) for s in PENTA]
    scala = [m - 12 if tonica > 6 else m for m in scala]
    k_c, k_r = cassa(), [rullante(rng, tipo_rull) for _ in range(4)]
    k_h, k_a = [piatto(rng) for _ in range(6)], piatto(rng, True)
    colpi_cassa = []
    b0 = 0
    for ns, (nome, n) in enumerate(sezioni):
        g = giro_b if nome.startswith("B") else giro
        piena = nome not in ("intro", "respiro", "coda")
        for b in range(n):
            t0 = (b0 + b) * 4 * q
            grado, acc_t = g[b % 4]
            fond = 36 + (tonica + grado) % 12
            note = voci(48 + (tonica + grado) % 12, acc_t)
            pad.metti(t0, tappeto(note[:4], 4 * q), 0.055 if piena else 0.085)
            # accordo sul battere, spesso ripreso in levare; mano umana: note non proprio insieme
            for q0, d, v in ((0, 2.4, 0.72), (2.5 if rng.random() < 0.7 else 3.5, 1.3, 0.5)):
                for i, m in enumerate(note):
                    acc.metti(t0 + q0 * q + i * rng.uniform(0.008, 0.022) + rng.uniform(0, 0.012), tasti(m, d * q, v * rng.uniform(0.8, 1.05)),
                              0.13, (i / max(1, len(note) - 1) - 0.5) * 0.7)
            if arpeggio and nome in ("A2", "B2", "intro", "respiro"):
                for i in range(8):
                    m = note[(i * 2 + b) % len(note)] + 12
                    mel.metti(t0 + (i * 0.5 + (swing if i % 2 else 0)) * q, vibrafono(m, 0.4, 0.32), 0.10, 0.5 * (-1) ** i)
            if nome != "intro":
                for q0, d, i in ((0, 1.7, 0), (2 + (0.5 if b % 2 else 0), 1.2, 0 if b % 4 != 3 else 7)):
                    bas.metti(t0 + q0 * q, basso(fond + i - (12 if fond + i > 47 else 0), d * q), 0.125)
            # melodia: due battute si', due meno; il motivo torna
            if nome in ("A", "A2", "A3", "B", "B2", "respiro", "coda") and b % 2 == 0 and not (nome == "A" and b % 4 == 2 and rng.random() < .6):
                mt = motivi[(0 if nome.startswith("A") else 1 if nome.startswith("B") else 2)]
                cl = {(tonica + grado + i) % 12 for i in acc_t}
                for qq, d, p in mt:
                    if rng.random() < 0.1:
                        continue
                    m = scala[min(p, len(scala) - 1)]
                    if d >= 1:   # le note lunghe cadono su una nota dell'accordo
                        m = min((x for x in range(m - 3, m + 4) if x % 12 in cl), key=lambda x: abs(x - m), default=m)
                    off = swing if qq % 1 else 0
                    mel.metti(t0 + (qq + off) * q + rng.uniform(0, 0.02), voce(m + (12 if voce is vibrafono and m < 66 else 0), d * q * 0.95, rng.uniform(0.42, 0.6)), 0.17, 0.12)
            if piena:
                pari = (b % 2) * 8
                for c in casse:
                    if pari <= c < pari + 8:
                        o = c - pari
                        tc = t0 + (o * 0.5 + (swing if o % 2 else 0)) * q
                        bat.metti(tc, k_c, 0.40 if o == 0 else 0.32)
                        colpi_cassa.append(tc)
                for o in (1, 3):
                    bat.metti(t0 + o * q + 0.012, k_r[int(rng.integers(4))], 0.33 * rng.uniform(0.9, 1.08), 0.05)
                if rng.random() < 0.25:
                    bat.metti(t0 + (3.5 + swing) * q, k_r[0], 0.07)
                for o in range(8):
                    if rng.random() < 0.93:
                        bat.metti(t0 + (o * 0.5 + (swing if o % 2 else 0)) * q + rng.uniform(0, 0.007), k_h[int(rng.integers(6))],
                                  (0.30 if o % 2 == 0 else 0.20) * rng.uniform(0.75, 1.1), 0.28)
                if b % 4 == 3:
                    bat.metti(t0 + (3.5 + swing) * q, k_a, 0.18, 0.28)
        b0 += n
    # la cassa fa "respirare" accordi e pad
    duck = np.ones(len(acc.a), np.float32)
    curva = 1 - 0.36 * np.exp(-_t(0.42) * 9)
    for tc in colpi_cassa:
        i = int(tc * SR)
        duck[i:i + len(curva)] = np.minimum(duck[i:i + len(curva)], curva[:len(duck) - i])
    trem = 1 + 0.10 * np.sin(2 * np.pi * np.arange(len(acc.a)) / SR * (bpm / 60) )[:, None] * np.array([[1, -1]], np.float32)
    armonia = (acc.a * trem + pad.a) * duck[:, None]
    melodia = eco(mel.a, 0.75 * q, 0.32)
    # scaldati come su cassetta: medie morbide, alti tagliati
    mus = riverbero(armonia + melodia * 0.95, 2.8, 0.30, seme % 97)
    mus = np.stack([filtro(mus[:, c], 5200 + 1500 * rng.random()) for c in range(2)], 1)
    bt = np.stack([filtro(bat.a[:, c], 9500) for c in range(2)], 1)
    x = nastro_vecchio(mus, seme) + bas.a * duck[:, None] * 0.85 + riverbero(bt, 0.7, 0.10, 3)
    x = np.stack([filtro(x[:, c], 32, alto=True) for c in range(2)], 1)
    x = np.tanh(x * 1.5) / 1.5
    x = x[:int((tot + 4) * SR)]
    rms = np.sqrt((x ** 2).mean()) + 1e-9
    x *= 0.115 / rms
    fade = _t(3.5) / 3.5
    x[-len(fade):] *= fade[::-1, None]
    return np.tanh(x * 1.05).astype(np.float32), {"bpm": bpm, "tonica": tonica, "seme": seme}


def fruscio(sec, seme=1):
    """Vinile: soffio basso continuo e qualche crepitio, piu' un rombo leggero di navicella."""
    rng = np.random.default_rng(seme)
    n = int(sec * SR)
    pezzo = SR * 30
    out = np.zeros((n, 2), np.float32)
    for i in range(0, n, pezzo):
        m = min(pezzo, n - i)
        s = np.stack([filtro(rng.standard_normal(m).astype(np.float32), 5200) for _ in range(2)], 1) * 0.0022
        r = filtro(rng.standard_normal(m).astype(np.float32), 95) * 0.035
        s += r[:, None]
        k = rng.integers(0, m, int(m / SR * 5))
        s[k] += (rng.standard_normal((len(k), 1)) * rng.random((len(k), 1)) ** 3 * 0.10).astype(np.float32)
        ck = np.stack([filtro(s[:, c], 6500) for c in range(2)], 1)
        out[i:i + m] = ck
    return out


def _uno(a):
    return brano(*a)[0]


def genera(sec, seme=1, medio=205, processi=None):
    """'sec' secondi di musica continua: brani diversi che sfumano uno nell'altro. -> (array stereo, [inizio di ogni brano])"""
    from concurrent.futures import ProcessPoolExecutor
    quanti = max(1, round(sec / (medio - 4)))
    lun = (sec + (quanti - 1) * 5) / quanti
    with ProcessPoolExecutor(processi) as p:
        pezzi = list(p.map(_uno, [(seme * 100 + i, lun) for i in range(quanti + 1)]))
    out, t, inizi = np.zeros((int(sec * SR), 2), np.float32), 0, []
    for x in pezzi:
        if t >= len(out):
            break
        m = min(len(x), len(out) - t)
        out[t:t + m] += x[:m]
        inizi.append(t / SR)
        t += len(x) - 4 * SR
    out += fruscio(sec, seme)
    f = _t(min(8, sec / 4)) / min(8, sec / 4)
    out[-len(f):] *= f[::-1, None]
    out[:SR] *= (_t(1.0))[:, None]
    return out, inizi


def scrivi(x, dest):
    """WAV/M4A a -16 LUFS (volume da sottofondo, uguale per tutto il video)."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", dest], input=x.tobytes(), check=True)
    return dest


if __name__ == "__main__":
    x, inizi = genera(float(sys.argv[2]) if len(sys.argv) > 2 else 60, int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    scrivi(x, sys.argv[1])
    print("brani a:", [round(i) for i in inizi])
