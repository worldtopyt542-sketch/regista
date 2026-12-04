"""Carosello di voto: un video alla volta, 👍/👎 per passare al prossimo (senza rete: Telegram finto)."""
import os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import carosello  # noqa: E402


def gruppo(gid, nuovo=True):
    return {"id": gid, "titolo": f"Video {gid}", "carosello": nuovo, "nota": "Fonti ok",
            "versioni": {c: {"titolo": f"{gid} {c}", "file_id": f"f_{gid}_{c}"} for c in ("en", "it", "es")}}


class Carosello(unittest.TestCase):
    def setUp(self):
        self.chiamate = []
        self.prossimo = 100

        def finto(token, metodo, **dati):
            self.chiamate.append((metodo, dati))
            self.prossimo += 1
            return {"message_id": self.prossimo}
        self.p = mock.patch.object(carosello, "_tg", side_effect=finto)
        self.p.start()
        self.tutti = {"a": gruppo("a"), "b": gruppo("b"), "vecchio": gruppo("vecchio", nuovo=False)}
        self.st = {"feedback": [], "gruppi_fatti": []}

    def tearDown(self):
        self.p.stop()

    def premi(self, dato, chat=1):
        q = {"id": "q", "data": dato, "message": {"chat": {"id": chat}, "message_id": 101}, "from": {"id": chat}}
        gid = dato.split(":")[2] if dato.count(":") >= 2 else None

        def voto(v):
            self.st["feedback"].append({"gruppo": gid, "chi": "Fra", "chat": chat, "voto": v})
        return carosello.bottone("t", self.st, q, self.tutti, voto)

    def test_un_video_alla_volta_e_si_avanza_solo_votando(self):
        carosello.giro("t", self.st, self.tutti, [1])
        self.assertEqual([c[0] for c in self.chiamate], ["sendVideo"])  # un solo messaggio, solo i video nuovi
        self.assertEqual(self.chiamate[0][1]["video"], "f_a_en")
        self.assertEqual(self.st["carosello"]["1"]["coda"], ["a", "b"])
        self.premi("car:l:it")  # cambiare lingua non fa avanzare
        carosello.giro("t", self.st, self.tutti, [1])
        self.assertEqual(self.chiamate[-1][0], "editMessageMedia")
        self.assertEqual(self.chiamate[-1][1]["media"]["media"], "f_a_it")
        self.premi("car:su:a")
        carosello.giro("t", self.st, self.tutti, [1])
        self.assertEqual(self.chiamate[-1][1]["media"]["media"], "f_b_it")  # stesso messaggio, video dopo
        self.assertEqual(self.st["feedback"][-1]["voto"], "su")

    def test_voto_su_video_gia_passato_ignorato_e_indietro(self):
        carosello.giro("t", self.st, self.tutti, [1])
        self.premi("car:giu:a")
        self.assertIsNone(self.premi("car:su:a"))  # doppio tocco: niente doppio voto
        self.assertEqual(len(self.st["feedback"]), 1)
        self.premi("car:indietro")
        self.assertEqual(self.st["carosello"]["1"]["coda"][0], "a")

    def test_approva_vale_come_like_e_passa_al_pubblicatore(self):
        carosello.giro("t", self.st, self.tutti, [1])
        self.assertEqual(self.premi("car:ok:a"), "ok:a")
        self.assertEqual(self.st["feedback"][-1]["voto"], "su")

    def test_fine_coda_e_vota_rimanda_in_fondo_anche_i_vecchi(self):
        carosello.giro("t", self.st, self.tutti, [1])
        self.premi("car:su:a")
        self.premi("car:su:b")
        carosello.giro("t", self.st, self.tutti, [1])
        self.assertEqual(self.chiamate[-1][0], "editMessageCaption")
        carosello.avvia("t", self.st, 1, self.tutti, [1])
        self.assertEqual(self.st["carosello"]["1"]["coda"], ["vecchio"])
        self.assertEqual([c[0] for c in self.chiamate[-2:]], ["deleteMessage", "sendVideo"])

    def test_risposta_vocale_al_carosello(self):
        carosello.giro("t", self.st, self.tutti, [1])
        msg = self.st["carosello"]["1"]["msg"]
        self.assertEqual(carosello.gid_mostrato(self.st, 1, msg), "a")
        self.assertIsNone(carosello.gid_mostrato(self.st, 1, msg + 5))

    def test_ogni_membro_ha_la_sua_coda(self):
        self.st["feedback"].append({"gruppo": "a", "chi": "Jaja", "chat": 2, "voto": "su"})
        carosello.giro("t", self.st, self.tutti, [1, 2])
        self.assertEqual(self.st["carosello"]["2"]["coda"], ["b"])
        _, _, testo, _ = carosello.vista(self.st, 1, self.tutti, [1, 2])
        self.assertIn("👍 Jaja", testo)


if __name__ == "__main__":
    unittest.main()
