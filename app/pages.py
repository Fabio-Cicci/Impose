"""Strumenti pagina: sequenza logica (elimina, inserisci, riordina) e contenuto di ogni pagina
(rifilo, abbondanze, ridimensionamento, mascherature, testi, sovrapposizioni)."""
import io
import re
from dataclasses import dataclass, replace
from typing import Literal

from pikepdf import Array, Dictionary, Name, Pdf
from pydantic import BaseModel, Field, field_validator
from reportlab.lib.colors import CMYKColor
from reportlab.pdfgen import canvas

from . import engine
from .engine import MM, RenderError, _font
from .layers import flatten_page, hidden_groups, page_group
from .pagefix import Fixer

MAX_PAGES = 20_000


class Op(BaseModel):
    op: Literal["delete", "keep", "reverse", "rotate", "insert_blank", "insert", "duplicate", "move", "shuffle", "interleave", "trim", "gray", "spot", "font"]
    pages: str = Field("", max_length=4000)  # "1-3,5,ultima", "pari", "dispari"; vuoto = tutte
    at: int = Field(1, ge=1)  # inserisce prima di questa posizione
    count: int = Field(1, ge=1, le=1000)
    angle: Literal[90, 180, 270] = 90
    input_id: str = ""
    rule: str = Field("", max_length=2000)  # shuffle: "4 1 2 3", 0 = bianca
    reverse: bool = False  # interleave: i retri arrivano in ordine inverso (pila girata sullo scanner)
    collate: bool = True  # duplicate: True = 111 222 333 (copie accanto alla pagina), False = 123 123 123
    trim_left: float = Field(0, ge=-200, le=500)  # trim: rifilo e spostamento delle sole pagine scelte (mm)
    trim_right: float = Field(0, ge=-200, le=500)
    trim_top: float = Field(0, ge=-200, le=500)
    trim_bottom: float = Field(0, ge=-200, le=500)
    shift_x: float = Field(0, ge=-500, le=500)
    shift_y: float = Field(0, ge=-500, le=500)  # positivo = verso il basso (misurato dall'alto)
    from_name: str = Field("", max_length=200)  # spot: tinta piatta da cambiare; font: nome PostScript del font
    to_name: str = Field("", max_length=200)  # spot: nuova tinta (to_kind "spot"); font: font di destinazione
    to_kind: Literal["spot", "cmyk"] = "spot"
    cmyk: tuple[float, float, float, float] | None = None  # percentuali 0-100; spot→spot: None = conserva il CMYK del file



class Stamp(BaseModel):
    text: str = Field(max_length=300)  # <<pagina>>, <<totale>>, <<numero>>
    pages: str = ""
    x: float = 10  # mm dal rifilo, angolo alto sinistro
    y: float = 10
    size: float = Field(9, gt=1, le=300)
    align: Literal["left", "center", "right"] = "left"
    start: int = 1
    pad: int = Field(0, ge=0, le=20)  # numerazione Bates
    cmyk: tuple[float, float, float, float] = (0, 0, 0, 100)
    font: str = "DejaVuSans"
    rotate: Literal[0, 90, 180, 270] = 0  # gradi antiorari attorno al punto (x, y)


class Mask(BaseModel):
    pages: str = ""
    x: float
    y: float
    w: float = Field(gt=0, le=2000)
    h: float = Field(gt=0, le=2000)


class Overlay(BaseModel):
    input_id: str
    page: int = Field(1, ge=1)
    pages: str = ""
    x: float = 0
    y: float = 0
    scale: float = Field(1, gt=0, le=20)


