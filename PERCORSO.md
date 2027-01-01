# Percorso — Planet Off Scale

La strada del canale, a target. Le percentuali contano solo cio' che e' **verificato** (girato davvero su
Actions o pubblicato davvero). Formato rigido: `## Target N — nome · **X%**` e righe con ✅ o ⬜, perche' la
mappa di Fra (Egghead) lo legge con uno script. Lo aggiornate tutti e due, nella stessa PR del lavoro.

Aggiornato: 16 dicembre 2026

---

## Target 1 — Il format, uno stampo solo · **60%**

| Task | Stato | Nota |
|---|---|---|
| Brand kit in config.json, niente nome del canale nel codice | ✅ | PR #4 |
| Tema solo universo e spazio profondo: temi, ricerche del clipper, bio SEO nelle 3 lingue | ⬜ | config.json brand.bio, fatti.temi, clipper.ricerche |
| Template 9:16: gancio, karaoke, logo, barra, credito, CTA tradotta | ✅ | anteprima locale |
| Avatar per lingua dalla stessa matrice | ✅ | assets/avatar_*.png |
| Logo nuovo: bollino nel video, scritta sulle copertine, colore della palette | ✅ | src/logo.py |
| Scritte e logo centrati, clip tagliate in 9:16 intorno al soggetto | ✅ | editor + fonti.pulisci_clip |
| Feedback del 03/12: gancio "TOP 5", CTA finale, classifica laterale, stella sulla barra, navicella, musica chill, voce +12%, niente immagini ripetute | ⬜ | Issue #64, da provare su Actions |
| Schermata di chiusura: logo, invito a like e follow, icone dei canali con l'handle per lingua | ⬜ | src/chiusura.py, Issue #64 |
| Feedback del 09/12: chiusura animata (foto profilo, tocco su like e follow), razzo sulla barra a video alterni, fonte in un solo riquadro "SOURCE: NASA" | ⬜ | src/chiusura.py, editor.razzo_path, editor.righe_fonte |
| Logo nuovo (09/12): filigrana, copertine, avatar, foto profilo nella chiusura; un colore del logo per canale (EN giallo, IT turchese, ES arancio) | ⬜ | brand.logo_icona, brand.colori_lingua, assets/profilo_*.png |
| Testo del post su misura per YouTube, TikTok e Instagram (emoji, hashtag, invito a salvare) | ⬜ | src/testi_post.py, da vedere sui primi post pubblici |
| Video n001-n070 rifatti col look nuovo (stessi soggetti della scaletta), a blocchi da 6 che si rilanciano da soli; le versioni vecchie escono dalla Release | ✅ | finito il 12/12; con quota Gemini finita aspetta il reset o passa i numeri al giro dopo (fatti.quota_finita) |
| Titolo in un solo rettangolo centrato, loghi veri dei social nel finale, sigla IT/ES accanto al logo | ⬜ | editor.righe_testata, assets/social, logo.sigla |
| Giro vero su Actions dopo il merge, video controllati a occhio | ⬜ | n001 ok il 09/12 (Issue #111); sottotitoli: punteggiatura staccata riattaccata ("A*", non "A *") |
| Anteprima con un video CC vero nella CI | ⬜ | |
| Grafica da /linka (16/12): zoom lento +15% in 4 s con curva morbida, stelle in parallasse nei primi 3 s, riquadro fonte che sfuma dopo 2.5 s | ✅ | Issue #182/#183, PR #184 unita il 22/12 |
| Grafica da /linka (22/12): sottotitoli che entrano con un fade-in rapido e ombra morbida, dissolvenza fra le clip al posto del lampo bianco | ✅ | Issue #212/#217, PR #221 unita il 22/12 (ok di Fra) |
| Numeri che contano (feedback del team 25/12): la cifra detta nei sottotitoli sale da 0 al valore in 0,5 s | ✅ | Issue #250, PR #251 (ok di Fra 27/12), editor.numero_contato/righe_conta, config fatti.numeri_animati |
| Numeri con la virgola sempre interi nei sottotitoli ("23.4", non "23. 4") | ⬜ | editor._stesso_numero; da vedere sul prossimo video con decimali |
| Galassie e James Webb solo con voci maschili (feedback del team 29/12) | ✅ | Issue #252, fatti.voce_femminile/solo_maschili, config fatti.solo_voci_maschili |

## Target 2 — I format · **55%**

| Task | Stato | Nota |
|---|---|---|
| Clip da video YouTube CC BY (audio + fotogrammi) | ✅ | |
| Top 5 con voce narrante | ✅ | solo EN |
| Off Scale Facts con filmati NASA | ✅ | primo giro su Actions 27/11: EN/IT/ES ok |
| Top 5 in IT ed ES (voce tradotta per segmento) | ⬜ | codice pronto (top5.monta per lingua), da provare su Actions |
| Facts rifatto sugli Shorts di riferimento di Fra | ✅ | testata, numero + nome, whoosh, tappeto, loop |
| Scaletta di 100 video spazio, seguita in ordine dal bot | ✅ | scaletta.json |
| Ogni voce della scaletta con filmati in alta qualita' | ✅ | 97 su 100 coperti con Pixabay (04/12) |
| Formato Storia (un soggetto in 5 battute) | ✅ | scaletta: formato storia |
| Space Sounds (sonificazioni NASA come payoff) | ⬜ | 16/12: niente podcast (#175), riserva SVS, sotto 3 suoni si salta (#176/#177); n098-n100 riscritti su suoni NASA noti (Sputnik, Voyager, Juno, Perseverance, Cassini); Chandra fuori per licenza; 25/12: SVS spostato su science.nasa.gov, ricerca rifatta (filmati e suoni SVS di nuovo trovati) |
| Cosmic Drift: ambient spaziale lento, musica chill originale, nome piccolo per scena | ⬜ | src/ambient.py, Fra ha scelto la prova 1 (05/12) |
| Scale Check (confronti di grandezza) | ⬜ | src/scala.py + scala.json, scaletta n. 101-104, da provare su Actions |
| Facts piu' corti: 70-85 parole, video 30-40 s | ⬜ | scrittore.PAROLE, da verificare su Actions |
| Versione lunga solo TikTok (65-75 s, una frase in piu' per fatto, stesse clip): TikTok paga solo da 1 minuto | ✅ | giro 05/12: 10 su 12 oltre i 60 s; poi testo piu' lungo, traduzione intera e voce a ritmo normale se resta corta |

## Target 3 — Senza rischi · **88%**

| Task | Stato | Nota |
|---|---|---|
| Licenza CC verificata anche per i link manuali | ✅ | scopri.verifica |
| Attribuzione completa nel post | ✅ | comune.attribuzione |
| Bot Telegram solo per il proprietario | ✅ | |
| Errori temporanei non bruciano i video | ✅ | 3 tentativi |
| Stato salvato con retry, niente push silenziosi | ✅ | salva-stato.sh |
| Una clip mancante o troppo pesante non fa perdere il video | ✅ | fonti.trova_clip |
| Clip NASA senza titoli, loghi o conferenze stampa (controllo Gemini) | ✅ | fonti.pulisci_clip |
| Niente clip sgranate: ritaglio 9:16 >= 1080 px, Gemini scarta lo sfocato, nebulosa generata come riserva | ✅ | fonti.nitida, animazione.py |
| Look variato: palette, cornice semitrasparente, riquadro fonte, copertine, avatar, voci e musiche a rotazione | ✅ | da scegliere su Telegram |
| Foto NASA ad alta risoluzione (Hubble, Webb) come clip con zoom | ✅ | fonti.nasa_foto |
| Foto vere di persone, animali, missioni e scienziati nominati nel video (Fra 22/12), licenza controllata foto per foto | ⬜ | src/foto_vere.py; Laika mancava nei n. 97 e 121 (sito occupato), corretto: da vedere quando si rifanno |
| Foto vere a tutta pagina, centrate sul soggetto e ripulite se piccole (Fra 22/12), anche in copertine e caroselli | ⬜ | src/foto_vere.py, src/nitidezza.py; da vedere sui n. 97, 120, 121 rifatti |
| Visualizzazioni NASA SVS in 1080p-4K (pubblico dominio) | ⬜ | codice pronto (fonti.svs), da provare su Actions |
| Pianeti 3D generati da noi come riserva per i temi sui pianeti | ⬜ | codice pronto (pianeti.py), da provare su Actions |
| Repository pubblico (Actions gratis senza limiti), stato del bot cifrato sul ramo stato e storia in chiaro cancellata | ⬜ | secret STATO_CHIAVE + workflow "Cifra lo stato", .github/cifra-stato.sh |

## Target 4 — Tante pagine, tante lingue · **40%**

| Task | Stato | Nota |
|---|---|---|
| Pagine EN su TikTok, Instagram, YouTube | ✅ | |
| Via pubblico: tutte le piattaforme, 3 uscite al giorno per lingua negli orari di punta | ⬜ | pubblica.prova false, da verificare coi primi post |
| Un ✅ per tutte le lingue, canali per lingua | ✅ | pubblica.canali |
| Pagine IT su TikTok, Instagram, YouTube collegate a Buffer | ⬜ | account Buffer gratuito IT, secret BUFFER_API_KEY_IT |
| Pagine ES su TikTok, Instagram, YouTube collegate a Buffer | ⬜ | account Buffer gratuito ES, secret BUFFER_API_KEY_ES |
| YouTube senza Buffer (API diretta, 100 video al giorno) | ⬜ | src/youtube_diretto.py, secret YT_* |
| Auto-pubblicazione sopra soglia accesa | ⬜ | auto_pubblica_sopra |
| Agent revisore: titoli, descrizioni e hashtag riscritti (meno "da AI", piu' virali), punteggio 0-100 da un giudice separato; sopra 80 esce da solo dopo 3 ore se nessuno mette 👎 | ✅ | src/revisore.py, giri su Actions 10-12/12 (giudice separato dal 12/12) |
| Descrizioni dei profili adattate al contenuto (spazio, fatti veri, fonti), EN/IT/ES | ⬜ | brand.bio in config.json, da incollare a mano |
| Canale Hindi, canale di punta: lingua hi nella pipeline (traduzione in hindi parlato, voce hi-IN-MadhurNeural, font Mukta per la devanagari, copertine per social, orari India, hashtag hindi + inglesi, colore zafferano) | ⬜ | config lingue.hi, PR canale Hindi; da vedere al primo giro su Actions |
| I video migliori prima sul canale Hindi (prima quelli gia' usciti in IT/EN/ES, i piu' visti davanti; poi classifiche estreme) | ⬜ | src/ammiraglia.py, workflow Off Scale Facts numero=ammiraglia lingue=hi |
| Avvio del canale Hindi: i video gia' rifatti escono da soli in un ordine studiato (soggetto indiano per primo), 2 in coda alla volta | ⬜ | config pubblica.avvio_punta, pubblica.avvio_punta |
| Video da ~30 s alternati a quelli piu' lunghi in ogni canale (Hindi per primo) | ⬜ | scrittore.frasi_brevi, fatti.breve_lingue, pubblica.scegli_breve |
| Spinta YouTube IT (Fra 17/12): 2 video in piu' al giorno solo su YouTube IT, soggetti migliori mai fatti, orari in piu' 10:30 e 16:00 | ⬜ | config pubblica.spinta, ammiraglia.scelta(spinta=True), workflow Off Scale Facts numero=spinta (ogni mattina) |
| Planning di pubblicazione: orari per giorno (weekend al mattino), fasi del canale nuovo (HI 1 -> 2 -> 3 al giorno), orari che imparano dalle views | ⬜ | config pubblica.orari (giorni, fasi), pubblica.ore_del_giorno, statistiche.orari_migliori |
| Ogni giorno escono video (Andrea 21/12): weekend con le stesse uscite dei feriali (EN 5, IT 4, ES 4, HI come la sua fase); dopo le 15:00 (Roma) gli orari vuoti delle 24 ore dopo si riempiono da soli coi video pronti non decisi, ordine di /vota, mai con 👎 o blocchi del revisore | ⬜ | config pubblica.senza_ok, pubblica.senza_ok; da vedere al primo weekend |
| Pagine HI su TikTok, Instagram, YouTube collegate a Buffer | ⬜ | account Buffer gratuito HI, secret BUFFER_API_KEY_HI gia' su GitHub (scade 12/12/2027, in config scadenze); scaletta n105-n108 con soggetti per l'India |
| Foto profilo e copertina YouTube per lingua, modello ES con bollino nel colore del canale (2560x1440, testo nell'area sicura 1546x423) | ✅ | src/banner.py, src/profilo_social.py (bollino nel colore del canale, modello HI) |
| Format What If (60-90 s, scenari con fisica vera, timbro "WHAT IF?"), scaletta n109-n118 in 4 lingue | ⬜ | formato whatif in fatti.py; prova n109 |
| Argomenti nuovi con foto vere, scaletta n119-n121 (cielo del 2027, in auto nello spazio, Laika) | ⬜ | scelti da Fra il 22/12; si producono dopo le foto vere nei video; n119 entro inizio gennaio |
| Video di Capodanno: la Terra nel punto piu' vicino al Sole (perielio del 3/1/2027, 147,1 milioni di km), scaletta n122 | ⬜ | date e distanza da IMCCE; si vota su Telegram, da far uscire entro il 3-4 gennaio |
| Caroselli a slide (Instagram 4:5 + TikTok foto 9:16): copertina senza spoiler, 5 fatti con foto NASA, domanda finale; uno al giorno per lingua, auto dopo 6 h se nessuno mette ❌ | ⬜ | src/caroselli.py, workflow "Caroselli"; prova n001; 17/12 buchi neri disegnati ricchi (nebulose, lente gravitazionale, getti), 22/12 anche stelle di neutroni (pulsar, magnetar, kilonova), titoletti mai lasciati in inglese e controllo lingua prima di ogni post |
| Caroselli: ogni foto controllata (niente testo, collage o soggetto sbagliato), cielo disegnato se manca; titoli di copertina mai tagliati nel senso | ✅ | caroselli.cerca_foto, copertina.titolo_corto |
| Caroselli: una Release a settimana (a dicembre quella del mese e' arrivata a 1000 file e il 30 e 31/12 non sono usciti) | ⬜ | caroselli.url_pubblico; da vedere al primo giro dopo il merge |

## Target 5 — Crescita misurata · **0%**

| Task | Stato | Nota |
|---|---|---|
| Views per video, formato, lingua e ricerca salvate ogni giorno | ⬜ | src/statistiche.py -> statistiche.json, da provare coi primi post |
| Lezioni dalle views (titolo con numero, palette, musica, orario...) nei prompt e nel look; resoconto settimanale su Telegram | ⬜ | statistiche.lezioni, comune.stile_unito, workflow "Revisore + statistiche - ora" |
| Ricerche e temi pesati su cio' che funziona | ⬜ | |
| Bot condiviso: stessi video e stesso ✅ per i due proprietari | ⬜ | PR bot condiviso, da provare |
| 5 video di prova alle 06:00 con 👍/👎 e vocali di feedback | ⬜ | fatti.ora_invio |
| Rimandare a tutti i video pronti e mai pubblicati (/rimanda) | ⬜ | pubblica.py |
| Avvisi su Telegram prima che scada una chiave (config scadenze) | ⬜ | pubblica.py |
| Bot e fonti robusti: riprova su 'connection reset', salta i siti giu', URL strani | ✅ | test |
| Voto a carosello: un video alla volta in un solo messaggio, 👍/👎 obbligatorio per passare al prossimo (/vota) | ⬜ | src/carosello.py |
| Carosello: ogni video si vota una volta sola; dei video rifatti si propone solo la versione nuova | ✅ | src/carosello.py |
| Su Telegram solo video col look di oggi (pubblica.look_dal): i vecchi non si votano, non si propongono, non escono da soli | ✅ | src/comune.py look_ok |
| Riordina Telegram: via i video rimandati in tutte le lingue, si vota solo dal carosello (un video alla volta), una volta per data pubblica.riordina | ✅ | Pubblicatore input riordina, pubblica.ritira_extra |
| Pausa sui video nuovi (Fra 10/12): si rifanno solo i video gia fatti col look nuovo, finche non ne pubblichiamo diversi | ✅ | config fatti.pausa_nuovi |
| Carosello: pulsante ⚙️ Modifiche (testo o vocale, solo questo video o default per tutti i prossimi) al posto di 👍 + commento | ✅ | carosello.modifica_salvata, fatti.trascrivi_modifiche |
| Bot: /revisiona (tutti i video ancora da decidere nel carosello) e /scaletta (prossimi post, ora e piattaforme) | ✅ | carosello.revisiona, pubblica.testo_scaletta |
| Un solo comando /vota (Fra 14/12): Vota, Revisiona e Proponi uniti in un carosello, prima i 👍, poi i mai votati, poi gli altri; anche la proposta del giorno lo apre | ⬜ | pubblica.vota, pubblica.ordine_vota |
| Zona sicura comune a TikTok, Reels e Shorts: bollino, titolo, fonte, navicella e chiusura fuori da barre e pulsanti delle app | ✅ | editor.SICURA_SU/GIU/DX, chiusura |
| Copertina come primi 2 fotogrammi di ogni video pubblicato (Buffer non ha un campo copertina; thumbnailOffset 0) | ✅ | pubblica.con_copertina |
| Copertine leggibili sia nei Reel (9:16) sia nella griglia del profilo Instagram (centro 3:4): logo e titolo dentro y 240-1680 | ⬜ | copertina.LOGO_Y, GRIGLIA_Y0/Y1 |
| Video creati prima delle copertine centrate: la copertina si rifa' dal video al momento di pubblicare | ⬜ | pubblica.copertina_per, config pubblica.copertine_centrate_dal |
| Una copertina per social (Instagram 3:4, TikTok lontano da didascalia e icone, YouTube Shorts intero) | ⬜ | copertina.PIATTAFORME, pubblica.copertina_per |
| Copertine senza spoiler (13/12): niente classifica dei Top 5, barra o scritte dal video montato; titolo che si rimpicciolisce finche' sta fra logo e fondo, mai puntini | ⬜ | copertina.RITAGLIO_MONTATO, copertina.ALTO_LOGO, tests/test_copertina_spoiler.py |
| Instagram ES collegato tardi: i video ES gia' usciti vanno solo su Instagram, uno ogni 3 ore | ⬜ | config pubblica.recupera, pubblica.recupera |
| Insight nei log: views di ogni post per social, totali per lingua/formato/ora, canali YouTube | ✅ | statistiche.insight |
| Numeri veri dalla fonte per ogni canale (lingua x social): YouTube pubblico + Analytics, Instagram insights, TikTok; curva di ogni video (1h, 6h, 24h, 3g, 7g, 30g) ogni ora | ⬜ | src/analista.py, workflow "Numeri veri dei canali" |
| Orari migliori misurati per lingua e social (views a 24h per ora del pubblico, follower online di Instagram) e riassunto nel resoconto | ⬜ | analista.orari, analista.ore_online, analista.riassunto |
| Orari misurati che entrano da soli nel planning, temi pesati, /stats sul bot e cruscotto | ⬜ | Fase 3-4 del progetto statistiche (Fra 18/12) |
| Ritmo Instagram dai numeri veri (Fra 22/12): test 4 contro 2 Reel al giorno, poi IT 3 / ES 2 / EN 2 nelle ore migliori; caroselli IG mar/gio/dom, TikTok ogni giorno | ⬜ | config pubblica.ritmo_instagram, pubblica.servizi_post, caroselli.giorni |
| Domanda finale nei testi dei post per far commentare (0 commenti nei primi 21 post) | ⬜ | testi_post.DOMANDA |
| Eventi del calendario nei post: frase spaziale e hashtag di Capodanno nelle 4 lingue, accesi e spenti da soli per data (Andrea 01/01) | ✅ | eventi_post.json, testi_post.evento |
| Fonti in due righe corte in fondo al post e una curiosita' extra vera al loro posto (Fra 14/12) | ⬜ | testi_post.fonti_breve, testi_post.bonus, bonus_post.json |
| Testo alternativo (Fra 22/12): alt text vero su ogni slide Instagram; per i video le API non hanno il campo (niente riga nel testo del post) | ⬜ | src/accessibile.py, da vedere sui primi post |
| Copertine con titolo corto (Fra 14-15/12): mai piu' di 4 righe (titolo riscritto da Gemini o accorciato, poi testo piu' piccolo se servono 5 righe); pannello Instagram sopra il contatore delle views della griglia | ⬜ | copertina.titolo_corto, copertina.MAX_RIGHE, tests/test_copertina_corta.py |
| Copertine dei video gia pubblicati: YouTube via thumbnails.set, Instagram/TikTok lista da cambiare a mano su Telegram | ⬜ | workflow "Copertine dei video gia pubblicati" |
| Video con 👍 + commento rifatti come "Modifica 1, 2, 3..." con tutte le correzioni (max 3 per giro) | ✅ | src/fatti.py rifiniture |
| Pubblicatore che si rilancia da solo a fine giro: il carosello non resta mai senza risposta | ✅ | pubblica.yml |
| Classifica laterale: solo il numero finché non si svela (niente "???"); via i fotogrammi neri dalle clip | ✅ | src/editor.py, src/fonti.py |
| Invio su Telegram che aspetta e riprova se Telegram dice "troppe richieste" (429) | ✅ | src/telegram.py |
| I migliori per voti proposti su Telegram (/proponi) + analisi subito (workflow) | ⬜ | feedback.yml |
| Proposta automatica ogni giorno alle 13:00, anche senza voti | ⬜ | pubblica.proposta_giornaliera |
| Feedback di entrambi analizzati ogni notte (consenso) -> regole per i video dopo | ⬜ | src/feedback.py, linee_guida.json |
| Voce e testi sempre nella lingua del canale: traduzione ritentata, niente voci multilingua, ogni frase ascoltata con Whisper | ✅ | src/lingua_voce.py, scrittore.traduci |
| Servizio delle voci che non risponde: si riprova, poi salta solo quella lingua e il video esce nelle altre | ✅ | lingua_voce.VoceAssente (n097, 22/12) |
| Copertina con la foto vera di chi da' il titolo al video (nei Top 5 mai il #1), intera fra logo e titolo; soggetti scritti nella scaletta obbligatori | ✅ | fatti.foto_copertina, copertina.crea(foto=), fatti.soggetti_scaletta |
| Top 5: titolo lungo rimpicciolito a 3 righe, il numero grande non lo copre piu' | ✅ | editor.righe_testata (n097, 22/12) |
| Modifiche di codice proposte su Telegram: un ✅ di uno dei due -> Issue a entrambi | ⬜ | team.github |
| /linka su Telegram: Reel/Short/TikTok di altri canali -> spunti nei prompt, idee prima della scaletta, migliorie grafiche col ✅ | ✅ | src/ispirazione.py; 24/12: ispirazioni.json si salva sempre, lo stesso link non torna a ogni giro (#239-#242) |
| Prima settimana con almeno 10 video al giorno pubblicati | ⬜ | |

## Target 6 — Pubblicatore nostro, senza Buffer · **15%**

Milestone decisa da Fra il 12/12: per ora si resta su Buffer, poi software nostro per pubblicare e leggere gli insight (Issue #71).

| Task | Stato | Nota |
|---|---|---|
| App sviluppatore Google, Meta e TikTok create e collegate ai canali delle 3 lingue | ⬜ | guida-app-pubblicazione.md, lo fa l'amico |
| YouTube diretto attivo (codice pronto) | ⬜ | src/youtube_diretto.py, secret YT_*, pubblica.diretto |
| Codice diretto per YouTube, Instagram e TikTok + collega.py per canale | ✅ | PUBBLICATORE.md, src/diretto.py |
| Instagram diretto (Graph API, account Business, app in modalita' sviluppo) | ⬜ | codice pronto, servono app Meta e IG_TOKEN_* |
| Audit YouTube: non serve piu', dal 02/11/2026 i video caricati via API sono pubblici anche senza | ✅ | developers.google.com/youtube/v3/revision_history |
| Insight veri per post (views, salvataggi, reach) da YouTube e Instagram dentro statistiche.json | ⬜ | src/statistiche.py |
| TikTok diretto dopo l'audit di TikTok (senza audit i post escono solo privati) | ⬜ | serve sito + privacy policy |
| Buffer gratuito nei limiti: letture a blocchi, coda YouTube (1 video ogni 24 ore per canale), recupero dei video persi | ✅ | src/buffer.py, pubblica.giro_youtube, PR 198 |
| Buffer gratuito chiude YouTube (28/12/2026): un solo avviso, un tentativo al giorno, coda salva, video legati a una data davanti | ✅ | pubblica.yt_chiuso, config youtube_buffer.prima; riparte coi secret YT_* (#71) |
| Buffer spento: tutte le lingue e piattaforme pubblicate dal nostro codice | ⬜ | |

## Target 7 — Monetizzazione · **50%**

Piano di Fra del 12/12 (doc "Piano di monetizzazione Planet Off Scale"): TikTok paga solo oltre 1 minuto, YouTube dal 01/02/2027 vuole 8.000 ore o 20 milioni di views Shorts in 90 giorni, Instagram in Europa non paga le views.

| Task | Stato | Nota |
|---|---|---|
| Versione TikTok sopra il minuto per ogni Facts (solo TikTok) | ✅ | fatti.tiktok_lungo, pubblica.pubblica_buffer |
| Comando /soglie e soglie nel resoconto settimanale | ✅ | src/statistiche.py soglie(), config soglie |
| Account TikTok EN e IT personali (non Business), TikTok IT sbloccato | ⬜ | in app |
| Format "Lungo" YouTube: compilation 16:9 settimanale dai Facts gia' fatti | ✅ | src/lungo.py, primo giro 13/12: EN 12 min, IT e ES 13 min, HI 7 min (Release lunghi), giro della domenica 9:17 UTC; categoria scelta per lingua |
| Lungo: capitoli tradotti nella lingua del video, miniatura e intro senza spoiler (pianeta 3D o nebulosa nostra, testo corto) | ✅ | lungo.traduci_titoli, lungo.sfondo_pulito, lungo.copertina |
| Lungo: fuori i capitoli con voce o testi in un'altra lingua, descrizione entro il limite di YouTube, miniatura col soggetto giusto | ✅ | lungo.capitolo_ok, lungo.crediti_brevi, lungo.soggetto |
| Format "Viaggio lo-fi": un'ora 16:9 con la navicella fra i corpi celesti veri, musica lo-fi nostra, 4 lingue (Fra 25/12) | ✅ | src/viaggio.py, viaggio.json, workflow "Viaggio lo-fi"; file nella Release "lunghi", su YouTube si carica a mano |
| Pagina link in bio con affiliazioni spazio | ✅ | src/link_bio.py -> docs/link/<lingua>.html, config link_bio; a mano: tag Amazon Associates e GitHub Pages da /docs |
| AdSense, modulo fiscale USA, pagamenti TikTok | ⬜ | a mano |
| Piu' uscite al giorno (EN 5, IT/ES 4) per arrivare prima alle soglie | ✅ | pubblica.orari |
| Classifiche di estremi prima in scaletta (analisi 01/01: vincono in ogni lingua, YouTube IT mediana 880 views) | ✅ | scaletta.json n123-132 "prima", fatti.prossime |
| TikTok EN nel Creator Rewards (10.000 follower, 100.000 views in 30 giorni) | ⬜ | |
| YouTube livello base (500 iscritti, 3 milioni di views Shorts in 90 giorni) | ⬜ | |
| YouTube Partner Program (1.000 iscritti, 8.000 ore) | ⬜ | |

**Il prossimo passo:** primi post pubblici (bio incollate, PR via pubblico unita), poi visualizzazioni vere nell'analisi (Target 5).
