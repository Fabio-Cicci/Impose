"""Strumenti sui PDF già esistenti: informazioni per pagina, annulla booklet, divisione in file."""
import re
from pathlib import Path

from pikepdf import Array, Dictionary, Name, Pdf

from .engine import MM, RenderError
from .impose import Impose, plan
from .pages import parse_pages

MAX_ROWS = 2000


def _mm(v) -> float:
    return round(float(v) / MM, 2)


def pages_info(path: Path) -> dict:
    """Per ogni pagina: formato di rifilo, pagina intera, abbondanza sui 4 lati e rotazione (mm)."""
    try:
        with Pdf.open(path) as pdf:
            rows = []
            for n, p in enumerate(pdf.pages, 1):
                media = [float(v) for v in p.mediabox]
                crop = [float(v) for v in p.cropbox]
                trim = [float(v) for v in p.trimbox]
                bleed = [float(v) for v in p.bleedbox] if "/BleedBox" in p.obj else None
                has_trim = "/TrimBox" in p.obj
                rows.append({
                    "n": n, "w": _mm(trim[2] - trim[0]), "h": _mm(trim[3] - trim[1]),
                    "page": [_mm(crop[2] - crop[0]), _mm(crop[3] - crop[1])],
                    "bleed": [_mm(trim[0] - crop[0]), _mm(crop[3] - trim[3]), _mm(crop[2] - trim[2]), _mm(trim[1] - crop[1])],
                    "bleedbox": bool(bleed), "trimbox": has_trim, "media": [_mm(media[2] - media[0]), _mm(media[3] - media[1])],
                    "rotate": int(p.obj.get("/Rotate", 0)) % 360,
                })
                if n >= MAX_ROWS:
                    break
            total = len(pdf.pages)
    except Exception as e:
        raise RenderError("PDF illeggibile o protetto") from e
    sizes = {(r["w"], r["h"]) for r in rows}
    return {"total": total, "rows": rows, "shown": len(rows), "mixed": len(sizes) > 1, "formats": sorted(sizes)[:12]}


# ---- annulla booklet -------------------------------------------------------------------------

def _side_map(kind: str, signature: int, pages: int):
    """Per ogni pagina logica (0-based): (facciata, metà 0=sinistra/1=destra). Usa lo stesso schema dell'impose."""
    total = pages * 2
    if kind == "sequence":
        sides = [[2 * i, 2 * i + 1] for i in range(pages)]
    else:
        _, _, sides, _ = plan(total, Impose(mode=kind, signature=signature or 16))
    where = {}
    for s, pair in enumerate(sides):
        for half, logical in enumerate(pair):
            if logical is not None and logical < total:
                where[logical] = (s, half)
    return total, where


def _labels(pdf_path: Path, limit: int = 16):
    """Numeri di pagina stampati nei margini alto/basso di ogni metà: {(facciata, metà): numero}."""
    import pdfplumber

    found = {}
    try:
        with pdfplumber.open(pdf_path) as doc:
            for s, page in enumerate(doc.pages[:limit]):
                mid = page.width / 2
                for half in (0, 1):
                    box = (half * mid, 0, (half + 1) * mid, page.height)
                    words = page.crop(box).extract_words()
                    edge = [w for w in words if re.fullmatch(r"\d{1,4}", w["text"])
                            and (w["top"] < page.height * 0.12 or w["bottom"] > page.height * 0.88)]
                    if edge:
                        found[s, half] = int(edge[0]["text"])
    except Exception:
        return {}
    return found


def detect_booklet(path: Path) -> dict:
    """Riconosce se il file è fatto di facciate imposte e con quale schema (punto metallico, brossura, in sequenza)."""
    info = pages_info(path)
    rows = info["rows"]
    n = info["total"]
    ratios = [r["page"][0] / r["page"][1] for r in rows]
    spreads = all(1.0 < v < 2.4 for v in ratios[:50]) and not info["mixed"]
    out = {"spreads": spreads, "pages": n, "kind": None, "signature": 0, "confidence": "bassa", "scores": {}}
    if not spreads:
        return out
    cands = [("saddle", 0)] + [("perfect", s) for s in (8, 16, 32, 64) if s < n * 2 and (n * 2) % s == 0] + [("sequence", 0)]
    labels = _labels(path)
    if len(labels) >= 4:
        for kind, sig in cands:
            total, where = _side_map(kind, sig, n)
            diffs = {}
            for logical, key in where.items():
                if key in labels:
                    diffs[labels[key] - (logical + 1)] = diffs.get(labels[key] - (logical + 1), 0) + 1
            best = max(diffs.values(), default=0)
            out["scores"][f"{kind}:{sig}"] = round(best / len(labels), 2)
        top = max(out["scores"], key=out["scores"].get)
        if out["scores"][top] >= 0.6:
            out["kind"], out["signature"] = top.split(":")[0], int(top.split(":")[1])
            out["confidence"] = "alta"
            return out
    # senza numeri leggibili: il punto metallico è il caso più comune
    out["kind"] = "saddle" if (n * 2) % 4 == 0 else "sequence"
    return out