class Content(BaseModel):
    ops: list[Op] = Field([], max_length=500)
    legacy_pdf: bool = False  # compatibilità RIP datati: PDF senza object stream
    bleed: float = Field(0, ge=0, le=20)  # mm
    bleed_mode: Literal["existing", "mirror", "scale"] = "existing"
    trim_left: float = Field(0, ge=-200, le=500)  # positivo = rifila, negativo = allarga
    trim_right: float = Field(0, ge=-200, le=500)
    trim_top: float = Field(0, ge=-200, le=500)
    trim_bottom: float = Field(0, ge=-200, le=500)
    shift_x: float = Field(0, ge=-500, le=500)
    shift_y: float = Field(0, ge=-500, le=500)  # positivo = verso il basso (misurato dall'alto)
    resize_w: float = Field(0, ge=0, le=2000)  # 0 = formato originale
    resize_h: float = Field(0, ge=0, le=2000)
    resize_mode: Literal["none", "percent", "fit", "fill"] = "none"  # non scalare, percentuale, adatta al formato, riempi
    resize_pct: float = Field(100, gt=0, le=1000)  # con resize_mode="percent"
    resize_center: bool = True  # contenuto al centro del formato; altrimenti in alto a sinistra

    @field_validator("resize_mode", mode="before")
    @classmethod
    def _legacy_mode(cls, v):
        return "none" if v == "center" else v  # vecchio «centra senza scalare»
    stamps: list[Stamp] = Field([], max_length=10)
    masks: list[Mask] = Field([], max_length=20)
    overlays: list[Overlay] = Field([], max_length=5)


@dataclass(frozen=True)
class Ref:
    doc: str  # "" = documento principale, altrimenti id del file inserito
    index: int
    rotate: int = 0
    adj: tuple = (0, 0, 0, 0, 0, 0)  # rifilo sx dx alto basso e spostamento x y (mm) di questa pagina
    gray: bool = False  # pagina in bianco e nero
    edits: tuple = ()  # correzioni di tinte piatte e font (vedi pagefix)


def parse_pages(spec: str, n: int) -> list[int]:
    """Indici 0-based nell'ordine scritto."""
    spec = spec.strip().lower()
    if spec in ("", "tutte", "all"):
        return list(range(n))
    if spec in ("pari", "dispari", "even", "odd"):
        return list(range(1 if spec in ("pari", "even") else 0, n, 2))

    tok = r"(?:ultim[ao]|last)(?:\s*-\s*\d+)?|\d+"

    def num(t):
        m = re.fullmatch(r"(?:(?:ultim[ao]|last)(?:\s*-\s*(\d+))?)|(\d+)", t.strip())
        v = (int(m[2]) if m[2] else n - int(m[1] or 0)) if m else 0
        if not 1 <= v <= n:
            raise RenderError(f"Pagina non valida: {t.strip()!r} (il documento ne ha {n})")
        return v - 1

    out = []
    for part in spec.split(","):
        # "a..b" o "a-b", con a e b numeri o "ultima[-k]": "ultima-3-ultima-1", "2..ultima-1"; a > b = ordine inverso
        m = re.fullmatch(rf"\s*({tok})\s*(?:(?:\.\.|-)\s*({tok}))?\s*", part)
        if not m:
            raise RenderError(f"Pagina non valida: {part.strip()!r} (il documento ne ha {n})")
        i = num(m[1])
        j = num(m[2]) if m[2] else i
        out += range(i, j + 1) if i <= j else range(i, j - 1, -1)
        if len(out) > MAX_PAGES:
            raise RenderError("Intervallo troppo lungo")
    return out


