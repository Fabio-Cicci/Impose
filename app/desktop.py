"""Lanciatore desktop: avvia il server solo su 127.0.0.1 e apre la finestra nativa."""
import os
import secrets
import socket
import threading
import time

import uvicorn
import webview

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


def main() -> None:
    token = secrets.token_urlsafe(32)  # un token per avvio: sblocca il canale /api/desktop/
    port = _free_port()
    root = dl.data_dir()
    os.environ.update({
        "DESKTOP_TOKEN": token,
        "DATA_DIR": str(root / "files"),
        "FONT_UPLOAD_DIR": str(root / "fonts"),
        "BASE_URL": f"http://127.0.0.1:{port}",
    })
    # importato dopo aver impostato l'ambiente: app.main legge la configurazione all'import
    from .main import app

    threading.Thread(target=uvicorn.run, kwargs={"app": app, "host": "127.0.0.1", "port": port,
                                                 "log_level": "warning"}, daemon=True).start()
    _wait(port)
    threading.Thread(target=dl.refresh, daemon=True).start()  # rinnovo del token, se c'è rete
    webview.create_window("VDP Studio", f"http://127.0.0.1:{port}/desk/enter?t={token}",
                          width=1280, height=860, min_size=(1024, 700))
    webview.start()
