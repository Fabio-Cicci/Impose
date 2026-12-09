"""Correzioni sul contenuto delle pagine: tinte piatte (→ altra tinta, → CMYK) e sostituzione di font semplici.

Tutto avviene sulla copia di lavoro delle pagine nel PDF di uscita, "copy-on-write": gli oggetti condivisi con
altre pagine non vengono mai modificati, se ne creano di nuovi (memorizzati, così un form usato da mille pagine
si riscrive una volta sola).

Modifiche (tuple, così le pagine uguali condividono il risultato):
  ("spot", da, "spot"|"cmyk", nuovo_nome, (c, m, y, k) | None)   percentuali 0-100
  ("font", da, a)                                                  nomi PostScript senza prefisso del sottoinsieme
"""
import io
import re
from copy import copy

from fontTools.agl import toUnicode
from fontTools.ttLib import TTCollection, TTFont
from pikepdf import (Array, ContentStreamInstruction, Dictionary, Name, Operator, Stream, String, parse_content_stream,
                     unparse_content_stream)

SIMPLE = {"/Type1", "/TrueType", "/MMType1"}
STD14 = {"Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique", "Times-Roman", "Times-Bold",
         "Times-Italic", "Times-BoldItalic", "Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique"}


def _num(v) -> bool:
    try:
        float(v)
        return True
    except (TypeError, ValueError):
        return False


def base_name(font) -> str:
    return str(font.get("/BaseFont", "")).lstrip("/").split("+")[-1]


# ---- funzioni di tinta: CMYK della tinta piena (per precompilare lo strumento) --------------------------

def _ps(prog: str, stack: list[float]) -> list[float]:
    """Mini interprete delle funzioni PostScript (tipo 4) usate per le tinte: solo aritmetica e pila."""
    for tok in re.findall(r"[^\s{}]+", prog):
        try:
            stack.append(float(tok))
            continue
        except ValueError:
            pass
        if tok == "dup": stack.append(stack[-1])
        elif tok == "pop": stack.pop()
        elif tok == "exch": stack[-1], stack[-2] = stack[-2], stack[-1]
        elif tok in ("add", "sub", "mul", "div"):
            b, a = stack.pop(), stack.pop()
            stack.append({"add": a + b, "sub": a - b, "mul": a * b, "div": a / b if b else 0}[tok])
        elif tok == "neg": stack[-1] = -stack[-1]
        elif tok == "index": stack.append(stack[-1 - int(stack.pop())])
        elif tok == "copy":
            n = int(stack.pop())
            stack.extend(stack[-n:] if n else [])
        elif tok == "roll":
            j, n = int(stack.pop()), int(stack.pop())
            if n > 0:
                j %= n
                if j:
                    stack[-n:] = stack[-j:] + stack[-n:-j]
        else:
            raise ValueError(tok)
    return stack


def tint_cmyk(cs, t: float = 1.0):
    """CMYK (0-100) della tinta t secondo lo spazio alternativo del file; None se non calcolabile."""
    try:
        alt, fn = cs[2], cs[3]
        if str(alt) != "/DeviceCMYK":
            return None
        kind = int(fn.get("/FunctionType", -1))
        if kind == 2:
            c0 = [float(v) for v in fn.get("/C0", [0])]
            c1 = [float(v) for v in fn.get("/C1", [1])]
            n = float(fn.get("/N", 1))
            out = [a + (t ** n) * (b - a) for a, b in zip(c0, c1)]
        elif kind == 4:
            out = _ps(fn.read_bytes().decode("latin-1"), [t])
        elif kind == 0:
            size = int(fn.Size[0]); bps = int(fn.BitsPerSample)
            if bps != 8:
                return None
            data = fn.read_bytes()
            i = round(t * (size - 1))
            out = [v / 255 for v in data[i * 4:(i + 1) * 4]]
        else:
            return None
        return [round(max(0.0, min(1.0, v)) * 100, 1) for v in out[:4]] if len(out) >= 4 else None
    except Exception:
        return None


