# Solo lettura: elenco dei post pubblicati (data, lingua, social, link) + miniature pubbliche YouTube/TikTok
# per controllare a occhio le copertine. Non manda niente su Telegram e non cambia niente.
import html, json, os, re, sys
import requests
sys.path.insert(0, os.path.dirname(__file__))
import comune, statistiche
from comune import RADICE, carica

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
OUT = os.path.join(RADICE, "controllo")
os.makedirs(OUT, exist_ok=True)
st = carica(os.path.join(RADICE, "pubblica.json"), {})
tutti = comune.gruppi()
righe, visti = [], set()
for x in sorted(st.get("log") or [], key=lambda x: x.get("data", "")):
    if x.get("esito") != "ok":
        continue
    g = tutti.get(x.get("gruppo")) or {}
    lingua = x.get("lingua", "")
    titolo = ((g.get("versioni") or {}).get(lingua) or {}).get("titolo") or g.get("titolo", "")
    voci = [("youtube", f"https://youtube.com/shorts/{y}", None) for y in x.get("yt") or []]
    for pid in x.get("buffer") or []:
        if pid in visti:
            continue
        visti.add(pid)
        m, link = statistiche.metriche_buffer(pid, lingua)
        serv = statistiche.servizio_da_link(link) or (next(iter(m), "") if m else "")
        voci.append((serv, link or "", pid))
    for serv, link, pid in voci:
        r = {"data": x.get("data", "")[:16], "lingua": lingua, "social": serv, "link": link, "buffer": pid,
             "gruppo": x.get("gruppo"), "creato": (g.get("creato") or "")[:16], "titolo": titolo,
             "solo": x.get("solo"), "errori": x.get("errori")}
        n = len(righe)
        try:
            img = None
            if serv == "youtube" and statistiche.YT_ID.search(link):
                yid = statistiche.YT_ID.search(link).group(1)
                for nome in ("oardefault.jpg", "maxresdefault.jpg", "hqdefault.jpg"):
                    q = requests.get(f"https://i.ytimg.com/vi/{yid}/{nome}", timeout=30)
                    if q.ok and len(q.content) > 2000:
                        img = q.content; break
            elif serv == "tiktok" and link:
                pulito = link.split("?")[0].replace("://tiktok.com", "://www.tiktok.com")
                t = requests.get("https://www.tiktok.com/oembed", params={"url": pulito}, timeout=30,
                                 headers={"User-Agent": UA}).json()
                if t.get("thumbnail_url"):
                    img = requests.get(t["thumbnail_url"], timeout=30).content
            elif serv == "instagram" and link:
                h = requests.get(link, timeout=30, headers={"User-Agent": "facebookexternalhit/1.1"}).text
                mm = re.search(r'property="og:image" content="([^"]+)"', h)
                if mm:
                    img = requests.get(html.unescape(mm.group(1)), timeout=30).content
            if img:
                r["miniatura"] = f"{n:03d}_{lingua}_{serv}.jpg"
                open(os.path.join(OUT, r["miniatura"]), "wb").write(img)
            else:
                print("   miniatura non trovata", serv, link)
        except Exception as e:
            print("   miniatura errore", serv, str(e)[:100])
            r["miniatura_errore"] = str(e)[:120]
        righe.append(r)
        print(r["data"], lingua, serv, link, r.get("miniatura", "-"), titolo[:50])
json.dump(righe, open(os.path.join(OUT, "elenco.json"), "w"), ensure_ascii=False, indent=1)
print("post:", len(righe))
