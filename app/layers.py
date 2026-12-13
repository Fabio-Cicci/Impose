"""Livelli (OCG) e gruppi di trasparenza: i livelli spenti in stampa vengono tolti dal contenuto
(la pagina si comporta uguale su ogni RIP) e il gruppo di pagina originale viene conservato."""
from pikepdf import Array, Dictionary, Name, Object, Operator, parse_content_stream, unparse_content_stream

MAX_DEPTH = 8


def _key(o) -> tuple:
    return o.objgen


def hidden_groups(pdf) -> set:
    """objgen degli OCG non visibili in stampa, secondo la configurazione /D del file."""
    props = pdf.Root.get("/OCProperties")
    if props is None:
        return set()
    cfg = props.get("/D", Dictionary())
    allg = [g for g in props.get("/OCGs", []) if isinstance(g, Object) and g.is_indirect]
    off = {_key(g) for g in allg} if cfg.get("/BaseState") == "/OFF" else set()
    for g in cfg.get("/ON", []):
        off.discard(_key(g))
    for g in cfg.get("/OFF", []):
        off.add(_key(g))
    for a in cfg.get("/AS", []):  # uso automatico: evento Print
        if a.get("/Event") != "/Print":
            continue
        for g in a.get("/OCGs", []):
            state = g.get("/Usage", Dictionary()).get("/Print", Dictionary()).get("/PrintState")
            if state == "/OFF":
                off.add(_key(g))
            elif state == "/ON":
                off.discard(_key(g))
    return off


def _visible(oc, off: set) -> bool:
    """oc = dizionario /OC (OCG o OCMD). I /VE (espressioni) non sono valutati: visibili."""
    if oc is None:
        return True
    if oc.get("/Type") == "/OCMD":
        gs = oc.get("/OCGs")
        if gs is None:
            return True
        gs = list(gs) if isinstance(gs, Array) else [gs]
        if not gs:
            return True
        on = [_key(g) not in off for g in gs]
        return {"/AllOn": all(on), "/AnyOff": not all(on), "/AllOff": not any(on)}.get(str(oc.get("/P", "/AnyOn")), any(on))
    return _key(oc) not in off


def _clean(src, stream, resources, off: set, seen: set, depth: int) -> None:
    """Toglie da un contenuto (pagina o form) i blocchi e gli XObject dei livelli spenti."""
    xo = resources.get("/XObject") if resources is not None else None
    changed = False
    if xo is not None:
        for name, x in list(xo.items()):
            if not _visible(x.get("/OC"), off):
                del xo[name]
                changed = True
            elif x.get("/Subtype") == "/Form" and depth < MAX_DEPTH and _key(x) not in seen:
                seen.add(_key(x))
                _clean(x, x, x.get("/Resources", resources), off, seen, depth + 1)
    props = resources.get("/Properties", Dictionary()) if resources is not None else Dictionary()
    out, skip = [], 0
    for operands, op in parse_content_stream(src):
        o = str(op)
        if skip:  # dentro un blocco di livello spento
            skip += (o in ("BDC", "BMC")) - (o == "EMC")
            continue
        if o == "BDC" and len(operands) == 2 and operands[0] == Name.OC:
            ocg = props.get(str(operands[1])) if isinstance(operands[1], Name) else operands[1]
            if not _visible(ocg, off):
                skip, changed = 1, True
                continue
        out.append((operands, op))
    if changed:
        stream.write(unparse_content_stream(out))


def flatten_page(page, off: set) -> None:
    """Toglie i livelli spenti dalla pagina; i blocchi BDC/EMC possono attraversare più flussi: li unisce."""
    if not off or "/Contents" not in page.obj:
        return
    page.contents_coalesce()
    _clean(page, page.obj.Contents, page.obj.get("/Resources"), off, set(), 0)


def page_group(page):
    """Gruppo di trasparenza della pagina (copia), o None."""
    g = page.obj.get("/Group")
    return g if g is not None and g.get("/S") == "/Transparency" else None
