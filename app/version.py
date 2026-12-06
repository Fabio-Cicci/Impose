"""Versione dell'app: VERSION (MAJOR.MINOR.PATCH) più il numero di build, automatico a ogni compilazione.

MAJOR 0 finché non si è in produzione; MINOR = funzione nuova; PATCH = correzione.
La build è il numero dei commit: la scrive packaging/build_desktop.py in app/_build.py."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))  # nel pacchetto PyInstaller: cartella dati


def version() -> str:
    try:
        return (ROOT / "VERSION").read_text().strip()
    except OSError:
        return "0.0.0"


def build() -> int:
    try:
        from . import _build  # generato in fase di compilazione
        return int(_build.BUILD)
    except (ImportError, ValueError):
        pass
    try:  # sviluppo: numero dei commit
        out = subprocess.run(["git", "rev-list", "--count", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=5)
        return int(out.stdout.strip()) if out.returncode == 0 else 0
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0


def info() -> dict:
    v, b = version(), build()
    return {"version": v, "build": b, "label": f"{v} (build {b})", "production": int(v.split(".")[0]) >= 1}