def spot_name(cs) -> str | None:
    """Nome dell'inchiostro se lo spazio colore è una tinta piatta singola (Separation o DeviceN a un colore)."""
    try:
        kind = str(cs[0])
        if kind == "/Separation":
            return str(cs[1]).lstrip("/")
        if kind == "/DeviceN" and len(cs[1]) == 1:
            return str(cs[1][0]).lstrip("/")
    except Exception:
        pass
    return None


# ---- font: decodifica del vecchio, codifica del nuovo -------------------------------------------------

def _cmap_table(stream) -> dict[int, str]:
    """ToUnicode a un byte: {codice: carattere}."""
    out: dict[int, str] = {}
    text = stream.read_bytes().decode("latin-1")
    for block in re.findall(r"beginbfchar(.*?)endbfchar", text, re.S):
        for a, b in re.findall(r"<([0-9A-Fa-f]{2})>\s*<([0-9A-Fa-f]+)>", block):
            out[int(a, 16)] = bytes.fromhex(b).decode("utf-16-be", "replace")[:1]
    for block in re.findall(r"beginbfrange(.*?)endbfrange", text, re.S):
        for a, b, c in re.findall(r"<([0-9A-Fa-f]{2})>\s*<([0-9A-Fa-f]{2})>\s*<([0-9A-Fa-f]+)>", block):
            start = int(bytes.fromhex(c).decode("utf-16-be", "replace")[:1].encode("utf-16-be").hex() or "0", 16)
            for k in range(int(a, 16), int(b, 16) + 1):
                out[k] = chr(start + k - int(a, 16))
    return out


class OldFont:
    """Font semplice del file: da byte a testo e larghezza di ogni codice (in millesimi)."""

    def __init__(self, font):
        self.ok, self.why = True, ""
        sub = str(font.get("/Subtype", ""))
        if sub not in SIMPLE:
            self.ok, self.why = False, "font composito o Type 3"
            return
        desc = font.get("/FontDescriptor")
        flags = int(desc.get("/Flags", 32)) if desc is not None else 32
        enc = font.get("/Encoding")
        self.table: dict[int, str] = {}
        base = "cp1252"
        diffs = None
        if isinstance(enc, Name):
            base = "mac_roman" if str(enc) == "/MacRomanEncoding" else "cp1252"
        elif enc is not None:
            be = enc.get("/BaseEncoding")
            base = "mac_roman" if be is not None and str(be) == "/MacRomanEncoding" else "cp1252"
            diffs = enc.get("/Differences")
        for c in range(256):
            try:
                self.table[c] = bytes([c]).decode(base)
            except UnicodeDecodeError:
                self.table[c] = ""
        if diffs is not None:
            code = 0
            for item in diffs:
                if isinstance(item, Name):
                    self.table[code] = toUnicode(str(item).lstrip("/")) or ""
                    code += 1
                else:
                    code = int(item)
        tu = font.get("/ToUnicode")
        if tu is not None:
            try:
                self.table.update({k: v for k, v in _cmap_table(tu).items() if v})
            except Exception:
                pass
        elif (flags & 4 and enc is None) or (enc is None and "+" in str(font.get("/BaseFont", "")) and sub == "/TrueType"):
            self.ok, self.why = False, "sottoinsieme senza codifica leggibile"
            return
        first = int(font.get("/FirstChar", 0))
        self.widths: dict[int, float] = {}
        w = font.get("/Widths")
        if w is not None:
            self.widths = {first + i: float(v) for i, v in enumerate(w)}
        self.missing = float(desc.get("/MissingWidth", 0)) if desc is not None else 0.0
        self.std = base_name(font) if base_name(font) in STD14 else None
        if w is None and not self.std:
            self.ok, self.why = False, "larghezze non presenti nel file"

    def width(self, data: bytes) -> float:
        total = 0.0
        for b in data:
            if self.widths or not self.std:
                total += self.widths.get(b, self.missing)
            else:
                from reportlab.pdfbase.pdfmetrics import stringWidth
                total += stringWidth(self.table.get(b) or " ", self.std, 1000)
        return total

    def text(self, data: bytes) -> str:
        return "".join(self.table.get(b) or "?" for b in data)


