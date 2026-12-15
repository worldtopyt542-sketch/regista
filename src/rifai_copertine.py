# Copertine nuove (titolo corto, max 4 righe) per i post gia' pubblicati da correggere a mano (Fra 15/12).
# Legge controllo/elenco.json + controllo/titoli_corti.json, scarica i video (Telegram, poi Release) e scrive
# controllo/copertine/<social>-<lingua>/<data>_<titolo>.jpg. Non pubblica e non manda niente.
import json, os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(__file__))
import comune, copertina, editor, pubblica
from comune import RADICE

C = os.path.join(RADICE, "controllo")
r = json.load(open(os.path.join(C, "elenco.json")))
corti = json.load(open(os.path.join(C, "titoli_corti.json")))
copertina._CORTI.update(corti)
SOLO = {int(x) for x in os.environ.get("SOLO_IDX", "").split(",") if x}
IG = {int(x) for x in os.environ.get("INSTAGRAM_IDX", "").split(",") if x}
tutti = comune.gruppi()
token = os.environ.get("TELEGRAM_BOT_TOKEN")
video_di, fatti, errori = {}, 0, []
for i, x in enumerate(r):
    soc, l = x["social"], x["lingua"]
    if x["data"] < "2026-12-10" or not (soc in ("youtube", "tiktok") or i in IG):
        continue
    if SOLO and i not in SOLO:
        continue
    g = tutti.get(x["gruppo"])
    if not g:
        errori.append(f"{i} gruppo mancante"); continue
    k = (x["gruppo"], l)
    try:
        if k not in video_di:
            v = (g.get("versioni") or {}).get(l) or {}
            video_di[k] = pubblica.scarica_video(token, v["file_id"], g, l)
        titolo = x["titolo"]
        slug = re.sub(r"[^\w]+", "-", copertina.titolo_corto(titolo, l, chiave=""), flags=re.U).strip("-")[:50]
        cart = os.path.join(C, "copertine", f"{soc}-{l}")
        os.makedirs(cart, exist_ok=True)
        out = os.path.join(cart, f"{x['data'][:10]}_{x['data'][11:13]}{x['data'][14:16]}_{slug}.jpg")
        editor.LINGUA = l
        copertina.crea(video_di[k], titolo, out, (g.get("variante") or {}).get("palette"), cartella=tempfile.mkdtemp(),
                       pulita=False, piattaforma=soc)
        fatti += 1
        print("ok", out)
    except Exception as e:
        errori.append(f"{i} {soc} {l} {x['titolo'][:40]}: {str(e)[:150]}")
        print("ERRORE", errori[-1])
print("fatte", fatti, "errori", len(errori))
open(os.path.join(C, "errori.txt"), "w").write("\n".join(errori))
