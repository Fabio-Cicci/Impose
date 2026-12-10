"""Genera le icone del programma dall'immagine sorgente (packaging/icons/impose-icon.png, 1024×1024 con trasparenza):
Impose.icns (macOS), Impose.ico (Windows), favicon per l'interfaccia. Uso: python packaging/make_icons.py"""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "packaging" / "icons" / "impose-icon.png"
OUT = ROOT / "packaging" / "icons"


def main():
    im = Image.open(SRC).convert("RGBA")
    assert im.size[0] == im.size[1] >= 512, "serve un quadrato di almeno 512 px"
    im = im.resize((1024, 1024), Image.LANCZOS) if im.size != (1024, 1024) else im
    im.save(OUT / "Impose.icns", format="ICNS")
    im.save(OUT / "Impose.ico", format="ICO", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    im.resize((64, 64), Image.LANCZOS).save(ROOT / "static" / "favicon.png", optimize=True)
    im.resize((180, 180), Image.LANCZOS).save(ROOT / "static" / "apple-touch-icon.png", optimize=True)


if __name__ == "__main__":
    main()
