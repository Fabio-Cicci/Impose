# Impose

App desktop (macOS 13+, Windows) per imposizione e gestione delle pagine PDF (famiglia di prodotti con VDP, codice separato). Solo desktop: nessun server, nessun Docker. La versione web non viene più aggiornata (decisione dell'utente): modifiche e test riguardano solo l'app desktop.

- Stack: Starlette + SQLite locale, ReportLab, pikepdf, pywebview + PyInstaller, JavaScript senza build.
- Struttura: `app/` (API, worker, motore), `static/` (interfaccia), `db/schema_sqlite.sql`, `packaging/` (build), `tests/`.
- Test: `sh tests/run.sh` (poppler-utils, Playwright).
- Versione: file `VERSION` (MAJOR.MINOR.PATCH, MAJOR 0 finché non è in produzione) + numero di build = commit Git.
- Build: GitHub Actions `.github/workflows/desktop.yml` (Intel, Apple Silicon, Windows).
- Da fare: pagamenti; imposizione manuale.
- Limiti noti: vedi `README.md`.

Rispondere in italiano, in modo conciso, mostrando prima il codice.
