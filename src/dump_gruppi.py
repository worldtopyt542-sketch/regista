# Solo lettura: per i gruppi dei post in controllo/elenco.json scrive nome copertina, palette, titoli, scaletta.
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import comune, pubblica
from comune import RADICE
r = json.load(open(os.path.join(RADICE, "controllo", "elenco.json")))
tutti = comune.gruppi()
nomi = pubblica.nomi_anteprime()
out = {}
for x in r:
    g = tutti.get(x["gruppo"]) or {}
    l = x["lingua"]
    k = f'{x["gruppo"]}:{l}'
    if k in out or not g:
        continue
    v = (g.get("versioni") or {}).get(l) or {}
    out[k] = {"nome": pubblica.nome_copertina(g, l, nomi=nomi), "nome_tiktok": pubblica.nome_copertina(g, l, tiktok=True, nomi=nomi),
              "variante": g.get("variante"), "titolo": v.get("titolo") or g.get("titolo"), "creato": g.get("creato"),
              "scaletta": g.get("scaletta"), "formato": g.get("formato"), "tipo": g.get("tipo"), "lingua": l,
              "breve": bool(v.get("file_id_breve"))}
json.dump(out, open(os.path.join(RADICE, "controllo", "gruppi.json"), "w"), ensure_ascii=False, indent=1)
json.dump(sorted(nomi), open(os.path.join(RADICE, "controllo", "anteprime.json"), "w"), indent=0)
print(len(out), "gruppi;", len(nomi), "asset")
