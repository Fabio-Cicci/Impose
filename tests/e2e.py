"""Impose: browser reale contro API, worker e database veri."""
import os
import re
import time
from email import message_from_bytes, policy
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from reportlab.pdfgen import canvas

from app.admin import create_invite
from app.engine import MM

out = Path(os.environ["OUT"])
# 10000 pagine 90x55 mm: un PDF base con numeri di pagina
c = canvas.Canvas(str(out / "base.pdf"), pagesize=(90 * MM, 55 * MM))
for i in range(1, 10001):
    c.drawString(5 * MM, 5 * MM, f"Pagina {i}")
    c.showPage()
c.save()
c = canvas.Canvas(str(out / "biglietto.pdf"), pagesize=(90 * MM, 55 * MM))
c.setFillColorCMYK(0.8, 0.5, 0, 0.1)
c.rect(0, 40 * MM, 90 * MM, 15 * MM, fill=1, stroke=0)
c.drawString(5 * MM, 5 * MM, "Evento di prova")
c.save()

with sync_playwright() as p:
    page = p.chromium.launch().new_page(viewport={"width": 1400, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(create_invite("test@example.com"))
    page.fill("[name=email]", "test@example.com")
    page.fill("[name=password]", "password-di-prova")
    page.fill("#company", "Tipografia Prova")
    page.click("#auth button")
    expect(page.locator("#quota")).to_contain_text("Tipografia Prova")
    # nuovo lavoro: si sceglie il PDF
    expect(page.locator("#step1")).to_be_visible()
    page.screenshot(path=str(out / "wizard.png"))
    page.set_input_files("#wz-pdf", str(out / "base.pdf"))
    expect(page.locator("#wizard")).to_be_hidden()
    expect(page.locator("#pdfname")).to_contain_text("base.pdf")
    # default all'apertura: solo pagine, segni di taglio spenti e in solo K
    assert page.input_value("#impose [name=mode]") == "none"
    assert not page.is_checked("#impose [name=marks]")
    assert page.input_value("#impose [name=mark_color]") == "k"
    page.select_option("#impose [name=mode]", "nup")
    page.check("#impose [name=marks]")
    assert not page.is_visible("#impose [name=mark_offset]")  # la spunta non apre i valori
    page.evaluate("document.querySelector('[name=marks]').closest('details').open = true")
    page.fill("#impose [name=cols]", "3")
    page.fill("#impose [name=rows]", "7")
    start = time.time()
    expect(page.locator("#sheetinfo")).to_contain_text("10000 pagine", timeout=60_000)
    with page.expect_download(timeout=400_000) as d:  # a fine lavoro il PDF viene salvato da solo
        page.click("#impose button.primary")
    print(f"Impose 10000 pagine: {time.time() - start:.0f}s")
    d.value.save_as(out / "imposto.pdf")
    # "Cambia" sceglie un altro PDF; la scelta sopravvive all'aggiornamento dell'elenco
    page.set_input_files("#up-impdf", str(out / "biglietto.pdf"))
    expect(page.locator("#pdfname")).to_contain_text("biglietto.pdf")
    expect(page.locator("#thumbs figure")).to_have_count(1)
    page.click("#dupbox summary")
    page.fill("#dupcount", "3")
    page.click("#dupbtn")  # selezione vuota: avviso
    page.select_option("#dupscope", "pages"); page.fill("#duppages", "1")
    page.click("#dupbtn")
    expect(page.locator("#thumbs figure")).to_have_count(4, timeout=20_000)
    # menu sul nome dell'app -> Preferenze
    page.click("#appmenubtn"); expect(page.locator("#appmenulist")).to_be_visible()
    page.click("#prefsbtn"); expect(page.locator("#prefsdlg")).to_be_visible()
    page.click("#prefsok"); expect(page.locator("#appmenulist")).to_be_hidden()
    # rifila e sposta solo sulla pagina 2; bianco e nero sulla 3; barre comprimibili
    page.click("#ileft summary:text-is('Rifila e sposta')")
    page.select_option("#trimscope", "pages"); page.fill("#trimpages", "2"); page.fill("#ileft [name=trim_top]", "3"); page.click("#trimapply")
    expect(page.locator("#ops li").last).to_contain_text("Rifila e sposta")
    assert page.input_value("#ileft [name=trim_top]") == "0"
    page.click("#ileft #grayopen")
    page.locator("#graygrid figure").nth(2).click()
    expect(page.locator("#graygrid figure.on .flagbox")).to_be_visible()
    page.click("#graygrid figure.on .flagbox")  # il flag deseleziona
    expect(page.locator("#graygrid figure.on")).to_have_count(0)
    page.locator("#graygrid figure").nth(2).click(); page.click("#grayok")
    expect(page.locator("#ops li").last).to_contain_text("Bianco e nero")
    page.click("#togsettings"); expect(page.locator("#iright")).to_be_hidden()
    page.click("#togsettings"); expect(page.locator("#iright")).to_be_visible()
    page.locator("#thumbs figure").nth(1).click()
    page.click("[data-op=delete]")
    expect(page.locator("#thumbs figure")).to_have_count(3, timeout=20_000)
    # miniature: trascina la prima pagina prima della terza
    page.drag_and_drop("#thumbs figure >> nth=0", "#thumbs figure >> nth=2", target_position={"x": 5, "y": 20})
    expect(page.locator("#ops li").last).to_contain_text("Sposta")
    page.fill("#impose [name=bleed]", "3")
    page.select_option("#impose [name=bleed_mode]", "mirror")
    page.evaluate("document.querySelector('[name=marks]').closest('details').open = true")
    page.fill("#impose [name=mark_offset]", "4")
    page.press("#impose [name=mark_offset]", "Tab")
    page.click("#fill")
    expect(page.locator("#sheetinfo")).to_contain_text("3 pagine", timeout=20_000)
    page.wait_for_timeout(1500)
    page.screenshot(path=str(out / "impose.png"))
    # cronologia: le impostazioni sono voci annullabili
    expect(page.locator("#ops li.set").filter(has_text="Origine")).to_have_count(1)
    page.locator("#ops li.set").filter(has_text="Origine").locator("button").click()  # × ripristina il valore precedente
    page.wait_for_timeout(800)
    assert page.input_value("#impose [name=bleed_mode]") != "mirror"
    page.click("#undo"); page.click("#redo")  # undo/redo restano coerenti
    # lavoro .impose trascinato dove va un PDF: si apre con la cronologia completa
    import json, zipfile
    proj = out / "prova.impose"
    with zipfile.ZipFile(proj, "w") as z:
        z.write(out / "biglietto.pdf", "files/1-biglietto.pdf")
        ref = {"$file": "files/1-biglietto.pdf", "name": "biglietto.pdf", "kind": "pdf"}
        z.writestr("project.json", json.dumps({"format": "impose", "version": 1, "impose": {
            "fields": {"input_id": ref, "mode": "nup", "cols": "2", "rows": "1", "gap": "3"},
            "ops": [{"op": "delete", "pages": "1", "at": 1, "count": 1}],
            "history": {"log": [{"set": {"text": "Interspazio: 0 → 3", "from": {"gap": "0"}, "to": {"gap": "3"}}}, {"op": 0}],
                        "redo": [{"set": {"text": "Colonne: 2 → 3", "from": {"cols": "2"}, "to": {"cols": "3"}}}]}}}))
    page.set_input_files("#up-impdf", str(proj))
    expect(page.locator("#askdlg")).to_be_visible(); page.click("#askdlg button.primary")  # conferma: il lavoro aperto si chiude
    expect(page.locator("#ops li").first).to_contain_text("Interspazio: 0 → 3", timeout=20_000)
    expect(page.locator("#ops li")).to_have_count(3)
    expect(page.locator("#ops li.future")).to_have_count(1)
    assert page.input_value("#impose [name=gap]") == "3"
    page.click("#clearops")  # cancellare la cronologia riporta il lavoro alle condizioni iniziali, dopo un avviso
    expect(page.locator("#askdlg p")).to_contain_text("condizioni iniziali")
    page.click("#askdlg button.primary")
    expect(page.locator("#ops li")).to_have_count(0)
    assert page.input_value("#impose [name=gap]") == "0"
    # quota: altri 4 lavori completano le 50.000 pagine, il successivo è rifiutato
    asset = page.evaluate("""async () => (await (await fetch('/api/assets')).json()).find(a => a.name === 'base.pdf').id""")
    codes = page.evaluate("""async id => (await fetch('/api/jobs', {method: 'POST', headers: {'X-Requested-With': 'vdp'},
        body: JSON.stringify({kind: 'impose', input_id: id, params: {sheet_w: 20000}})})).status""", asset)
    print("parametri non validi:", codes)
    assert 400 <= codes < 500, codes
    over = page.evaluate("""async id => { const r = [];
        for (let i = 0; i < 5; i++) r.push((await fetch('/api/jobs', {method: 'POST',
          headers: {'X-Requested-With': 'vdp'}, body: JSON.stringify({kind: 'impose', input_id: id})})).status);
        return r }""", asset)
    print("quota:", over)
    assert over[-1] == 402, over
    assert page.evaluate("async () => (await fetch('/api/logout', {method: 'POST'})).status") == 403
    assert not errors, errors
print("E2E OK")
