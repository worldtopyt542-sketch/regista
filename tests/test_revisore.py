"""Agent revisore e statistiche delle views: senza rete e senza chiavi."""
import datetime as dt, os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import comune, pubblica, revisore, statistiche  # noqa: E402

CFG = {"brand": {"hashtag_fissi": ["#shorts"], "nome": "X", "nicchia": "space"},
       "revisore": {"auto_pubblica_sopra": 80, "max_auto_al_giorno": 6}}


def gruppo():
    return {"id": "g1", "titolo": "5 Biggest Stars", "formato": "facts", "critic_ok": True, "versioni": {
        "en": {"titolo": "Get ready to delve into the 5 biggest stars!!!", "descrizione": "In this video we explore stars.\n\n📚 Sources: nasa.gov",
               "hashtags": ["#space", "#stars", "#shorts"], "file_id": "a"},
        "it": {"titolo": "Le 5 stelle piu' grandi", "descrizione": "Stelle enormi. Quale ti sorprende?\n\n📚 Fonti: nasa.gov",
               "hashtags": ["#spazio", "#stelle", "#shorts", "#universo"], "file_id": "b"}}}


def gemini_finto(voti, titolo_en="5 Biggest Stars Ever Measured"):
    def f(chiave, prompt, temp=0.5):
        return {"versioni": {"en": {"titolo": titolo_en, "descrizione": "The 5 biggest stars in space. Which one shocked you?",
                                    "hashtags": ["#space", "#stars", "#astronomy", "#universe"]}},
                "voti": voti, "migliorie": ["titolo piu' naturale"]}
    return f


class Revisore(unittest.TestCase):
    def test_controlli_trovano_testo_da_ai(self):
        p = revisore.controlli(gruppo()["versioni"]["en"], "en")
        self.assertTrue(any("frasi da AI" in x for x in p))
        self.assertTrue(any("urlata" in x for x in p))
        self.assertTrue(any("domanda" in x for x in p))
        self.assertEqual(revisore.controlli(gruppo()["versioni"]["it"], "it"), [])

    def test_riscrittura_tiene_le_fonti_e_passa(self):
        g = gruppo()
        with mock.patch.object(revisore, "lezioni_testo", return_value="-"), mock.patch.object(revisore, "contesto_giudice", return_value=("-", "-")):
            rev = revisore.rivedi(g, "k", CFG, gemini_finto({k: 90 for k in revisore.PESI}))
        en = g["versioni"]["en"]
        self.assertEqual(en["titolo"], "5 Biggest Stars Ever Measured")
        self.assertTrue(en["descrizione"].endswith("📚 Sources: nasa.gov"))
        self.assertIn("#shorts", en["hashtags"])
        self.assertEqual(en["file_id"], "a")
        self.assertGreaterEqual(rev["punteggio"], 80)
        self.assertTrue(revisore.decidi_auto(g, CFG, {}, []))
        self.assertTrue(g["auto"])

    def test_numeri_inventati_rifiutati(self):
        g = gruppo()
        with mock.patch.object(revisore, "lezioni_testo", return_value="-"), mock.patch.object(revisore, "contesto_giudice", return_value=("-", "-")):
            revisore.rivedi(g, "k", CFG, gemini_finto({k: 90 for k in revisore.PESI}, "5 Stars 1,700 Times the Sun"))
        self.assertIn("delve", g["versioni"]["en"]["titolo"])

    def test_niente_auto_con_un_pollice_giu_o_senza_ai(self):
        g = gruppo()
        with mock.patch.object(revisore, "lezioni_testo", return_value="-"), mock.patch.object(revisore, "contesto_giudice", return_value=("-", "-")):
            revisore.rivedi(g, "k", CFG, gemini_finto({k: 95 for k in revisore.PESI}))
        self.assertFalse(revisore.decidi_auto(g, CFG, {}, [{"gruppo": "g1", "voto": "giu", "chi": "Fra"}]))
        g2 = gruppo()
        revisore.rivedi(g2, None, CFG)  # senza Gemini: mai auto
        self.assertFalse(revisore.decidi_auto(g2, CFG, {}, []))

    def test_giudice_separato_decide_il_voto(self):
        g = gruppo()
        chiamate = []

        def finto(chiave, prompt, temp=0.5):
            chiamate.append(prompt)
            if "harsh judge" in prompt:  # il giudice e' severo anche se la riscrittura si da' 99
                return {"voti": {k: 60 for k in revisore.PESI}, "motivo": "titolo generico"}
            return gemini_finto({k: 99 for k in revisore.PESI})(chiave, prompt, temp)
        with mock.patch.object(revisore, "lezioni_testo", return_value="-"), \
                mock.patch.object(revisore, "contesto_giudice", return_value=("-", "-")):
            rev = revisore.rivedi(g, "k", CFG, finto)
        self.assertEqual(len(chiamate), 2)
        self.assertLess(rev["punteggio"], 80)
        self.assertEqual(rev["giudizio"], "titolo generico")
        self.assertFalse(revisore.decidi_auto(g, CFG, {}, []))

    def test_senza_giudice_niente_auto(self):
        g = gruppo()

        def finto(chiave, prompt, temp=0.5):
            if "harsh judge" in prompt:
                raise RuntimeError("429")
            return gemini_finto({k: 99 for k in revisore.PESI})(chiave, prompt, temp)
        with mock.patch.object(revisore, "lezioni_testo", return_value="-"), \
                mock.patch.object(revisore, "contesto_giudice", return_value=("-", "-")):
            rev = revisore.rivedi(g, "k", CFG, finto)
        self.assertIn("giudizio AI non riuscito", rev["blocchi"])
        self.assertFalse(revisore.decidi_auto(g, CFG, {}, []))

    def test_tetto_giornaliero(self):
        oggi = dt.datetime.now(dt.timezone.utc).isoformat()
        tutti = {str(i): {"revisione": {"auto": True, "data": oggi}} for i in range(6)}
        g = gruppo()
        g["revisione"] = {"punteggio": 99, "blocchi": []}
        self.assertFalse(revisore.decidi_auto(g, CFG, tutti, []))

    def test_finestra_di_veto_nel_pubblicatore(self):
        adesso = dt.datetime.now(dt.timezone.utc)
        g = {"id": "g1", "auto": True, "revisione": {"auto": True, "data": (adesso - dt.timedelta(hours=1)).isoformat()}}
        with mock.patch.object(pubblica, "carica", return_value={"revisore": {"attesa_ore": 3}}):
            self.assertFalse(pubblica.auto_pronto(g, {"feedback": []}, adesso))
            self.assertTrue(pubblica.auto_pronto(g, {"feedback": []}, adesso + dt.timedelta(hours=3)))
            st = {"feedback": [{"gruppo": "g1", "voto": "giu"}]}
            self.assertFalse(pubblica.auto_pronto(g, st, adesso + dt.timedelta(hours=5)))

    def test_didascalia_rivista(self):
        cap = "vecchio\n\ndesc\n\n#a\n\n🔥 FACTS · EN · Credit: NASA"
        nuova = revisore.didascalia_rivista(cap, {"titolo": "Nuovo", "descrizione": "D?", "hashtags": ["#x"]})
        self.assertTrue(nuova.startswith("Nuovo"))
        self.assertTrue(nuova.endswith("🔥 FACTS · EN · Credit: NASA"))


