"""Base comune: font, controllo e sblocco dei PDF."""
import io
import os
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

from fontTools.ttLib import TTCollection
from fontTools.ttLib import TTFont as SfntFont
from pikepdf import Pdf, PasswordError
from reportlab.graphics.shapes import STATE_DEFAULTS
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from . import fontsub

MM = 72 / 25.4
STATE_DEFAULTS["fontName"] = "DejaVuSans"  # il default Times-Roman non verrebbe incorporato
# font del progetto (licenze libere, testi in fonts-ofl/licenses): sempre presenti, anche nell'app desktop
OFL_DIR = Path(__file__).resolve().parent.parent / "fonts-ofl"
# font caricati dall'utente (solo TrueType, vedi upload_font)
UPLOAD_DIR = Path(os.environ.get("FONT_UPLOAD_DIR", "/data/fonts"))


def system_font_dirs() -> list[Path]:
    """Cartelle dei font installati sul computer (app desktop) o sul server."""
    home = Path.home()
    if sys.platform == "darwin":
        return [Path("/System/Library/Fonts"), Path("/Library/Fonts"), home / "Library/Fonts"]
    if sys.platform == "win32":
        local = Path(os.environ.get("LOCALAPPDATA", home / "AppData/Local"))
        return [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts", local / "Microsoft/Windows/Fonts"]
    return [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), home / ".local/share/fonts"]


# a parità di nome vince la prima cartella: progetto, poi sistema, poi caricati. FONT_DIRS usa os.pathsep
_env_dirs = os.environ.get("FONT_DIRS")
FONT_DIRS = ([Path(p) for p in _env_dirs.split(os.pathsep)] if _env_dirs else [OFL_DIR, *system_font_dirs()]) \
    + [UPLOAD_DIR]


class RenderError(ValueError):
    pass


class FontRef(NamedTuple):
    path: Path
    index: int  # faccia dentro una collezione .ttc; 0 per i .ttf


FONT_EXT = {".ttf", ".ttc"}


def _faces(path: Path) -> list[tuple[str, int]]:
    """Facce incorporabili di un file: TrueType (glyf), cmap Unicode, licenza che consente l'incorporamento.
    Esclusi i CFF/.otf (ReportLab non li incorpora) e i font a colori o bitmap."""
    try:
        faces = TTCollection(path, lazy=True).fonts if path.suffix.lower() == ".ttc" else [SfntFont(path, lazy=True)]
    except Exception:  # file danneggiati o formati non gestiti: si ignorano
        return []
    out = []
    try:
        for i, f in enumerate(faces):
            if "glyf" not in f or "OS/2" not in f or f["OS/2"].fsType & FSTYPE_RESTRICTED:
                continue
            if not any(t.isUnicode() for t in f["cmap"].tables):
                continue
            name = re.sub(r"[^A-Za-z0-9_.+-]", "", f["name"].getDebugName(6) or "") or path.stem
            out.append((name, i))
    except Exception:
        return []
    finally:
        for f in faces:
            f.close()
    return out


def _dirs_signature() -> tuple:
    """Cambia quando si aggiunge o toglie un font: l'indice si ricostruisce."""
    sig = []
    for d in FONT_DIRS:
        if d.is_dir():
            sig.extend((str(x), x.stat().st_mtime_ns) for x in [d, *(y for y in d.rglob("*") if y.is_dir())])
    return tuple(sig)


@lru_cache(maxsize=2)
def _index(signature: tuple) -> tuple[dict[str, FontRef], dict[str, FontRef]]:
    """(facce per nome PostScript, alias per nome di file usati dai modelli esistenti)."""
    faces: dict[str, FontRef] = {}
    aliases: dict[str, FontRef] = {}
    for d in FONT_DIRS:
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*")):
            if p.suffix.lower() in FONT_EXT and p.is_file():
                for name, i in _faces(p):
                    faces.setdefault(name, FontRef(p, i))
                    if i == 0:
                        aliases.setdefault(p.stem, FontRef(p, 0))
    return faces, aliases


def fonts() -> dict[str, FontRef]:
    """Font utilizzabili (progetto, computer, caricati), per nome PostScript o nome del file."""
    faces, aliases = _index(_dirs_signature())
    return {**aliases, **faces}


def font_names() -> list[str]:
    """Nomi da mostrare nei menu: uno per faccia."""
    return sorted(_index(_dirs_signature())[0], key=str.lower)


FONT_MAX = 20 << 20
FSTYPE_RESTRICTED = 0x0002  # licenza "solo anteprima": non incorporabile


def upload_font(raw: bytes, filename: str) -> str:
    """Valida un TrueType installabile e lo salva in UPLOAD_DIR. Restituisce il nome del font."""
    if len(raw) > FONT_MAX:
        raise RenderError("Font troppo grande (max 20 MB)")
    try:
        sfnt = SfntFont(io.BytesIO(raw))
    except Exception as e:
        raise RenderError("File font non valido") from e
    if "glyf" not in sfnt:  # OTF/CFF: ReportLab non li incorpora
        raise RenderError("Serve un font TrueType (.ttf); i .otf CFF non sono supportati")
    if sfnt["OS/2"].fsType & FSTYPE_RESTRICTED:
        raise RenderError("La licenza del font non ne consente l'incorporamento")
    stem = re.sub(r"[^A-Za-z0-9_-]", "", Path(filename).stem)[:60] or "Font"
    # nei menu compare il nome PostScript: è quello che non deve esistere già (file o computer)
    name = re.sub(r"[^A-Za-z0-9_.+-]", "", sfnt["name"].getDebugName(6) or "") or stem
    if name in fonts() or stem in fonts():
        raise RenderError(f"Esiste già un font chiamato {name if name in fonts() else stem}")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    tmp = UPLOAD_DIR / f".{stem}.part"
    tmp.write_bytes(raw)
    tmp.replace(UPLOAD_DIR / f"{stem}.ttf")
    return name