def sequence(ops: list[Op], count) -> list[Ref | None]:
    """count(doc_id) -> numero di pagine. None = pagina bianca."""
    seq: list[Ref | None] = [Ref("", i) for i in range(count(""))]
    for o in ops:
        n = len(seq)
        if o.op in ("insert_blank", "insert"):
            at = min(o.at - 1, n)
            if o.op == "insert_blank":
                new = [None] * o.count
            else:
                new = [Ref(o.input_id, i) for i in parse_pages(o.pages, count(o.input_id))] * o.count
            seq[at:at] = new
        elif o.op == "interleave":
            # fronti e retri scansionati a parte: f1 r1 f2 r2 ... I retri vengono dal file scelto o dalla seconda metà
            if o.input_id:
                fronts, backs = seq, [Ref(o.input_id, i) for i in range(count(o.input_id))]
            else:
                if n % 2:
                    raise RenderError("Per fondere fronti e retri serve un numero pari di pagine")
                fronts, backs = seq[: n // 2], seq[n // 2 :]
            if o.reverse:
                backs = backs[::-1]
            if len(fronts) != len(backs):
                raise RenderError(f"Fronti e retri non coincidono: {len(fronts)} contro {len(backs)} pagine")
            seq = [p for pair in zip(fronts, backs) for p in pair]
        elif o.op == "shuffle":
            try:
                rule = [int(v) for v in o.rule.replace(",", " ").split()]
            except ValueError:
                raise RenderError("Regola di riordino non valida")
            size = max(rule, default=0)
            if size < 1 or min(rule) < 0:
                raise RenderError("Regola di riordino non valida")
            if -(-n // size) * len(rule) > MAX_PAGES:
                raise RenderError("Troppe pagine dopo il riordino")
            seq = [group[r - 1] if r else None
                   for s in range(0, n, size)
                   for group in [(seq[s : s + size] + [None] * size)[:size]]
                   for r in rule]
        else:
            sel = parse_pages(o.pages, n)
            chosen = set(sel)
            if o.op == "delete":
                seq = [p for i, p in enumerate(seq) if i not in chosen]
            elif o.op == "keep":
                seq = [seq[i] for i in sel]
            elif o.op == "reverse":
                values = [seq[i] for i in sorted(chosen)]
                for i, v in zip(sorted(chosen), reversed(values)):
                    seq[i] = v
            elif o.op == "rotate":
                for i in chosen:
                    if seq[i]:
                        seq[i] = replace(seq[i], rotate=(seq[i].rotate + o.angle) % 360)
            elif o.op == "trim":
                vals = (o.trim_left, o.trim_right, o.trim_top, o.trim_bottom, o.shift_x, o.shift_y)
                for i in chosen:
                    if seq[i]:
                        seq[i] = replace(seq[i], adj=tuple(a + b for a, b in zip(seq[i].adj, vals)))
            elif o.op in ("spot", "font"):
                if not o.from_name or (o.op == "font" or o.to_kind == "spot") and not o.to_name:
                    raise RenderError("Sostituzione incompleta: indica da cosa e a cosa")
                if o.cmyk and not all(0 <= v <= 100 for v in o.cmyk):
                    raise RenderError("Valori CMYK da 0 a 100")
                e = (("font", o.from_name, o.to_name) if o.op == "font"
                     else ("spot", o.from_name, o.to_kind, o.to_name, o.cmyk))
                for i in chosen:
                    if seq[i]:
                        seq[i] = replace(seq[i], edits=seq[i].edits + (e,))
            elif o.op == "gray":
                for i in chosen:
                    if seq[i]:
                        seq[i] = replace(seq[i], gray=True)
            elif o.op == "duplicate":
                if n + len(chosen) * o.count > MAX_PAGES:
                    raise RenderError("Troppe pagine")
                if o.collate:
                    seq = [q for i, p in enumerate(seq) for q in [p] * (1 + o.count * (i in chosen))]
                else:  # 123 123 123: le copie dell'intera selezione seguono l'ultima pagina scelta
                    block = [seq[i] for i in sorted(chosen)] * o.count
                    last = max(chosen) + 1 if chosen else 0
                    seq = seq[:last] + block + seq[last:]
            elif o.op == "move":
                moved = [seq[i] for i in sel]
                at = min(o.at - 1, n)
                at -= sum(1 for i in chosen if i < at)
                seq = [p for i, p in enumerate(seq) if i not in chosen]
                seq[at:at] = moved
        if len(seq) > MAX_PAGES:
            raise RenderError(f"Troppe pagine (max {MAX_PAGES})")
        if not seq:
            raise RenderError("Non resta nessuna pagina")
    return seq


def _cm(a, b, c, d, e, f) -> str:
    return " ".join(f"{v:.5f}" for v in (a, b, c, d, e, f)) + " cm"


@dataclass
class Cell:
    form: object  # XObject: (0,0) = angolo basso sinistro del rifilo
    w: float
    h: float
    bleed: tuple  # disponibile: sinistra, basso, destra, alto
    short: bool = False  # abbondanza richiesta ma non presente nel file


class Builder:
    def __init__(self, out: Pdf, resolve, content: Content):
        """resolve(doc_id) -> percorso del PDF (con controllo del cliente)."""
        self.out, self.resolve, self.o = out, resolve, content
        self.docs: dict[str, Pdf] = {}
        self.lists: dict[str, list] = {}  # len() e indici di pikepdf sono lineari sul numero di pagine
        self.sources: dict = {}
        self.cache: dict = {}
        self.stamps: dict = {}
        self.keep: list = []
        self.seq = sequence(content.ops, lambda d: len(self.page_list(d)))
        n = len(self.seq)
        self.targets = {id(r): set(parse_pages(r.pages, n))
                        for r in [*content.stamps, *content.masks, *content.overlays]}
        self.blank_size = None
        self.off: dict[str, set] = {}  # livelli spenti in stampa, per documento
        self.has_group, self.group_cs = False, None  # gruppo da dichiarare sul foglio
        self.groups: dict = {}  # (doc, pagina) -> gruppo di trasparenza originale
        self.warnings: set[str] = set()
        self.fixer = Fixer(out, self.warnings.add, lambda n: engine.fonts().get(n))

    def doc(self, key: str) -> Pdf:
        if key not in self.docs:
            try:
                pdf = Pdf.open(self.resolve(key))
                pdf.flatten_annotations("print")  # note e campi stampabili entrano nel contenuto: il foglio non ha annotazioni
                self.docs[key] = pdf
            except RenderError:
                raise
            except Exception as e:
                raise RenderError("PDF illeggibile o non trovato") from e
        return self.docs[key]

    def finish(self) -> None:
        """Riporta sul file finale l'intento di stampa (OutputIntent) del documento principale, o del primo che lo ha."""
        for key in sorted(self.docs, key=lambda k: k != ""):
            intents = self.docs[key].Root.get("/OutputIntents")
            if intents is not None and len(intents):
                self.out.Root.OutputIntents = self.out.copy_foreign(self.docs[key].make_indirect(intents))
                return

    def version(self) -> str:
        """Versione PDF più alta tra i file usati (almeno 1.4: il foglio usa gruppi di trasparenza)."""
        v = [str(d.pdf_version) for d in self.docs.values()] + ["1.4"]
        return max(v, key=lambda x: tuple(int(n) for n in x.split(".")))

    def page_list(self, key: str) -> list:
        if key not in self.lists:
            self.lists[key] = list(self.doc(key).pages)
        return self.lists[key]

    def close(self):
        for d in [*self.docs.values(), *self.keep]:
            d.close()

    def source(self, doc: str, index: int, edits: tuple = ()):
        """Pagina sorgente come XObject nelle sue coordinate, con MediaBox e TrimBox."""
        if (doc, index, edits) not in self.sources:
            pdf, pages = self.doc(doc), self.page_list(doc)
            if index >= len(pages):
                raise RenderError("Pagina inesistente nel file")
            p = pages[index]
            media = [float(v) for v in p.mediabox]
            trim = [float(v) for v in p.trimbox]
            if doc not in self.off:
                self.off[doc] = hidden_groups(pdf)
            flatten_page(p, self.off[doc])
            form = p.as_form_xobject()
            if "/Matrix" in form:
                del form["/Matrix"]
            form.BBox = Array(media)
            if (g := page_group(p)) is not None:  # il gruppo di pagina (spazio di fusione, isolato, knockout) resta quello del file
                form.Group = pdf.make_indirect(g) if not g.is_indirect else g
                self.groups[doc, index] = g.get("/CS")  # None = senza spazio dichiarato
            xobj = self.out.copy_foreign(pdf.make_indirect(form))
            if edits:
                xobj = self.fixer.apply(xobj, edits)
            self.sources[doc, index, edits] = (xobj, media, trim, int(p.obj.get("/Rotate", 0)) % 360)
        return self.sources[doc, index, edits]

    def _oriented(self, ref: Ref):
        form, media, (x1, y1, x2, y2), rotate = self.source(ref.doc, ref.index, ref.edits)
        angle = (rotate + ref.rotate) % 360
        m = {0: (1, 0, 0, 1, -x1, -y1), 90: (0, -1, 1, 0, -y1, x2),
             180: (-1, 0, 0, -1, x2, y2), 270: (0, 1, -1, 0, y2, -x1)}[angle]
        w, h = (x2 - x1, y2 - y1) if angle in (0, 180) else (y2 - y1, x2 - x1)
        a, b, c, d, e, f = m
        xs = [a * x + c * y + e for x in (media[0], media[2]) for y in (media[1], media[3])]
        ys = [b * x + d * y + f for x in (media[0], media[2]) for y in (media[1], media[3])]
        return form, m, w, h, (min(xs), min(ys), max(xs), max(ys))

    def rotation(self, i: int) -> int:
        """Rotazione totale (gradi) della pagina logica i: /Rotate del file più quella richiesta."""
        ref = self.seq[i]
        if ref is None:
            return 0
        return (self.source(ref.doc, ref.index)[3] + ref.rotate) % 360

    def _adj(self, ref: Ref):
        """Rifilo e spostamento (mm) della pagina: valori generali più quelli applicati solo a lei."""
        o, a = self.o, ref.adj
        return (o.trim_left + a[0], o.trim_right + a[1], o.trim_top + a[2], o.trim_bottom + a[3],
                o.shift_x + a[4], o.shift_y + a[5])

    def geometry(self, i: int):
        """Formato finale (pt) della pagina logica i."""
        o, ref = self.o, self.seq[i]
        if o.resize_w and o.resize_h:
            return o.resize_w * MM, o.resize_h * MM
        if ref is None:
            if not self.blank_size:
                j = next((k for k, r in enumerate(self.seq) if r), None)
                if j is None:
                    _, _, w, h, _ = self._oriented(Ref("", 0))
                    self.blank_size = (w, h)
                else:
                    self.blank_size = self.geometry(j)
            return self.blank_size
        _, _, w, h, _ = self._oriented(ref)
        tl, tr, tt, tb = self._adj(ref)[:4]
        w -= (tl + tr) * MM
        h -= (tt + tb) * MM
        if w <= 1 or h <= 1:
            raise RenderError("Il rifilo elimina l'intera pagina")
        return w, h

    def prepare(self, indices):
        """Genera in un solo PDF i testi delle pagine richieste (font incorporato una volta)."""
        wanted = [i for i in sorted(set(indices))
                  if i not in self.stamps and any(i in self.targets[id(s)] for s in self.o.stamps)]
        if not wanted:
            return
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pageCompression=1, initialFontName=_font("DejaVuSans"))
        for i in wanted:
            w, h = self.geometry(i)
            c.setPageSize((w, h))
            for s in self.o.stamps:
                if i not in self.targets[id(s)]:
                    continue
                text = (s.text.replace("<<pagina>>", str(i + 1)).replace("<<totale>>", str(len(self.seq)))
                        .replace("<<numero>>", str(s.start + i).zfill(s.pad)))
                c.setFont(_font(s.font), s.size)
                c.setFillColor(CMYKColor(*(v / 100 for v in s.cmyk)))
                draw = {"left": c.drawString, "center": c.drawCentredString, "right": c.drawRightString}[s.align]
                c.saveState()
                c.translate(s.x * MM, h - s.y * MM)  # angolo alto sinistro del testo
                c.rotate(s.rotate)
                draw(0, -s.size, text)
                c.restoreState()
            c.showPage()
        c.save()
        buf.seek(0)
        pdf = Pdf.open(buf)
        self.keep.append(pdf)
        for i, p in zip(wanted, pdf.pages):
            self.stamps[i] = self.out.copy_foreign(pdf.make_indirect(p.as_form_xobject()))

    def cell(self, i: int) -> Cell:
        if i in self.cache:
            return self.cache[i]
        o, ref = self.o, self.seq[i]
        w, h = self.geometry(i)
        req = o.bleed * MM
        ops, xo, short = [], {}, False
        sides = (req,) * 4
        if ref:
            form, m, ow, oh, media = self._oriented(ref)
            adj = self._adj(ref)
            tl, tr, tt, tb = (v * MM for v in adj[:4])
            cw, ch = ow - tl - tr, oh - tt - tb  # formato dopo il rifilo
            k = 1
            if o.resize_mode == "percent":
                k = o.resize_pct / 100
            elif o.resize_mode in ("fit", "fill") and o.resize_w and o.resize_h:
                k = (max if o.resize_mode == "fill" else min)(w / cw, h / ch)
            dx = ((w - cw * k) / 2 if o.resize_center else 0) + adj[4] * MM
            dy = ((h - ch * k) / 2 if o.resize_center else h - ch * k) - adj[5] * MM  # Y misurato dall'alto
            ex, ey = dx - tl * k, dy - tb * k
            have = (-(media[0] * k + ex), -(media[1] * k + ey), media[2] * k + ex - w, media[3] * k + ey - h)
            xo["/S"] = form
            draw = f"q {_cm(k, 0, 0, k, ex, ey)} {_cm(*m)} /S Do Q"
            if req and o.bleed_mode == "scale":
                s = max((w + 2 * req) / w, (h + 2 * req) / h)
                ops.append(f"q {_cm(s, 0, 0, s, w / 2 * (1 - s), h / 2 * (1 - s))} {draw} Q")
            elif req and o.bleed_mode == "mirror":
                lap = 0.15  # sovrapposizione contro i filetti bianchi sulle giunture
                # asse di riflessione spostato di lap: la sovrapposizione campiona sempre dentro il rifilo
                xs = [(-req, req + lap, -1, 2 * lap), (0, w, 1, 0), (w - lap, req + lap, -1, 2 * (w - lap))]
                ys = [(-req, req + lap, -1, 2 * lap), (0, h, 1, 0), (h - lap, req + lap, -1, 2 * (h - lap))]
                for x, rw, a, e in xs:
                    for y, rh, d, f in ys:
                        if (a, d) != (1, 1):
                            ops.append(f"q {x:.4f} {y:.4f} {rw:.4f} {rh:.4f} re W n {_cm(a, 0, 0, d, e, f)} {draw} Q")
                ops.append(f"q 0 0 {w:.4f} {h:.4f} re W n {draw} Q")
            else:
                sides = tuple(max(0.0, min(req, v)) for v in have)
                short = any(v < req - 0.1 for v in have)
                ops.append(draw)
        if ref and ref.gray:  # bianco e nero: la saturazione del gruppo di pagina viene azzerata (testi e vettori restano tali)
            ops.append(f"q /GSgray gs 1 g {-req:.4f} {-req:.4f} {w + 2 * req:.4f} {h + 2 * req:.4f} re f Q")
        for mask in o.masks:
            if i in self.targets[id(mask)]:
                ops.append(f"q 0 0 0 0 k {mask.x * MM:.4f} {h - (mask.y + mask.h) * MM:.4f} "
                           f"{mask.w * MM:.4f} {mask.h * MM:.4f} re f Q")
        for n, ov in enumerate(o.overlays):
            if i in self.targets[id(ov)]:
                form, m, _, oh, _ = self._oriented(Ref(ov.input_id, ov.page - 1))
                xo[f"/O{n}"] = form
                ops.append(f"q {_cm(ov.scale, 0, 0, ov.scale, ov.x * MM, h - ov.y * MM - oh * ov.scale)} "
                           f"{_cm(*m)} /O{n} Do Q")
        self.prepare([i])
        if i in self.stamps:
            xo["/T"] = self.stamps[i]
            ops.append("q /T Do Q")
        stream = self.out.make_stream("\n".join(ops).encode())
        stream.Type, stream.Subtype = Name.XObject, Name.Form
        left, bottom, right, top = sides
        stream.BBox = Array([-left, -bottom, w + right, h + top])
        stream.Resources = Dictionary(XObject=Dictionary({k: v for k, v in xo.items()}))
        if ref and ref.gray:
            stream.Resources.ExtGState = Dictionary(GSgray=Dictionary(Type=Name.ExtGState, BM=Name.Saturation))
        grouped = bool(ref) and (ref.doc, ref.index) in self.groups
        gcs = self.groups.get((ref.doc, ref.index)) if grouped else None
        if grouped or (ref and ref.gray):  # la cella è un gruppo isolato nello spazio di fusione della pagina
            stream.Group = Dictionary(S=Name.Transparency, I=True, K=False)
            if gcs is not None:
                cs = self.out.copy_foreign(gcs) if gcs.is_indirect else gcs
                stream.Group.CS = cs
                self.group_cs = self.group_cs if self.group_cs is not None else cs
            self.has_group = True
        self.cache[i] = Cell(stream, w, h, sides, short)
        return self.cache[i]
