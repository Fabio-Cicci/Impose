# Impose

Applicazione per l'**imposizione** e la gestione delle pagine dei PDF (N-up, cut & stack, step & repeat, punto metallico, brossura, tile, abbondanze, segni di taglio, annulla booklet, divisione, monitor pagine).
Fa parte della stessa famiglia di prodotti di **VDP** (repository `Fabio-Cicci/VDP`), che si occupa dei dati variabili.
Il nome è provvisorio. Le due applicazioni condividono piattaforma (accesso, clienti, licenze, quote, font, app desktop) e sono ora codice separato: ciascuna ha il proprio repository, test e build. Nessuna build automatica su GitHub: la compilazione si fa in locale (`packaging/`).

## Build

Versione in `VERSION`; il numero di build è il conteggio dei commit. La CI (`.github/workflows/desktop.yml`) produce `.dmg` (macOS 13+, Intel e Apple Silicon) e `.zip` (Windows). In locale: `python packaging/build_desktop.py`.

## Limiti attuali

- I font non incorporati nel PDF caricato vengono segnalati all'upload con un font installato simile (tabella di equivalenze Arial→Arimo, Times→Tinos, Courier→Cousine, Calibri→Carlito, Cambria→Caladea, Georgia→Gelasio, Garamond→EB Garamond, Myriad→Source Sans; poi similarità del nome). Non bloccano il lavoro.
- Sostituzione di tinte piatte: tinta → altra tinta e tinta → CMYK (in proporzione alla percentuale di tinta) valgono per le tinte singole (Separation o DeviceN a un colore) in testi, vettori e immagini non JPEG; sfumature (shading), DeviceN a più colori e annotazioni restano invariati.
- Sostituzione di font: solo font semplici (Type 1 e TrueType) con codifica leggibile (WinAnsi, MacRoman, Differences o ToUnicode); i font composti (Identity-H) e i Type 3 vengono segnalati e non toccati. Il testo mantiene la larghezza della riga (scalatura orizzontale 40–250%); kerning e legature del nuovo font non sono applicati.
- Annotazioni e campi modulo: solo quelli stampabili con aspetto (appearance stream) vengono appiattiti nel contenuto; le altre (link, nascoste) non vengono riportate. I livelli spenti in stampa sono rimossi; le espressioni di visibilità `/VE` non sono valutate. Il gruppo di trasparenza di pagina e l'OutputIntent (del file principale) sono conservati, ma il file non dichiara conformità PDF/X.
- Font caricati dal titolare (solo .ttf, licenza che consente l'incorporamento) sono condivisi da tutta l'installazione, non per tenant: usare solo font di cui si possiede la licenza. Inclusi Arimo, Tinos, Cousine, Gelasio, EB Garamond, Carlito e Caladea (SIL OFL 1.1 o equivalente, metriche compatibili con Arial/Times/Courier/Georgia/Garamond/Calibri/Cambria), più i font Adobe Source Sans, Serif e Code Pro (SIL OFL 1.1, cartella `fonts-ofl/`). Gli Adobe Fonts del Creative Cloud non sono inclusi: la loro licenza non ne consente l'uso sul server.
- Mancano imposizione manuale, assistente di riordino, inserimenti condizionali, generazione di PDF/X conformi.
- Prova colore (solo anteprima, mai nel file generato): Little CMS via Pillow con un profilo CMYK caricato dall'utente o l'OutputIntent del documento; nessun profilo di stampa è incluso (licenze FOGRA/SWOP proprie). Modo «Separazioni»: un inchiostro alla volta (C, M, Y, K o tinta piatta). La sovrastampa è simulata con fusione Multiply (approssimazione); sfumature (shading) e immagini inline non vengono convertite; immagini Indexed/Lab restano com'erano.
- Monitor: controlli di prestampa in stile PDF/X (OutputIntent, RGB, trasparenze, livelli, coerenza dei box, inchiostri) a titolo informativo: l'app non genera né certifica PDF/X, e non esiste un validatore libero completo.
- Le sequenze salvate restano nel browser.

## Test

`sh tests/run.sh` (richiede poppler-utils, Playwright).