def _font(name: str) -> str:
    if name not in pdfmetrics.getRegisteredFontNames():
        ref = fonts().get(name)
        if not ref:
            raise RenderError(f"Font non disponibile: {name}")
        try:
            pdfmetrics.registerFont(TTFont(name, str(ref.path), subfontIndex=ref.index))
        except Exception as e:  # tabelle che ReportLab non sa leggere
            raise RenderError(f"Font non utilizzabile: {name}") from e
    return name




FONT_FILES = ("/FontFile", "/FontFile2", "/FontFile3")


def check_fonts(path: Path) -> list[dict]:
    """Font usati dal PDF (anche nei moduli) e se sono incorporati."""
    found: dict[str, bool] = {}
    flags: dict[str, tuple[bool, bool]] = {}  # grassetto/corsivo dal descrittore, per il suggerimento
    seen: set[tuple[int, int]] = set()
    try:
        with Pdf.open(path) as pdf:
            stack = [p.resources for p in pdf.pages]
            while stack:
                res = stack.pop()
                if res is None or not res.keys():
                    continue
                if res.is_indirect:
                    if res.objgen in seen:
                        continue
                    seen.add(res.objgen)
                for f in (res.get("/Font") or {}).values():
                    kind = str(f.get("/Subtype", ""))
                    desc = f.get("/FontDescriptor")
                    if kind == "/Type0":
                        desc = f.DescendantFonts[0].get("/FontDescriptor")
                    name = re.sub(r"^[A-Z]{6}\+", "", str(f.get("/BaseFont", "?"))[1:])
                    embedded = kind == "/Type3" or (desc is not None and any(k in desc for k in FONT_FILES))
                    found[name] = found.get(name, True) and embedded
                    if not embedded and desc is not None:
                        flags.setdefault(name, (
                            int(desc.get("/FontWeight", 400)) >= 600 or int(desc.get("/StemV", 0)) >= 140,
                            float(desc.get("/ItalicAngle", 0)) != 0,
                        ))
                for x in (res.get("/XObject") or {}).values():
                    if x.get("/Subtype") == "/Form":
                        stack.append(x.get("/Resources"))
    except Exception as e:
        raise RenderError("PDF illeggibile o protetto") from e
    available = fonts()
    out = []
    for n, e in sorted(found.items()):
        row = {"name": n, "embedded": e}
        if not e:  # font mancante: il motore propone il più simile installato
            row["suggestion"] = fontsub.suggest(n, available, *flags.get(n, (False, False)))
        out.append(row)
    return out


def unlock(path: Path, password: str = "") -> None:
    """Rimuove la cifratura in place: i passi successivi aprono il file senza password."""
    tmp = path.with_suffix(".unlocked.pdf")
    try:
        with Pdf.open(path, password=password) as pdf:
            if not pdf.is_encrypted:  # pikepdf al salvataggio non cifra: nessuna opzione encryption
                return
            pdf.save(tmp)
    except PasswordError as e:
        raise RenderError("PDF protetto: password mancante o errata") from e
    except Exception as e:  # file corrotti: qpdf tenta la riparazione all'apertura
        raise RenderError("PDF illeggibile") from e
    tmp.replace(path)


def check_pdf(path: Path) -> list[dict]:
    """Valida un PDF e restituisce dimensioni e rifilo (mm, dall'angolo alto sinistro)."""
    try:
        with Pdf.open(path) as pdf:
            out = []
            for p in pdf.pages:
                if int(p.obj.get("/Rotate", 0)) % 360:
                    raise RenderError("Pagine ruotate non supportate: riesporta il PDF senza rotazione")
                x1, y1, x2, y2 = map(float, p.cropbox)
                t = [float(v) for v in p.trimbox]
                out.append({"w": (x2 - x1) / MM, "h": (y2 - y1) / MM,
                            "trim": [(t[0] - x1) / MM, (y2 - t[3]) / MM,
                                     (t[2] - t[0]) / MM, (t[3] - t[1]) / MM]})
    except RenderError:
        raise
    except Exception as e:
        raise RenderError("PDF illeggibile o protetto") from e
    if not out:
        raise RenderError("PDF senza pagine")
    return out




def save_pdf(pdf, dst, legacy: bool = False, min_version: str = "1.4") -> None:
    """Salvataggio finale: flussi compressi e object stream (file più piccoli, apertura più rapida).
    legacy = compatibilità con RIP datati: niente object stream, PDF 1.4 (trasparenza nativa)."""
    from pikepdf import ObjectStreamMode
    pdf.save(dst, min_version=min_version, compress_streams=True, recompress_flate=False,
             object_stream_mode=ObjectStreamMode.disable if legacy else ObjectStreamMode.generate)
