"""Imposizione: n-up, cut & stack, step & repeat, punto metallico, brossura, tile, sole pagine."""
from pathlib import Path
from typing import Literal

from pikepdf import Array, Dictionary, Name, Pdf
from pydantic import Field

from .engine import MM, RenderError, save_pdf
from .pages import Builder, Content


class Impose(Content):
    mode: Literal["none", "nup", "cut_stack", "step_repeat", "saddle", "perfect", "tile"] = "none"
    sheet_w: float = Field(320, ge=20, le=2000)  # mm
    sheet_h: float = Field(450, ge=20, le=2000)
    sheet_auto: bool = False  # foglio "su misura": formato = ingombro del lavoro (pagine, interspazi, abbondanza o segni)
    sheet_fixed: bool = False  # «Solo pagine»: ogni pagina è centrata su un foglio di formato scelto (sheet_w × sheet_h)
    cols: int = Field(2, ge=1, le=50)
    rows: int = Field(2, ge=1, le=50)
    gap: float = Field(0, ge=0, le=100)
    gaps_x: list[float] = Field(default_factory=list, max_length=64)  # interspazio per ogni confine tra colonne (mm); vuoto = gap
    gaps_y: list[float] = Field(default_factory=list, max_length=64)  # idem tra righe, dall'alto
    slot_rot: dict[str, Literal[0, 180]] = Field(default_factory=dict)  # rotazione di un solo riquadro: «facciata:posizione»
    duplex: bool = False
    center: bool = True  # blocco di pagine al centro del foglio; altrimenti in alto a sinistra
    signature: int = Field(16, ge=4, le=64, multiple_of=4)
    creep: float = Field(0, ge=0, le=2)  # mm per foglio piegato
    overlap: float = Field(10, ge=0, le=100)  # tile
    margin: float = Field(10, ge=0, le=100)  # tile
    marks: bool = False
    mark_color: Literal["k", "cmyk"] = "k"  # k = solo nero; cmyk = 100% C M Y K (quadricromia)
    mark_length: float = Field(5, gt=0, le=30)  # mm
    mark_width: float = Field(0.25, gt=0, le=3)  # pt
    mark_offset: float = Field(3, ge=0, le=30)  # mm dal rifilo
    fold_marks: bool = True


