# VDP Studio

## Installazione (VPS Linux con Docker, dominio puntato al server)

```sh
cat > .env <<EOF
DOMAIN=vdp.tuodominio.it
SECRET_KEY=$(openssl rand -hex 32)
POSTGRES_PASSWORD=$(openssl rand -hex 24)
DB_PASSWORD=$(openssl rand -hex 24)
EOF
chmod 600 .env
mkdir -p fonts            # TTF aggiuntivi
docker compose up -d --build
docker compose exec api python -m app.admin cliente@esempio.it   # primo invito
```

Con 2 GB di RAM aggiungere 2-4 GB di swap.

## Backup

```sh
docker compose exec db pg_dump -U postgres vdp > vdp.sql   # più il volume `files`
```

## Limiti attuali

- Barcode: Code128, GS1-128, Code39, EAN-13/8, UPC-A, ITF, QR. Mancano DataMatrix, PDF417, Aztec (richiedono libzint).
- I font non incorporati nel PDF caricato restano tali: manca un preflight del fondo.
- Annotazioni e campi modulo dei PDF non vengono riportati nell'impose.
- Docker e il driver psycopg reale non sono ancora stati provati: fare un collaudo sul VPS.
- Solo font TTF; niente tinte piatte, PDF/VT, .xls.
- Impose: mancano imposizione manuale, assistente di riordino, inserimenti condizionali, PDF/X.
- Le sequenze salvate di impose restano nel browser.
- Pagamenti non collegati; i limiti si cambiano nella tabella `plans`.
- Un utente appartiene a un solo cliente.
- Il rendering di anteprima gira nel processo API.

## Test

`sh tests/run.sh` (richiede PostgreSQL 16 locale, poppler-utils, Playwright).
Il driver in `tests/shim` sostituisce psycopg solo nei test offline.