def undo_booklet(src: Path, dst: Path, kind: str, signature: int = 0, margin: float = 0.0, skip_blank: bool = False):
    """Divide ogni facciata in due pagine e le rimette nell'ordine di lettura. Restituisce il numero di pagine."""
    if kind not in ("saddle", "perfect", "sequence"):
        raise RenderError("Schema non valido")
    with Pdf.open(src) as pdf, Pdf.new() as out:
        n = len(pdf.pages)
        if n > 10_000:
            raise RenderError("Troppe facciate")
        total, where = _side_map(kind, signature, n)
        m = margin * MM
        forms = {}
        count = 0
        for logical in range(total):
            if logical not in where:
                continue
            s, half = where[logical]
            if s >= n:
                continue
            p = pdf.pages[s]
            x1, y1, x2, y2 = (float(v) for v in p.cropbox)
            if x2 - x1 <= 2 * m or y2 - y1 <= 2 * m:
                raise RenderError("Il margine elimina l'intera pagina")
            mid = (x1 + x2) / 2
            bx = (x1 + m, mid) if half == 0 else (mid, x2 - m)
            box = [bx[0], y1 + m, bx[1], y2 - m]
            if s not in forms:
                f = p.as_form_xobject()
                if "/Matrix" in f:
                    del f["/Matrix"]
                forms[s] = out.copy_foreign(pdf.make_indirect(f))
            form = out.make_stream(b"")
            form.Type, form.Subtype = Name.XObject, Name.Form
            form.BBox = Array(box)
            form.Resources = Dictionary(XObject=Dictionary({"/S": forms[s]}))
            form.write(b"/S Do")
            w, h = box[2] - box[0], box[3] - box[1]
            page = out.add_blank_page(page_size=(w, h))
            page.obj.Resources = Dictionary(XObject=Dictionary({"/F": form}))
            page.obj.Contents = out.make_stream(f"q 1 0 0 1 {-box[0]:.4f} {-box[1]:.4f} cm /F Do Q".encode())
            count += 1
        out.save(dst)
    return count


# ---- dividi pagine ---------------------------------------------------------------------------

def halve_pages(src: Path, dst: Path, direction: str = "vertical", margin: float = 0.0, pages: str = "") -> int:
    """Divide ogni pagina in due: «vertical» = taglio verticale (sinistra, destra), «horizontal» = taglio orizzontale
    (sopra, sotto). Restituisce il numero di pagine create."""
    if direction not in ("vertical", "horizontal"):
        raise RenderError("Direzione non valida")
    with Pdf.open(src) as pdf, Pdf.new() as out:
        if len(pdf.pages) > 10_000:
            raise RenderError("Troppe pagine")
        m = margin * MM
        count = 0
        chosen = set(parse_pages(pages, len(pdf.pages)))
        for n, p in enumerate(pdf.pages):
            if n not in chosen:  # pagina non scelta: resta com'è
                out.pages.append(p)
                count += 1
                continue
            x1, y1, x2, y2 = (float(v) for v in p.cropbox)
            if x2 - x1 <= 2 * m or y2 - y1 <= 2 * m:
                raise RenderError("Il margine elimina l'intera pagina")
            f = p.as_form_xobject()
            if "/Matrix" in f:
                del f["/Matrix"]
            form = out.copy_foreign(pdf.make_indirect(f))
            if direction == "vertical":
                mid = (x1 + x2) / 2
                boxes = [[x1 + m, y1 + m, mid, y2 - m], [mid, y1 + m, x2 - m, y2 - m]]
            else:
                mid = (y1 + y2) / 2
                boxes = [[x1 + m, mid, x2 - m, y2 - m], [x1 + m, y1 + m, x2 - m, mid]]  # prima la metà alta
            for box in boxes:
                clip = out.make_stream(b"")
                clip.Type, clip.Subtype = Name.XObject, Name.Form
                clip.BBox = Array(box)
                clip.Resources = Dictionary(XObject=Dictionary({"/S": form}))
                clip.write(b"/S Do")
                page = out.add_blank_page(page_size=(box[2] - box[0], box[3] - box[1]))
                page.obj.Resources = Dictionary(XObject=Dictionary({"/F": clip}))
                page.obj.Contents = out.make_stream(f"q 1 0 0 1 {-box[0]:.4f} {-box[1]:.4f} cm /F Do Q".encode())
                count += 1
        out.save(dst)
    return count