def booklet(pages: list):
    """Facciate 2-up di una segnatura: (fronte sx, dx), (retro sx, dx), ..."""
    p = pages + [None] * (-len(pages) % 4)
    n = len(p)
    for i in range(n // 4):
        yield [p[n - 1 - 2 * i], p[2 * i]]
        yield [p[2 * i + 1], p[n - 2 - 2 * i]]


def plan(total: int, o: Impose):
    """Restituisce (colonne, righe, facciate con gli indici pagina, foglio di piega per facciata)."""
    if o.mode in ("saddle", "perfect"):
        pages = list(range(total))
        size = total if o.mode == "saddle" else o.signature
        sides, folds = [], []
        for s in range(0, total, max(size, 1)):
            group = list(booklet(pages[s : s + size]))
            sides += group
            folds += [i // 2 for i in range(len(group))]
        return 2, 1, sides, folds
    if o.mode in ("none", "tile"):
        return 1, 1, [[i] for i in range(total)], [0] * total
    slots, per_leaf = o.cols * o.rows, 2 if o.duplex else 1
    leaves = -(-total // per_leaf)

    def page(leaf, side):
        i = leaf * per_leaf + side
        return i if leaf < leaves and i < total else None

    if o.mode == "step_repeat":
        groups = [[leaf] * slots for leaf in range(leaves)]
    elif o.mode == "nup":
        groups = [[s * slots + k for k in range(slots)] for s in range(-(-leaves // slots))]
    else:
        sheets = -(-leaves // slots)
        # dopo il taglio, le pile impilate restano in sequenza
        groups = [[k * sheets + s for k in range(slots)] for s in range(sheets)]
    sides = []
    for g in groups:
        sides.append([page(leaf, 0) for leaf in g])
        if o.duplex:
            back = [page(leaf, 1) for leaf in g]
            # voltata sul lato lungo: sul retro le colonne si specchiano
            sides.append([back[r * o.cols + o.cols - 1 - c] for r in range(o.rows) for c in range(o.cols)])
    return o.cols, o.rows, sides, [0] * len(sides)


class Layout:
    """Un lavoro di impose. Costruisce solo le facciate richieste: l'anteprima resta leggera."""

    def __init__(self, resolve, o: Impose):
        self.o = o
        self.out = Pdf.new()
        try:
            self.b = Builder(self.out, resolve, o)
            self.total = len(self.b.seq)
            self.cols, self.rows, sides, folds = plan(self.total, o)
            self.w, self.h = self.b.geometry(0)
            if o.sheet_auto and o.mode not in ("none", "tile"):
                self._auto_sheet()
                o = self.o
            if o.mode == "tile":
                self._tiles()
            else:
                self.sides = [(s, f, 0, 0) for s, f in zip(sides, folds)]
                if o.mode != "none":
                    self._check_fit()
        except Exception:
            self.close()
            raise
        self.warnings: set[str] = set()
        if o.marks and o.mark_offset < o.bleed:
            self.warnings.add("I segni di taglio partono dentro l'abbondanza: aumenta la distanza")

    def close(self):
        if hasattr(self, "b"):
            self.b.close()
        self.out.close()

    @property
    def reach(self) -> float:
        """Spazio richiesto fuori dal rifilo."""
        o = self.o
        return max(o.bleed, o.mark_offset + o.mark_length if o.marks else 0) * MM

    def _auto_sheet(self):
        """Formato del foglio = ingombro del blocco di pagine più lo spazio fuori dal rifilo (abbondanza o segni)."""
        o = self.o
        folded = o.mode in ("saddle", "perfect")
        pick = lambda vals, n: [0 if folded else (vals[i] if len(vals) == n - 1 else o.gap) * MM for i in range(n - 1)]
        bw = self.cols * self.w + sum(pick(o.gaps_x, self.cols))
        bh = self.rows * self.h + sum(pick(o.gaps_y, self.rows))
        self.o = o.model_copy(update={"sheet_w": (bw + 2 * self.reach) / MM, "sheet_h": (bh + 2 * self.reach) / MM, "center": True})

    def _check_fit(self):
        o = self.o
        folded = o.mode in ("saddle", "perfect")
        self.gap = 0 if folded else o.gap * MM
        pick = lambda vals, n: [0 if folded else (vals[i] if len(vals) == n - 1 else o.gap) * MM for i in range(n - 1)]
        self.gx, self.gy = pick(o.gaps_x, self.cols), pick(o.gaps_y, self.rows)
        sw, sh = o.sheet_w * MM, o.sheet_h * MM
        self.bw = self.cols * self.w + sum(self.gx)  # ingombro del blocco di pagine
        self.bh = self.rows * self.h + sum(self.gy)
        if o.center:
            self.mx, self.my = (sw - self.bw) / 2, (sh - self.bh) / 2
        else:  # angolo in alto a sinistra, a distanza dall'esterno pari a quanto serve fuori dal rifilo
            self.mx, self.my = self.reach, sh - self.bh - self.reach
        right = sw - self.bw - self.mx
        if min(self.mx, self.my, right) < self.reach - 0.01:
            need_w = (self.bw + 2 * self.reach) / MM
            need_h = (self.bh + 2 * self.reach) / MM
            raise RenderError(f"Il layout non entra nel foglio: servono almeno {need_w:.1f} × {need_h:.1f} mm")

    def _tiles(self):
        o = self.o
        self.aw, self.ah = (o.sheet_w - 2 * o.margin) * MM, (o.sheet_h - 2 * o.margin) * MM
        sx, sy = self.aw - o.overlap * MM, self.ah - o.overlap * MM
        if min(sx, sy) <= 10:
            raise RenderError("Foglio troppo piccolo per margini e sovrapposizione")
        self.sides = []
        for i in range(self.total):
            w, h = self.b.geometry(i)
            nx = max(1, -int(-(w - o.overlap * MM - 0.01) // sx))
            ny = max(1, -int(-(h - o.overlap * MM - 0.01) // sy))
            self.sides += [([i], 0, x * sx, y * sy) for y in range(ny) for x in range(nx)]
            if len(self.sides) > 20_000:
                raise RenderError("Troppi riquadri")

    def _marks(self, xs, ys, box, sw, sh):
        """Segni di taglio all'esterno del blocco box=(x1, y1, x2, y2)."""
        o = self.o
        off, ln = o.mark_offset * MM, o.mark_length * MM
        x1, y1, x2, y2 = box
        ink = "1 1 1 1" if o.mark_color == "cmyk" else "0 0 0 1"
        ops = [f"q {ink} K {o.mark_width:.3f} w"]
        for x in sorted(set(xs)):
            for y, d in ((y1, -1), (y2, 1)):
                ops.append(f"{x:.4f} {y + d * off:.4f} m {x:.4f} {y + d * (off + ln):.4f} l S")
        for y in sorted(set(ys)):
            for x, d in ((x1, -1), (x2, 1)):
                ops.append(f"{x + d * off:.4f} {y:.4f} m {x + d * (off + ln):.4f} {y:.4f} l S")
        return ops + ["Q"]

    def _place(self, ops, xo, i, x, y, clip, spin=0, w=0, h=0):
        cell = self.b.cell(i)
        if cell.short:
            self.warnings.add("Il file non contiene tutta l'abbondanza richiesta: usa specchia o scala")
        name = f"/P{len(xo)}"
        xo[name] = cell.form
        cx1, cy1, cx2, cy2 = clip
        turn = {0: "", 180: f"-1 0 0 -1 {2 * x + w:.4f} {2 * y + h:.4f} cm "}.get(spin, "")  # 180° attorno al centro del riquadro
        ops.append(f"q {cx1:.4f} {cy1:.4f} {cx2 - cx1:.4f} {cy2 - cy1:.4f} re W n "
                   f"{turn}1 0 0 1 {x:.4f} {y:.4f} cm {name} Do Q")

    def _same_size(self, i):
        w, h = self.b.geometry(i)
        if abs(w - self.w) > 0.5 or abs(h - self.h) > 0.5:
            raise RenderError(f"Pagina {i + 1} di formato diverso: usa «Ridimensiona pagine»")

    def add_side(self, n: int):
        o = self.o
        side, fold, ox, oy = self.sides[n]
        ops, xo = [], {}
        bleed = o.bleed * MM
        if o.mode == "none":
            i = side[0]
            w, h = self.b.geometry(i)
            if o.sheet_fixed:
                sw, sh = o.sheet_w * MM, o.sheet_h * MM
                px, py = (sw - w) / 2, (sh - h) / 2
                if w > sw + 0.5 or h > sh + 0.5:
                    self.warnings.add("La pagina è più grande del foglio")
            else:
                pad = self.reach
                sw, sh = w + 2 * pad, h + 2 * pad
                px = py = pad
            spin = o.slot_rot.get(f"{n}:0", 0)
            self._place(ops, xo, i, px, py, (max(0, px - bleed), max(0, py - bleed), min(sw, px + w + bleed), min(sh, py + h + bleed)), spin, w, h)
            if o.marks:
                ops += self._marks([px, px + w], [py, py + h], (px, py, px + w, py + h), sw, sh)
            trim, outer = (px, py, px + w, py + h), bleed
            slots, block = [(px, py, w, h, i, 0, spin)], (px, py, px + w, py + h)
        elif o.mode == "tile":
            i = side[0]
            w, h = self.b.geometry(i)
            sw, sh, m = o.sheet_w * MM, o.sheet_h * MM, o.margin * MM
            x, y = m - ox, sh - m - h + oy  # riquadri dall'alto a sinistra
            clip = (max(m, x - bleed), max(m, y - bleed), min(sw - m, x + w + bleed), min(sh - m, y + h + bleed))
            self._place(ops, xo, i, x, y, clip)
            if o.marks and m >= (o.mark_offset + o.mark_length) * MM:
                ops += self._marks([m, sw - m], [m, sh - m], (m, m, sw - m, sh - m), sw, sh)
            trim, outer = None, 0
            slots, block = [(x, y, w, h, i, 0, 0)], (m, m, sw - m, sh - m)
        else:
            sw, sh = o.sheet_w * MM, o.sheet_h * MM
            slots = []
            xs = [self.mx + c * self.w + sum(self.gx[:c]) for c in range(self.cols)]
            # righe dall'alto: ysv[r] è il bordo inferiore della riga r (origine in basso)
            ysv = [self.my + (self.rows - 1 - r) * self.h + sum(self.gy[r:]) for r in range(self.rows)]
            ys = ysv[::-1]
            inner = min([bleed] + [g / 2 for g in self.gx + self.gy])  # l'abbondanza non invade la pagina vicina
            folded = o.mode in ("saddle", "perfect")
            for k, i in enumerate(side):
                if i is None:
                    continue
                self._same_size(i)
                r, c = divmod(k, self.cols)
                x, y = xs[c], ysv[r]
                clip = (x - (bleed if c == 0 else inner),
                        y - (bleed if r == self.rows - 1 else inner),
                        x + self.w + (bleed if c == self.cols - 1 else inner),
                        y + self.h + (bleed if r == 0 else inner))
                # creep: le pagine dei fogli interni si avvicinano al dorso
                shift = fold * o.creep * MM * (1 if c == 0 else -1) if folded else 0
                spin = o.slot_rot.get(f"{n}:{k}", 0)
                self._place(ops, xo, i, x + shift, y, clip, spin, self.w, self.h)
                slots.append((x + shift, y, self.w, self.h, i, k, spin))
            block = (self.mx, self.my, self.mx + self.bw, self.my + self.bh)
            if o.marks:
                ops += self._marks([v for x in xs for v in (x, x + self.w)],
                                   [v for y in ys for v in (y, y + self.h)], block, sw, sh)
                if folded and o.fold_marks:
                    off, ln, mid = o.mark_offset * MM, o.mark_length * MM, sw / 2
                    ops.append(f"q 1 1 1 1 K {o.mark_width:.3f} w [2 2] 0 d")
                    for y, d in ((block[1], -1), (block[3], 1)):
                        ops.append(f"{mid:.4f} {y + d * off:.4f} m {mid:.4f} {y + d * (off + ln):.4f} l S")
                    ops.append("Q")
            trim, outer = None, 0
        self.geo = self._geometry(sw, sh, slots, block)
        self.geo["side"] = n
        page = self.out.add_blank_page(page_size=(sw, sh))
        page.obj.Resources = Dictionary(XObject=Dictionary(xo))
        page.obj.Contents = self.out.make_stream("\n".join(ops).encode())
        if self.b.has_group:  # il foglio dichiara la trasparenza e lo spazio di fusione dei file: stesso risultato su ogni RIP
            page.obj.Group = Dictionary(S=Name.Transparency, I=False, K=False)
            if self.b.group_cs is not None:
                page.obj.Group.CS = self.b.group_cs
        if trim:
            page.obj[Name.TrimBox] = Array(trim)
            page.obj[Name.BleedBox] = Array([trim[0] - outer, trim[1] - outer, trim[2] + outer, trim[3] + outer])

    def _geometry(self, sw, sh, slots, block) -> dict:
        """Posizione di pagine, rifili e segni sull'ultima facciata costruita, in mm con origine in alto a sinistra."""
        o = self.o

        def box(x, y, w, h):
            return [round(x / MM, 3), round((sh - y - h) / MM, 3), round(w / MM, 3), round(h / MM, 3)]

        reach = (o.mark_offset + o.mark_length) * MM if o.marks else 0
        return {"sheet": [round(sw / MM, 3), round(sh / MM, 3)], "bleed": o.bleed, "marks": o.marks,
                "mark_offset": o.mark_offset, "mark_length": o.mark_length,
                "block": box(block[0], block[1], block[2] - block[0], block[3] - block[1]),
                "marks_box": box(block[0] - reach, block[1] - reach, block[2] - block[0] + 2 * reach, block[3] - block[1] + 2 * reach),
                "slots": [{"page": i + 1, "k": k, "box": box(x, y, w, h), "rot": (self.b.rotation(i) + spin) % 360}
                          for x, y, w, h, i, k, spin in slots]}

    def info(self) -> dict:
        o = self.o
        return {"pages": self.total, "sides": len(self.sides), "w": self.w / MM, "h": self.h / MM,
                "warnings": sorted(self.warnings | self.b.warnings), "duplex": o.duplex or o.mode in ("saddle", "perfect")}


def impose(resolve, dst: Path, o: Impose, progress=lambda done: None):
    if isinstance(resolve, (str, Path)):
        path = resolve
        resolve = lambda doc: path  # un solo documento
    job = Layout(resolve, o)
    try:
        count = len(job.sides)
        job.b.prepare(range(job.total))
        for n in range(count):
            job.add_side(n)
            if n % 100 == 0:
                progress(min(job.total, (n + 1) * job.total // count))
        job.b.finish()
        save_pdf(job.out, dst, o.legacy_pdf, job.b.version())
    finally:
        job.close()
