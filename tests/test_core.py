import io
import subprocess
import zipfile

import pdfplumber
import pytest
from pikepdf import Array, Dictionary, Encryption, Name, Pdf
from openpyxl import Workbook
from PIL import Image
from reportlab.pdfgen import canvas

from app import engine
from app.engine import MM
from app.impose import Impose, impose, plan
from app.pages import Op, parse_pages, sequence


def make_pdf(path, pages=1, w=90, h=55):
    c = canvas.Canvas(str(path), pagesize=(w * MM, h * MM))
    for i in range(pages):
        c.drawString(10, 10, f"FONDO{i + 1}")
        c.showPage()
    c.save()
    return path


def test_plans():
    assert plan(8, Impose(mode="saddle"))[2] == [[7, 0], [1, 6], [5, 2], [3, 4]]
    assert plan(8, Impose(mode="cut_stack"))[2] == [[0, 2, 4, 6], [1, 3, 5, 7]]
    assert plan(2, Impose(mode="step_repeat", duplex=True))[2] == [[0] * 4, [1] * 4]
    assert plan(8, Impose(mode="nup", duplex=True))[2] == [[0, 2, 4, 6], [3, 1, 7, 5]]
    assert len(plan(20, Impose(mode="perfect", signature=8))[2]) == 10


@pytest.mark.parametrize("mode", ["nup", "cut_stack", "step_repeat", "saddle", "perfect"])
def test_impose(tmp_path, mode):
    impose(make_pdf(tmp_path / "t.pdf", 8), tmp_path / "o.pdf", Impose(mode=mode, bleed=3, gap=6))
    with pdfplumber.open(tmp_path / "o.pdf") as p:
        assert "FONDO" in p.pages[0].extract_text()


def test_page_sequence():
    assert parse_pages("1-3,ultima,ultima-1", 10) == [0, 1, 2, 9, 8]
    run = lambda *ops: [r.index + 1 if r else 0 for r in sequence([Op(**o) for o in ops], lambda d: 6)]
    assert run({"op": "delete", "pages": "2,4"}) == [1, 3, 5, 6]
    assert run({"op": "insert_blank", "at": 2, "count": 2}) == [1, 0, 0, 2, 3, 4, 5, 6]
    assert run({"op": "move", "pages": "5-6", "at": 1}) == [5, 6, 1, 2, 3, 4]
    assert run({"op": "move", "pages": "1", "at": 4}) == [2, 3, 1, 4, 5, 6]
    assert run({"op": "reverse"}) == [6, 5, 4, 3, 2, 1]
    assert run({"op": "duplicate", "pages": "1"}) == [1, 1, 2, 3, 4, 5, 6]
    assert run({"op": "keep", "pages": "pari"}) == [2, 4, 6]
    assert run({"op": "shuffle", "rule": "2 1"}) == [2, 1, 4, 3, 6, 5]
    with pytest.raises(engine.RenderError):
        run({"op": "delete", "pages": "99"})


def colored(path, w=60, h=40):
    c = canvas.Canvas(str(path), pagesize=(w * MM, h * MM))
    c.setFillColorRGB(1, 0, 0)
    c.rect(0, 0, w * MM, h * MM, fill=1, stroke=0)
    c.save()
    return path


def pixels(path, dpi=100):
    subprocess.run(["pdftoppm", "-png", "-r", str(dpi), "-f", "1", "-l", "1", "-singlefile",
                    str(path), str(path) + "x"], check=True)
    im = Image.open(str(path) + "x.png").convert("RGB")
    return lambda x, y: im.getpixel((int(x / 25.4 * dpi), int(y / 25.4 * dpi)))


@pytest.mark.parametrize("mode", ["mirror", "scale"])
def test_generated_bleed(tmp_path, mode):
    impose(colored(tmp_path / "t.pdf"), tmp_path / "o.pdf",
           Impose(mode="none", bleed=3, bleed_mode=mode, marks=False))
    [p] = engine.check_pdf(tmp_path / "o.pdf")
    assert [round(v, 1) for v in (p["w"], p["h"], *p["trim"])] == [66, 46, 3, 3, 60, 40]
    at = pixels(tmp_path / "o.pdf")
    for point in ((0.8, 0.8), (65, 45), (33, 0.8), (3, 23), (33, 23)):
        assert at(*point)[0] > 200 and at(*point)[1] < 60, point


def test_bleed_never_covers_neighbour(tmp_path):
    from pikepdf import Pdf
    make = colored(tmp_path / "t.pdf")
    with Pdf.new() as two, Pdf.open(make) as red:
        two.pages.append(red.pages[0])
        two.add_blank_page(page_size=(60 * MM, 40 * MM))
        two.save(tmp_path / "two.pdf")
    # una colonna, due righe, senza interspazio: l'abbondanza rossa sopra non scende sulla bianca
    impose(tmp_path / "two.pdf", tmp_path / "o.pdf",
           Impose(mode="nup", cols=1, rows=2, sheet_w=100, sheet_h=120, bleed=3, bleed_mode="mirror", marks=False))
    at = pixels(tmp_path / "o.pdf")
    assert at(50, 59)[1] < 60 and at(50, 61)[1] > 200


def test_crop_marks_geometry(tmp_path):
    impose(make_pdf(tmp_path / "t.pdf"), tmp_path / "o.pdf",
           Impose(mode="nup", cols=1, rows=1, sheet_w=150, sheet_h=100, marks=True, mark_length=7, mark_offset=4, mark_width=0.5))
    with pdfplumber.open(tmp_path / "o.pdf") as p:
        lines = p.pages[0].lines
    assert len(lines) == 8
    assert {round(max(l["width"], l["height"]) / MM, 1) for l in lines} == {7.0}
    assert {round(l["linewidth"], 2) for l in lines} == {0.5}
    left = min(lines, key=lambda l: l["x0"])
    assert round(left["x1"] / MM, 1) == round((150 - 90) / 2 - 4, 1)


def _mark_color(tmp_path, **kw):
    impose(make_pdf(tmp_path / "t.pdf"), tmp_path / "o.pdf",
           Impose(mode="nup", cols=1, rows=1, sheet_w=150, sheet_h=100, marks=True, **kw))
    with pdfplumber.open(tmp_path / "o.pdf") as p:
        return {tuple(l["stroking_color"]) for l in p.pages[0].lines}


def test_defaults_and_mark_color(tmp_path):
    d = Impose()
    assert d.marks is False and d.mode == "none" and d.mark_color == "k"
    assert _mark_color(tmp_path) == {(0, 0, 0, 1)}
    assert _mark_color(tmp_path, mark_color="cmyk") == {(1, 1, 1, 1)}


def test_slot_rotation_in_geometry(tmp_path):
    from app.impose import Layout
    src = make_pdf(tmp_path / "t.pdf", 2)
    job = Layout(lambda doc: src, Impose(mode="nup", cols=2, rows=1, sheet_w=200, sheet_h=100,
                                         ops=[{"op": "rotate", "pages": "2", "angle": 180}]))
    try:
        job.b.prepare(range(job.total))
        job.add_side(0)
        assert {s["page"]: s["rot"] for s in job.geo["slots"]} == {1: 0, 2: 180}
    finally:
        job.close()