def join_pages(src: Path, dst: Path, direction: str = "h", pages: str = "") -> int:
    """Unisce le pagine scelte due a due: «h» affiancate, «v» una sopra l'altra. Le altre restano com'erano.
    La pagina unita prende il posto della prima della coppia; un'eventuale ultima pagina dispari resta singola."""
    if direction not in ("h", "v"):
        raise RenderError("Direzione non valida")
    with Pdf.open(src) as pdf, Pdf.new() as out:
        total = len(pdf.pages)
        if total > 10_000:
            raise RenderError("Troppe pagine")
        chosen = sorted(set(parse_pages(pages, total)))
        partner = dict(zip(chosen[0::2], chosen[1::2]))  # prima -> seconda
        skip = set(partner.values())
        made = 0

        def form_of(p):
            f = p.as_form_xobject()
            if "/Matrix" in f:
                del f["/Matrix"]
            return out.copy_foreign(pdf.make_indirect(f)), [float(v) for v in p.cropbox]

        for n, p in enumerate(pdf.pages):
            if n in skip:
                continue
            if n not in partner:
                out.pages.append(p)
                continue
            (fa, a), (fb, b) = form_of(p), form_of(pdf.pages[partner[n]])
            wa, ha, wb, hb = a[2] - a[0], a[3] - a[1], b[2] - b[0], b[3] - b[1]
            w, h = (wa + wb, max(ha, hb)) if direction == "h" else (max(wa, wb), ha + hb)
            # prima pagina a sinistra / in alto
            ax, ay = (0, h - ha) if direction == "h" else (0, hb)
            bx, by = (wa, h - hb) if direction == "h" else (0, 0)
            page = out.add_blank_page(page_size=(w, h))
            page.obj.Resources = Dictionary(XObject=Dictionary({"/A": fa, "/B": fb}))
            page.obj.Contents = out.make_stream(
                f"q 1 0 0 1 {ax - a[0]:.4f} {ay - a[1]:.4f} cm /A Do Q q 1 0 0 1 {bx - b[0]:.4f} {by - b[1]:.4f} cm /B Do Q".encode())
            made += 1
        out.save(dst)
    return made


# ---- divisione ----------------------------------------------------------------------------------

def split_parts(total: int, every: int = 0, ranges: str = "") -> list[list[int]]:
    """Elenco delle parti (indici 0-based): ogni N pagine, oppure per intervalli «1-8, 9-16»; ogni intervallo è una parte."""
    if ranges.strip():
        parts = [parse_pages(r, total) for r in ranges.split(";") if r.strip()] if ";" in ranges else \
            [parse_pages(r, total) for r in _chunks(ranges)]
    elif every >= 1:
        parts = [list(range(i, min(i + every, total))) for i in range(0, total, every)]
    else:
        raise RenderError("Indica ogni quante pagine dividere oppure gli intervalli")
    if not parts or any(not p for p in parts):
        raise RenderError("Intervalli vuoti")
    if len(parts) > 500:
        raise RenderError("Troppe parti (max 500)")
    return parts


def _chunks(spec: str):
    """«1-8, 9-16, 20»: le virgole separano le parti (un intervallo per parte)."""
    return [c for c in (x.strip() for x in spec.split(",")) if c]


def write_parts(src: Path, parts: list[list[int]], dsts: list[Path]) -> None:
    with Pdf.open(src) as pdf:
        for idx, dst in zip(parts, dsts):
            with Pdf.new() as out:
                for i in idx:
                    out.pages.append(pdf.pages[i])
                out.save(dst)
