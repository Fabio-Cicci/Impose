"""Strumenti sui PDF già esistenti: informazioni per pagina, annulla booklet, divisione in file."""
import re
from pathlib import Path

from pikepdf import Array, Dictionary, Name, Pdf

from .engine import MM, RenderError, save_pdf
from .impose import Impose, plan
from .pagefix import tint_cmyk
from .pages import parse_pages

MAX_ROWS = 2000


def _mm(v) -> float:
    return round(float(v) / MM, 2)


def _walk_res(res, found, seen, depth=0):
    """Raccoglie font, spazi colore e immagini dalle risorse di una pagina (anche nei form XObject)."""
    if res is None or depth > 6:
        return
    for name, f in (res.get("/Font") or {}).items():
        try:
            d = f.get("/FontDescriptor")
            if d is None and "/DescendantFonts" in f:
                d = f.DescendantFonts[0].get("/FontDescriptor")
            emb = d is not None and any(k in d for k in ("/FontFile", "/FontFile2", "/FontFile3"))
            base = str(f.get("/BaseFont", name)).lstrip("/")
            found["fonts"][base.split("+")[-1]] = emb
        except Exception:
            continue
    for name, cs in (res.get("/ColorSpace") or {}).items():
        _color_space(cs, found)
    for name, xo in (res.get("/XObject") or {}).items():
        try:
            key = xo.objgen
            if key in seen:
                continue
            seen.add(key)
            if xo.get("/Subtype") == "/Image":
                if "/ColorSpace" in xo:
                    _color_space(xo.ColorSpace, found)
            elif xo.get("/Subtype") == "/Form":
                _walk_res(xo.get("/Resources"), found, seen, depth + 1)
        except Exception:
            continue
    for _, g in (res.get("/Pattern") or {}).items():
        try:
            _walk_res(g.get("/Resources"), found, seen, depth + 1)
        except Exception:
            continue


def _color_space(cs, found):
    try:
        if isinstance(cs, Name):
            n = str(cs)
            if n == "/DeviceCMYK": found["cmyk"] = True
            elif n == "/DeviceRGB": found["rgb"] = True
            elif n == "/DeviceGray": found["gray"] = True
            return
        kind = str(cs[0])
        if kind == "/ICCBased":
            n = int(cs[1].get("/N", 0))
            found["cmyk" if n == 4 else "rgb" if n == 3 else "gray"] = True
            found["profiles"].add(_profile_name(cs[1], n))
        elif kind in ("/CalRGB",): found["rgb"] = True
        elif kind in ("/CalGray",): found["gray"] = True
        elif kind in ("/Separation", "/DeviceN"):
            names = [str(cs[1]).lstrip("/")] if kind == "/Separation" else [str(x).lstrip("/") for x in cs[1]]
            for n in names:
                if n not in ("None",):
                    found["spots"].add(n)
                    found["spot_cmyk"].setdefault(n, tint_cmyk(cs))
            _color_space(cs[2], found)
        elif kind == "/Indexed":
            _color_space(cs[1], found)
    except Exception:
        pass


def icc_description(data: bytes) -> str | None:
    """Descrizione del profilo ICC (tag 'desc': testo ASCII nei profili v2, 'mluc' unicode nei v4)."""
    try:
        count = int.from_bytes(data[128:132], "big")
        for k in range(min(count, 100)):
            sig, off, size = data[132 + 12 * k:136 + 12 * k], *(int.from_bytes(data[136 + 12 * k + j:140 + 12 * k + j], "big") for j in (0, 4))
            if sig != b"desc":
                continue
            tag = data[off:off + size]
            if tag[:4] == b"desc":
                n = int.from_bytes(tag[8:12], "big")
                return tag[12:12 + n].split(b"\0")[0].decode("latin-1").strip() or None
            if tag[:4] == b"mluc":
                length, rel = int.from_bytes(tag[20:24], "big"), int.from_bytes(tag[24:28], "big")
                return tag[rel:rel + length].decode("utf-16-be", "replace").strip("\0 ") or None
    except Exception:
        pass
    return None


def _profile_name(stream, n):
    try:
        name = icc_description(stream.read_bytes()[:4096])
        if name:
            return name
    except Exception:
        pass
    return {4: "ICC CMYK", 3: "ICC RGB"}.get(n, "ICC grigio")


_OPS = {"k": "cmyk", "K": "cmyk", "rg": "rgb", "RG": "rgb", "g": "gray", "G": "gray"}


def _content_colors(page, found):
    """Colori dichiarati direttamente nel contenuto (k, rg, g...) della pagina."""
    try:
        from pikepdf import parse_content_stream
        for ins in parse_content_stream(page):
            op = str(ins.operator)
            if op in _OPS:
                found[_OPS[op]] = True
    except Exception:
        pass


def page_analysis(page) -> dict:
    found = {"fonts": {}, "profiles": set(), "spots": set(), "spot_cmyk": {}, "cmyk": False, "rgb": False, "gray": False}
    _content_colors(page, found)
    _walk_res(page.obj.get("/Resources"), found, set())
    spots = sorted(found["spots"] - {"All"})
    return {"cmyk": found["cmyk"], "rgb": found["rgb"], "gray": found["gray"],
            "fonts": [{"name": n, "embedded": e} for n, e in sorted(found["fonts"].items())],
            "spots": spots, "spot_cmyk": {n: found["spot_cmyk"].get(n) for n in spots}, "profiles": sorted(found["profiles"])}


