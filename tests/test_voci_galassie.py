import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import fatti


class VociGalassie(unittest.TestCase):
    def test_riconosce_voci_femminili(self):
        self.assertTrue(fatti.voce_femminile("it-IT-IsabellaNeural"))
        self.assertTrue(fatti.voce_femminile("es-ES-ElviraNeural"))
        self.assertFalse(fatti.voce_femminile("it-IT-DiegoNeural"))
        self.assertFalse(fatti.voce_femminile("en-US-GuyNeural"))

    def test_galassie_e_webb(self):
        for t in ("La galassia di Andromeda", "James Webb ha visto", "JWST deep field", "Galaxias que chocan"):
            self.assertTrue(fatti.solo_maschili(t), t)
        self.assertFalse(fatti.solo_maschili("Buchi neri giganti"))

    def test_variante_senza_voci_femminili_sulle_galassie(self):
        cfg = fatti.comune.carica(fatti.CONFIG, {})
        for k in range(8):
            voci = fatti.variante(cfg, k, testo="La galassia piu' lontana vista dal James Webb")["voci"]
            for v in voci.values():
                self.assertFalse(fatti.voce_femminile(v), v)

    def test_altri_temi_restano_uguali(self):
        cfg = fatti.comune.carica(fatti.CONFIG, {})
        for k in range(4):
            self.assertEqual(fatti.variante(cfg, k)["voci"], fatti.variante(cfg, k, testo="Saturno e i suoi anelli")["voci"])


if __name__ == "__main__":
    unittest.main()
