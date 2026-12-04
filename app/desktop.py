"""Lanciatore desktop: backend locale su 127.0.0.1 (SQLite + worker) e finestra nativa."""
import logging
import os
import secrets
import shutil
import socket
import threading
import time
import uuid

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


class DeskApi:
    """Esposta alla pagina come window.pywebview.api: dialoghi nativi che la webview non offre."""

    def save_pdf(self, asset_id: str) -> dict:
        """Chiede dove salvare il PDF generato e lo copia lì. Un link di download in WKWebView
        sostituirebbe la pagina con il PDF, senza modo di tornare indietro."""
        import webview

        from . import db
        try:
            aid = str(uuid.UUID(str(asset_id)))
        except ValueError:
            return {"error": "Identificativo non valido"}
        with db.tx("WORKER") as q:
            r = q("SELECT name, path FROM assets WHERE id=%s AND kind='output' AND path<>''", (aid,))
        if not r:
            return {"error": "File non più disponibile: generalo di nuovo"}
        save = getattr(getattr(webview, "FileDialog", None), "SAVE", None) or webview.SAVE_DIALOG
        dest = webview.windows[0].create_file_dialog(save, save_filename=r[0]["name"], file_types=("PDF (*.pdf)",))
        if not dest:
            return {"cancelled": True}
        dest = dest if isinstance(dest, str) else dest[0]
        try:
            shutil.copyfile(r[0]["path"], dest)
        except OSError as e:
            logging.exception("salvataggio fallito")
            return {"error": f"Salvataggio non riuscito: {e.strerror or e}"}
        return {"saved": dest}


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
    # font: quello predefinito è nel pacchetto; quelli del computer si leggono dalle cartelle di sistema
    from . import engine
    assert engine._font("DejaVuSans") == "DejaVuSans"
    print("font disponibili:", len(engine.font_names()))
    print("selftest OK", base)


def main() -> None:
    _log_to_file()
    try:
        import webview  # solo nel desktop: i test e la CI non richiedono una GUI

        port, token = start_backend()
        logging.info("backend su 127.0.0.1:%s", port)
        webview.create_window("VDP Studio", f"http://127.0.0.1:{port}/desk/enter?t={token}",
                              width=1280, height=860, min_size=(1024, 700), js_api=DeskApi())
        webview.start()
    except Exception:
        logging.exception("avvio fallito")
        raise