class NewFont:
    """Font di destinazione: TrueType semplice (WinAnsi) incorporato per intero, con le larghezze del file."""

    def __init__(self, out: "Pdf", name: str, path, index: int):
        if str(path).lower().endswith(".ttc"):
            tt = TTCollection(str(path)).fonts[index]
        else:
            tt = TTFont(str(path))
        raw = open(path, "rb").read()
        if str(path).lower().endswith(".ttc"):
            buf = io.BytesIO()
            tt.save(buf)
            raw = buf.getvalue()
        upm = tt["head"].unitsPerEm
        self.cmap = tt.getBestCmap() or {}
        hmtx = tt["hmtx"].metrics
        self.w: dict[str, float] = {}
        widths = []
        for code in range(32, 256):
            try:
                ch = bytes([code]).decode("cp1252")
            except UnicodeDecodeError:
                ch = ""
            g = self.cmap.get(ord(ch)) if ch else None
            wd = round(hmtx[g][0] * 1000 / upm, 1) if g in hmtx else 0
            widths.append(wd)
            if ch:
                self.w[ch] = wd
        ps = next((n.toUnicode() for n in tt["name"].names if n.nameID == 6), None) or name.replace(" ", "")
        ps = re.sub(r"[^A-Za-z0-9-]", "", ps) or "Font"
        os2 = tt["OS/2"] if "OS/2" in tt else None
        asc = tt["hhea"].ascent * 1000 / upm
        desc = Dictionary(
            Type=Name.FontDescriptor, FontName=Name("/" + ps), Flags=32,
            FontBBox=Array([round(tt["head"].xMin * 1000 / upm), round(tt["head"].yMin * 1000 / upm),
                            round(tt["head"].xMax * 1000 / upm), round(tt["head"].yMax * 1000 / upm)]),
            ItalicAngle=float(tt["post"].italicAngle), Ascent=round(asc), Descent=round(tt["hhea"].descent * 1000 / upm),
            CapHeight=round((getattr(os2, "sCapHeight", 0) or asc) * 1000 / upm), StemV=80)
        ff = out.make_stream(b"")
        ff.write(raw, filter=Name.FlateDecode)
        ff.Length1 = len(raw)
        desc.FontFile2 = ff
        self.obj = out.make_indirect(Dictionary(
            Type=Name.Font, Subtype=Name.TrueType, BaseFont=Name("/" + ps), FirstChar=32, LastChar=255,
            Widths=Array(widths), Encoding=Name.WinAnsiEncoding, FontDescriptor=out.make_indirect(desc)))

    def encode(self, text: str) -> tuple[bytes, int]:
        """Byte WinAnsi e quanti caratteri non esistono nel font (sostituiti da '?')."""
        out, missing = bytearray(), 0
        for ch in text:
            try:
                b = ch.encode("cp1252")
            except UnicodeEncodeError:
                b = b""
            if not b or ord(ch) not in self.cmap:
                b, missing = b"?", missing + 1
            out += b
        return bytes(out), missing

    def width(self, data: bytes) -> float:
        return sum(self.w.get(bytes([b]).decode("cp1252", "replace"), 0) for b in data)


# ---- il rielaboratore ---------------------------------------------------------------------------------

