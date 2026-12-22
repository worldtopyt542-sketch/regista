"""Voce e testi sempre nella lingua del canale (Fra 22/12). Senza rete e senza Whisper."""
import os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import comune, fatti, lingua_voce, scrittore  # noqa: E402

GIUSTE = {
    "en": ["The space shuttle flew 135 missions.", "TON 618 is 66 billion times heavier than the Sun.", "Like and follow for more!"],
    "it": ["Top 5 animali andati nello spazio per primi. Aspetta il numero 1.", "Kepler-452b è il 60% più grande della Terra.",
           "Sopravviveresti vicino a una magnetar? Diccelo nei commenti!", "Metti like e segui per altri video!", "TON 618, James Webb Space Telescope", "Oumuamua ha sorpreso tutti nel 2017."],
    "es": ["Los 5 lugares más fríos del universo. Espera al número uno.", "TON 618 pesa 66 mil millones de soles.",
           "Dale like y síguenos para más.", "Un agujero negro no perdona."],
    "hi": ["ब्लैक होल में गिरने पर क्या होता है?", "NASA का James Webb टेलीस्कोप सबसे दूर देखता है।", "TON 618", "🔭 James Webb और Hubble की खोजें"],
}


class Frasi(unittest.TestCase):
    def test_ogni_frase_solo_nella_sua_lingua(self):
        for cod, frasi in GIUSTE.items():
            for f in frasi:
                self.assertTrue(comune.frase_ok(f, cod), (cod, f))
        for cod in ("it", "es", "hi"):
            self.assertFalse(comune.frase_ok("The orbiter returned to Earth as a glider without any engines.", cod))
        self.assertFalse(comune.frase_ok("Aspetta il numero uno, è il più grande della Terra.", "es"))
        self.assertFalse(comune.frase_ok("Espera al número uno, es el más grande de los planetas.", "it"))
        self.assertFalse(comune.frase_ok(GIUSTE["hi"][0], "en"))


    def test_nessun_falso_allarme_sulle_frasi_vere(self):
        n = 0
        for voci in comune.carica(os.path.join(comune.RADICE, "bonus_post.json"), {}).values():
            for v in voci if isinstance(voci, list) else []:
                for cod, f in v.items():
                    if cod in GIUSTE:
                        n += 1
                        self.assertTrue(comune.frase_ok(f, cod), (cod, f))
        self.assertGreater(n, 80)


class Traduttore(unittest.TestCase):
    dati = {"titolo": "The Space Shuttle", "frasi": ["The shuttle flew 135 missions.", "Follow for more space stories."],
            "hashtags": ["#space"]}
    it = {"titolo": "Lo Space Shuttle", "frasi": ["Lo shuttle ha volato per 135 missioni.", "Segui per altre storie."], "hashtags": ["#spazio"]}

    def test_una_frase_inglese_si_ritraduce_solo_quella_lingua(self):
        mezza = dict(self.it, frasi=[self.dati["frasi"][0], self.it["frasi"][1]])
        es = {"titolo": "El transbordador", "frasi": ["El transbordador voló 135 misiones.", "Sigue para más."], "hashtags": ["#e"]}
        with mock.patch.object(scrittore, "gemini", side_effect=[{"it": mezza, "es": es}, {"it": self.it}]) as g:
            out = scrittore.traduci("k", self.dati, {"it": "Italian", "es": "Spanish"})
        self.assertEqual(out, {"it": self.it, "es": es})
        self.assertNotIn('"es" = Spanish', g.call_args[0][1])

    def test_mai_inglese_al_posto_della_traduzione(self):
        with mock.patch.object(scrittore, "gemini", return_value={"it": self.dati}):
            self.assertEqual(scrittore.traduci("k", self.dati, {"it": "Italian"}), {})
        with mock.patch.object(scrittore, "gemini", side_effect=RuntimeError("Gemini HTTP 429")) as g:
            self.assertEqual(scrittore.traduci("k", self.dati, {"it": "Italian"}), {})
        self.assertEqual(g.call_count, 1)

    def test_una_frase_dubbia_non_toglie_la_lingua(self):
        dubbia = dict(self.it, frasi=[self.it["frasi"][0], "Hasta los muy pequeños."])
        with mock.patch.object(scrittore, "gemini", return_value={"it": dubbia}) as g:
            self.assertEqual(scrittore.traduci("k", self.dati, {"it": "Italian"}), {"it": dubbia})
        self.assertEqual(g.call_count, 3)  # prima si riprova comunque

    def test_copione_non_in_inglese_scartato(self):
        s = {"titolo": "सूरज के 5 सबसे डरावने सच", "hook": "x", "hook_query": "q", "finale": "x", "items": []}
        self.assertIn("copione non in inglese", scrittore.valida(s))


