"""Prova colore (soft-proof) delle anteprime.

Non tocca mai il PDF di lavoro: riscrive i colori del PDF temporaneo da cui nasce l'anteprima (operatori di
colore, spazi colore, immagini) con Little CMS (via Pillow). Modi:
  proof  colori come li renderebbe la stampa con il profilo CMYK scelto (e, se richiesto, sovrastampa simulata
         con fusione Multiply: è un'approssimazione, non una simulazione per inchiostro)
  sep    un solo inchiostro (C, M, Y, K o una tinta piatta) in tinte di grigio, 100% = nero
Profilo: quello caricato dall'utente, altrimenti l'OutputIntent del documento. Nessun profilo viene incluso:
quelli di stampa (FOGRA, SWOP, ...) hanno licenze proprie.
"""
import hashlib
import io
import os
import re
import zlib
from pathlib import Path
from typing import Literal

from PIL import Image, ImageCms
from pikepdf import (Array, ContentStreamInlineImage, ContentStreamInstruction, Dictionary, Name, ObjectType, Operator,
                     PdfImage, Stream, parse_content_stream, unparse_content_stream)
from pydantic import BaseModel

from .engine import RenderError
from .pagefix import _num, _ps

PROFILE_DIR = Path(os.environ.get("FONT_UPLOAD_DIR", "/data/fonts")).parent / "profiles"
PROFILE_MAX = 20 << 20
MAX_PIXELS = 24_000_000  # oltre, l'immagine si riduce: l'anteprima non ne ha bisogno
INTENTS = {"perceptual": ImageCms.Intent.PERCEPTUAL, "relative": ImageCms.Intent.RELATIVE_COLORIMETRIC,
           "absolute": ImageCms.Intent.ABSOLUTE_COLORIMETRIC}
CHANNELS = {"C": 0, "M": 1, "Y": 2, "K": 3}


class Proof(BaseModel):
    mode: Literal["off", "proof", "sep"] = "off"
    profile: str = ""  # id di un profilo caricato; vuoto = OutputIntent del documento
    intent: Literal["perceptual", "relative", "absolute"] = "relative"
    channel: str = "K"  # sep: C, M, Y, K o nome di una tinta piatta
    overprint: bool = False  # proof: sovrastampa simulata


# ---- profili caricati --------------------------------------------------------------------------------

def _open(raw: bytes):
    try:
        return ImageCms.ImageCmsProfile(io.BytesIO(raw))
    except Exception as e:
        raise RenderError("Profilo ICC non valido") from e


def describe(raw: bytes) -> dict:
    p = _open(raw)
    return {"name": (ImageCms.getProfileDescription(p) or "").strip() or "Profilo senza nome",
            "space": p.profile.xcolor_space.strip()}


def save_profile(raw: bytes, filename: str = "") -> dict:
    if len(raw) > PROFILE_MAX:
        raise RenderError("Profilo troppo grande (max 20 MB)")
    info = describe(raw)
    if info["space"] != "CMYK":
        raise RenderError("Serve un profilo CMYK di stampa")
    pid = hashlib.sha1(raw).hexdigest()[:16]
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    (PROFILE_DIR / f"{pid}.icc").write_bytes(raw)
    return {"id": pid, **info}


def list_profiles() -> list[dict]:
    out = []
    for f in sorted(PROFILE_DIR.glob("*.icc")) if PROFILE_DIR.is_dir() else []:
        try:
            out.append({"id": f.stem, **describe(f.read_bytes())})
        except RenderError:
            continue
    return out


def load_profile(pid: str) -> bytes:
    if not re.fullmatch(r"[0-9a-f]{16}", pid) or not (PROFILE_DIR / f"{pid}.icc").is_file():
        raise RenderError("Profilo non trovato")
    return (PROFILE_DIR / f"{pid}.icc").read_bytes()


def intent_profile(pdf) -> bytes | None:
    """Profilo CMYK dell'OutputIntent del documento, se c'è."""
    for oi in pdf.Root.get("/OutputIntents", []):
        prof = oi.get("/DestOutputProfile")
        if prof is not None and int(prof.get("/N", 0)) == 4:
            return prof.read_bytes()
    return None


# ---- funzioni di tinta ---------------------------------------------------------------------------------

