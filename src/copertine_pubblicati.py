# ==== COPERTINE DEI VIDEO GIA' PUBBLICATI (Fra 11/12) ====
# Per ogni post riuscito (pubblica.json -> log) trova il link vero dal post Buffer e la copertina giusta
# (Release "anteprime"). YouTube: la imposta con thumbnails.set (secret YT_CLIENT_ID/SECRET + YT_REFRESH_TOKEN_<LINGUA>;
# il canale deve essere verificato col telefono per le copertine personalizzate). Instagram e TikTok non lasciano
# cambiare la copertina via API dopo la pubblicazione: il bot manda su Telegram la lista da sistemare a mano nell'app.
import json, os, sys, tempfile
import requests

sys.path.insert(0, os.path.dirname(__file__))
import comune, pubblica, statistiche
from comune import RADICE, carica

THUMB = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"


def post_pubblicati(st, tutti):
    """[(gruppo, lingua, servizio, link)] dai post Buffer (e YouTube diretto) del log."""
    out, visti = [], set()
    for x in st.get("log") or []:
        g = tutti.get(x.get("gruppo"))
        if x.get("esito") != "ok" or not g:
            continue
        for yid in x.get("yt") or []:
            if yid not in visti:
                visti.add(yid)
                out.append((g, x["lingua"], "youtube", f"https://youtube.com/shorts/{yid}"))
        for pid in x.get("buffer") or []:
            if pid in visti:
                continue
            visti.add(pid)
            m, link = statistiche.metriche_buffer(pid, x["lingua"])
            servizio = next(iter(m), "") if m else ""
            link = link or ""
            servizio = ("youtube" if statistiche.YT_ID.search(link) else "instagram" if "instagram" in link
                        else "tiktok" if "tiktok" in link else servizio)
            if link and link not in visti:
                visti.add(link)
                out.append((g, x["lingua"], servizio, link))
    return out


def imposta_youtube(yid, jpg, lingua):
    import youtube_diretto
    if not youtube_diretto.attivo(lingua):
        return "manca il token YouTube di " + lingua.upper()
    with open(jpg, "rb") as f:
        r = requests.post(THUMB, params={"videoId": yid}, data=f.read(), timeout=120,
                          headers={"Authorization": "Bearer " + youtube_diretto.accesso(lingua), "Content-Type": "image/jpeg"})
    return "ok" if r.status_code < 300 else f"HTTP {r.status_code}: {r.text[:160]}"


def main():
    st = carica(os.path.join(RADICE, "pubblica.json"), {})
    tutti = comune.gruppi()
    nomi = pubblica.nomi_anteprime()
    fatti, a_mano, errori = [], [], []
    for g, lingua, servizio, link in post_pubblicati(st, tutti):
        nome = pubblica.nome_copertina(g, lingua, tiktok=(servizio == "tiktok"), nomi=nomi)
        titolo = ((g.get("versioni") or {}).get(lingua) or {}).get("titolo") or g.get("titolo", "")
        print(servizio, lingua, link, nome)
        if servizio == "youtube":
            jpg = pubblica.scarica_copertina(nome)
            yid = statistiche.YT_ID.search(link).group(1)
            esito = imposta_youtube(yid, jpg, lingua) if jpg else "copertina non trovata"
            (fatti if esito == "ok" else errori).append(f"YouTube {lingua.upper()} · {titolo[:50]}: {esito}")
        else:
            a_mano.append(f"{servizio.capitalize() or 'Post'} {lingua.upper()} · {titolo[:50]}\n  {link}\n  copertina: "
                          f"https://github.com/{os.environ.get('GITHUB_REPOSITORY', '')}/releases/download/anteprime/{nome}"
                          if nome else f"{servizio} {lingua.upper()} · {titolo[:50]}: copertina non trovata")
    testo = (f"🖼 Copertine dei video gia' pubblicati\n✅ YouTube sistemati: {len(fatti)}"
             + ("\n\n⚠️ Non riusciti:\n" + "\n".join(errori) if errori else "")
             + ("\n\n✋ Da cambiare a mano nell'app (Instagram e TikTok non lo permettono via API):\n" + "\n".join(a_mano)
                if a_mano else ""))
    print(testo)
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if token:
        for c in comune.destinatari():
            for i in range(0, len(testo), 3900):
                pubblica.tg(token, "sendMessage", chat_id=c, text=testo[i:i + 3900], disable_web_page_preview=True)


if __name__ == "__main__":
    main()
