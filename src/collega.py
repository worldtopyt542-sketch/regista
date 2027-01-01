# ==== Collega un canale al nostro pubblicatore: l'unico passo con le mani di una persona ====
# Il metodo: tu crei il canale (username, password, foto) e lo colleghi UNA volta con questo comando sul tuo PC.
# Il login lo fai tu nella pagina ufficiale del social (la password non passa mai da qui ne' da Claude);
# lo script prende il token e lo mette da solo nei secret di GitHub con `gh` (se c'e'), poi fa tutto il bot.
# Uso (nella cartella di regista):
#   python src/collega.py youtube it client.json     (JSON del client OAuth Google, una volta per progetto)
#   python src/collega.py instagram it               (incolli il token generato nel pannello dell'app Meta)
#   python src/collega.py tiktok it                  (servono TIKTOK_CLIENT_KEY e TIKTOK_CLIENT_SECRET nell'ambiente)
# Canale di un altro tema nello stesso repo: aggiungi --prefisso CUCINA_ (secret IG_TOKEN_CUCINA_IT ecc.)
import getpass, os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import diretto


def metti_secret(nome, valore):
    """Scrive il secret nel repo con la GitHub CLI; senza gh lo stampa da incollare in Settings > Secrets > Actions."""
    if shutil.which("gh"):
        r = subprocess.run(["gh", "secret", "set", nome, "--body", valore], capture_output=True, text=True)
        if r.returncode == 0:
            print(f"   ✅ secret {nome} salvato su GitHub")
            return True
        print(f"   gh non ha salvato {nome}: {r.stderr.strip()[:200]}")
    # mai il valore a schermo (finirebbe nei log o nell'output di un assistente): va in un file leggibile solo da te
    cartella = os.path.join(os.path.expanduser("~"), ".regista-secret")
    os.makedirs(cartella, mode=0o700, exist_ok=True)
    percorso = os.path.join(cartella, nome)
    with os.fdopen(os.open(percorso, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write(valore)
    print(f"   Mettilo a mano in Settings > Secrets > Actions come {nome}: il valore e' nel file {percorso} "
          f"(cancellalo dopo)")
    return False


def collega(social, lingua, argomenti):
    suf = diretto.suffisso(lingua)
    if social == "youtube":
        import youtube_diretto
        if not argomenti:
            sys.exit("Serve il JSON del client OAuth Google: python src/collega.py youtube it client.json")
        r = youtube_diretto.autorizza(argomenti[0], stampa=False)
        canale = r.get("canale") or "nome non letto: YouTube Data API v3 e' attiva nel progetto Google?"
        if input(f"   Canale scelto: {canale}. E' quello {lingua.upper()}? [s/N] ").strip().lower() not in ("s", "si", "sì"):
            sys.exit("Niente salvato: rilancia il comando e scegli il canale giusto.")
        metti_secret("YT_CLIENT_ID", r["YT_CLIENT_ID"])
        metti_secret("YT_CLIENT_SECRET", r["YT_CLIENT_SECRET"])
        metti_secret(f"YT_REFRESH_TOKEN_{suf}", r["refresh"])
    elif social == "instagram":
        import instagram_diretto
        print("Pannello app Meta > Instagram > Configurazione API > Genera token, per l'account giusto.\n"
              "Permessi: instagram_business_basic, instagram_business_content_publish e "
              "instagram_business_manage_insights (quest'ultimo serve ai numeri veri, src/analista.py).")
        tok = getpass.getpass("Incolla il token (non si vede mentre scrivi): ").strip()
        os.environ[f"IG_TOKEN_{suf}"] = tok
        nome = instagram_diretto._chiama("GET", "me", fields="username", access_token=tok).get("username")
        print(f"   Token valido per @{nome}")
        metti_secret(f"IG_TOKEN_{suf}", tok)
    elif social == "tiktok":
        import tiktok_diretto
        metti_secret(f"TIKTOK_REFRESH_TOKEN_{suf}", tiktok_diretto.autorizza(stampa=False))
    else:
        sys.exit("Social: youtube, instagram o tiktok")
    print(f"Fatto. I numeri veri di questo canale si leggono da subito (src/analista.py). Per PUBBLICARE senza Buffer "
          f"'{social}' deve stare anche in config pubblica.diretto.")


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--prefisso" in a:
        i = a.index("--prefisso")
        diretto.PREFISSO = a[i + 1]
        a = a[:i] + a[i + 2:]
    if len(a) < 2:
        sys.exit(__doc__ or "Uso: python src/collega.py <youtube|instagram|tiktok> <lingua> [client.json] [--prefisso X_]")
    collega(a[0], a[1], a[2:])
