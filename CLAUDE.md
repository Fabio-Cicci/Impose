# Impose

SaaS multi-cliente per imposizione e gestione delle pagine PDF (famiglia di prodotti con VDP, codice separato). VPS minimo: 1 CPU / 2 GB.

- Stack: Starlette, PostgreSQL con RLS, ReportLab, pikepdf, JavaScript senza build.
- Struttura: `app/` (API, worker, motore), `static/` (interfaccia), `db/` (schema), `tests/`.
- Test: `sh tests/run.sh` (PostgreSQL 16, poppler-utils, Playwright); `DB_BACKEND=sqlite sh tests/run.sh` per il backend desktop.
- Backend desktop: `app/desktop.py` + `db/schema_sqlite.sql` (SQLite, un solo cliente, quote via trigger SQLite).
- `tests/shim/psycopg` sostituisce il driver reale solo nei test offline.
- Da fare: collaudo di Docker e psycopg reale sul VPS; pagamenti; imposizione manuale.
- Limiti noti: vedi `README.md`.

Rispondere in italiano, in modo conciso, mostrando prima il codice.
