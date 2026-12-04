"""Lanciatore desktop: backend locale su 127.0.0.1 (SQLite + worker) e finestra nativa."""
import logging
import os
import secrets
import socket
import threading
import time

import uvicorn

from . import desktop_license as dl


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait(port: int, timeout: float = 15.0) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("Server locale non avviato")


def _install_secret(root) -> str:
    """Chiave di firma delle sessioni: una per installazione, creata al primo avvio, mai nel repo."""
    path = root / "secret.key"
    if not path.exists():
        path.write_text(secrets.token_urlsafe(48))
        os.chmod(path, 0o600)
    return path.read_text().strip()


def start_backend() -> tuple[int, str]:
    """Avvia server e worker. Restituisce porta e token della sessione."""
    token = secrets.token_urlsafe(32)  # un token per avvio: sblocca il canale /api/desktop/
    port = _free_port()
    root = dl.data_dir()
    root.mkdir(parents=True, exist_ok=True)
    os.environ.update({
        "DESKTOP_TOKEN": token,
        "SECRET_KEY": _install_secret(root),
        "DB_BACKEND": "sqlite",
        "DB_PATH": str(root / "vdp.sqlite3"),
        "DATA_DIR": str(root / "files"),
        "FONT_UPLOAD_DIR": str(root / "fonts"),
        "BASE_URL": f"http://127.0.0.1:{port}",
        "SECURE_COOKIE": "0",  # http://127.0.0.1: i cookie Secure non sono accettati dalle webview
    })
    # importati dopo aver impostato l'ambiente: i moduli leggono la configurazione all'import
    from . import worker
    from .main import app

    threading.Thread(target=uvicorn.run, kwargs={"app": app, "host": "127.0.0.1", "port": port,
                                                 "log_level": "warning", "log_config": None},  # errori in vdp.log
                     daemon=True).start()
    threading.Thread(target=worker.main, daemon=True).start()
    _wait(port)
    threading.Thread(target=dl.refresh, daemon=True).start()  # rinnovo del token, se c'è rete
    return port, token


def _log_to_file() -> None:
    """App senza console: errori in <dati>/vdp.log, l'unico modo di diagnosticare un avvio fallito."""
    root = dl.data_dir()
    root.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=root / "vdp.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def selftest() -> None:
    """Avvia il backend dell'app compilata e ne verifica le pagine: usato dalla CI, senza finestra."""
    import http.cookiejar
    import urllib.request

    import webview  # noqa: F401  verifica che la webview sia nel pacchetto

    port, token = start_backend()
    base = f"http://127.0.0.1:{port}"
    web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    for path in ("/static/app.js", f"/desk/enter?t={token}", "/", "/api/desktop/license"):
        with web.open(base + path, timeout=10) as r:
            assert r.status == 200, (path, r.status)
    # motori nel pacchetto: un PDF generato, letto da pikepdf e rasterizzato da PDFium
    from reportlab.pdfgen import canvas

    from .main import rasterize
    pdf = dl.data_dir() / "selftest.pdf"
    c = canvas.Canvas(str(pdf))
    c.drawString(72, 720, "VDP Studio")
    c.save()
    assert rasterize(pdf, 1, 36).startswith(b"\x89PNG")
    print("selftest OK", base)


def main() -> None:
    _log_to_file()
    try:
        import webview  # solo nel desktop: i test e la CI non richiedono una GUI

        port, token = start_backend()
        logging.info("backend su 127.0.0.1:%s", port)
        webview.create_window("VDP Studio", f"http://127.0.0.1:{port}/desk/enter?t={token}",
                              width=1280, height=860, min_size=(1024, 700))
        webview.start()
    except Exception:
        logging.exception("avvio fallito")
        raise
