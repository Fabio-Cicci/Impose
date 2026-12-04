"""Guardia desktop: sola lettura senza licenza attiva, e canale locale protetto da token.

Attiva solo con DESKTOP_TOKEN impostato (dal lanciatore). Il server SaaS non la usa.
"""
import hmac
import json
import os

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse
from starlette.routing import Route

import os
import uuid

from . import auth, db
from . import desktop_license as dl

WRITE = {"POST", "PUT", "PATCH", "DELETE"}
WRITABLE = {"active", "trial"}  # licenza attiva o prova offline in corso
COOKIE = "vdp_desk"
# accesso e recupero password restano disponibili senza licenza: altrimenti non si entra nell'app
OPEN_WRITES = {"/api/register", "/api/login", "/api/logout", "/api/password/forgot", "/api/password/reset",
               "/api/license/seats", "/api/license/free",  # liberare un posto serve anche con licenza scaduta
               "/api/preview", "/api/impose/preview", "/api/impose/thumbs"}  # anteprime: calcolano, non salvano


def _token() -> str:
    return os.environ.get("DESKTOP_TOKEN", "")


class Gate:
    """Middleware ASGI: blocca le scritture quando la licenza non è attiva."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if scope["type"] != "http" or not path.startswith("/api/") or path.startswith("/api/desktop/"):
            return await self.app(scope, receive, send)
        if scope["method"] in WRITE and path not in OPEN_WRITES and dl.status()["state"] not in WRITABLE:
            res = JSONResponse({"error": "Licenza non attiva: app in sola lettura"}, 402)
            return await res(scope, receive, send)
        return await self.app(scope, receive, send)


def _authorized(request: Request) -> bool:
    expected = _token()
    got = request.cookies.get(COOKIE, "")
    return bool(expected) and hmac.compare_digest(got, expected)


async def enter(request: Request):
    """Il lanciatore apre /desk/enter?t=TOKEN una sola volta e salva il cookie."""
    if not hmac.compare_digest(request.query_params.get("t", ""), _token() or "\0"):
        return JSONResponse({"error": "Accesso negato"}, 403)
    res = RedirectResponse("/", 303)
    res.set_cookie(COOKIE, _token(), httponly=True, samesite="strict", path="/")
    return res


async def license_status(request: Request):
    if not _authorized(request):
        return JSONResponse({"error": "Accesso negato"}, 403)
    return JSONResponse(await run_in_threadpool(dl.status))


async def license_activate(request: Request):
    if not _authorized(request):
        return JSONResponse({"error": "Accesso negato"}, 403)
    try:
        key = str((await request.json()).get("key", "")).strip()
    except (ValueError, AttributeError):
        return JSONResponse({"error": "Richiesta non valida"}, 400)
    try:
        state = await run_in_threadpool(dl.activate, key)
    except dl.LicenseError as e:
        return JSONResponse({"error": str(e)}, 403)
    except dl.Offline as e:
        return JSONResponse({"error": str(e)}, 503)
    return JSONResponse(state)


async def license_deactivate(request: Request):
    if not _authorized(request):
        return JSONResponse({"error": "Accesso negato"}, 403)
    try:
        state = await run_in_threadpool(dl.deactivate)
    except dl.Offline as e:
        return JSONResponse({"error": str(e)}, 503)
    return JSONResponse(state)


def _needs_setup() -> bool:
    with db.tx("AUTH") as q:
        return not q("SELECT 1 FROM tenants LIMIT 1")


async def setup_status(request: Request):
    if not _authorized(request):
        return JSONResponse({"error": "Accesso negato"}, 403)
    return JSONResponse({"needed": await run_in_threadpool(_needs_setup)})


async def setup(request: Request):
    """Primo avvio: crea il cliente locale e il titolare. Chiuso appena esiste un cliente."""
    if not _authorized(request):
        return JSONResponse({"error": "Accesso negato"}, 403)
    try:
        b = await request.json()
    except ValueError:
        return JSONResponse({"error": "Richiesta non valida"}, 400)
    email = str(b.get("email", "")).strip().lower()
    pw = str(b.get("password", ""))
    if "@" not in email or len(pw) < 10:
        return JSONResponse({"error": "Email valida e password di almeno 10 caratteri"}, 400)

    def create():
        with db.tx("AUTH") as q:
            if q("SELECT 1 FROM tenants LIMIT 1"):
                return None
            tenant, user = str(uuid.uuid4()), str(uuid.uuid4())
            q("INSERT INTO tenants(id,name) VALUES (%s,%s)", (tenant, str(b.get("company") or email)[:100]))
            q("INSERT INTO users(id,email,password_hash) VALUES (%s,%s,%s)", (user, email, auth.hash_password(pw)))
            q("INSERT INTO memberships(tenant_id,user_id,role) VALUES (%s,%s,'owner')", (tenant, user))
            return user, tenant

    made = await run_in_threadpool(create)
    if made is None:
        return JSONResponse({"error": "Installazione già configurata"}, 409)
    res = JSONResponse({"ok": True})
    res.set_cookie("session", auth.sign(*made), max_age=auth.SESSION_SECONDS, httponly=True,
                   samesite="strict", secure=os.environ.get("SECURE_COOKIE", "0") == "1")
    return res


def routes() -> list[Route]:
    """Rotte aggiunte solo in modalità desktop."""
    return [
        Route("/desk/enter", enter),
        Route("/api/desktop/license", license_status),
        Route("/api/desktop/license/activate", license_activate, methods=["POST"]),
        Route("/api/desktop/license/deactivate", license_deactivate, methods=["POST"]),
        Route("/api/desktop/setup", setup_status),
        Route("/api/desktop/setup", setup, methods=["POST"]),
    ]