def _geo(tmp_path, n=0, pages=3, **kw):
    from app.impose import Layout
    src = make_pdf(tmp_path / "t.pdf", pages)
    job = Layout(lambda doc: src, Impose(**kw))
    try:
        job.b.prepare(range(job.total))
        job.add_side(n)
        return job.geo
    finally:
        job.close()


def test_gap_per_boundary(tmp_path):
    g = _geo(tmp_path, mode="nup", cols=3, rows=1, sheet_w=300, sheet_h=100, gap=2, gaps_x=[5, 20])
    b = [s["box"] for s in g["slots"]]
    assert round(b[1][0] - (b[0][0] + b[0][2]), 2) == 5 and round(b[2][0] - (b[1][0] + b[1][2]), 2) == 20
    g = _geo(tmp_path, mode="nup", cols=1, rows=3, sheet_w=100, sheet_h=300, gap=2, gaps_y=[4, 9])
    b = [s["box"] for s in g["slots"]]
    assert round(b[1][1] - (b[0][1] + b[0][3]), 2) == 4 and round(b[2][1] - (b[1][1] + b[1][3]), 2) == 9


def test_rotate_single_slot_in_step_repeat(tmp_path):
    g = _geo(tmp_path, mode="step_repeat", cols=2, rows=1, sheet_w=200, sheet_h=100, slot_rot={"0:1": 180})
    assert [s["rot"] for s in g["slots"]] == [0, 180] and g["side"] == 0


def test_trim_gray_and_collate_ops(tmp_path):
    from app.pages import Op, sequence
    # rifila e sposta solo sulle pagine scelte
    seq = sequence([Op(op="trim", pages="2", trim_top=5, shift_y=3)], lambda d: 3)
    assert [r.adj for r in seq] == [(0,) * 6, (0, 0, 5, 0, 0, 3), (0,) * 6]
    assert [r.gray for r in sequence([Op(op="gray", pages="1,3")], lambda d: 3)] == [True, False, True]
    # duplica: fascicolato 1 1 2 2 3 3, non fascicolato 1 2 3 1 2 3
    coll = sequence([Op(op="duplicate", pages="1-3", count=1)], lambda d: 3)
    assert [r.index for r in coll] == [0, 0, 1, 1, 2, 2]
    plain = sequence([Op(op="duplicate", pages="1-3", count=2, collate=False)], lambda d: 3)
    assert [r.index for r in plain] == [0, 1, 2, 0, 1, 2, 0, 1, 2]


def test_gray_and_top_based_shift_render(tmp_path):
    import pypdfium2 as pdfium
    src = tmp_path / "band.pdf"
    c = canvas.Canvas(str(src), pagesize=(100 * MM, 100 * MM))
    c.setFillColorRGB(1, 0, 0); c.rect(0, 90 * MM, 100 * MM, 10 * MM, fill=1, stroke=0)  # rosso in alto
    c.save()

    def px(**kw):
        impose(src, tmp_path / "o.pdf", Impose(mode="none", marks=False, **kw))
        im = pdfium.PdfDocument(str(tmp_path / "o.pdf"))[0].render(scale=1).to_pil().convert("RGB")
        return im
    g = px(ops=[{"op": "gray", "pages": "1"}]).getpixel((140, 2))
    assert g[0] == g[1] == g[2] and g[0] < 255  # grigio, non rosso
    im = px(ops=[{"op": "trim", "pages": "1", "shift_y": 10}])  # + = verso il basso
    assert im.getpixel((140, 2)) == (255, 255, 255) and im.getpixel((140, 40))[1] < 50


def test_halve_and_join_selected_pages(tmp_path):
    from app import pagetools
    src = make_pdf(tmp_path / "t.pdf", 4)
    assert pagetools.halve_pages(src, tmp_path / "h.pdf", "vertical", 0, "2") == 5
    assert pagetools.join_pages(src, tmp_path / "j.pdf", "h", "2-3") == 1
    with Pdf.open(tmp_path / "j.pdf") as p:
        assert len(p.pages) == 3  # 1, (2+3), 4
        a, b = (float(v) for v in p.pages[1].mediabox[2:])
    with Pdf.open(src) as o:
        w0 = float(o.pages[0].mediabox[2])
    assert abs(a - 2 * w0) < 0.01


def test_rotation_trim_resize_stamp(tmp_path):
    make_pdf(tmp_path / "t.pdf", 3)
    impose(tmp_path / "t.pdf", tmp_path / "r.pdf",
           Impose(mode="none", marks=False, ops=[{"op": "rotate", "pages": "1"}]))
    assert round(engine.check_pdf(tmp_path / "r.pdf")[0]["w"]) == 55
    impose(tmp_path / "t.pdf", tmp_path / "s.pdf", Impose(
        mode="none", marks=False, resize_w=100, resize_h=100,
        stamps=[{"text": "ID <<numero>> pag <<pagina>>/<<totale>>", "start": 41, "pad": 6}],
        masks=[{"x": 0, "y": 80, "w": 20, "h": 10}]))
    with pdfplumber.open(tmp_path / "s.pdf") as p:
        assert "ID 000042 pag 2/3" in p.pages[1].extract_text()
        assert round(p.pages[0].width / MM) == 100


def test_tile_and_creep(tmp_path):
    make_pdf(tmp_path / "t.pdf", 1, 500, 300)
    impose(tmp_path / "t.pdf", tmp_path / "o.pdf",
           Impose(mode="tile", sheet_w=210, sheet_h=297, overlap=10, margin=10, marks=False))
    with pdfplumber.open(tmp_path / "o.pdf") as p:
        assert len(p.pages) == 6  # 3 colonne x 2 righe
    make_pdf(tmp_path / "b.pdf", 8)
    impose(tmp_path / "b.pdf", tmp_path / "c.pdf", Impose(mode="saddle", creep=0.5))
    with pdfplumber.open(tmp_path / "c.pdf") as p:
        first = lambda n: min(w["x0"] for w in p.pages[n].extract_words())
        assert round((first(2) - first(0)) / MM, 2) == 0.5


def test_insert_other_file_and_overlay(tmp_path):
    a, b = make_pdf(tmp_path / "a.pdf", 2), make_pdf(tmp_path / "b.pdf", 3)
    impose({"": a, "x": b}.__getitem__, tmp_path / "o.pdf", Impose(
        mode="none", marks=False, ops=[{"op": "insert", "input_id": "x", "pages": "3", "at": 2}],
        overlays=[{"input_id": "x", "page": 2, "pages": "1", "y": 20}]))
    with pdfplumber.open(tmp_path / "o.pdf") as p:
        assert len(p.pages) == 3 and "FONDO3" in p.pages[1].extract_text()
        assert "FONDO2" in p.pages[0].extract_text()


