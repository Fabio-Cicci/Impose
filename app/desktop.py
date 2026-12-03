"""Lanciatore desktop: backend locale su 127.0.0.1 (SQLite + worker) e finestra nativa."""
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
                                                 "log_level": "warning"}, daemon=True).start()
    threading.Thread(target=worker.main, daemon=True).start()
    _wait(port)
    threading.Thread(target=dl.refresh, daemon=True).start()  # rinnovo del token, se c'è rete
    return port, token


def main() -> None:
    import webview  # solo nel desktop: i test e la CI non richiedono una GUI

    port, token = start_backend()
    webview.create_window("VDP Studio", f"http://127.0.0.1:{port}/desk/enter?t={token}",
                          width=1280, height=860, min_size=(1024, 700))
    webview.start()
