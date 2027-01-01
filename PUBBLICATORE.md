# Pubblicatore nostro, senza Buffer (Issue #71, PERCORSO Target 6)

## Come funziona Buffer dentro
Buffer non ha accessi speciali: e' un'app approvata da Google, Meta e TikTok che chiama le loro **API ufficiali** con un token per ogni canale collegato. Il resto e' il suo calendario e i suoi limiti commerciali (3 canali e 10 post in coda nel piano gratis, una chiave API per account). Quei limiti sono di Buffer, non dei social.

Noi il calendario lo abbiamo gia': `pubblica.py` gira ogni 15 minuti, sceglie gli slot, la coda e il ✅. Buffer fa solo l'ultimo passo, il caricamento. Quindi per spegnerlo bastano tre moduli di caricamento, uno per social, con le stesse API ufficiali che usa Buffer. Niente reverse engineering e niente trucchi sui piani di Buffer: i suoi termini lo vietano e non serve.

## Cosa sblocchiamo rispetto a Buffer
| | Buffer | Noi (API ufficiali) |
|---|---|---|
| Canali | 3 per account gratis, chiave per account | quanti ne vogliamo, un token per canale |
| Copertina Instagram | no (solo il primo fotogramma) | **sì, `cover_url`**: la copertina vera del Reel |
| Copertina TikTok | no | fotogramma al millisecondo (`video_cover_timestamp_ms`) |
| Copertina YouTube Shorts | no | `thumbnails.set`, ma YouTube la mostra sugli Shorts solo ai canali nel Programma Partner |
| Trial Reels (a chi non ci segue) | no | sì (`instagram_trial`) |
| Insight per post (views, reach, salvataggi) | pochi | sì, Instagram e YouTube |
| Etichetta AI, duetti, stitch | no | sì |

## I limiti che restano (sono dei social, valgono anche per Buffer)
- **YouTube**: 100 caricamenti al giorno per progetto Google. Dal 02/11/2026 i video sono pubblici anche senza l'audit di Google ([novita'](https://developers.google.com/youtube/v3/revision_history)): l'audit serve solo per superare i 100 al giorno. Se un video resta privato, il bot torna da solo su Buffer e lo scrive.
  Dal 28/12/2026 Buffer gratuito non pubblica piu' su YouTube: gratis si esce solo collegando i canali cosi':
  1. [console.cloud.google.com](https://console.cloud.google.com): un progetto nuovo, attiva "YouTube Data API v3" e "YouTube Analytics API".
  2. Schermata di consenso OAuth: utenti esterni, poi "Pubblica app" (In produzione; in "Test" il token scade dopo 7 giorni).
  3. Credenziali -> ID client OAuth -> "App desktop" -> scarica il JSON (resta sul PC, mai in chat o nel repo).
  4. `python src/collega.py youtube it client.json`, poi `en`, `es`, `hi`: l'avviso "app non verificata" e' normale (Avanzate -> Continua), lo script chiede conferma del nome del canale. Dal giro dopo la coda si smaltisce da sola.
- **Instagram**: 100 post ogni 24 ore per account. Con l'app Meta in modalita' sviluppo funziona per i nostri account senza revisione. Account professionale.
- **TikTok**: senza audit i post escono solo privati. L'audit vuole un sito con privacy policy e termini; finche' non passa TikTok resta su Buffer (`tiktok_auditato: false`). Le foto (caroselli) vogliono un dominio verificato: si fa dopo, con GitHub Pages.

## Il metodo per un canale nuovo (qualsiasi tema)
1. Una persona crea l'account (username, password, foto). Questo resta a mano: i social vietano gli account creati dai bot e il login con password non passa mai da Claude.
2. Sul PC: `python src/collega.py <youtube|instagram|tiktok> <lingua>`: login nella pagina ufficiale del social, il token va da solo nei secret di GitHub.
3. Il social va in `config.json` -> `pubblica.diretto`. Da li' il bot pubblica, rinnova i token da solo (stato cifrato, `token_diretti`) e legge gli insight.
4. Canale di un altro tema nello stesso repo: `--prefisso CUCINA_` e `pubblica.prefisso_account` (secret `IG_TOKEN_CUCINA_IT` ecc.). Il brand kit resta in `config.json` -> `brand`.

## Codice
- `src/diretto.py`: sceglie i social diretti per canale, salva i token rinnovati, esito nello stesso formato di Buffer.
- `src/youtube_diretto.py`, `src/instagram_diretto.py` (Reel, carosello, insight, rinnovo token ogni 20 giorni), `src/tiktok_diretto.py` (Direct Post a pezzi, refresh token).
- `src/collega.py`: il collegamento di un canale.
- `pubblica.pubblica_buffer`: prima i social diretti, poi Buffer per quelli che restano.

## Ordine
1. Instagram diretto (subito, risolve le copertine IG).
2. YouTube diretto (subito: basta collegare i canali con `collega.py`).
3. Insight veri nello `statistiche.json`.
4. Sito + audit TikTok, poi TikTok diretto. Buffer spento.

## Numeri veri (src/analista.py, Fra 18/12)
Gli stessi collegamenti servono anche a LEGGERE: il workflow "Numeri veri dei canali" gira ogni ora e scrive in
`numeri.json` (stato suo, gruppo di concurrency suo) -> `canali` (lingua x social: conto, giorni, video con la curva 1h/6h/24h/3g/7g/30g, pubblico) e `analisi`.
- Senza collegamenti: YouTube pubblico (iscritti e views di tutti i video del canale) con `YOUTUBE_API_KEY`.
  Canali presi dai video del bot o da `config.json` -> `analista.youtube` (`{"it": "@handle"}` o `"UC..."`).
- YouTube Analytics (% guardata, minuti, iscritti guadagnati, paesi, eta', fonti di traffico): ricollegare il canale con
  `python src/collega.py youtube <lingua> client.json` (dal 18/12 chiede anche i permessi di sola lettura). L'app Google
  deve stare "In produzione" nella schermata di consenso: in "Test" Google fa scadere il token dopo 7 giorni.
- Instagram: token con `instagram_business_manage_insights` (views, reach, salvataggi, condivisioni, follower online per ora).
- TikTok: scope `user.info.stats` e `video.list`. Dal 05/11/2026 TikTok cambia il refresh token a ogni rinnovo: se TikTok
  e' in `pubblica.diretto` l'analista usa solo il token d'accesso salvato dal Pubblicatore, altrimenti tiene lui la catena.
