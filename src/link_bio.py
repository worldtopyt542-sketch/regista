# ==== LINK IN BIO: pagina con affiliazioni spazio, una per lingua (Andrea 13/12, PERCORSO Target 7) ====
# Uso: python src/link_bio.py  -> docs/link/<lingua>.html + docs/link/logo.png (GitHub Pages da /docs).
# Dati in config.json -> link_bio.<lingua>: mercato Amazon, tag affiliato, titolo, nota di trasparenza, voci.
# Le voci sono ricerche Amazon (non prodotti precisi): non scadono e non vanno ricontrollate.
import html, os, sys, urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comune  # noqa: E402

USCITA = os.path.join(comune.RADICE, "docs", "link")
COLORI = {"giallo": "#FFD401", "turchese": "#04EFD3", "arancio": "#FF9F1C", "zafferano": "#FF7A00"}  # = editor.PALETTE
BLU_NOTTE = "#011933"


def link(mercato, ricerca, tag=""):
    q = {"k": ricerca}
    if tag:
        q["tag"] = tag
    return f"https://www.{mercato}/s?{urllib.parse.urlencode(q)}"


def pagina(lingua, dati, brand):
    colore = COLORI.get((brand.get("colori_lingua") or {}).get(lingua), brand.get("colore", "#FFD400"))
    e = html.escape
    voci = "\n".join(
        f'<a class="voce" href="{e(link(dati["mercato"], q, dati.get("tag", "")))}" rel="sponsored noopener" target="_blank">'
        f'<span>{e(ico)}</span>{e(testo)}</a>' for ico, testo, q in dati["voci"])
    return f"""<!DOCTYPE html>
<html lang="{lingua}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(brand["nome"])}</title>
<style>
body{{margin:0;min-height:100vh;background:{BLU_NOTTE};color:#fff;font-family:system-ui,-apple-system,"Segoe UI",sans-serif;
display:flex;flex-direction:column;align-items:center;padding:32px 16px;box-sizing:border-box}}
img{{width:96px;height:96px;border-radius:50%;border:3px solid {colore}}}
h1{{font-size:20px;margin:12px 0 4px}} h2{{font-size:16px;font-weight:600;color:{colore};margin:0 0 20px}}
.voce{{display:flex;gap:12px;align-items:center;width:100%;max-width:420px;box-sizing:border-box;margin:6px 0;padding:14px 18px;
border-radius:14px;background:#ffffff14;border:1px solid {colore}66;color:#fff;text-decoration:none;font-weight:600}}
.voce:hover{{background:{colore};color:{BLU_NOTTE}}} .voce span{{font-size:22px}}
p{{max-width:420px;font-size:12px;opacity:.7;text-align:center;margin-top:24px}}
</style></head><body>
<img src="logo.png" alt="">
<h1>{e(brand["nome"])}</h1><h2>{e(dati["titolo"])}</h2>
{voci}
<p>{e(dati["nota"])}</p>
</body></html>
"""


def genera(cfg=None):
    cfg = comune.carica(comune.CONFIG, {}) if cfg is None else cfg
    brand = comune.brand(cfg)
    os.makedirs(USCITA, exist_ok=True)
    logo = os.path.join(comune.RADICE, brand.get("logo_icona") or "")
    if os.path.isfile(logo):
        from PIL import Image
        Image.open(logo).convert("RGBA").resize((192, 192), Image.LANCZOS).save(os.path.join(USCITA, "logo.png"), optimize=True)
    fatte = []
    for lingua, dati in (cfg.get("link_bio") or {}).items():
        with open(os.path.join(USCITA, f"{lingua}.html"), "w", encoding="utf-8") as f:
            f.write(pagina(lingua, dati, brand))
        fatte.append(lingua)
        if not dati.get("tag"):
            print(f"[link_bio] {lingua}: manca il tag Amazon (link senza guadagno)")
    return fatte


if __name__ == "__main__":
    print("[link_bio] pagine:", ", ".join(genera()))