class Voce(unittest.TestCase):
    def test_nessuna_voce_multilingua(self):
        cfg = comune.carica(comune.CONFIG, {})
        cfg["fatti"]["voci_prova"]["it"] = ["it-IT-GiuseppeMultilingualNeural", "es-ES-AlvaroNeural", "it-IT-IsabellaNeural"]
        for k in range(6):
            self.assertEqual(fatti.variante(cfg, k)["voci"]["it"], "it-IT-IsabellaNeural")
        vero = comune.carica(comune.CONFIG, {})
        for cod, voci in vero["fatti"]["voci_prova"].items():
            for v in voci:
                self.assertTrue(comune.voce_ammessa(v, vero["lingue"][cod]["voce"]), v)

    def _parla(self, testo, quote, cod="it"):
        with mock.patch.object(lingua_voce.editor, "voce_ai", return_value=[(0, 1, "x")]) as v, \
                mock.patch.object(lingua_voce, "sentita", side_effect=quote):
            lingua_voce.parla(testo, "it-IT-IsabellaNeural", "it-IT-DiegoNeural", "a.mp3", cod)
        return [c[0][1] for c in v.call_args_list]

    def test_audio_sbagliato_riprova_poi_si_ferma(self):
        lunga, si, no = "Kepler-452b è il 60% più grande della Terra", {"it": .95, "en": .05}, {"it": .05, "en": .95}
        self.assertEqual(self._parla(lunga, [si]), ["it-IT-IsabellaNeural"])
        self.assertEqual(self._parla(lunga, [no, si]), ["it-IT-IsabellaNeural", "it-IT-DiegoNeural"])
        with self.assertRaises(lingua_voce.LinguaSbagliata):
            self._parla(lunga, [no, no])
        self.assertEqual(len(self._parla("TON 618", [no, no])), 2)  # solo nomi: non basta per fermare il video
        self.assertEqual(self._parla(lunga, [{}]), ["it-IT-IsabellaNeural"])  # senza Whisper vale il testo

    def test_testo_sbagliato_non_si_legge(self):
        en = "The orange tank held over 500,000 gallons of fuel."
        with mock.patch.object(lingua_voce, "_modello", return_value=False), self.assertRaises(lingua_voce.LinguaSbagliata):
            self._parla(en, [])
        with mock.patch.object(lingua_voce, "_modello", return_value=True), self.assertRaises(lingua_voce.LinguaSbagliata):
            self._parla(en, [{"it": .1, "en": .9}] * 2)

    def test_servizio_voci_assente(self):
        """n097 22/12: Edge TTS chiudeva la connessione sull'hindi e si perdeva il video in tutte le lingue."""
        frase, ultima, giu = "Laika parte da sola verso lo spazio", "it-IT-DiegoNeural", OSError("close code 1006")

        def prova(risposte):
            with mock.patch.object(lingua_voce.editor, "voce_ai", side_effect=risposte), \
                    mock.patch.object(lingua_voce, "sentita", return_value={}), \
                    mock.patch.object(lingua_voce.time, "sleep") as pausa:
                try:
                    return lingua_voce.parla(frase, ultima, ultima, "a.mp3", "it"), pausa.call_count
                except lingua_voce.VoceAssente:
                    return None, pausa.call_count
        self.assertEqual(prova([giu, giu, [(0, 1, "x")]]), ([(0, 1, "x")], 2))
        self.assertEqual(prova([giu] * 4), (None, 3))
        self.assertTrue(issubclass(lingua_voce.VoceAssente, lingua_voce.LinguaSbagliata))  # fatti e top5 saltano la lingua

    def test_urdu_vale_hindi(self):
        self.assertIsNone(lingua_voce.altra_lingua(lingua_voce.quote([("ur", .7), ("hi", .2), ("en", .1)], ["en", "it", "es", "hi"]), "hi"))


if __name__ == "__main__":
    unittest.main()
