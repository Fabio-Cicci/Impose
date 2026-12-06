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
    page.fill("#impose [name=cols]", "3")
    page.fill("#impose [name=rows]", "7")
    start = time.time()
    expect(page.locator("#sheetinfo")).to_contain_text("10000 pagine", timeout=60_000)
    page.click("#impose button.primary")
    expect(page.locator("#iright .job").first).to_contain_text("impose · 10000 pag. · pronto", timeout=400_000)
    print(f"Impose 10000 pagine: {time.time() - start:.0f}s")
    with page.expect_download() as d:
        page.locator("#iright .job [data-save]").first.click()
    d.value.save_as(out / "imposto.pdf")
    # "Cambia" sceglie un altro PDF; la scelta sopravvive all'aggiornamento dell'elenco
    page.set_input_files("#up-impdf", str(out / "biglietto.pdf"))
    expect(page.locator("#pdfname")).to_contain_text("biglietto.pdf")
    expect(page.locator("#thumbs figure")).to_have_count(1)
    page.fill("#count", "3")
    page.click("[data-op=duplicate]")  # senza selezione: avviso
    page.fill("#range", "1")
    page.click("[data-op=duplicate]")
    expect(page.locator("#thumbs figure")).to_have_count(4, timeout=20_000)
    page.locator("#thumbs figure").nth(1).click()
    page.click("[data-op=delete]")
    expect(page.locator("#thumbs figure")).to_have_count(3, timeout=20_000)
    # miniature: trascina la prima pagina prima della terza
    page.drag_and_drop("#thumbs figure >> nth=0", "#thumbs figure >> nth=2", target_position={"x": 5, "y": 20})
    expect(page.locator("#ops li").last).to_contain_text("Sposta")
    page.fill("#impose [name=bleed]", "3")
    page.select_option("#impose [name=bleed_mode]", "mirror")
    page.fill("#impose [name=mark_offset]", "4")
    page.press("#impose [name=mark_offset]", "Tab")
    page.click("#fill")
    expect(page.locator("#sheetinfo")).to_contain_text("3 pagine", timeout=20_000)
    page.wait_for_timeout(1500)
    page.screenshot(path=str(out / "impose.png"))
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
    # recupero password: il link arriva nella casella (qui: trasporto file), poi si accede con la nuova
    page.context.clear_cookies()
    page.goto(os.environ["BASE_URL"] + "/")
    page.click("#forgot-link")
    page.fill("#forgotform [name=email]", "test@example.com")
    page.click("#forgotform button")
    expect(page.locator("#toast")).to_contain_text("riceverai")
    mails = list(Path(os.environ["MAIL_OUTBOX"]).glob("*.eml"))
    assert len(mails) == 1, mails
    token = re.search(r"#reset=([\w-]+)", message_from_bytes(mails[0].read_bytes(), policy=policy.default).get_content()).group(1)
    page.goto("about:blank")  # come un link da email: pagina nuova, non solo cambio di hash
    page.goto(f"{os.environ['BASE_URL']}/#reset={token}")
    page.fill("#resetform [name=password]", "nuova-password-123")
    page.click("#resetform button")
    page.fill("#auth [name=email]", "test@example.com")
    page.fill("#auth [name=password]", "nuova-password-123")
    page.click("#auth button")
    expect(page.locator("#quota")).to_contain_text("Tipografia Prova")
    assert not errors, errors
print("E2E OK")