class Fixer:
    def __init__(self, out, warn, find_font):
        """find_font(nome) -> (percorso, indice) o None."""
        self.out, self.warn, self.find_font = out, warn, find_font
        self.memo: dict = {}
        self.new_fonts: dict[str, NewFont | None] = {}

    # font di destinazione, creato una volta sola nel PDF di uscita
    def new_font(self, name: str):
        if name not in self.new_fonts:
            ref = self.find_font(name)
            try:
                self.new_fonts[name] = NewFont(self.out, name, ref[0], ref[1]) if ref else None
            except Exception:
                self.new_fonts[name] = None
            if self.new_fonts[name] is None:
                self.warn(f"Font di destinazione non utilizzabile: {name}")
        return self.new_fonts[name]

    def apply(self, form, edits):
        return self.fix_form(form, edits)[0]

    # -- tinte
    def _spot_edit(self, name, edits):
        return next((e for e in edits if e[0] == "spot" and e[1] == name), None)

    def fix_cs(self, cs, edits):
        """Spazio colore → (nuovo, cmyk_per_il_contenuto o None, modificato)."""
        name = spot_name(cs)
        e = self._spot_edit(name, edits) if name else None
        if not e:
            return cs, None, False
        _, _, kind, to, cmyk = e
        if kind == "cmyk":
            return cs, tuple(cmyk or tint_cmyk(cs) or (0, 0, 0, 100)), False
        alt, fn = (cs[2], cs[3]) if str(cs[0]) == "/Separation" else (cs[2], cs[3])
        if cmyk:
            alt = Name.DeviceCMYK
            fn = Dictionary(FunctionType=2, Domain=Array([0, 1]), C0=Array([0, 0, 0, 0]),
                            C1=Array([v / 100 for v in cmyk]), N=1)
        return Array([Name.Separation, Name("/" + to), alt, fn]), None, True

    def fix_image(self, img, edits):
        cs = img.get("/ColorSpace")
        if cs is None or isinstance(cs, Name):
            return img, False
        new, cmyk, changed = self.fix_cs(cs, edits)
        if not changed and not cmyk:
            return img, False
        if cmyk:
            bpc = int(img.get("/BitsPerComponent", 8))
            filt = str(img.get("/Filter", ""))
            if "DCT" in filt or "JPX" in filt or bpc not in (1, 2, 4, 8):
                self.warn("Immagine con tinta piatta non convertibile in CMYK (JPEG): lasciata com'è")
                return img, False
            n = 2 ** bpc
            dec = img.get("/Decode")
            inv = dec is not None and float(dec[0]) > float(dec[1])
            lut = bytearray()
            for v in range(n):
                t = v / (n - 1)
                t = 1 - t if inv else t
                lut += bytes(round(255 * min(1, max(0, p / 100 * t))) for p in cmyk)
            new = Array([Name.Indexed, Name.DeviceCMYK, n - 1, String(bytes(lut))])
        out = self.out.make_stream(img.read_raw_bytes())
        for k in img.keys():
            if k not in ("/Length", "/ColorSpace") and not (cmyk and k == "/Decode"):
                out[k] = img[k]
        out.ColorSpace = new
        return out, True

    # -- risorse
    def fix_res(self, res, edits):
        """→ (nuove risorse, {nome_cs: cmyk}, {nome_font: (vecchio, nuovo)}, modificate)"""
        nres = Dictionary({k: res[k] for k in res.keys()})
        changed, cmyk_names, fonts = False, {}, {}
        if "/ColorSpace" in res:
            d = Dictionary({k: res.ColorSpace[k] for k in res.ColorSpace.keys()})
            for k in res.ColorSpace.keys():
                try:
                    new, cmyk, ch = self.fix_cs(res.ColorSpace[k], edits)
                except Exception:
                    continue
                if cmyk:
                    cmyk_names[str(k).lstrip("/")] = cmyk
                if ch:
                    d[k], changed = new, True
            nres.ColorSpace = d
        fedits = {e[1]: e[2] for e in edits if e[0] == "font"}
        if fedits and "/Font" in res:
            d = Dictionary({k: res.Font[k] for k in res.Font.keys()})
            for k in res.Font.keys():
                f = res.Font[k]
                try:
                    target = fedits.get(base_name(f))
                except Exception:
                    continue
                if not target:
                    continue
                old = OldFont(f)
                nf = self.new_font(target)
                if not old.ok:
                    self.warn(f"Font {base_name(f)} non sostituibile: {old.why}")
                    continue
                if nf is None:
                    continue
                d[k] = nf.obj
                fonts[str(k).lstrip("/")] = (old, nf)
                changed = True
            nres.Font = d
        for key in ("/XObject", "/Pattern"):
            if key in res:
                d = Dictionary({k: res[key][k] for k in res[key].keys()})
                for k in res[key].keys():
                    obj = res[key][k]
                    try:
                        if not isinstance(obj, Stream):
                            continue
                        sub = str(obj.get("/Subtype", ""))
                        if sub == "/Image":
                            new, ch = self.fix_image(obj, edits)
                        elif sub == "/Form" or int(obj.get("/PatternType", 0)) == 1:
                            new, ch = self.fix_form(obj, edits)
                        else:
                            continue
                    except Exception:
                        continue
                    if ch:
                        d[k], changed = new, True
                nres[key] = d
        return nres, cmyk_names, fonts, changed

    def fix_form(self, form, edits):
        key = (form.objgen, edits)
        if key in self.memo:
            return self.memo[key]
        res = form.get("/Resources")
        nres, cmyk_names, fonts, changed = self.fix_res(res, edits) if res is not None else (None, {}, {}, False)
        data = None
        if cmyk_names or fonts:
            data = self.rewrite(form, cmyk_names, fonts)
        if not changed and data is None:
            self.memo[key] = (form, False)
            return self.memo[key]
        new = self.out.make_stream(data if data is not None else form.read_raw_bytes())
        skip = {"/Length", "/Filter", "/DecodeParms"} if data is not None else {"/Length"}
        for k in form.keys():
            if k not in skip:
                new[k] = form[k]
        if nres is not None:
            new.Resources = nres
        self.memo[key] = (self.out.make_indirect(new), True)
        return self.memo[key]

    # -- contenuto
    def rewrite(self, form, cmyk_names, fonts):
        state = {"fill": None, "stroke": None, "font": None, "size": 1.0, "tz": 100.0}
        stack, out = [], []

        for ins in parse_content_stream(form):
            op, args = str(ins.operator), list(ins.operands)
            if op == "q":
                stack.append(copy(state)); out.append(ins)
            elif op == "Q":
                if stack:
                    state = stack.pop()
                out.append(ins)
            elif op in ("cs", "CS"):
                key = "fill" if op == "cs" else "stroke"
                nm = str(args[0]).lstrip("/")
                if nm in cmyk_names:
                    state[key] = cmyk_names[nm]  # tinta piena finché non arriva scn
                    out.append(self._k(key, [v / 100 for v in cmyk_names[nm]]))
                else:
                    state[key] = None
                    out.append(ins)
            elif op in ("scn", "SCN", "sc", "SC"):
                key = "fill" if op in ("scn", "sc") else "stroke"
                if state[key] is not None and len(args) == 1 and _num(args[0]):
                    t = float(args[0])
                    out.append(self._k(key, [v / 100 * t for v in state[key]]))
                else:
                    out.append(ins)
            elif op in ("g", "rg", "k"):
                state["fill"] = None; out.append(ins)
            elif op in ("G", "RG", "K"):
                state["stroke"] = None; out.append(ins)
            elif op == "Tf":
                state["font"], state["size"] = str(args[0]).lstrip("/"), float(args[1])
                out.append(ins)
            elif op == "Tz":
                state["tz"] = float(args[0]); out.append(ins)
            elif op in ("Tj", "TJ", "'", '"') and state["font"] in fonts:
                out.extend(self._show(ins, op, args, state, *fonts[state["font"]]))
            else:
                out.append(ins)
        return unparse_content_stream(out)

    @staticmethod
    def _k(key, vals):
        return ContentStreamInstruction([round(v, 4) for v in vals], Operator("k" if key == "fill" else "K"))

    def _show(self, ins, op, args, state, old: OldFont, new: NewFont):
        size, tz = state["size"], state["tz"]
        strings = [a for a in (args[0] if op == "TJ" else [args[-1]]) if isinstance(a, String)]
        raw = [bytes(s) for s in strings]
        w_old = sum(old.width(r) for r in raw)
        enc, nw = [], 0.0
        for r in raw:
            e, miss = new.encode(old.text(r))
            if miss:
                self.warn("Alcuni caratteri non esistono nel font di destinazione e diventano «?»")
            enc.append(e)
            nw += new.width(e)
        it = iter(enc)
        if op == "TJ":
            arr = Array([String(next(it)) if isinstance(a, String) else a for a in args[0]])
            new_ins = ContentStreamInstruction([arr], Operator("TJ"))
        else:
            a2 = list(args[:-1]) + [String(next(it))]
            new_ins = ContentStreamInstruction(a2, Operator(op))
        s = w_old / nw if nw > 0 and w_old > 0 else 1.0
        s = min(2.5, max(0.4, s))
        if abs(s - 1) < 0.002:
            return [new_ins]
        return [ContentStreamInstruction([tz * s], Operator("Tz")), new_ins, ContentStreamInstruction([tz], Operator("Tz"))]