def eval_fn(fn, xs: list[float]) -> list[float]:
    kind = int(fn.get("/FunctionType", -1))
    dom = [float(v) for v in fn.get("/Domain", [0, 1])]
    xs = [min(max(x, dom[2 * i]), dom[2 * i + 1]) for i, x in enumerate(xs)]
    rng = [float(v) for v in fn.get("/Range", [])]
    if kind == 2:
        c0 = [float(v) for v in fn.get("/C0", [0])]
        c1 = [float(v) for v in fn.get("/C1", [1])]
        n = float(fn.get("/N", 1))
        out = [a + (xs[0] ** n) * (b - a) for a, b in zip(c0, c1)]
    elif kind == 3:
        subs, bounds = list(fn.Functions), [float(v) for v in fn.Bounds]
        enc = [float(v) for v in fn.Encode]
        edges = [dom[0], *bounds, dom[1]]
        k = next((i for i in range(len(subs)) if xs[0] < edges[i + 1]), len(subs) - 1)
        lo, hi = edges[k], edges[k + 1]
        t = (xs[0] - lo) / (hi - lo) if hi > lo else 0
        out = eval_fn(subs[k], [enc[2 * k] + t * (enc[2 * k + 1] - enc[2 * k])])
    elif kind == 4:
        out = _ps(fn.read_bytes().decode("latin-1"), list(xs))[-(len(rng) // 2 or 1):]
    elif kind == 0 and len(xs) == 1:
        size, bps, n = int(fn.Size[0]), int(fn.BitsPerSample), len(rng) // 2
        data, pos = fn.read_bytes(), xs[0] * (size - 1)
        i0 = int(pos); i1 = min(i0 + 1, size - 1); f = pos - i0
        top = (1 << bps) - 1
        sample = lambda i, j: int.from_bytes(data[(i * n + j) * bps // 8:(i * n + j + 1) * bps // 8], "big") / top
        out = [sample(i0, j) * (1 - f) + sample(i1, j) * f for j in range(n)]
        dec = [float(v) for v in fn.get("/Decode", rng)]
        out = [dec[2 * j] + v * (dec[2 * j + 1] - dec[2 * j]) for j, v in enumerate(out)]
    else:
        raise ValueError(kind)
    if rng:
        out = [min(max(v, rng[2 * i]), rng[2 * i + 1]) for i, v in enumerate(out)]
    return out


# ---- il motore ---------------------------------------------------------------------------------------

DEVICE = {"/DeviceGray": "gray", "/G": "gray", "/CalGray": "gray", "/DeviceRGB": "rgb", "/RGB": "rgb", "/CalRGB": "rgb",
          "/DeviceCMYK": "cmyk", "/CMYK": "cmyk"}
BY_N = {1: "gray", 3: "rgb", 4: "cmyk"}


class Proofer:
    def __init__(self, cmyk_profile: bytes, opts: Proof):
        self.o = opts
        flags = 0 if opts.intent == "absolute" else ImageCms.Flags.BLACKPOINTCOMPENSATION
        intent = INTENTS[opts.intent]
        cmyk, srgb = _open(cmyk_profile), ImageCms.createProfile("sRGB")
        self.c2r = ImageCms.buildTransform(cmyk, srgb, "CMYK", "RGB", intent, flags)
        self.r2c = ImageCms.buildTransform(srgb, cmyk, "RGB", "CMYK", intent, flags)
        self.rt = ImageCms.buildProofTransform(srgb, srgb, cmyk, "RGB", "RGB", intent, intent, flags | ImageCms.Flags.SOFTPROOFING)
        self.sep = opts.mode == "sep"
        self.idx = CHANNELS.get(opts.channel.upper()) if opts.channel.upper() in CHANNELS else None
        self.memo: dict = {}
        self.seen: set = set()
        self.warnings: set[str] = set()

    # colore singolo -> operando di uscita: ("rgb", r, g, b) in proof, ("gray", v) in sep (v = 1 - copertura)
    def _px(self, t, mode, vals):
        key = (id(t), vals)
        if key not in self.memo:
            im = Image.new(mode, (1, 1), tuple(round(v * 255) for v in vals))
            self.memo[key] = tuple(v / 255 for v in ImageCms.applyTransform(im, t).getpixel((0, 0)))
        return self.memo[key]

    def paint(self, kind: str, vals, spot=None):
        """kind: gray|rgb|cmyk; spot = (nomi, tinte) se il colore è una tinta piatta (sep)."""
        vals = tuple(round(max(0.0, min(1.0, v)), 3) for v in vals)
        if not self.sep:
            if kind == "cmyk":
                return ("rgb", *self._px(self.c2r, "CMYK", vals))
            if kind == "gray":
                return ("rgb", *self._px(self.c2r, "CMYK", (0, 0, 0, 1 - vals[0])))
            return ("rgb", *self._px(self.rt, "RGB", vals))
        cov = 0.0
        if spot is not None:
            names, tints = spot
            cov = max([t for n, t in zip(names, tints) if n in (self.o.channel, "All")] or [0.0])
        elif self.idx is not None:
            if kind == "cmyk":
                cov = vals[self.idx]
            elif kind == "gray":
                cov = 1 - vals[0] if self.idx == 3 else 0.0
            else:
                cov = self._px(self.r2c, "RGB", vals)[self.idx]
        return ("gray", 1 - cov)

    # spazi colore ------------------------------------------------------------------------------------
    def space(self, cs, spaces):
        """('dev', tipo) | ('tint', nomi, alt, funzione) | ('pass',)"""
        try:
            if cs._type_code == ObjectType.name_:
                n = str(cs)
                if n in DEVICE:
                    return ("dev", DEVICE[n])
                return self.space(spaces[n], spaces) if n in spaces else ("pass",)
            kind = str(cs[0])
            if kind in DEVICE:
                return ("dev", DEVICE[kind])
            if kind == "/ICCBased":
                return ("dev", BY_N.get(int(cs[1].get("/N", 0)), "pass")) if int(cs[1].get("/N", 0)) in BY_N else ("pass",)
            if kind == "/Separation":
                return ("tint", [str(cs[1]).lstrip("/")], self.space(cs[2], spaces), cs[3])
            if kind == "/DeviceN":
                return ("tint", [str(n).lstrip("/") for n in cs[1]], self.space(cs[2], spaces), cs[3])
        except Exception:
            pass
        return ("pass",)

    def resolve(self, desc, comps):
        """Operando di uscita per un colore nello spazio desc, o None se non gestito."""
        kind = desc[0]
        if kind == "dev":
            n = {"gray": 1, "rgb": 3, "cmyk": 4}[desc[1]]
            return self.paint(desc[1], (list(comps) + [0] * n)[:n]) if len(comps) >= 1 or n == 1 else None
        if kind == "tint":
            _, names, alt, fn = desc
            try:
                out = eval_fn(fn, list(comps))
                if alt[0] != "dev":
                    raise ValueError
                return self.paint(alt[1], out, spot=(names, list(comps)))
            except Exception:
                t = comps[0] if comps else 1.0
                return self.paint("gray", [1 - t], spot=(names, list(comps)))
        return None

    def default(self, desc):
        if desc[0] == "dev":
            return {"gray": [0.0], "rgb": [0.0] * 3, "cmyk": [0, 0, 0, 1.0]}[desc[1]]
        return [1.0] * len(desc[1])

    def op(self, painted, stroke: bool):
        if painted[0] == "gray":
            return ContentStreamInstruction([painted[1]], Operator("G" if stroke else "g"))
        return ContentStreamInstruction(list(painted[1:]), Operator("RG" if stroke else "rg"))

    # contenuto -----------------------------------------------------------------------------------------
    def stream(self, src, target, res) -> None:
        spaces = res.get("/ColorSpace", Dictionary()) if res is not None else Dictionary()
        fill = stroke = ("dev", "gray")
        stack, out, changed = [], [], False
        for ins in parse_content_stream(src):
            if isinstance(ins, ContentStreamInlineImage):
                out.append(ins)
                continue
            o, args = str(ins.operator), list(ins.operands)
            new = None
            if o == "q":
                stack.append((fill, stroke))
            elif o == "Q" and stack:
                fill, stroke = stack.pop()
            elif o in ("g", "G", "rg", "RG", "k", "K") and all(_num(a) for a in args):
                kind = {"g": "gray", "rg": "rgb", "k": "cmyk"}[o.lower()]
                new = self.op(self.paint(kind, [float(a) for a in args]), o.isupper())
                if o.isupper():
                    stroke = ("dev", kind)
                else:
                    fill = ("dev", kind)
            elif o in ("cs", "CS") and args:
                desc = self.space(args[0], spaces)
                if o == "cs":
                    fill = desc
                else:
                    stroke = desc
                if desc[0] != "pass":
                    new = self.op(self.resolve(desc, self.default(desc)), o == "CS")
                    if new is None:
                        new = ins
            elif o in ("sc", "scn", "SC", "SCN"):
                desc = stroke if o.isupper() else fill
                nums = [a for a in args if _num(a)]
                if desc[0] != "pass" and nums and len(nums) == len(args):
                    painted = self.resolve(desc, [float(a) for a in nums])
                    if painted is not None:
                        new = self.op(painted, o.isupper())
            if new is None:
                out.append(ins)
            else:
                out.append(new)
                changed = True
        if changed:
            target.write(unparse_content_stream(out))

    # immagini ------------------------------------------------------------------------------------------
    def image(self, obj) -> None:
        if obj.get("/ImageMask") or not isinstance(obj, Stream):
            return
        cs = obj.get("/ColorSpace")
        desc = self.space(cs, {}) if cs is not None else ("pass",)
        if desc[0] == "pass":
            return
        try:
            pil = PdfImage(obj).as_pil_image()
            if pil.width * pil.height > MAX_PIXELS:
                k = (MAX_PIXELS / (pil.width * pil.height)) ** 0.5
                pil = pil.resize((max(1, int(pil.width * k)), max(1, int(pil.height * k))), Image.BILINEAR)
            if desc[0] == "tint":  # una sola componente: tabella di 256 tinte
                pil = pil.convert("L")
                lut = []
                for v in range(256):
                    lut.append(self.resolve(desc, [v / 255] * len(desc[1])))
                if self.sep:
                    res = pil.point([round(p[1] * 255) for p in lut])
                else:
                    res = Image.merge("RGB", [pil.point([round(p[1 + c] * 255) for p in lut]) for c in range(3)])
            else:
                kind = desc[1]
                if pil.mode not in ("L", "RGB", "CMYK"):
                    pil = pil.convert({"gray": "L", "rgb": "RGB", "cmyk": "CMYK"}[kind])
                if pil.mode == "L":
                    kind = "gray"
                    pil = Image.merge("CMYK", [Image.new("L", pil.size, 0)] * 3 + [pil.point(lambda v: 255 - v)])
                if pil.mode == "RGB" and not self.sep:
                    res = ImageCms.applyTransform(pil, self.rt)
                elif pil.mode == "CMYK" and not self.sep:
                    res = ImageCms.applyTransform(pil, self.c2r)
                else:  # sep
                    cmyk = pil if pil.mode == "CMYK" else ImageCms.applyTransform(pil, self.r2c)
                    res = cmyk.split()[self.idx].point(lambda v: 255 - v) if self.idx is not None else Image.new("L", pil.size, 255)
        except Exception:
            self.warnings.add("immagine non convertita nella prova colore")
            return
        obj.write(zlib.compress(res.tobytes(), 1), filter=Name.FlateDecode)
        obj.Width, obj.Height = res.width, res.height
        obj.ColorSpace = Name.DeviceGray if res.mode == "L" else Name.DeviceRGB
        obj.BitsPerComponent = 8
        for k in ("/Decode", "/DecodeParms", "/Mask"):
            if k in obj:
                del obj[k]

    # risorse -------------------------------------------------------------------------------------------
    def group(self, holder) -> None:
        g = holder.get("/Group")
        if g is not None and "/CS" in g:
            g.CS = Name.DeviceGray if self.sep else Name.DeviceRGB

    def resources(self, res, parent=None) -> None:
        if res is None:
            return
        for gs in res.get("/ExtGState", Dictionary()).values():
            if self.o.overprint and not self.sep and (gs.get("/op") or gs.get("/OP")) and "/BM" not in gs:
                gs.BM = Name.Multiply
        for obj in res.get("/XObject", Dictionary()).values():
            key = obj.objgen
            if key in self.seen:
                continue
            self.seen.add(key)
            sub = obj.get("/Subtype")
            if sub == "/Image":
                self.image(obj)
            elif sub == "/Form":
                inner = obj.get("/Resources", res)
                self.group(obj)
                self.stream(obj, obj, inner)
                self.resources(inner)
        for pat in res.get("/Pattern", Dictionary()).values():
            if isinstance(pat, Stream) and int(pat.get("/PatternType", 0)) == 1 and int(pat.get("/PaintType", 1)) == 1 \
                    and pat.objgen not in self.seen:
                self.seen.add(pat.objgen)
                inner = pat.get("/Resources", res)
                self.stream(pat, pat, inner)
                self.resources(inner)

    def page(self, page) -> None:
        page.contents_coalesce()
        res = page.obj.get("/Resources")
        self.group(page.obj)
        if "/Contents" in page.obj:
            self.stream(page, page.obj.Contents, res)
        self.resources(res)


def apply(pdf, spec: Proof, doc_profile: bytes | None = None) -> set[str]:
    """Riscrive in place i colori del PDF d'anteprima. Restituisce gli avvisi."""
    if spec.mode == "off":
        return set()
    raw = load_profile(spec.profile) if spec.profile else doc_profile or intent_profile(pdf)
    if raw is None:
        raise RenderError("Nessun profilo CMYK: caricane uno o usa un PDF con OutputIntent")
    if _open(raw).profile.xcolor_space.strip() != "CMYK":
        raise RenderError("Il profilo della prova deve essere CMYK")
    p = Proofer(raw, spec)
    for page in pdf.pages:
        p.page(page)
    return p.warnings
