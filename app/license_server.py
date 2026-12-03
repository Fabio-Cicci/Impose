"""Server di licenza: attivazione, rinnovo, disattivazione e gestione da riga di comando.

Chiave privata in LICENSE_PRIVATE_KEY (seed Ed25519 in base64). Mai nel repo.
Uso CLI: python -m app.license_server {keygen|create|seats|free} ...
"""
import argparse
import base64
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse

from . import db, license as lic

MACHINE_RE = re.compile(r"^[0-9a-f]{64}$")


def fail(msg: str, code: int = 400):
    raise HTTPException(code, msg)


def _private_key() -> Ed25519PrivateKey:
    raw = os.environ.get("LICENSE_PRIVATE_KEY", "")
    if not raw:
        raise RuntimeError("LICENSE_PRIVATE_KEY non impostata")
    return Ed25519PrivateKey.from_private_bytes(base64.b64decode(raw))


def _fields(b: dict) -> tuple[str, str]:
    key, machine = str(b.get("key", "")), str(b.get("machine", ""))
    if not (8 <= len(key) <= 64) or not MACHINE_RE.match(machine):
        fail("Richiesta non valida")
    return lic.key_hash(key), machine


def _claim(kh: str, machine: str, refresh: bool) -> str:
    """Assegna o rinnova un posto. Le scritture avvengono nella stessa transazione del lock sulla licenza."""
    with db.tx("AUTH") as q:
        rows = q("SELECT tenant_id, seats, expires_at FROM licenses "
                 "WHERE key_hash=%s AND revoked_at IS NULL AND expires_at>now() FOR UPDATE", (kh,))
        if not rows:
            fail("Chiave non valida o scaduta", 403)
        license_row = rows[0]
        active = {r["machine_hash"] for r in q("SELECT machine_hash FROM activations WHERE key_hash=%s", (kh,))}
        decision = lic.seat_decision(license_row["seats"], active, machine)
        if refresh and decision != "existing":  # il rinnovo non assegna mai nuovi posti
            fail("Installazione non attivata", 403)
        if decision == "full":
            fail("Nessun posto disponibile: disattiva un'altra installazione", 409)
        if decision == "new":
            q("INSERT INTO activations(key_hash, machine_hash) VALUES (%s,%s)", (kh, machine))
        else:
            q("UPDATE activations SET last_seen=now() WHERE key_hash=%s AND machine_hash=%s", (kh, machine))
    return lic.issue(_private_key(), tenant=str(license_row["tenant_id"]), machine=machine,
                     license_expires=db.epoch(license_row["expires_at"]), now=int(time.time()))


async def activate(request: Request):
    kh, machine = _fields(await _json(request))
    token = await run_in_threadpool(_claim, kh, machine, False)
    return JSONResponse({"token": token, "offline_days": lic.OFFLINE_DAYS})


async def refresh(request: Request):
    kh, machine = _fields(await _json(request))
    token = await run_in_threadpool(_claim, kh, machine, True)
    return JSONResponse({"token": token, "offline_days": lic.OFFLINE_DAYS})


async def deactivate(request: Request):
    kh, machine = _fields(await _json(request))

    def release():
        with db.tx("AUTH") as q:
            q("DELETE FROM activations WHERE key_hash=%s AND machine_hash=%s", (kh, machine))

    await run_in_threadpool(release)
    return JSONResponse({"ok": True})


async def _json(request: Request) -> dict:
    try:
        b = await request.json()
    except ValueError:
        fail("JSON non valido")
    return b if isinstance(b, dict) else fail("JSON non valido")


# ---- amministrazione (CLI) -------------------------------------------------

def _cli(argv: list[str]) -> None:
    p = argparse.ArgumentParser(prog="python -m app.license_server")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("keygen", help="genera la coppia di chiavi di firma")
    c = sub.add_parser("create", help="crea una licenza e stampa la chiave (mostrata una sola volta)")
    c.add_argument("--tenant", required=True)
    c.add_argument("--seats", type=int, default=3)
    c.add_argument("--days", type=int, default=365)
    s = sub.add_parser("seats", help="elenca le installazioni attive")
    s.add_argument("key")
    f = sub.add_parser("free", help="libera un posto (prefisso dell'hash installazione)")
    f.add_argument("key")
    f.add_argument("machine_prefix")
    a = p.parse_args(argv)

    if a.cmd == "keygen":
        priv = Ed25519PrivateKey.generate()
        seed = priv.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                  serialization.NoEncryption())
        pub = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        print(f"LICENSE_PRIVATE_KEY={base64.b64encode(seed).decode()}  # solo sul server")
        print(f"pubkey (da inserire nel client): {base64.b64encode(pub).decode()}")
    elif a.cmd == "create":
        key = lic.new_key()
        with db.tx("AUTH") as q:
            expires = datetime.now(timezone.utc) + timedelta(days=a.days)
            q("INSERT INTO licenses(key_hash, tenant_id, seats, expires_at) VALUES (%s,%s,%s,%s)",
              (lic.key_hash(key), a.tenant, a.seats, expires.strftime("%Y-%m-%d %H:%M:%S")))
        print(key)
    elif a.cmd == "seats":
        with db.tx("AUTH") as q:
            for r in q("SELECT a.machine_hash, a.activated_at, a.last_seen FROM activations a "
                       "JOIN licenses l USING (key_hash) WHERE l.key_hash=%s", (lic.key_hash(a.key),)):
                print(r["machine_hash"], r["activated_at"], r["last_seen"])
    elif a.cmd == "free":
        with db.tx("AUTH") as q:
            n = q("DELETE FROM activations WHERE key_hash=%s AND machine_hash LIKE %s RETURNING machine_hash",
                  (lic.key_hash(a.key), a.machine_prefix + "%"))
        print(f"liberati: {len(n)}")


if __name__ == "__main__":
    _cli(sys.argv[1:])
