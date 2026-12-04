"""Condizioni d'uso dell'app desktop: accettazione obbligatoria al primo avvio e a ogni nuova versione.

Il testo è static/termini.html. Si registrano versione, impronta del testo e data: un testo cambiato
senza aggiornare la versione richiede comunque una nuova accettazione.
"""
import hashlib
import json
import time
from pathlib import Path

from . import desktop_license as dl

TERMS_VERSION = 1
TEXT = Path(__file__).resolve().parent.parent / "static" / "termini.html"


def digest() -> str:
    return hashlib.sha256(TEXT.read_bytes()).hexdigest()


def _file() -> Path:
    return dl.data_dir() / "terms.json"


def accepted() -> bool:
    try:
        t = json.loads(_file().read_text())
    except (OSError, ValueError):
        return False
    return t.get("version") == TERMS_VERSION and t.get("sha256") == digest() and t.get("specific") is True


def accept(version: int, specific: bool) -> None:
    """Accettazione delle Condizioni e approvazione specifica delle clausole (artt. 1341-1342 c.c.)."""
    if version != TERMS_VERSION:
        raise ValueError("Le condizioni sono cambiate: rileggile prima di accettare")
    if specific is not True:
        raise ValueError("Serve anche l'approvazione specifica delle clausole indicate")
    _file().parent.mkdir(parents=True, exist_ok=True)
    _file().write_text(json.dumps({"version": TERMS_VERSION, "sha256": digest(), "specific": True,
                                   "accepted_at": int(time.time())}))
