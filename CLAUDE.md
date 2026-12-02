# VDP Studio

SaaS multi-cliente per stampa a dati variabili e impose. VPS minimo: 1 CPU / 2 GB.

- Stack: Starlette, PostgreSQL con RLS, ReportLab, pikepdf, JavaScript senza build.
- Struttura: `app/` (API, worker, motore), `static/` (interfaccia), `db/` (schema), `tests/`.
- Test: `sh tests/run.sh` (PostgreSQL 16, poppler-utils, Playwright).
- `tests/shim/psycopg` sostituisce il driver reale solo nei test offline.
- Da fare: collaudo di Docker e psycopg reale sul VPS; DataMatrix, PDF417, Aztec (libzint);
  formato numerico per ogni segnaposto; pagamenti; recupero password; tinte piatte.
- Limiti noti: vedi `README.md`.

Rispondere in italiano, in modo conciso, mostrando prima il codice.