def _has_transparency(res, seen, depth=0) -> bool:
    if res is None or depth > 4:
        return False
    for gs in (res.get("/ExtGState") or {}).values():
        try:
            if float(gs.get("/CA", 1)) < 1 or float(gs.get("/ca", 1)) < 1 or gs.get("/SMask", "/None") != "/None" \
                    or gs.get("/BM", "/Normal") not in ("/Normal", "/Compatible"):
                return True
        except Exception:
            continue
    for xo in (res.get("/XObject") or {}).values():
        try:
            if xo.objgen in seen:
                continue
            seen.add(xo.objgen)
            if "/SMask" in xo or (xo.get("/Subtype") == "/Form" and (
                    xo.get("/Group", {}).get("/S") == "/Transparency" or _has_transparency(xo.get("/Resources"), seen, depth + 1))):
                return True
        except Exception:
            continue
    return False


def prepress(pdf, rows) -> list[dict]:
    """Controlli pratici di prestampa (stile PDF/X), senza dichiarare né garantire la conformità."""
    out = []

    def add(level, text):
        out.append({"level": level, "text": text})

    declared = str(pdf.docinfo.get("/GTS_PDFXVersion", "")) if hasattr(pdf, "docinfo") else ""
    if declared:
        add("info", f"Dichiara {declared}: la conformità non è verificata")
    if not len(pdf.Root.get("/OutputIntents", [])):
        add("warn", "Nessun OutputIntent (condizione di stampa)")
    if any(r["rgb"] for r in rows):
        add("warn", "Contiene colori RGB")
    seen: set = set()
    pages = list(pdf.pages)[:MAX_ROWS]
    if any(p.obj.get("/Group", {}).get("/S") == "/Transparency" or _has_transparency(p.obj.get("/Resources"), seen) for p in pages):
        add("warn", "Usa trasparenze (ammesse solo da PDF/X-4)")
    if "/OCProperties" in pdf.Root:
        add("info", "Contiene livelli: quelli spenti in stampa vengono rimossi dall'impose")
    inks = ["CMYK"] if any(r["cmyk"] for r in rows) else []
    spots = sorted({s for r in rows for s in r["spots"]})
    if inks or spots:
        add("info", "Inchiostri: " + " ".join(inks + spots))
    return out


BOX_TOL = 0.5  # pt: sotto questa soglia gli scarti sono arrotondamenti dell'esportazione

BOX_ISSUES = {
    "trim_missing": "TrimBox assente: si usa la CropBox come rifilo",
    "trim_outside_media": "TrimBox fuori dalla pagina (MediaBox)",
    "trim_outside_bleed": "TrimBox fuori dalla BleedBox",
    "bleed_outside_media": "BleedBox fuori dalla pagina (MediaBox)",
    "crop_outside_media": "CropBox fuori dalla MediaBox",
    "empty_box": "Box con area nulla o negativa",
}


def box_issues(p) -> list[str]:
    """Incoerenze tra MediaBox, CropBox, BleedBox e TrimBox di una pagina (codici di BOX_ISSUES)."""
    out = []
    media = [float(v) for v in p.mediabox]
    crop = [float(v) for v in p.cropbox]
    trim = [float(v) for v in p.trimbox]
    boxes = {"media": media, "crop": crop, "trim": trim}
    has_bleed = "/BleedBox" in p.obj
    if has_bleed:
        boxes["bleed"] = [float(v) for v in p.bleedbox]
    if any(b[2] - b[0] <= 0 or b[3] - b[1] <= 0 for b in boxes.values()):
        return ["empty_box"]
    inside = lambda a, b: a[0] >= b[0] - BOX_TOL and a[1] >= b[1] - BOX_TOL and a[2] <= b[2] + BOX_TOL and a[3] <= b[3] + BOX_TOL
    if "/TrimBox" not in p.obj:
        out.append("trim_missing")
    if not inside(crop, media):
        out.append("crop_outside_media")
    if not inside(trim, media):
        out.append("trim_outside_media")
    if has_bleed:
        if not inside(boxes["bleed"], media):
            out.append("bleed_outside_media")
        if not inside(trim, boxes["bleed"]):
            out.append("trim_outside_bleed")
    return out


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
                    **page_analysis(p),
                })
                if n >= MAX_ROWS:
                    break
            total = len(pdf.pages)
            found: dict[str, list[int]] = {}
            for n, p in enumerate(pdf.pages, 1):  # controllo leggero: su tutte le pagine, non solo sulle prime
                for code in box_issues(p):
                    found.setdefault(code, []).append(n)
            if len(found.get("trim_missing", [])) == total:  # nessuna pagina ha TrimBox: file non preparato, non un'incoerenza
                del found["trim_missing"]
            boxes = [{"issue": BOX_ISSUES[c], "count": len(v), "pages": v[:8]} for c, v in found.items()]
            check = prepress(pdf, rows)
            repaired = bool(pdf.get_warnings())  # qpdf ha ricostruito la struttura del file
            intents = []
            for oi in pdf.Root.get("/OutputIntents", []):
                try:
                    prof = oi.get("/DestOutputProfile")
                    name = (icc_description(prof.read_bytes()[:4096]) if prof is not None else None) or str(oi.get("/OutputConditionIdentifier", "")) or None
                    if name and name not in intents:
                        intents.append(name)
                except Exception:
                    continue
    except Exception as e:
        raise RenderError("PDF illeggibile o protetto") from e
    sizes = {(r["w"], r["h"]) for r in rows}
    return {"total": total, "rows": rows, "shown": len(rows), "intents": intents, "repaired": repaired, "boxes": boxes, "prepress": check, "mixed": len(sizes) > 1, "formats": sorted(sizes)[:12]}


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
        save_pdf(out, dst)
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
        save_pdf(out, dst)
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
        save_pdf(out, dst)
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
                save_pdf(out, dst)
