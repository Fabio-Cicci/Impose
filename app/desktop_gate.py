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

from . import desktop_license as dl

WRITE = {"POST", "PUT", "PATCH", "DELETE"}
COOKIE = "vdp_desk"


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
        if scope["method"] in WRITE and dl.status()["state"] != "active":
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


def routes() -> list[Route]:
    """Rotte aggiunte solo in modalità desktop."""
    return [
        Route("/desk/enter", enter),
        Route("/api/desktop/license", license_status),
        Route("/api/desktop/license/activate", license_activate, methods=["POST"]),
        Route("/api/desktop/license/deactivate", license_deactivate, methods=["POST"]),
    ]