def test_font_preflight(tmp_path):
    fonts = {f["name"]: f["embedded"] for f in engine.check_fonts(make_pdf(tmp_path / "h.pdf"))}
    assert fonts == {"Helvetica": False}  # standard non incorporato: va segnalato


@pytest.mark.parametrize("angle,expected", [(90, 90), (180, 180), (270, 270)])
def test_rotate_angles(angle, expected):
    seq = sequence([Op(op="rotate", pages="1", angle=angle)], lambda d: 2)
    assert seq[0].rotate == expected and seq[1].rotate == 0


def test_rotate_accumulates_and_rejects_other_angles():
    seq = sequence([Op(op="rotate", pages="1", angle=90), Op(op="rotate", pages="1", angle=270)], lambda d: 1)
    assert seq[0].rotate == 0
    with pytest.raises(ValueError):
        Op(op="rotate", angle=45)


def test_ofl_fonts_bundled_and_embedded(tmp_path):
    assert {"SourceSansPro-Regular", "SourceSerifPro-BoldIt", "SourceCodePro-It"} <= set(engine.fonts())


def test_font_suggestion_table_and_heuristics():
    from pathlib import Path

    from app import fontsub

    av = {s: Path(s) for s in ["Arimo-Regular", "Arimo-Bold", "Arimo-Italic", "Arimo-BoldItalic", "Tinos-Regular",
                               "Cousine-Regular", "SourceSansPro-Regular", "SourceSerifPro-Regular", "DejaVuSans"]}
    pick = lambda n, b=False, i=False: fontsub.suggest(n, av, b, i)["font"]
    assert pick("ABCDEF+Arial-BoldMT") == "Arimo-Bold"          # sottoinsieme + stile dal nome
    assert pick("Helvetica-Oblique") == "Arimo-Italic"          # base-14 standard
    assert pick("TimesNewRomanPS-BoldItalicMT") == "Tinos-Regular"  # bold/italic mancanti -> base
    assert pick("CourierNewPSMT") == "Cousine-Regular"
    assert pick("MyriadPro-Regular") == "SourceSansPro-Regular"
    assert pick("Minion-Pro-Regular") == "SourceSerifPro-Regular"
    assert pick("Verdana") == "DejaVuSans"
    assert pick("Mystery Serif") == "Tinos-Regular"            # euristica serif sul nome
    assert pick("Helvetica", b=True) == "Arimo-Bold"            # bold dal descrittore


def test_missing_font_gets_suggestion(tmp_path):
    rows = {f["name"]: f for f in engine.check_fonts(make_pdf(tmp_path / "h.pdf"))}
    assert rows["Helvetica"]["embedded"] is False
    assert rows["Helvetica"]["suggestion"]["font"].startswith(("Arimo", "Liberation"))


def test_upload_font_validation(tmp_path, monkeypatch):
    from pathlib import Path

    monkeypatch.setattr(engine, "UPLOAD_DIR", tmp_path / "up")
    monkeypatch.setattr(engine, "FONT_DIRS", [tmp_path / "up"])
    ttf = (Path(engine.OFL_DIR) / "SourceSansPro-Regular.ttf").read_bytes()
    with pytest.raises(engine.RenderError):
        engine.upload_font(b"non e' un font", "x.ttf")
    assert engine.upload_font(ttf, "Mio Font!.ttf") == "SourceSansPro-Regular"   # nome PostScript, come nei menu
    assert (tmp_path / "up" / "MioFont.ttf").exists()
    assert "SourceSansPro-Regular" in engine.font_names()
    with pytest.raises(engine.RenderError):   # duplicato
        engine.upload_font(ttf, "Altro.ttf")


def test_system_fonts_ttc_and_exclusions(tmp_path, monkeypatch):
    """Font del computer: collezioni .ttc (una voce per faccia), esclusi CFF e font non incorporabili."""
    from pathlib import Path

    from fontTools.ttLib import TTCollection, TTFont

    sysdir = tmp_path / "Library" / "Fonts"
    sysdir.mkdir(parents=True)
    ofl = Path(engine.OFL_DIR)
    coll = TTCollection()
    coll.fonts = [TTFont(ofl / "Arimo-Regular.ttf"), TTFont(ofl / "Tinos-Bold.ttf")]
    coll.save(sysdir / "Famiglia.ttc")
    locked = TTFont(ofl / "Cousine-Regular.ttf")
    locked["OS/2"].fsType = 0x0002                       # licenza: solo anteprima
    locked["name"].setName("Bloccato-Regular", 6, 3, 1, 0x409)
    locked.save(sysdir / "Bloccato.ttf")
    (sysdir / "Finto.otf").write_bytes(b"OTTO non valido")
    monkeypatch.setattr(engine, "FONT_DIRS", [sysdir])

    names = engine.font_names()
    assert names == ["Arimo-Regular", "Tinos-Bold"], names
    assert engine.fonts()["Tinos-Bold"].index == 1
    assert engine._font("Tinos-Bold") == "Tinos-Bold"     # ReportLab registra la seconda faccia della collezione
    assert engine.fonts()["Famiglia"].index == 0          # alias per nome di file


def test_license_tokens_and_seats():
    import re as _re

    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    from app import license as lic

    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key()
    key = lic.new_key()
    assert _re.fullmatch(r"VDP-([A-Z2-9]{4}-){3}[A-Z2-9]{4}", key)
    assert lic.key_hash(key) == lic.key_hash(key.lower().replace("-", " "))  # normalizzazione
    m1, m2 = lic.machine_hash("uuid-pc-1"), lic.machine_hash("uuid-pc-2")
    now, day = 1_800_000_000, 86400
    tok = lic.issue(priv, tenant="t", machine=m1, license_expires=now + 400 * day, now=now)
    assert lic.verify(tok, pub, m1, now + 59 * day) == "active"
    assert lic.verify(tok, pub, m1, now + 61 * day) == "readonly"     # tolleranza offline di 60 giorni
    with pytest.raises(ValueError):
        lic.verify(tok, pub, m2, now)                                 # token di un'altra installazione
    body, sig = tok.split(".")
    forged = body[:-2] + ("AA" if body[-2:] != "AA" else "BB") + "." + sig
    with pytest.raises(ValueError):
        lic.verify(forged, pub, m1, now)                              # corpo alterato
    short = lic.issue(priv, tenant="t", machine=m1, license_expires=now + 10 * day, now=now)
    assert lic.verify(short, pub, m1, now + 11 * day) == "readonly"   # non oltre la scadenza commerciale
    assert lic.seat_decision(3, {m1, m2}, m1) == "existing"
    assert lic.seat_decision(3, {m1, m2}, lic.machine_hash("pc-3")) == "new"
    assert lic.seat_decision(2, {m1, m2}, lic.machine_hash("pc-3")) == "full"