class Statistiche(unittest.TestCase):
    def test_post_confronti_e_lezioni(self):
        vecchio = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=5)).isoformat()
        stat = {"post": {}}
        log = [{"esito": "ok", "gruppo": f"g{i}", "lingua": "en", "data": vecchio[:15] + str(i) + vecchio[16:], "yt": [], "buffer": []}
               for i in range(8)]
        tutti = {f"g{i}": {"titolo": t, "formato": "facts", "variante": {"palette": "blu" if i < 4 else "rosso"},
                           "versioni": {"en": {"titolo": t}}}
                 for i, t in enumerate(["5 Stars", "7 Moons", "3 Voids", "9 Suns", "Big stars", "Huge moons", "Dark voids", "Hot suns"])}
        self.assertEqual(statistiche.nuovi_post({"log": log}, tutti, stat), 8)
        self.assertEqual(statistiche.nuovi_post({"log": log}, tutti, stat), 0)  # niente doppioni
        for p in stat["post"].values():
            p["views"] = 1000 if any(c.isdigit() for c in p["titolo"]) else 100
            p["aggiornato"] = vecchio
        conf = statistiche.confronti(statistiche.maturi(stat))
        lezioni = statistiche.scrivi_lezioni(conf)
        self.assertTrue(any("WITH a number" in l for l in lezioni))
        self.assertIn("blu", statistiche.stile_da_views(conf)["palette_preferite"])

    def test_diagnosi_dice_perche_mancano_le_views(self):
        vecchio = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=5)).isoformat()
        stat = {"post": {str(i): {"data": vecchio, "yt": [], "buffer": ["b"], "metriche": {}, "aggiornato": vecchio}
                         for i in range(4)}}
        d = statistiche.diagnosi(stat)
        self.assertEqual(d["con_views"], 0)
        self.assertTrue(any("Buffer non restituisce" in x for x in d["problemi"]))
        stat["diagnosi"] = d
        self.assertIn("con views: 0", statistiche.resoconto(stat, statistiche.maturi(stat)))

    def test_stile_unito_vince_il_team(self):
        with mock.patch.object(comune, "linee_guida", return_value={"stile": {"palette_evitare": ["blu"]}}), \
                mock.patch.object(statistiche, "stile", return_value={"palette_preferite": ["blu", "verde"]}):
            s = comune.stile_unito()
        self.assertEqual(s["palette_preferite"], ["verde"])
        self.assertEqual(s["palette_evitare"], ["blu"])


if __name__ == "__main__":
    unittest.main()
