# Format di Planet Off Scale

Un solo stampo, tanti video: ogni format usa lo stesso **brand kit** (`config.json` → `brand`) e lo stesso
template grafico. Per un canale nuovo si cambiano solo brand, ricerche, temi e `assets/` (agent `nuovo-canale`).

![anteprima](assets/anteprima_format.png)

## Il template (uguale per tutti i format)
- 9:16 1080x1920, video al centro con sfondo sfocato dello stesso video.
- **Gancio** nel box giallo in alto per i primi 3 s (max 6 parole, maiuscolo).
- **Sottotitoli karaoke** (parola pronunciata nel colore del brand), zona sicura sopra i pulsanti dei social.
- **Logo** in alto a sinistra del video (bollino generato da `src/logo.py`: pianeta con l'anello che esce dal cerchio, l'anello prende l'accento della palette; sulle copertine la scritta completa, stesso colore) + **barra di avanzamento a cornice**: il bordo del video si colora col tempo, dall'angolo in alto a sinistra in senso antiorario (giu', destra, su, sinistra) fino a chiudersi alla fine. Il credito delle fonti sta nella descrizione del post (`fatti.credito_a_schermo: false`; true lo rimette in sovrimpressione).
- **Credito** sempre visibile ("Clip: Autore (CC BY)" / "Footage: NASA").
- **Invito a seguire** negli ultimi 2,5 s, tradotto per lingua (`brand.cta`).
- Volume a -14 LUFS, controllato dal Critic.
- Un avatar per lingua (`assets/avatar_<lingua>.png`, `python src/avatar.py`): stessa matrice, etichetta EN/IT/ES nel colore del canale.
- Foto profilo dei social (YouTube, TikTok, Instagram) per lingua: `python src/profilo_social.py` -> `assets/profilo_social_<lingua>.png` 800x800, sfondo bianco, logo, bollino della lingua nel colore del canale, PLANET + pillola OFFSCALE (modello HI, Andrea 12/12: si parte da qui per ogni canale nuovo). Copertina YouTube: `python src/banner.py`.
- Logo ufficiale (`brand.logo_icona`, 09/12): filigrana in alto a sinistra, copertine e foto profilo della chiusura (`python src/logo.py` rifà bollino, scritta e `assets/profilo_<lingua>.png`).
- Un colore del logo per canale (`brand.colori_lingua`): EN giallo, IT turchese, ES arancio, su blu notte. Vince sulla palette a rotazione.
- Rifare video gia' fatti: workflow "Off Scale Facts" con `numero` (es. 1-12) e `poi` (es. 13-70): a blocchi di `blocco`, si rilancia da solo; i file vecchi escono dalla Release solo quando c'e' quello nuovo.
- Canale di punta (Hindi, Fra 12/12): workflow "Off Scale Facts" con `numero` = `ammiraglia` e `lingue` = `hi` rifa' in sola versione Hindi i video migliori ancora da fare (prima le views vere, poi le classifiche estreme), a blocchi di `blocco`, fino a `pubblica.ammiraglia.massimo`. Nei gruppi con tutte le lingue l'Hindi esce per primo.
- What If (Fra 12/12): `formato` = `whatif` (scaletta n109-n118): scenario ipotetico con fisica vera in 5 passi, timbro "WHAT IF?" nel gancio, il testo lungo (60-90 s) e' il video su tutti i social. Prova: `numero` = `109`.

## Format attivi
| Format | Da dove | Cosa | Quanti | Dove nel codice |
|---|---|---|---|---|
| **Clip** | video YouTube CC BY ≥ 1M views | 12-35 s del momento migliore, scelto da Gemini guardando audio **e fotogrammi** | 8/giorno × lingue | `src/clipper.py` |
| **Top 5** | stesso video CC BY | countdown di 5 momenti con voce narrante | 2/giorno (EN) | `src/top5.py` |
| **Cosmic Drift** (prova) | galassie e nebulose generate da noi, pianeti 3D, foto NASA grandi | ~40 s di viaggio lento e contemplativo: 4 inquadrature in dissolvenza, musica chill originale, zero testo o un nome piccolo per inquadratura | da decidere | `src/ambient.py` |
| **Off Scale Facts** | NASA (pubblico dominio) + ESA/Hubble, ESA/Webb, ESO (CC BY 4.0) + Pixabay/Pexels | 5 fatti veri "fuori scala" con voce narrante e fonti da controllare | 1/giorno × lingue | `src/fatti.py` |
| **Caroselli** | stessi soggetti della scaletta gia' fatti in video + foto NASA (pubblico dominio) | 7 slide da sfogliare: copertina col gancio (mai il #1), 5 fatti, domanda e "salva"; Instagram 1080x1350 e TikTok foto 1080x1920 (zona sicura) | 1/giorno × lingue | `src/caroselli.py` |

Un ✅ su Telegram approva **tutte le lingue** del video. Con `pubblica.auto_pubblica_sopra` (es. 75) le clip con
punteggio alto e Critic OK vanno in programma da sole. Ogni lingua esce sui **suoi** canali (`pubblica.canali`).

## Prossimi format (idee, in ordine di facilità)
1. **Scale Check** — "Quanto e' grande davvero?": un oggetto (stella, balena, vulcano) confrontato con cose note,
   barre/sagome disegnate da ffmpeg sopra filmati NASA/Pixabay. Riusa `fatti.py` con un prompt diverso.
2. **Launch Recap** — ogni lancio della settimana in 30 s, dai video NASA/SpaceX con licenza libera.
3. ~~**Animal POV**~~ — abbandonato: dal 09/12 il canale e' solo spazio.
4. **Then vs Now** — immagini NASA dello stesso luogo in anni diversi (ghiacciai, laghi, citta' di notte).
5. **Versione lunga TikTok (65-75 s)** — ogni Facts ha anche una versione con una frase "extra" per fatto e le stesse clip; va SOLO su TikTok, che paga solo i video da 1 minuto (Creator Rewards: 10.000 follower, 100.000 views in 30 giorni). Se esce sotto i 61 s si usa la corta. `config.json -> fatti.tiktok_lungo`.

## Regole che non cambiano
- Solo **YouTube CC BY** (licenza ricontrollata via API anche per i link mandati a mano) o **NASA**.
- Nel post: autore, link all'originale, licenza, "edited" (`comune.attribuzione`).
- Niente loghi/scritte di altri canali, niente musica protetta in primo piano.


## Shorts di riferimento

Workflow "Analizza Shorts di riferimento" (`src/riferimenti.py`): incolli i link, Gemini guarda i video e scrive la ricetta (hook, battute, ritmo, testi, voce, finale) in `riferimenti/`, piu' una sintesi unica da applicare al format.

**Ricetta ricavata (4 Shorts di Fra, 28/11), applicata a Off Scale Facts:** 45-55 s, tono cupo e misterioso;
gancio con domanda retorica o "These are the 5 ..." + sfida; testata fissa in alto per tutto il video; per ogni
voce numero grande + nome (`"nome"` nel copione); karaoke 3 parole bianco/giallo; lampo bianco + whoosh a ogni
cambio scena; tappeto dark ambient generato da ffmpeg; finale aperto che rimanda al gancio (loop), niente CTA
(`fatti.cta_finale`, `fatti.musica` in config.json). Prova locale: `python src/anteprima.py facts`.
Prossimo format suggerito dai riferimenti: **Space Sounds** (sonificazioni NASA vere come payoff finale).

## Scale Check (formato `scala`)

Confronti di grandezza animati, disegnati da noi (`src/scala.py`, nessuna licenza di terzi): 5 oggetti veri di
`scala.json` (diametri in km con la fonte, "~" per le stelle giganti) dal piu' piccolo al piu' grande, allineati al
centro. Ogni voce parte dall'oggetto precedente e la telecamera si allontana finche' il nuovo entra tutto (il gigante
arriva come un muro); il finale va dal primo a tutti insieme. Sotto ogni oggetto la misura, il nome lo mette il
montaggio nella lingua del video. Prova: `python src/scala.py earth jupiter sun betelgeuse` (PNG in anteprima/) o
workflow "Off Scale Facts" con `formato` = `scala`. Nuovi confronti: aggiungere oggetti a `scala.json` e voci in scaletta.
Immagini (Fra, 05/12: "piu' definite, prendi immagini vere"): per ogni oggetto con `foto` in `scala.json` si cerca la foto
NASA (pubblico dominio: SDO per il Sole, Blue Marble, Voyager, New Horizons...) e se c'e' un disco intero, rotondo e
grande lo si ritaglia e lo si usa (credito NASA nel post); altrimenti sfera 3D con la texture dei pianeti di `pianeti.py`
(crateri, fasce, nuvole) e luce da sinistra; le stelle hanno granulazione e bordo piu' scuro. Sprite a 1400 px.

## Space Sounds (formato `suoni`)

Countdown di 5 suoni veri: la voce annuncia la voce (8-12 parole, finisce con "Listen."), poi si sentono 3,5 s del
suono vero dalla NASA Image and Video Library (`media_type=audio`, pubblico dominio), preso dal punto piu' forte
(`fonti.nasa_suono`), con il timbro "REAL SOUND / SUONO VERO / SONIDO REAL" mentre suona. Niente musica di sottofondo
e niente avatar sulle voci col suono, cosi' si sente pulito. Se per una voce non c'e' un suono NASA, la voce resta
normale. Niente podcast o puntate parlate: il titolo deve nominare il soggetto (`fonti.pertinente`). Se la Image
Library non ha niente si cercano le sonificazioni di NASA SVS (`fonti.svs_suono`). Sotto `fatti.suoni_minimi` (3)
suoni veri il video si salta. Credito "NASA (sound)" nella descrizione. Durata del suono: `fatti.secondi_suono`. Prova: workflow
"Off Scale Facts" con `formato` = `suoni`.

## Scaletta (100 video spazio)

`scaletta.json`: 100 idee in ordine (categoria, titolo, gancio, 5 voci, formato `top5` / `storia` / `suoni`).
Off Scale Facts la segue prima dei temi a caso e segna le fatte in `archivio.json -> scaletta_fatte`.
Per provare un formato: workflow "Off Scale Facts" con `formato` (es. `storia`) o `numero` (es. `42`).
Filmati: il workflow "Controlla i filmati della scaletta" (`src/copertura.py`) cerca ogni voce su NASA e Pexels (4K verticale) e segnala i video con meno di 4 voci coperte. NASA si scarica in `~large` (1080p) o `~orig`, mai sotto 1080p.

Qualita': un filmato entra solo se il ritaglio 9:16 e' alto almeno 1080 px (foto: 1600), quindi niente 720p ingrandito; NASA mai sotto 1080p; Gemini scarta anche i fotogrammi sgranati o sfocati. Se per un tema spaziale non c'e' un filmato nitido e pertinente, `src/animazione.py` genera una nebulosa 4K originale (nessuna licenza di terzi) invece di un filmato a caso; se il tema e' un pianeta (o la Luna), `src/pianeti.py` genera il pianeta in 3D che ruota. Fra le fonti c'e' anche NASA SVS (`fonti.svs`): visualizzazioni scientifiche 1080p-4K di pubblico dominio.
Foto vere (Fra 22/12): per ogni voce lo sceneggiatore indica il `soggetto` (titolo della voce di Wikipedia: Laika, Ham (chimpanzee), Sputnik 1) e lo `scienziato` della scoperta. `src/foto_vere.py` cerca su Wikipedia, NASA e Wikimedia Commons, controlla la licenza sulla scheda di ogni foto (pubblico dominio, CC0, CC BY) e fa scegliere a Gemini quella giusta: prima una foto vera, poi una statua, un francobollo o una replica. La foto riempie tutta la pagina, centrata sul soggetto (Gemini ne da' il riquadro); se il soggetto e' piu' largo della pagina la foto scorre e si ferma sul viso. Il viso sta sempre fra titolo (o numero dei Top 5) e sottotitoli: se la foto non ha spazio sopra si abbassa e l'alto continua riflesso e sfocato. Le foto piccole si ingrandiscono e ripuliscono con `src/nitidezza.py` (al massimo 4 volte). In copertina e nei caroselli riempiono la larghezza e sfumano dietro a titoli e testi. Si spegne con `fatti.foto_vere` = false. Se Wikimedia e' occupata si riprova dopo 1, 4 e 10 minuti; se la foto del protagonista manca ancora, il video resta fermo (`foto_mancanti`, blocco del revisore) e decide una persona.
Foto NASA: quando i video NASA non bastano o sono sporchi, si usano le foto ad alta risoluzione della NASA Image Library (Hubble, Webb, sonde), trasformate in clip verticali con zoom lento; le foto sotto 1000 px si scartano.

### Look variato e prove (dicembre 2026)

- **Palette** (`editor.PALETTE`, ordine in `fatti.palette`): ogni video cambia colore di numero, parola detta, cornice e box del titolo.
- **Cornice**: il tratto gia' percorso e' semitrasparente (60%).
- **Testo del post per piattaforma** (`src/testi_post.py`, 09/12): YouTube = titolo con emoji del soggetto e #shorts + 2 hashtag del soggetto (i primi 3 li mostra sopra il titolo); TikTok = prima riga gancio con emoji, 4 hashtag del soggetto + #planetoffscale, niente #shorts; Instagram = come TikTok + invito "💾 Salvalo · 📤 Mandalo a..." (`brand.invito_instagram` per cambiarlo). Crediti e fonti sempre.
- **Riquadro fonte**: "SOURCE: NASA" (FONTE/FUENTE) in UN solo riquadro arrotondato, piccolo in basso a sinistra, solo per NASA, ESA/Hubble, ESA/Webb, ESO. Niente loghi delle agenzie: il loro uso e' regolato e farebbe pensare a un'approvazione.
- **Copertina** (`src/copertina.py`): per ogni lingua, dalla clip del #1, titolo nei colori del video; va su Telegram come cover e nella Release `anteprime`.
- **Avatar parlante** (`src/robot.py`): robottino a blocchi disegnato da noi, bocca a tempo con la voce, in basso a destra; uno ogni `fatti.avatar_ogni` video.
- **Voci** (`fatti.voci_prova`) e **musiche** (`src/musica.py`, `fatti.musiche`) ruotano. Le musiche sono sintetizzate da noi e si ispirano solo a composizioni in pubblico dominio (Strauss, Holst, Satie, "Twinkle Twinkle"); mai brani protetti.
- Su Telegram ogni video riporta la "Variante di prova" (palette, musica, voci, avatar), cosi' chi approva sceglie le combinazioni migliori.

## Cosmic Drift (ambient, dicembre 2026)

Video "da guardare e basta": niente voce, niente karaoke, niente cornice. `src/ambient.py` monta 4 inquadrature
lente (~11 s) in dissolvenza incrociata, con dissolvenza dal nero e al nero (si guarda in loop):
- **galassia**: spirale generata (bracci logaritmici, polveri, regioni rosa), inclinata, che ruota piano mentre la camera si avvicina;
- **nebulosa**: la nebulosa 4K di `animazione.py` con volo in avanti e stelle davanti piu' veloci (parallasse);
- **pianeta**: il pianeta 3D di `pianeti.py`;
- **foto**: foto NASA grande (Webb/Hubble, pubblico dominio) attraversata con una panoramica lenta; se manca, nebulosa.
Camera sub-pixel e fotogrammi disegnati a 2160x3840 poi ridotti a 1080x1920 (crf 16): nitido, niente sfarfallio.
Musiche nuove in `musica.py`: `deriva` (organo e piano lenti) e `nebbia` (pad e campanelle), originali, -16 LUFS.
Testo (scelto da Fra il 05/12: `poco`): `poco` = nome piccolo di ogni inquadratura tradotto per lingua; `zero` = nessuna scritta (stesso file per tutte le lingue).
Le inquadrature generate sono animazioni artistiche: la descrizione del post lo dice sempre.
Marchio e CTA (Fra, 05/12): logo in alto a sinistra e negli ultimi 3,5 s la stessa schermata finale di Facts
(`chiusura.py`, animata dal 09/12: il video si sfoca, entra la foto profilo del canale con il "+", un tocco su LIKE
fa volare i cuoricini, un tocco su FOLLOW lo fa diventare FOLLOWING, sotto le icone dei canali).
- **Barra di avanzamento**: la testa alterna fra i video la stellina e un razzo che punta sempre dove va (`editor.TESTA_BARRA`).
Per chi segue #space #nasa #stars #universe: si parte subito sull'immagine (niente nero), una riga di gancio nei primi
2,5 s ("Alza il volume", "40 secondi di puro universo"...), titolo col nome del pianeta o della foto ("Alla deriva
verso Saturno 🌌 | spazio rilassante"), domanda per i commenti, hashtag #space #universe #stars #galaxy #cosmos
(+ #nasa solo se ci sono foto NASA). `ambient.gancio` / `ambient.chiusura` false li spengono.
I viaggi stanno in `config.json -> ambient.viaggi`; prova locale `python src/ambient.py prova 1`; su Actions:
workflow "Off Scale Facts" con `formato` = `ambient` (e `numero` = viaggio).

## Lungo (YouTube 16:9, dicembre 2026)

Piano di monetizzazione del 12/12: YouTube paga solo con le ore di visione dei video lunghi (gli Shorts non contano).
`src/lungo.py` monta ogni domenica una compilation 16:9 per lingua con 5-10 Facts gia' fatti della stessa categoria
della scaletta (versione lunga TikTok dalla Release anteprime): video verticale al centro su sfondo sfocato dello
stesso video, capitolo e titolo a sinistra, logo e handle a destra, intro col titolo, capitoli e crediti nella
descrizione. Nessun video nuovo: un numero usato in un lungo non torna (archivio.json -> lunghi).
Ogni capitolo deve essere tutto nella lingua del canale (Fra 22/12): testi del post e voce ascoltata con Whisper in due
punti; se la traduzione era fallita il Facts si scarta e se ne prende un altro. Titoli senza emoji (il font non le ha).
Descrizione sotto i 5.000 byte di YouTube: se non ci sta, NASA e stock in una riga per sito, i CC BY sempre interi.
Miniatura: soggetto dai titoli della scaletta (buco nero o pianeta disegnati, Terra per razzi e missioni, nebulosa).
Prova senza consegna: workflow "Video lungo YouTube" con `prova` (il risultato e' nel log).
Consegna: Release "lunghi" + Telegram; si carica a mano su YouTube finche' l'upload via API resta privato.



## Caroselli (Fra 14/12)

Post a slide per Instagram (4:5) e TikTok (modalita' foto, 9:16): l'algoritmo dei caroselli spinge salvataggi e
condivisioni, che contano per la crescita e non costano nulla. Ogni giorno il workflow "Caroselli" prende un soggetto
della scaletta gia' fatto in video (contenuti che piacevano), Gemini scrive 5 fatti brevi con numeri veri, ogni slide ha
una foto NASA (pubblico dominio, credito nel post) e la grafica del brand (colore del canale, logo, contatore 2/7).
Copertina: titolo corto senza tagli, mai lo spoiler del #1. Le slide vanno nella Release `caroselli-AAAAMM`, l'album
arriva su Telegram con ✅/❌; il Pubblicatore (`caroselli.giro`) li pubblica via Buffer uno al giorno per lingua dopo
`caroselli.ora_utc`. Con `caroselli.auto` escono da soli dopo `attesa_ore` se nessuno mette ❌.
Prova locale: `python src/caroselli.py anteprima` (PNG in anteprima/caroselli/). Prova vera: workflow "Caroselli" con `numero`.

## Viaggio lo-fi (YouTube 16:9, un'ora, Fra 25/12)

La navicella 3D (pilota in cuffia) resta al centro e vola fra le stelle; ogni 66 secondi passa vicino a un corpo celeste vero
e ne esce il nome, con una riga di distanza, nella lingua del canale. `viaggio.json` = tappe in ordine, testi delle 4 lingue,
mappe e foto con fonte e licenza (solo pubblico dominio e CC BY). `src/viaggio_motore.py` disegna i fotogrammi (sfere con le
mappe vere, foto vere di nebulose e galassie, buchi neri che piegano la luce), `src/lofi.py` compone la musica (nessun
campione di altri), `src/viaggio.py` divide il lavoro, scrive i nomi, unisce e consegna. Le immagini sono uguali per tutte le
lingue: si ricodificano solo i pezzi con una scritta. Navicella: `src/navicella3d.py` (Blender, solo se cambia il modello).
Workflow "Viaggio lo-fi": `secondi` vuoto = l'ora intera; `secondi` = `0-20,300-330` = prova senza Telegram.
Consegna: Release "lunghi" (mp4, miniatura, testo coi capitoli) + Telegram; su YouTube si carica a mano.
Per un altro viaggio: nuove tappe e un altro `seme_musica` in `viaggio.json`.