def test_desktop_license_flow(tmp_path, monkeypatch):
    import base64
    import json as _json
    import urllib.error

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    from app import desktop_license as dl
    from app import license as lic

    priv = Ed25519PrivateKey.generate()
    pub_b64 = base64.b64encode(priv.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()
    monkeypatch.setenv("LICENSE_PUBLIC_KEY", pub_b64)
    monkeypatch.setattr(dl, "data_dir", lambda: tmp_path / "app")
    mid = lic.machine_hash("uuid-test-pc")
    monkeypatch.setattr(dl, "machine", lambda: mid)
    key = lic.new_key()
    state = {"online": True, "revoke": False}

    def fake_post(server, path, body):
        if not state["online"]:
            raise OSError("offline")
        if state["revoke"]:
            raise dl.LicenseError("Chiave non valida o scaduta")
        assert body["machine"] == mid
        if path == "deactivate":
            return {"ok": True}
        tok = lic.issue(priv, tenant="t", machine=mid, license_expires=10**10, now=int(__import__("time").time()))
        return {"token": tok}

    monkeypatch.setattr(dl, "_post", fake_post)
    monkeypatch.setattr(dl, "TRIAL_DAYS", 0)  # questo test riguarda la licenza, non la prova
    assert dl.status()["state"] == "none"
    assert dl.activate(key)["state"] == "active"
    state["online"] = False
    assert dl.refresh()["state"] == "active"                 # offline: resta il token salvato
    state["online"] = True
    state["revoke"] = True
    assert dl.refresh()["state"] == "active"                 # revocata: niente rinnovo, token ancora valido
    state["revoke"] = False
    assert dl.deactivate()["state"] == "none"
    assert not dl.license_file().exists()
    # token scaduto -> sola lettura
    stale = lic.issue(priv, tenant="t", machine=mid, license_expires=10**10, now=1_000_000)
    dl._write({"key": key, "token": stale})
    assert dl.status()["state"] == "readonly"
    dl._write({"key": key, "token": "non-un-token"})
    assert dl.status()["state"] == "invalid"
    state["online"] = False
    dl._write({"key": key, "token": stale})
    import pytest as _pytest
    with _pytest.raises(dl.Offline):
        dl.deactivate()


def _asgi(app, method, path, headers=()):
    """Chiamata ASGI minima (senza httpx): restituisce lo status HTTP."""
    import asyncio

    out = {}
    scope = {"type": "http", "method": method, "path": path, "query_string": b"",
             "headers": [(k.lower().encode(), v.encode()) for k, v in headers], "root_path": ""}

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(msg):
        if msg["type"] == "http.response.start":
            out["status"] = msg["status"]
            out["headers"] = msg["headers"]

    asyncio.run(app(scope, receive, send))
    return out


def test_desktop_gate_readonly_and_token(monkeypatch):
    from starlette.applications import Starlette
    from starlette.responses import PlainTextResponse
    from starlette.routing import Route

    from app import desktop_gate as gate
    from app import desktop_license as dl

    async def ok(request):
        return PlainTextResponse("ok")

    inner = Starlette(routes=[Route("/api/jobs", ok, methods=["GET", "POST"]),
                              Route("/api/desktop/license", ok)])
    app = gate.Gate(inner)
    monkeypatch.setenv("DESKTOP_TOKEN", "t" * 43)
    monkeypatch.setattr(gate.terms, "accepted", lambda: False)
    monkeypatch.setattr(dl, "status", lambda: {"state": "active"})
    assert _asgi(app, "POST", "/api/jobs")["status"] == 403             # condizioni d'uso non accettate
    monkeypatch.setattr(gate.terms, "accepted", lambda: True)
    monkeypatch.setattr(dl, "status", lambda: {"state": "none"})
    assert _asgi(app, "GET", "/api/jobs")["status"] == 200              # lettura sempre permessa
    assert _asgi(app, "POST", "/api/jobs")["status"] == 402             # scrittura senza licenza
    monkeypatch.setattr(dl, "status", lambda: {"state": "readonly"})
    assert _asgi(app, "POST", "/api/jobs")["status"] == 402
    monkeypatch.setattr(dl, "status", lambda: {"state": "active"})
    assert _asgi(app, "POST", "/api/jobs")["status"] == 200
    monkeypatch.setattr(dl, "status", lambda: {"state": "trial", "days_left": 3})
    assert _asgi(app, "POST", "/api/jobs")["status"] == 200              # prova in corso
    monkeypatch.setattr(dl, "status", lambda: {"state": "expired"})
    assert _asgi(app, "POST", "/api/jobs")["status"] == 402             # prova scaduta
    # canale locale: il token va in un cookie HttpOnly; senza cookie o con valore errato è negato
    from starlette.requests import Request

    def req(cookie):
        h = [(b"cookie", f"vdp_desk={cookie}".encode())] if cookie is not None else []
        return Request({"type": "http", "method": "GET", "path": "/", "headers": h, "query_string": b""})

    assert gate._authorized(req("t" * 43)) is True
    assert gate._authorized(req("x" * 43)) is False
    assert gate._authorized(req(None)) is False


def test_unlock_encrypted_pdf(tmp_path):
    src = tmp_path / "p.pdf"
    with Pdf.new() as p:
        p.add_blank_page(page_size=(200, 200))
        p.save(src, encryption=Encryption(user="utente-1234567", owner="titolare-1234567"))
    with pytest.raises(engine.RenderError, match="protetto"):  # senza password
        engine.unlock(src, "")
    with pytest.raises(engine.RenderError, match="protetto"):  # password errata
        engine.unlock(src, "sbagliata")
    engine.unlock(src, "utente-1234567")
    with Pdf.open(src) as p:
        assert not p.is_encrypted and len(p.pages) == 1
    engine.unlock(src)  # già sbloccato: nessuna modifica né errore


def test_desktop_offline_trial(tmp_path, monkeypatch):
    import json as _json

    from app import desktop_license as dl

    monkeypatch.setattr(dl, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(dl, "TRIAL_DAYS", 10)
    day, t0 = 86400, 1_800_000_000
    assert dl.status(t0) == {"state": "trial", "days_left": 10}        # primo avvio: parte la prova
    assert dl.status(t0 + 9 * day + 1)["days_left"] == 1                # ultimo giorno
    assert dl.status(t0 + 10 * day)["state"] == "expired"               # 10 giorni esatti
    assert dl.status(t0 + day)["state"] == "expired"                    # orologio riportato indietro
    (tmp_path / "trial.json").write_text("{manomesso")
    assert dl.status(t0)["state"] == "expired"                          # file illeggibile: niente prova
    (tmp_path / "trial.json").write_text(_json.dumps({"start": t0, "seen": t0}))
    assert dl.status(t0 + 2 * day)["state"] == "trial"
    monkeypatch.setattr(dl, "TRIAL_DAYS", 0)
    assert dl.status(t0)["state"] == "none"                             # build senza prova


def test_project_file_roundtrip_and_safety(tmp_path, monkeypatch):
    """.vdp: riferimenti ai file reimportati con nuovi id; rifiutati percorsi fuori da files/ e file estranei."""
    import json as _json
    import zipfile as _zip

    from app import project, storage

    monkeypatch.setattr(storage, "ROOT", tmp_path / "data")

    def build(manifest, files):
        path = tmp_path / f"l{len(list(tmp_path.glob('*.vdp')))}.vdp"
        with _zip.ZipFile(path, "w") as z:
            z.writestr("project.json", _json.dumps(manifest))
            for arc, raw in files.items():
                z.writestr(arc, raw)
        return path

    seen = []

    def ingest(kind, path, name):
        seen.append((kind, name, path.read_bytes()))
        return f"id-{len(seen)}", {"ok": True}

    ref = {"$file": "files/1-base.pdf", "name": "base.pdf", "kind": "pdf"}
    good = build({"format": "impose", "version": 1, "editor": {"data": ref, "elements": [{"x": 1}]},
                  "impose": {"ops": [{"op": "insert", "input_id": {"$file": "files/2-out.pdf", "kind": "output"}}]}},
                 {"files/1-base.pdf": b"%PDF", "files/2-out.pdf": b"%PDF"})
    body = project.unpack("t1", good, ingest)
    assert body["editor"]["data"]["$asset"] == "id-1" and body["editor"]["elements"] == [{"x": 1}]
    assert body["impose"]["ops"][0]["input_id"]["kind"] == "pdf"     # un PDF generato torna PDF normale
    assert [s[:2] for s in seen] == [("pdf", "base.pdf"), ("pdf", "2-out.pdf")]

    for bad in (
        build({"format": "impose", "version": 1, "x": {"$file": "../../etc/passwd", "kind": "pdf"}}, {}),
        build({"format": "impose", "version": 1, "x": {"$file": "files/a", "kind": "script"}}, {"files/a": b"1"}),
        build({"format": "altro", "version": 1}, {}),
        build({"format": "impose", "version": 99}, {}),
    ):
        with pytest.raises(project.ProjectError):
            project.unpack("t1", bad, ingest)
    (tmp_path / "rotto.vdp").write_bytes(b"non zip")
    with pytest.raises(project.ProjectError):
        project.unpack("t1", tmp_path / "rotto.vdp", ingest)


def test_terms_acceptance(tmp_path, monkeypatch):
    """Condizioni d'uso: versione corrente, approvazione specifica, testo non modificato."""
    from app import terms

    monkeypatch.setenv("VDP_HOME", str(tmp_path))
    assert terms.accepted() is False
    with pytest.raises(ValueError):
        terms.accept(terms.TERMS_VERSION + 1, True, True)          # versione diversa da quella mostrata
    with pytest.raises(ValueError):
        terms.accept(terms.TERMS_VERSION, False, True)       # manca l'approvazione artt. 1341-1342
    with pytest.raises(ValueError):
        terms.accept(terms.TERMS_VERSION, True, False)       # manca l'assunzione del rischio
    terms.accept(terms.TERMS_VERSION, True, True)
    assert terms.accepted() is True
    d = tmp_path
    assert list(d.rglob("terms-log.jsonl")) and list(d.rglob(f"terms-v{terms.TERMS_VERSION}-accettate.html"))
    assert terms.digest() in terms.document(1)
    monkeypatch.setattr(terms, "digest", lambda: "testo-cambiato")
    assert terms.accepted() is False                          # nuovo testo: nuova accettazione


def test_intervalli_estesi_e_fusione_fronti_retri():
    assert parse_pages("2..ultima-1", 10) == list(range(1, 9))
    assert parse_pages("ultima..1", 4) == [3, 2, 1, 0]
    assert parse_pages("ultima-3-ultima-1", 10) == [6, 7, 8]
    assert parse_pages("last-1,2", 6) == [4, 1]
    with pytest.raises(Exception):
        parse_pages("0", 5)
    count = lambda d: 6 if d == "" else 3
    ids = lambda ops: [(r.doc, r.index) if r else None for r in sequence([Op(**o) for o in ops], count)]
    # fronti poi retri nello stesso file: 1 4 2 5 3 6; con retri al contrario: 1 6 2 5 3 4
    assert ids([{"op": "interleave"}]) == [("", 0), ("", 3), ("", 1), ("", 4), ("", 2), ("", 5)]
    assert ids([{"op": "interleave", "reverse": True}]) == [("", 0), ("", 5), ("", 1), ("", 4), ("", 2), ("", 3)]
    assert ids([{"op": "delete", "pages": "4-6"}, {"op": "interleave", "input_id": "b", "reverse": True}]) == \
        [("", 0), ("b", 2), ("", 1), ("b", 1), ("", 2), ("b", 0)]
    with pytest.raises(Exception):
        ids([{"op": "delete", "pages": "1"}, {"op": "interleave"}])  # numero dispari


def test_annulla_booklet_e_divisione(tmp_path):
    import numpy as np
    import pypdfium2 as pdfium
    from app import pagetools
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas

    src = tmp_path / "libro.pdf"
    c = canvas.Canvas(str(src), pagesize=(148 * mm, 210 * mm))
    for i in range(1, 17):
        c.setFont("Helvetica-Bold", 30 + 3 * i); c.drawCentredString(74 * mm, 100 * mm, f"P{i}" * (1 + i % 3))
        c.setFont("Helvetica", 10); c.drawCentredString(74 * mm, 8 * mm, str(i)); c.showPage()
    c.save()
    render = lambda path, i: np.asarray(pdfium.PdfDocument(str(path))[i].render(scale=0.5).to_pil().convert("L"), dtype=float)
    for mode, sig in (("saddle", 0), ("perfect", 8)):
        imposed, back = tmp_path / f"{mode}.pdf", tmp_path / f"{mode}-singole.pdf"
        impose(src, imposed, Impose(mode=mode, signature=sig or 16, sheet_w=296, sheet_h=210, marks=False))
        found = pagetools.detect_booklet(imposed)
        assert (found["kind"], found["signature"], found["confidence"]) == (mode, sig, "alta")
        assert pagetools.undo_booklet(imposed, back, found["kind"], found["signature"]) == 16
        assert all(np.abs(render(src, i) - render(back, i)).mean() < 1 for i in range(16))  # ordine e contenuto identici
    assert pagetools.detect_booklet(src)["spreads"] is False
    assert pagetools.split_parts(16, every=5) == [[0, 1, 2, 3, 4], [5, 6, 7, 8, 9], [10, 11, 12, 13, 14], [15]]
    assert pagetools.split_parts(16, ranges="1-8, 9-ultima") == [list(range(8)), list(range(8, 16))]
    with pytest.raises(Exception):
        pagetools.split_parts(16)
    parts = [tmp_path / "a.pdf", tmp_path / "b.pdf"]
    pagetools.write_parts(src, [[0, 1], [15]], parts)
    assert [len(Pdf.open(p).pages) for p in parts] == [2, 1]
    info = pagetools.pages_info(imposed)
    assert info["mixed"] is False and info["rows"][0]["w"] == 296.0 and info["total"] == 8




def test_stamp_font_is_embedded(tmp_path):
    src = make_pdf(tmp_path / "t.pdf")
    impose(src, tmp_path / "o.pdf", Impose(mode="none", marks=False, stamps=[{"text": "Perché € à", "font": "SourceSerifPro-Regular"}]))
    fonts = {f["name"]: f["embedded"] for f in engine.check_fonts(tmp_path / "o.pdf")}
    assert fonts["SourceSerifPro-Regular"] is True


def test_versione():
    from app import version
    parts = version.version().split(".")
    assert len(parts) == 3 and all(p.isdigit() for p in parts)
    info = version.info()
    assert info["label"] == f"{info['version']} (build {info['build']})" and isinstance(info["build"], int)


def test_pages_info_analysis(tmp_path):
    from reportlab.pdfgen import canvas
    from app.pagetools import pages_info
    p = tmp_path / "c.pdf"
    c = canvas.Canvas(str(p))
    c.setFillColorCMYK(1, 0, 0, 0); c.drawString(50, 50, "x"); c.setFillColorRGB(1, 0, 0); c.rect(10, 10, 20, 20, fill=1)
    c.showPage(); c.save()
    r = pages_info(p)["rows"][0]
    assert r["cmyk"] and r["rgb"] and not r["gray"]
    assert r["fonts"] == [{"name": "Helvetica", "embedded": False}]
    assert r["spots"] == [] and r["profiles"] == []


def _spot_pdf(path):
    from reportlab.lib.colors import CMYKColorSep
    c = canvas.Canvas(str(path), pagesize=(100 * MM, 60 * MM))
    c.setFillColor(CMYKColorSep(0, 0.8, 1, 0, spotName="PANTONE 485 C", density=0.5)); c.rect(10, 10, 60, 60, fill=1, stroke=0)
    c.setFillColorCMYK(0, 0, 0, 1); c.setFont("Helvetica", 14); c.drawString(10, 120, "Ciao mondo è bello")
    c.save()
    return path


def _form(pdf):
    return pdf.pages[0].Resources.XObject["/P0"].Resources.XObject["/S"]


def test_spot_to_cmyk_linear(tmp_path):
    from app import pagefix
    src = _spot_pdf(tmp_path / "s.pdf")
    impose(src, tmp_path / "o.pdf", Impose(mode="none", marks=False,
           ops=[Op(op="spot", from_name="PANTONE 485 C", to_kind="cmyk", cmyk=(0, 100, 100, 0))]))
    with Pdf.open(tmp_path / "o.pdf") as p:
        f = _form(p)
        text = f.read_bytes().decode("latin-1")
        assert "0 0.5 0.5 0 k" in text  # tinta al 50% = CMYK × 0,5
    with Pdf.open(src) as p0:  # l'originale non viene toccato; il CMYK di riserva è letto dalla funzione di tinta
        cs = p0.pages[0].Resources.ColorSpace["/PANTONE 485 C"]
        assert str(cs[0]) == "/Separation" and pagefix.tint_cmyk(cs) == [0, 80, 100, 0]


def test_spot_to_spot_renames(tmp_path):
    src = _spot_pdf(tmp_path / "s.pdf")
    impose(src, tmp_path / "o.pdf", Impose(mode="none", marks=False,
           ops=[Op(op="spot", from_name="PANTONE 485 C", to_name="PANTONE 300 C", cmyk=(100, 44, 0, 0))]))
    with Pdf.open(tmp_path / "o.pdf") as p:
        cs = _form(p).Resources.ColorSpace["/PANTONE 485 C"]  # la chiave della risorsa resta, cambia l'inchiostro
        assert str(cs[1]) == "/PANTONE 300 C" and [round(float(v), 2) for v in cs[3].C1] == [1, 0.44, 0, 0]


def test_font_swap_keeps_width(tmp_path):
    import pypdfium2 as pdfium
    src = _spot_pdf(tmp_path / "s.pdf")
    impose(src, tmp_path / "o.pdf", Impose(mode="none", marks=False,
           ops=[Op(op="font", from_name="Helvetica", to_name="DejaVuSans")]))
    with Pdf.open(tmp_path / "o.pdf") as p:
        f = _form(p)
        assert str(f.Resources.Font["/F1"].BaseFont).startswith("/DejaVuSans")
        assert " Tz" in f.read_bytes().decode("latin-1").replace("\n", " ")  # larghezza riportata a quella originale
    with pdfplumber.open(tmp_path / "o.pdf") as p:
        assert "Ciao mondo è bello" in p.pages[0].extract_text()
    assert pdfium.PdfDocument(str(tmp_path / "o.pdf"))[0].render(scale=1).to_pil().size[0] > 0


def test_fix_ops_validation():
    with pytest.raises(Exception):
        sequence([Op(op="font", from_name="X")], lambda d: 1)
    with pytest.raises(Exception):
        sequence([Op(op="spot", from_name="X", to_kind="cmyk", cmyk=(0, 0, 0, 200))], lambda d: 1)


def test_sheet_auto(tmp_path):
    # pagine 90x55, 2x2, abbondanza 3 mm: 90*2+3*2 x 55*2+3*2; +3 mm di interspazio = +3 per lato
    g = _geo(tmp_path, pages=4, mode="step_repeat", cols=2, rows=2, sheet_auto=True, bleed=3, gap=0)
    assert [round(v, 1) for v in g["sheet"]] == [186, 116]
    g = _geo(tmp_path, pages=4, mode="step_repeat", cols=2, rows=2, sheet_auto=True, bleed=3, gap=3)
    assert [round(v, 1) for v in g["sheet"]] == [189, 119]


def layered_pdf(path):
    """Pagina con livello nascosto (rosso), livello visibile (nero) e gruppo di trasparenza CMYK."""
    pdf = Pdf.new()
    page = pdf.add_blank_page(page_size=(200, 100))
    off = pdf.make_indirect(Dictionary(Type=Name.OCG, Name="nascosto"))
    on = pdf.make_indirect(Dictionary(Type=Name.OCG, Name="visibile"))
    pdf.Root.OCProperties = Dictionary(OCGs=Array([off, on]), D=Dictionary(OFF=Array([off]), Order=Array([off, on])))
    page.obj.Resources = Dictionary(Properties=Dictionary(L0=off, L1=on))
    page.obj.Contents = pdf.make_stream(b"/OC /L0 BDC 1 0 0 rg 0 0 100 100 re f EMC /OC /L1 BDC 0 g 100 0 100 100 re f EMC")
    page.obj.Group = Dictionary(S=Name.Transparency, CS=Name.DeviceCMYK, I=True)
    pdf.save(path)
    return path


def test_hidden_layers_removed_and_group_kept(tmp_path):
    impose(layered_pdf(tmp_path / "l.pdf"), tmp_path / "o.pdf", Impose(mode="none"))
    with Pdf.open(tmp_path / "o.pdf") as out:
        page = out.pages[0]
        assert page.obj.Group.S == Name.Transparency and page.obj.Group.CS == Name.DeviceCMYK
        form = next(iter(page.Resources.XObject.values()))
        assert form.Group.CS == Name.DeviceCMYK
        data = form.Resources.XObject["/S"].read_bytes()  # il form del file sorgente dentro la cella
        assert b"1 0 0 rg" not in data and b"0 g" in data  # livello spento tolto, livello acceso intatto


@pytest.mark.parametrize("legacy", [False, True])
def test_save_options_and_validity(tmp_path, legacy):
    import pypdfium2
    impose(layered_pdf(tmp_path / "l.pdf"), tmp_path / "o.pdf", Impose(mode="nup", legacy_pdf=legacy))
    with Pdf.open(tmp_path / "o.pdf") as out:
        assert out.get_warnings() == []  # struttura integra
        assert (b"/ObjStm" in (tmp_path / "o.pdf").read_bytes()) is (not legacy)
        assert tuple(map(int, str(out.pdf_version).split("."))) >= (1, 4)
    assert len(pypdfium2.PdfDocument(str(tmp_path / "o.pdf"))) == 1  # si apre e si disegna con un secondo motore


def test_damaged_pdf_is_recovered_and_flagged(tmp_path):
    from app.pagetools import pages_info
    src = make_pdf(tmp_path / "t.pdf", 3)
    raw = src.read_bytes()
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(raw[:raw.rindex(b"startxref")])  # coda (xref) troncata
    info = pages_info(bad)
    assert info["total"] == 3 and info["repaired"] is True
    assert pages_info(src)["repaired"] is False
    impose(bad, tmp_path / "o.pdf", Impose(mode="none"))
    with pdfplumber.open(tmp_path / "o.pdf") as p:
        assert "FONDO1" in p.pages[0].extract_text()


def test_annotations_flattened_and_output_intent_kept(tmp_path):
    pdf = Pdf.new()
    page = pdf.add_blank_page(page_size=(200, 100))
    ap = pdf.make_stream(b"1 0 0 rg 0 0 50 50 re f")
    ap.Type, ap.Subtype, ap.BBox = Name.XObject, Name.Form, Array([0, 0, 50, 50])
    shown = Dictionary(Type=Name.Annot, Subtype=Name.Square, Rect=Array([10, 10, 60, 60]), F=4, AP=Dictionary(N=ap))
    hidden = Dictionary(Type=Name.Annot, Subtype=Name.Square, Rect=Array([100, 10, 150, 60]), F=2, AP=Dictionary(N=ap))
    page.obj.Annots = Array([pdf.make_indirect(shown), pdf.make_indirect(hidden)])
    prof = pdf.make_stream(b"ICC")
    pdf.Root.OutputIntents = Array([pdf.make_indirect(Dictionary(Type=Name.OutputIntent, S=Name("/GTS_PDFX"),
                                                              OutputConditionIdentifier="FOGRA39", DestOutputProfile=prof))])
    pdf.save(tmp_path / "a.pdf")
    impose(tmp_path / "a.pdf", tmp_path / "o.pdf", Impose(mode="none"))
    with Pdf.open(tmp_path / "o.pdf") as out:
        assert "/Annots" not in out.pages[0].obj
        assert str(out.Root.OutputIntents[0].OutputConditionIdentifier) == "FOGRA39"
        cell = next(iter(out.pages[0].Resources.XObject.values())).Resources.XObject["/S"]
        assert cell.read_bytes().count(b" Do") == 1  # solo l'annotazione stampabile è nel contenuto


def test_overprint_state_preserved(tmp_path):
    pdf = Pdf.new()
    page = pdf.add_blank_page(page_size=(200, 100))
    gs = Dictionary(Type=Name.ExtGState, OP=True, op=True, OPM=1)
    page.obj.Resources = Dictionary(ExtGState=Dictionary(GS0=pdf.make_indirect(gs)))
    page.obj.Contents = pdf.make_stream(b"/GS0 gs 0 0 0 1 k 0 0 100 100 re f")
    pdf.save(tmp_path / "o.pdf")
    for kw in ({}, {"bleed": 3, "bleed_mode": "mirror"}, {"mode": "nup", "cols": 2, "rows": 1}):
        impose(tmp_path / "o.pdf", tmp_path / "r.pdf", Impose(**kw))
        with Pdf.open(tmp_path / "r.pdf") as out:
            def find(x, depth=0):
                for f in x.Resources.XObject.values():
                    if "/ExtGState" in f.get("/Resources", {}):
                        g = f.Resources.ExtGState.GS0
                        return bool(g.OP) and bool(g.op) and int(g.OPM) == 1
                    if depth < 4 and (r := find(f, depth + 1)) is not None:
                        return r
            assert find(out.pages[0]) is True, kw


def test_preview_cache_hits_and_invalidates(tmp_path):
    from app import main
    main._cache.clear()
    pdf = make_pdf(tmp_path / "t.pdf", 2)
    params, calls = Impose(), []
    build = lambda: calls.append(1) or {"png": "x" * 10}
    b = {"side": 1}
    main.memo("p", b, params, lambda i: pdf, build)
    main.memo("p", b, params, lambda i: pdf, build)
    assert len(calls) == 1  # seconda richiesta dalla cache
    main.memo("p", {"side": 2}, params, lambda i: pdf, build)
    pdf.write_bytes(pdf.read_bytes() + b"\n")  # file cambiato
    main.memo("p", b, params, lambda i: pdf, build)
    assert len(calls) == 3


def _proof_source(path):
    """Pagina 60x40 mm: K 100% a sinistra, ciano 100% al centro, tinta piatta PANTONE X a destra, RGB sotto."""
    pdf = Pdf.new()
    page = pdf.add_blank_page(page_size=(170, 100))
    tint = pdf.make_stream(b"{ dup 0 mul exch dup 0 mul exch 0 mul 1 index 0 mul }")
    sep = Array([Name.Separation, Name("/PANTONE X"), Name.DeviceCMYK, pdf.make_indirect(Dictionary(
        FunctionType=2, Domain=Array([0, 1]), C0=Array([0, 0, 0, 0]), C1=Array([0, 0.9, 1, 0]), N=1))])
    page.obj.Resources = Dictionary(ColorSpace=Dictionary(Sp=sep))
    page.obj.Contents = pdf.make_stream(
        b"0 0 0 1 k 0 50 50 50 re f  1 0 0 0 k 60 50 50 50 re f  /Sp cs 1 scn 120 50 50 50 re f  0 0 1 rg 0 0 50 50 re f")
    pdf.save(path)
    return path


def _proof_pixels(tmp_path, spec, src=None):
    import pypdfium2
    from app.proof import Proof, apply
    from tests.icc import cmyk_profile
    with Pdf.open(src or _proof_source(tmp_path / "s.pdf")) as pdf:
        apply(pdf, Proof(**spec), cmyk_profile())
        pdf.save(tmp_path / "p.pdf")
    im = pypdfium2.PdfDocument(str(tmp_path / "p.pdf"))[0].render(scale=1).to_pil().convert("RGB")
    return lambda x, y: im.getpixel((x, y))


def test_soft_proof_uses_icc_profile(tmp_path):
    px = _proof_pixels(tmp_path, {"mode": "proof"})
    assert px(25, 25) != (0, 0, 0) and max(px(25, 25)) < 40  # nero 100% K con il profilo: quasi nero ma non 0,0,0... 
    r, g, b = px(85, 25)
    assert b > 200 and r < 60  # ciano 100%
    assert px(145, 25)[0] > 200 and px(145, 25)[2] < 80  # tinta piatta via alternativo CMYK (M90 Y100): rosso/arancio


def test_separation_preview_channels(tmp_path):
    src = _proof_source(tmp_path / "s.pdf")
    k = _proof_pixels(tmp_path, {"mode": "sep", "channel": "K"}, src)
    c = _proof_pixels(tmp_path, {"mode": "sep", "channel": "C"}, src)
    spot = _proof_pixels(tmp_path, {"mode": "sep", "channel": "PANTONE X"}, src)
    assert k(25, 25)[0] < 10 and c(25, 25)[0] > 245  # K pieno solo sulla lastra K
    assert c(85, 25)[0] < 10 and k(85, 25)[0] > 245  # ciano solo sulla lastra C
    assert spot(145, 25)[0] < 10 and spot(25, 25)[0] > 245 and c(145, 25)[0] > 245  # la tinta piatta ha la sua lastra


def test_proof_images_nested_forms_and_overprint(tmp_path):
    """Immagine CMYK dentro un form annidato dall'impose: convertita; sovrastampa → Multiply; gruppo CS → RGB."""
    import pypdfium2
    from PIL import Image
    from app.proof import Proof, apply
    from tests.icc import cmyk_profile
    pdf = Pdf.new()
    page = pdf.add_blank_page(page_size=(100, 100))
    img = pdf.make_stream(Image.new("CMYK", (4, 4), (0, 0, 0, 255)).tobytes())
    img.Type, img.Subtype, img.Width, img.Height = Name.XObject, Name.Image, 4, 4
    img.ColorSpace, img.BitsPerComponent = Name.DeviceCMYK, 8
    page.obj.Resources = Dictionary(XObject=Dictionary(Im0=img), ExtGState=Dictionary(GS=Dictionary(op=True, OP=True)))
    page.obj.Contents = pdf.make_stream(b"/GS gs q 100 0 0 100 0 0 cm /Im0 Do Q")
    page.obj.Group = Dictionary(S=Name.Transparency, CS=Name.DeviceCMYK)
    pdf.save(tmp_path / "s.pdf")
    impose(tmp_path / "s.pdf", tmp_path / "o.pdf", Impose(mode="none"))
    with Pdf.open(tmp_path / "o.pdf") as out:
        assert apply(out, Proof(mode="proof", overprint=True), cmyk_profile()) == set()
        assert out.pages[0].obj.Group.CS == Name.DeviceRGB
        found = []
        def walk(res):
            for x in res.get("/XObject", {}).values():
                if x.get("/Subtype") == "/Image":
                    found.append(x)
                else:
                    walk(x.get("/Resources", {}))
            found.extend(g for g in res.get("/ExtGState", {}).values() if "/BM" in g)
        walk(out.pages[0].Resources)
        assert any(x.get("/ColorSpace") == Name.DeviceRGB for x in found if x.get("/Subtype") == "/Image")
        assert any(g.BM == Name.Multiply for g in found if g.get("/Type") != Name.XObject and "/BM" in g)
        out.save(tmp_path / "p.pdf")
    px = pypdfium2.PdfDocument(str(tmp_path / "p.pdf"))[0].render(scale=1).to_pil().convert("RGB").getpixel((50, 50))
    assert max(px) < 60 and px != (0, 0, 0)  # K 100% dell'immagine visto col profilo


def test_proof_needs_cmyk_profile(tmp_path):
    from app.proof import Proof, apply
    with Pdf.open(make_pdf(tmp_path / "t.pdf")) as pdf:
        with pytest.raises(engine.RenderError):
            apply(pdf, Proof(mode="proof"))  # niente profilo né OutputIntent
        assert apply(pdf, Proof(mode="off")) == set()


def test_box_consistency_report(tmp_path):
    from app.pagetools import pages_info
    pdf = Pdf.new()
    for _ in range(4):
        pdf.add_blank_page(page_size=(200, 100))
    p0, p1, p2, p3 = pdf.pages
    p0.obj.TrimBox = Array([10, 10, 190, 90]); p0.obj.BleedBox = Array([5, 5, 195, 95])  # coerente
    p1.obj.TrimBox = Array([10, 10, 190, 90]); p1.obj.BleedBox = Array([20, 20, 180, 80])  # trim fuori dalla bleed
    p2.obj.TrimBox = Array([-10, 0, 200, 100])  # trim fuori dalla pagina
    # p3: nessun TrimBox
    pdf.save(tmp_path / "b.pdf")
    got = {b["issue"]: b["pages"] for b in pages_info(tmp_path / "b.pdf")["boxes"]}
    assert got["TrimBox fuori dalla BleedBox"] == [2]
    assert got["TrimBox fuori dalla pagina (MediaBox)"] == [3]
    assert got["TrimBox assente: si usa la CropBox come rifilo"] == [4]
    assert all(1 not in v for v in got.values())


def test_prepress_report(tmp_path):
    from app.pagetools import pages_info
    got = lambda p: {x["text"] for x in pages_info(p)["prepress"]}
    plain = got(make_pdf(tmp_path / "t.pdf"))
    assert "Nessun OutputIntent (condizione di stampa)" in plain and not any("trasparenze" in t for t in plain)
    pdf = Pdf.new()
    page = pdf.add_blank_page(page_size=(100, 100))
    page.obj.Resources = Dictionary(ExtGState=Dictionary(G=Dictionary(ca=0.5)))
    page.obj.Contents = pdf.make_stream(b"/G gs 1 0 0 rg 0 0 50 50 re f 0 0 0 1 k 50 0 50 50 re f")
    pdf.Root.OCProperties = Dictionary(OCGs=Array([]), D=Dictionary())
    pdf.save(tmp_path / "x.pdf")
    t = got(tmp_path / "x.pdf")
    assert "Usa trasparenze (ammesse solo da PDF/X-4)" in t and "Contiene colori RGB" in t
    assert any(x.startswith("Inchiostri") or x.startswith("Contiene livelli") for x in t)
    assert any(x.startswith("Inchiostri: CMYK") for x in t)


def test_solo_pagine_formato_fisso(tmp_path):
    g = _geo(tmp_path, pages=2, mode="none", sheet_fixed=True, sheet_w=300, sheet_h=420)
    assert [round(v, 1) for v in g["sheet"]] == [300, 420]
    auto = _geo(tmp_path, pages=2, mode="none")
    assert auto["sheet"] != g["sheet"]
