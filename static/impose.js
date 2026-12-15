// Vista "Impose e pagine": miniature a sinistra, foglio al centro, impostazioni a destra.
const imp = { ops: [], redo: [], log: [], base: null, lastPdf: null, selected: new Set(), start: 1, total: 0, side: 1, sides: 1, info: null, token: 0, thumbToken: 0,
  gapsX: null, gapsY: null, gapBase: "0", slotRot: {} }; // interspazi modificati dal foglio; rotazioni di un solo riquadro
const form = $("#impose");
const val = name => form.elements[name].value;
// le misure sono mostrate in mm o pollici secondo le preferenze, ma al motore arrivano sempre in mm
const LENGTH = new Set(["sheet_w", "sheet_h", "gap", "creep", "overlap", "margin", "bleed", "mark_length", "mark_offset",
  "trim_left", "trim_right", "trim_top", "trim_bottom", "shift_x", "shift_y", "resize_w", "resize_h",
  "stamp_x", "stamp_y", "mask_x", "mask_y", "mask_w", "mask_h", "overlay_x", "overlay_y"]);
const toMm = v => (prefs.units === "in" ? Number(v) * 25.4 : Number(v));
const fromMm = mm => String(prefs.units === "in" ? Math.round(mm / 25.4 * 1000) / 1000 : Math.round(mm * 100) / 100);
const unit = () => (prefs.units === "in" ? "in" : "mm");
const fmt = mm => (prefs.units === "in" ? (mm / 25.4).toFixed(2) : mm.toFixed(1));
const num = name => (Number(val(name)) || 0) * (LENGTH.has(name) && prefs.units === "in" ? 25.4 : 1);
for (const n of LENGTH) form.elements[n].step = "any";

// formati foglio (mm, in verticale) per le stampanti digitali; l'elenco dipende dalle preferenze
const PAPER = {
  eu: { A5: [148, 210], A4: [210, 297], A3: [297, 420], SRA4: [225, 320], SRA3: [320, 450], "13×19\"": [330.2, 482.6],
    "12×18\"": [304.8, 457.2], "35×50 cm": [350, 500] },
  us: { Letter: [215.9, 279.4], Legal: [215.9, 355.6], "Tabloid 11×17\"": [279.4, 431.8], "12×18\"": [304.8, 457.2], "13×19\"": [330.2, 482.6] },
};
const CUSTOM = "custom", AUTO = "auto"; // AUTO: il foglio ha le dimensioni del lavoro
const formats = () => PAPER[prefs.paper] || PAPER.eu;
function fillFormats() {
  form.elements.preset.replaceChildren(...Object.keys(formats()).map(k => h("option", { value: k }, k)),
    h("option", { value: CUSTOM }, t("F.to personalizzato")), h("option", { value: AUTO }, t("Formato del lavoro (automatico)")));
  syncPreset();
}
// dalle misure scritte risale al formato (e all'orientamento); se non ne esiste uno, "personalizzato"
function syncPreset() {
  if (val("preset") === AUTO) return modeFields();
  const w = num("sheet_w"), hh = num("sheet_h");
  let hit = null;
  for (const [k, [a, b]] of Object.entries(formats()))
    for (const [pw, ph, o] of [[a, b, "v"], [b, a, "o"]]) if (Math.abs(w - pw) < 1 && Math.abs(hh - ph) < 1) hit ||= [k, o];
  form.elements.preset.value = hit ? hit[0] : CUSTOM;
  if (hit) form.elements.orient.value = hit[1];
  modeFields();
}
function applyPreset() {
  const d = formats()[val("preset")];
  if (!d) return;
  const [a, b] = val("orient") === "o" ? [d[1], d[0]] : d;
  form.elements.sheet_w.value = fromMm(a); form.elements.sheet_h.value = fromMm(b);
}
form.elements.preset.onchange = () => { applyPreset(); modeFields(); changed(); };
form.elements.orient.onchange = () => { applyPreset(); changed(); };

function params() {
  const p = { ops: imp.ops };
  for (const n of ["mode", "bleed_mode", "resize_mode", "mark_color"]) p[n] = val(n);
  for (const n of ["sheet_w", "sheet_h", "cols", "rows", "gap", "signature", "creep", "overlap", "margin", "bleed",
    "mark_length", "mark_width", "mark_offset",
    "resize_w", "resize_h", "resize_pct"]) p[n] = num(n);
  for (const n of ["duplex", "marks", "fold_marks", "center", "resize_center", "legacy_pdf"]) p[n] = form.elements[n].checked;
  p.sheet_auto = val("preset") === AUTO;
  p.sheet_fixed = val("mode") === "none" && val("preset") !== AUTO;
  if (imp.gapsX) p.gaps_x = imp.gapsX;
  if (imp.gapsY) p.gaps_y = imp.gapsY;
  if (Object.keys(imp.slotRot).length) p.slot_rot = imp.slotRot;
  p.stamps = val("stamp_text") ? [{ text: val("stamp_text"), pages: val("stamp_pages"), x: num("stamp_x"), y: num("stamp_y"),
    size: num("stamp_size"), start: num("stamp_start"), pad: num("stamp_pad"), align: val("stamp_align"),
    font: val("stamp_font"), rotate: Number(val("stamp_rotate")) }] : [];
  p.masks = num("mask_w") && num("mask_h") ? [{ pages: val("mask_pages"), x: num("mask_x"), y: num("mask_y"), w: num("mask_w"), h: num("mask_h") }] : [];
  p.overlays = val("overlay_id") ? [{ input_id: val("overlay_id"), pages: val("overlay_pages"), x: num("overlay_x"), y: num("overlay_y"), scale: num("overlay_scale") || 1 }] : [];
  return p;
}
const request = extra => ({ input_id: val("input_id"), params: params(), ...extra });
// prova colore: solo per le anteprime, mai per il file generato
const proofSpec = () => $("#iproof").classList.contains("on")
  ? { mode: $("#proofmode").value, profile: $("#proofprofile").value, intent: $("#proofintent").value, channel: $("#proofchannel").value || "K", overprint: $("#proofop").checked }
  : { mode: "off" };
const previewRequest = extra => ({ ...request(extra), proof: proofSpec() });

// la scelta dell'utente sopravvive agli aggiornamenti dell'elenco file
function fillFiles(assets) {
  const files = assets.filter(a => a.kind === "pdf" || a.kind === "output");
  for (const [name, empty] of [["input_id", null], ["overlay_id", "Nessuna"], ["insert_id", null]]) {
    const s = form.elements[name] || $("#" + name), keep = s.value;
    s.replaceChildren(...(empty ? [h("option", { value: "" }, empty)] : []),
      ...files.map(a => h("option", { value: a.id }, a.name)));
    if (files.some(a => a.id === keep) || (empty && !keep)) s.value = keep;
  }
  const sel = form.elements.input_id;
  if (!sel.value && files.length) sel.value = files.find(a => a.kind === "pdf")?.id || files[0].id;
  $("#pdfname").textContent = sel.selectedOptions[0]?.textContent || t("nessun file");
  $("#pdfname").title = $("#pdfname").textContent;
  updateButtons();
  if (!imp.info && !$("#iview").hidden) changed();
}
// Salva e Chiudi restano grigi finché non c'è un lavoro aperto
function updateButtons() {
  const open = !!(state.pdf || state.jobIds.length || form.elements.input_id.value);
  for (const id of ["#saveproject", "#closejob"]) $(id).disabled = !open;
}
// "Cambia": carica un altro PDF e lo sceglie per l'impose, senza menu con l'elenco dei file
async function usePdf(a) {
  await loadAssets();
  form.elements.input_id.value = a.id;
  Object.assign(imp, { ops: [], selected: new Set(), start: 1, side: 1 });
  fillFiles(known); changed();
}
$("#up-impdf").onchange = async e => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  if (isProject(file)) return openProjectFile(file);
  const f = new FormData();
  f.append("file", file);
  try { await usePdf(await uploadPdf(f)); } catch (err) { toast(err); }
};
// ---- strumenti sul file: monitor pagine, dimensioni pagine, annulla booklet, dividi
const dlgField = (d, n) => d.querySelector(`[name=${n}]`);
const needPdf = () => val("input_id") || (toast(t("Scegli un PDF")), false);
const pageInfo = () => api("pages/info", { input_id: val("input_id") });

const chip = (text, cls, click) => {
  const c = h(click ? "button" : "span", { className: `chip ${cls}`, type: click ? "button" : undefined, title: click ? t("Sostituisci…") : undefined }, text);
  if (click) c.onclick = click;
  return c;
};
// sostituzione di tinte piatte e font dal monitor: aggiunge un'operazione alla cronologia
const fixdlg = $("#fixdlg");
let fixing = null;
function openFix(kind, name, cmyk) {
  fixing = { kind, name };
  $("#fixtitle").textContent = `${kind === "spot" ? t("Tinta piatta") : t("Font")}: ${name}`;
  for (const d of fixdlg.querySelectorAll("[data-fix]")) d.hidden = d.dataset.fix !== kind;
  dlgField(fixdlg, "pages").value = "";
  if (kind === "spot") {
    dlgField(fixdlg, "fixname").value = "";
    fixdlg.querySelector("[name=fixkind][value=spot]").checked = true;
    const c = cmyk || [0, 0, 0, 100];
    for (const [i, n] of ["fc", "fm", "fy", "fk"].entries()) dlgField(fixdlg, n).value = c[i];
    $("#fixhint").textContent = cmyk ? t("Valori precompilati dal file (tinta al 100%)") : t("Il file non indica un CMYK equivalente: scrivilo tu");
  } else {
    const sel = dlgField(fixdlg, "fixfont");
    sel.replaceChildren(...state.me.fonts.map(f => h("option", { value: f }, f)));
    sel.value = state.me.fonts.includes("Arimo-Regular") ? "Arimo-Regular" : state.me.fonts[0];
  }
  fixdlg.showModal();
}
$("#fixcancel").onclick = () => fixdlg.close();
$("#fixok").onclick = e => {
  e.preventDefault();
  const pages = dlgField(fixdlg, "pages").value.trim();
  const o = { op: fixing.kind, pages, from_name: fixing.name, at: 1, count: 1 };
  if (fixing.kind === "font") o.to_name = dlgField(fixdlg, "fixfont").value;
  else {
    o.to_kind = fixdlg.querySelector("[name=fixkind]:checked").value;
    const c = ["fc", "fm", "fy", "fk"].map(n => Number(dlgField(fixdlg, n).value));
    if (c.some(v => !(v >= 0 && v <= 100))) return toast(t("Valori CMYK da 0 a 100"));
    o.cmyk = c;
    if (o.to_kind === "spot") {
      o.to_name = dlgField(fixdlg, "fixname").value.trim();
      if (!o.to_name) return toast(t("Scrivi il nome della nuova tinta"));
    }
  }
  push(o);
  fixdlg.close(); mondlg.close();
  changed();
};
// pagine citate in un elenco tipo "1-3,5,ultima"
const inPages = (spec, n, total) => !spec?.trim() || spec.split(",").some(part => {
  const [a, b = a] = part.trim().toLowerCase().split("-").map(x => (x === "ultima" || x === "last" ? total : Number(x)));
  return n >= a && n <= b;
});
const mondlg = $("#mondlg");
$("#monopen").onclick = async () => {
  if (!needPdf()) return;
  const r = await pageInfo(), first = r.rows[0], d = v => fmt(v);
  $("#monsum").textContent = r.mixed
    ? `${t("Attenzione")}: ${r.formats.length} ${t("formati diversi")} (${r.formats.slice(0, 6).map(([w, hh]) => `${d(w)}×${d(hh)}`).join(", ")}${r.formats.length > 6 ? "…" : ""}) · ${r.total} ${t("pagine")}`
    : `${t("Tutte le pagine hanno lo stesso formato")}: ${d(first.w)}×${d(first.h)} ${unit()} · ${r.total} ${t("pagine")}`;
  const swapped = (n, f) => imp.ops.findLast(o => o.op === "font" && o.from_name === f && inPages(o.pages, n, r.total));
  const missing = new Set(r.rows.flatMap(x => x.fonts.filter(f => !f.embedded && !swapped(x.n, f.name)).map(f => f.name)));
  if (missing.size) $("#monsum").append(h("br"), h("span", { className: "mon-bad" }, `${t("Font non incorporati")}: ${[...missing].slice(0, 8).join(", ")}${missing.size > 8 ? "…" : ""}`));
  const sub = [...new Set(r.rows.flatMap(x => x.fonts.map(f => swapped(x.n, f.name)).filter(Boolean)))];
  if (sub.length) $("#monsum").append(h("br"), h("span", { className: "mon-swap" }, `${t("Font sostituiti")}: ${sub.map(o => `${o.from_name} → ${o.to_name}`).join(", ")}`));
  for (const x of r.prepress || []) $("#monsum").append(h("br"), h("span", { className: x.level === "warn" ? "mon-bad" : "" }, t(x.text.split(": ")[0]) + (x.text.includes(": ") ? ": " + x.text.split(": ").slice(1).join(": ") : "")));
  for (const b of r.boxes || []) $("#monsum").append(h("br"), h("span", { className: "mon-bad" }, `${t(b.issue)}: ${b.count} ${t("pagine")} (${b.pages.join(", ")}${b.count > b.pages.length ? "…" : ""})`));
  if (r.repaired) $("#monsum").append(h("br"), h("span", { className: "mon-bad" }, t("File danneggiato: struttura ricostruita in apertura, controlla il risultato")));
  if (r.intents?.length) $("#monsum").append(h("br"), h("span", {}, `${t("Profili incorporati")}: ${r.intents.join(", ")}`));
  const head = h("tr", {}, ...["Pag.", "Rifilo", "Pagina intera", "Abbondanza (sx · alto · dx · basso)", "Box", "Rot.", "CMYK", "RGB", "Font", "Tinte piatte", "Profili colore"].map(x => h("th", {}, t(x))));
  const rows = r.rows.map(x => h("tr", { className: x.w !== first.w || x.h !== first.h ? "warn" : "" },
    h("td", {}, String(x.n)), h("td", {}, `${d(x.w)} × ${d(x.h)}`), h("td", {}, `${d(x.page[0])} × ${d(x.page[1])}`),
    h("td", {}, x.bleed.map(d).join(" · ")), h("td", {}, [x.trimbox && "TrimBox", x.bleedbox && "BleedBox"].filter(Boolean).join(" ") || "—"),
    h("td", {}, x.rotate ? `${x.rotate}°` : "—"),
    h("td", {}, x.cmyk ? chip("CMYK", "cmyk") : "—"), h("td", {}, x.rgb ? chip("RGB", "rgb") : "—"),
    h("td", {}, ...(x.fonts.length ? x.fonts.map(f => {
      const sw = swapped(x.n, f.name);
      if (sw) return chip(`${f.name} → ${sw.to_name} · ${t("sostituito")}`, "swap", () => openFix("font", f.name));
      return chip(f.embedded ? f.name : `${f.name} · ${t("non incorporato")}`, f.embedded ? "" : "bad", () => openFix("font", f.name));
    }) : ["—"])),
    h("td", {}, ...(x.spots.length ? x.spots.map(n => chip(n, "spot", () => openFix("spot", n, x.spot_cmyk?.[n]))) : ["—"])),
    h("td", {}, ...(x.profiles.length ? x.profiles.map(n => chip(n, "")) : ["—"]))));
  $("#montable").replaceChildren(h("table", {}, h("thead", {}, head), h("tbody", {}, ...rows)),
    ...(r.total > r.shown ? [h("p", { className: "hint" }, `${t("Mostrate le prime")} ${r.shown} ${t("pagine")}`)] : []));
  mondlg.showModal();
};
$("#bleedread").onclick = async () => {
  if (!needPdf()) return;
  const rows = (await pageInfo()).rows, b = rows[0]?.bleed || [0];
  if (!rows.some(x => x.bleedbox || x.trimbox)) return toast(t("Nel PDF non c'è un'abbondanza definita"));
  form.elements.bleed.value = fromMm(Math.max(...b)); form.elements.bleed_mode.value = "existing";
  changed();
};
$("#monclose").onclick = () => mondlg.close();

const sizedlg = $("#sizedlg");
function sizeOptions() {
  dlgField(sizedlg, "size").replaceChildren(h("option", { value: "first" }, t("Come la prima pagina")), h("option", { value: "largest" }, t("Come la pagina più grande")),
    ...Object.keys(formats()).map(k => h("option", { value: k }, k)), h("option", { value: CUSTOM }, t("F.to personalizzato")));
}
const sizeSync = () => {
  for (const el of sizedlg.querySelectorAll("[data-custom]")) el.hidden = dlgField(sizedlg, "size").value !== CUSTOM;
  for (const el of sizedlg.querySelectorAll("[data-scale]")) el.hidden = dlgField(sizedlg, "smode").value !== el.dataset.scale;
};
dlgField(sizedlg, "size").onchange = sizeSync;
dlgField(sizedlg, "smode").onchange = sizeSync;
$("#sizeopen").onclick = () => {
  if (!needPdf()) return;
  sizeOptions(); dlgField(sizedlg, "smode").value = val("resize_mode") === "none" ? "fit" : val("resize_mode");
  dlgField(sizedlg, "spct").value = val("resize_pct"); dlgField(sizedlg, "scenter").checked = form.elements.resize_center.checked;
  dlgField(sizedlg, "sw").value = fromMm(210); dlgField(sizedlg, "sh").value = fromMm(297);
  sizeSync(); sizedlg.showModal();
};
$("#sizecancel").onclick = () => sizedlg.close();
$("#sizereset").onclick = () => { form.elements.resize_w.value = "0"; form.elements.resize_h.value = "0"; form.elements.resize_mode.value = "none"; sizedlg.close(); modeFields(); changed(); };
$("#sizeok").onclick = async () => {
  const k = dlgField(sizedlg, "size").value;
  let w, hh;
  if (k === "first" || k === "largest") {
    const rows = (await pageInfo()).rows;
    const pick = k === "first" ? rows[0] : rows.reduce((a, b) => (b.w * b.h > a.w * a.h ? b : a));
    [w, hh] = [pick.w, pick.h];
  } else if (k === CUSTOM) [w, hh] = [toMm(dlgField(sizedlg, "sw").value), toMm(dlgField(sizedlg, "sh").value)];
  else [w, hh] = formats()[k];
  if (!(w > 0 && hh > 0)) return toast(t("Misure non valide"));
  form.elements.resize_w.value = fromMm(w); form.elements.resize_h.value = fromMm(hh);
  form.elements.resize_mode.value = dlgField(sizedlg, "smode").value;
  form.elements.resize_pct.value = Number(dlgField(sizedlg, "spct").value) > 0 ? dlgField(sizedlg, "spct").value : "100";
  form.elements.resize_center.checked = dlgField(sizedlg, "scenter").checked;
  sizedlg.close(); syncPreset(); changed();
};

const bookdlg = $("#bookdlg");
let bookDetect = null;
const bookSync = () => { bookdlg.querySelector("[data-sig]").hidden = dlgField(bookdlg, "kind").value !== "perfect"; };
dlgField(bookdlg, "kind").onchange = bookSync;
$("#bookopen").onclick = async () => {
  if (!needPdf()) return;
  bookDetect = await api("booklet/detect", { input_id: val("input_id") });
  const KIND = { saddle: t("punto metallico"), perfect: t("brossura"), sequence: t("facciate in ordine di lettura") };
  $("#bookinfo").textContent = !bookDetect.spreads
    ? t("Il file non sembra imposto: le pagine non sono facciate doppie. Puoi comunque scegliere uno schema.")
    : `${t("Riconosciuto")}: ${KIND[bookDetect.kind]}${bookDetect.signature ? ` (${bookDetect.signature} ${t("pagine")})` : ""} · ${bookDetect.pages} ${t("facciate")} · ${t("affidabilità")} ${t(bookDetect.confidence)}`
      + (bookDetect.confidence === "bassa" ? ` — ${t("controlla il risultato")}` : "");
  dlgField(bookdlg, "kind").value = bookDetect.spreads ? "auto" : "saddle";
  dlgField(bookdlg, "margin").value = "0";
  bookSync(); bookdlg.showModal();
};
$("#bookcancel").onclick = () => bookdlg.close();
$("#bookok").onclick = async () => {
  let kind = dlgField(bookdlg, "kind").value, signature = Number(dlgField(bookdlg, "signature").value) || 0;
  if (kind === "auto") { kind = bookDetect.kind; signature = bookDetect.signature; }
  try {
    const a = await api("booklet/undo", { input_id: val("input_id"), kind, signature, margin: toMm(dlgField(bookdlg, "margin").value) || 0 });
    bookdlg.close(); await usePdf(a);
    toast(`${t("Pagine singole create")}: ${a.meta.pages.length ? a.meta.pages.length : ""}`.replace(/: $/, ""));
  } catch { /* messaggio già mostrato da api() */ }
};

const splitdlg = $("#splitdlg");
$("#splitopen").onclick = () => { if (needPdf()) splitdlg.showModal(); };
$("#splitcancel").onclick = () => splitdlg.close();
$("#splitok").onclick = async () => {
  try {
    const r = await api("split", { input_id: val("input_id"), every: Number(dlgField(splitdlg, "every").value) || 0, ranges: dlgField(splitdlg, "ranges").value });
    splitdlg.close();
    const ids = r.parts.map(p => p.id), dk = window.pywebview?.api;
    if (dk) {
      const s = await dk.save_split(ids);
      if (s.error) toast(s.error); else if (s.saved) toast(`${s.count} ${t("file salvati in")} ${s.saved}`);
    } else for (const id of ids) { h("a", { href: `/api/assets/${id}/download`, download: "" }).click(); await new Promise(res => setTimeout(res, 400)); }
  } catch { /* messaggio già mostrato da api() */ }
};

// unisci 2 pagine: le pagine scelte diventano pagine doppie; il nuovo file sostituisce quello di lavoro
const joindlg = $("#joindlg");
$("#joinopen").onclick = () => { if (needPdf()) joindlg.showModal(); };
$("#joincancel").onclick = () => joindlg.close();
$("#joinok").onclick = async () => {
  try {
    const a = await api("pages/join", { input_id: val("input_id"), direction: dlgField(joindlg, "dir").value, pages: dlgField(joindlg, "pages").value.trim() });
    joindlg.close(); await usePdf(a);
  } catch { /* messaggio già mostrato da api() */ }
};
// dividi pagine: ogni pagina diventa due; il nuovo file sostituisce quello di lavoro
const halvedlg = $("#halvedlg");
$("#halveopen").onclick = () => { if (needPdf()) halvedlg.showModal(); };
$("#halvecancel").onclick = () => halvedlg.close();
$("#halveok").onclick = async () => {
  try {
    const a = await api("pages/halve", { input_id: val("input_id"), direction: dlgField(halvedlg, "direction").value, pages: dlgField(halvedlg, "pages").value.trim(),
      margin: toMm(dlgField(halvedlg, "margin").value) || 0 });
    const before = { id: val("input_id"), ops: [...imp.ops] }, d = halvedlg;
    halvedlg.close(); await usePdf(a);
    // la divisione entra nella cronologia: cancellarla riporta il lavoro al file e alle operazioni di prima
    imp.redo = [];
    imp.log.push({ file: { from: before.id, to: a.id, opsBefore: before.ops,
      text: `${t("Dividi pagine")} · ${dlgField(d, "direction").value === "vertical" ? t("verticale") : t("orizzontale")} · ${dlgField(d, "pages").value.trim() || t("tutte")}` } });
    listOps();
  } catch { /* messaggio già mostrato da api() */ }
};
// la spunta dei segni di taglio non apre/chiude la sezione: i valori si vedono solo con la freccia
document.addEventListener("click", e => {
  if (!e.target.closest("summary label.flag")) return;
  const d = e.target.closest("details"), was = d.open;
  setTimeout(() => { d.open = was; });
});
// scorrimento (creep): tre carte di riferimento modificabili, salvate nelle Preferenze
const CREEP_FACTORY = { light: { gsm: 80, bulk: 1.1, thick: 0.088 }, heavy: { gsm: 170, bulk: 1.1, thick: 0.187 }, custom: { gsm: 115, bulk: 1.1, thick: 0.127 } };
const creepVals = () => (prefs.creep_vals ||= structuredClone(CREEP_FACTORY));
const creepdlg = $("#creepdlg");
const cf = (k, n) => creepdlg.querySelector(`[data-k=${k}][name=${n}]`);
function syncCreep() { form.elements.creep.value = fromMm(creepVals()[val("creep_kind")]?.thick || 0); }
function creepFill() {
  for (const k of Object.keys(CREEP_FACTORY)) {
    const v = creepVals()[k];
    cf(k, "gsm").value = v.gsm; cf(k, "bulk").value = v.bulk; cf(k, "thick").value = fromMm(v.thick);
  }
  creepSum();
}
function creepSum() {
  const mm = creepVals()[val("creep_kind")]?.thick || 0;
  const per = val("mode") === "perfect" ? num("signature") : imp.total;
  const sheets = Math.ceil(per / 4), total = mm * Math.max(0, sheets - 1);
  $("#creepsum").textContent = `${t("Creep per foglio")}: ${fmt(mm)} ${unit()} · ${sheets} ${t("fogli")} · ${t("scorrimento massimo")}: ${fmt(total)} ${unit()}`;
}
creepdlg.addEventListener("input", e => {
  const k = e.target.dataset.k; if (!k) return;
  const v = creepVals()[k], n = e.target.name, x = Number(e.target.value);
  if (n === "thick") v.thick = toMm(e.target.value) || 0;
  else {
    v[n] = x;
    if (v.gsm > 0 && v.bulk > 0) { v.thick = v.gsm * v.bulk / 1000; cf(k, "thick").value = fromMm(v.thick); }
  }
  syncCreep(); creepSum(); savePrefs(); changed();
});
const openCreep = () => { creepFill(); creepdlg.showModal(); };
$("#creepopen").onclick = openCreep;
$("#creepprefs").onclick = openCreep;
$("#creepreset").onclick = () => { prefs.creep_vals = structuredClone(CREEP_FACTORY); creepFill(); syncCreep(); savePrefs(); changed(); };
$("#creepok").onclick = () => creepdlg.close();
form.elements.creep_kind.addEventListener("change", () => syncCreep());

// nuovo lavoro: tutti i valori tornano a quelli di fabbrica (e all'abbondanza predefinita delle preferenze)
function resetImpose() {
  Object.assign(imp, { ops: [], redo: [], log: [], base: null, start: 1, total: 0, side: 1, sides: 1, info: null });
  imp.selected.clear();
  const pdf = form.elements.input_id.value;
  form.reset();
  form.elements.input_id.value = pdf; // il PDF si sceglie a parte
  if (prefs.units === "in") for (const n of LENGTH) { const el = form.elements[n]; if (el?.value !== "") el.value = fromMm(Number(el.value)); }
  fillFormats();
  if (val("mode") === "none") { form.elements.preset.value = AUTO; modeFields(); }
  if (typeof applyBleedDefault === "function") { form.elements.input_id.value = ""; applyBleedDefault(); form.elements.input_id.value = pdf; }
  for (const id of ["#range", "#rotpages", "#insert_pages", "#rule"]) $(id).value = "";
  $("#at").value = $("#count").value = 1; $("#rotscope").value = "all"; $("#rotpages").hidden = true;
  $("#dupscope").value = "sel"; $("#trimscope").value = "all"; $("#duppages").hidden = $("#trimpages").hidden = true; $("#dupcount").value = 1; $("#trimpages").value = "";
  zoom.z = 1; zoom.fit = true;
  $("#sheetbox").hidden = true; $("#slottip").hidden = true;
  $("#overlay").replaceChildren();
  for (const g of ["#thumbs", "#sortgrid", "#ops", "#warnings", "#sidegrid"]) $(g).replaceChildren();
  imp.defaults = null; // le impostazioni di partenza si rileggono dal modulo appena azzerato
  clearGaps(); modeFields();
}

// titoli delle sezioni evidenziati quando contengono un valore diverso da quello di partenza
function markSections() {
  const now = snap();
  imp.defaults ||= now;
  const differs = el => {
    if (!el.name || el.type === "button" || el.type === "file") return false;
    const base = el.name in imp.defaults ? imp.defaults[el.name] : el.type === "checkbox" ? el.defaultChecked : el.defaultValue;
    const cur = el.type === "checkbox" ? el.checked : el.value;
    return base !== cur && !(base === "" && cur === "0");
  };
  for (const d of document.querySelectorAll("#iright details, #ileft details:not(.hl)")) {
    let on = [...d.querySelectorAll("input, select, textarea")].some(differs);
    if (d.querySelector("#pbleed")) on = differs(form.elements.bleed);
    d.classList.toggle("has", on);
  }
}

let timer;
function changed(name) { if (name !== true) trackSettings(name); clearTimeout(timer); timer = setTimeout(update, 400); }
// ---- cronologia delle impostazioni: ogni modifica ai campi (e ai ritocchi sul foglio) è una voce annullabile
const snap = () => {
  const o = {};
  for (const e of form.elements) if (e.name && !/_id$|^(trim|shift)_/.test(e.name)) o[e.name] = e.type === "checkbox" ? e.checked : e.value;
  o._gapsX = JSON.stringify(imp.gapsX); o._gapsY = JSON.stringify(imp.gapsY); o._slotRot = JSON.stringify(imp.slotRot);
  return o;
};
const fieldLabel = n => {
  const el = form.elements[n];
  if (!el || !el.closest) return n.startsWith("_gaps") ? t("Interspazio") + " (" + t("foglio") + ")" : n === "_slotRot" ? t("Rotazione riquadro") : n;
  const lab = el.closest("label") || el.closest("summary")?.querySelector("label");
  const txt = lab ? [...lab.childNodes].filter(x => x.nodeType === 3).map(x => x.textContent).join("").trim() : "";
  return txt || el.getAttribute("aria-label") || el.title || n;
};
const shown = (n, v) => {
  const el = form.elements[n];
  if (typeof v === "boolean") return v ? t("sì") : t("no");
  if (el?.options) return [...el.options].find(o => o.value === v)?.textContent || v;
  if (n.startsWith("_")) return v === "null" || v === "{}" ? t("predefinito") : t("modificato");
  return v === "" ? "—" : v;
};
const diffKeys = (a, b) => Object.keys(b).filter(k => a[k] !== b[k]);
function trackSettings(name) {
  const now = snap(), pdf = val("input_id");
  if (!imp.base || imp.lastPdf !== pdf) { Object.assign(imp, { base: now, initial: now, lastPdf: pdf, log: [], redo: [] }); return null; }
  const keys = diffKeys(imp.base, now);
  if (!keys.length) return null;
  const k = keys.includes(name) ? name : keys[0];
  const text = `${fieldLabel(k)}: ${shown(k, imp.base[k])} → ${shown(k, now[k])}${keys.length > 1 ? ` (+${keys.length - 1})` : ""}`;
  const entry = { set: { from: imp.base, to: now, text } };
  imp.log.push(entry);
  imp.redo = [];
  imp.base = now;
  return entry;
}
function restoreSnap(sn, only) {
  for (const k of only || Object.keys(sn)) {
    if (k === "_gapsX") imp.gapsX = JSON.parse(sn[k]);
    else if (k === "_gapsY") imp.gapsY = JSON.parse(sn[k]);
    else if (k === "_slotRot") imp.slotRot = JSON.parse(sn[k]);
    else { const e = form.elements[k]; if (e) e.type === "checkbox" ? (e.checked = sn[k]) : (e.value = sn[k]); }
  }
  form.elements.gap.classList.toggle("overridden", gapsSet());
  syncPreset();
  imp.base = snap();
}
const gapsSet = () => !!(imp.gapsX || imp.gapsY);
function clearGaps() { imp.gapsX = imp.gapsY = null; imp.slotRot = {}; form.elements.gap.classList.remove("overridden"); }
async function onFormChange(e) {
  const name = e.target.name;
  if (name === "gap" && gapsSet()) { // gli interspazi del foglio verrebbero sovrascritti: chiede conferma
    if (!(await askYes("Sostituire gli interspazi modificati singolarmente con questo valore?"))) { e.target.value = imp.gapBase; return; }
    clearGaps();
  }
  if (["mode", "cols", "rows"].includes(name)) clearGaps();
  if (name === "mode") { form.elements.cols.value = 1; form.elements.rows.value = 1; } // cambiando modo si riparte da 1 × 1
  if (name === "mode") { // punto metallico: foglio orizzontale di default (due pagine affiancate); gli altri modi tornano in verticale
    form.elements.orient.value = e.target.value === "saddle" ? "o" : "v";
    applyPreset();
  }
  if (name === "mode" && e.target.value === "none") form.elements.preset.value = AUTO; // solo pagine: foglio = formato del lavoro, finché non si sceglie un formato
  if (["cols", "rows"].includes(e.target.name) && !(Number(e.target.value) >= 1)) e.target.value = 1; // mai 0 (cut & stack compreso)
  if (e.target.name === "input_id") Object.assign(imp, { ops: [], selected: new Set(), start: 1, side: 1 });
  if (e.target.name === "sheet_w" || e.target.name === "sheet_h") syncPreset();
  const entry = trackSettings(name); // subito: syncScale è asincrona e potrebbe mescolare due modifiche
  if (SCALE_DEPS.includes(name)) await syncScale(name);
  if (entry) entry.set.to = imp.base = snap();
  changed(true);
}
// scala: in percentuale larghezza e altezza seguono la percentuale; «adatta» e «riempi» usano lo spazio di ogni pagina sul foglio
const SCALE_DEPS = ["resize_mode", "resize_pct", "mode", "cols", "rows", "gap", "sheet_w", "sheet_h", "preset", "orient", "bleed", "marks", "mark_length", "mark_offset"];
async function syncScale(name) {
  const mode = val("resize_mode"), f = form.elements;
  if (!val("input_id")) return;
  if (mode === "percent") {
    const first = (await pageInfo()).rows[0], k = (Number(val("resize_pct")) || 100) / 100;
    f.resize_w.value = fromMm(first.w * k); f.resize_h.value = fromMm(first.h * k);
  } else if ((mode === "fit" || mode === "fill") && val("preset") !== AUTO && GRID_MODES.includes(val("mode"))) {
    const booklet = ["saddle", "perfect"].includes(val("mode")); // libretto: due pagine affiancate, senza interspazi
    const reach = Math.max(num("bleed"), f.marks.checked ? num("mark_offset") + num("mark_length") : 0);
    const cols = booklet ? 2 : Math.max(1, Number(val("cols")) || 1), rows = booklet ? 1 : Math.max(1, Number(val("rows")) || 1);
    const gx = booklet ? 0 : imp.gapsX ? imp.gapsX.reduce((a, b) => a + b, 0) : (cols - 1) * num("gap");
    const gy = booklet ? 0 : imp.gapsY ? imp.gapsY.reduce((a, b) => a + b, 0) : (rows - 1) * num("gap");
    const w = (num("sheet_w") - 2 * reach - gx) / cols, hh = (num("sheet_h") - 2 * reach - gy) / rows;
    if (w > 0 && hh > 0) { f.resize_w.value = fromMm(w); f.resize_h.value = fromMm(hh); }
  } else if (mode === "none" && name === "resize_mode") { f.resize_w.value = 0; f.resize_h.value = 0; } // non scalare: torna alle misure originali
}
const GRID_MODES = ["nup", "cut_stack", "step_repeat", "saddle", "perfect"];
form.onchange = onFormChange;
// "Rifila e sposta" sta nella barra delle pagine ma fa parte dello stesso modulo
$("#ileft").addEventListener("change", e => { if (e.target.form === form) onFormChange(e); });

async function update() {
  listOps(); modeFields();
  if (!val("input_id") || $("#iview").hidden) return;
  await Promise.allSettled([thumbs(), sheet(), sideStrip(true)]);
}
// striscia delle facciate imposte: 24 alla volta, clic = apre la facciata
const strip = { start: 1, token: 0, total: 0 };
async function sideStrip(force) {
  const want = Math.floor((imp.side - 1) / 24) * 24 + 1;
  if (!force && want === strip.start && $("#sidegrid").children.length) return paintStrip();
  strip.start = want;
  const token = ++strip.token;
  try {
    const r = await api("impose/sides", previewRequest({ start: want }));
    if (token !== strip.token) return;
    Object.assign(strip, { total: r.total, start: r.start });
    const nav = (txt, to) => h("button", { type: "button", className: "icon", onclick: () => go(to) }, txt);
    $("#sidegrid").replaceChildren(
      ...(r.start > 1 ? [nav("‹", r.start - 1)] : []),
      ...r.thumbs.map((png, k) => {
        const n = r.start + k;
        const f = h("figure", { title: `${t("Facciata")} ${n}` }, h("img", { src: "data:image/png;base64," + png }), h("figcaption", {}, String(n)));
        f.dataset.side = n;
        f.onclick = () => showFit(n);
        return f;
      }),
      ...(r.start + r.thumbs.length <= r.total ? [nav("›", r.start + r.thumbs.length)] : []));
    paintStrip();
  } catch { if (token === strip.token) $("#sidegrid").replaceChildren(); }
}
function paintStrip() {
  for (const f of $("#sidegrid").children) f.classList?.toggle("on", Number(f.dataset.side) === imp.side);
  $("#sidegrid .on")?.scrollIntoView({ block: "nearest", inline: "nearest" });
}
// ---- finestra "Bianco e nero": si scelgono le pagine con il flag, poi si applica
const graydlg = $("#graydlg"), gray = { start: 1, total: 0, pick: new Set(), token: 0 };
const grayInfo = (n0, n1) => ($("#grayrange").textContent = `${n0}-${n1} ${t("di")} ${gray.total} · ${t("selezionate")}: ${gray.pick.size}`);
async function grayThumbs() {
  const token = ++gray.token;
  const r = await api("impose/thumbs", request({ start: gray.start }));
  if (token !== gray.token) return;
  Object.assign(gray, { total: r.total, start: r.start });
  const last = r.start + r.thumbs.length - 1;
  $("#graygrid").replaceChildren(...r.thumbs.map((png, k) => {
    const n = r.start + k;
    const f = h("figure", { className: gray.pick.has(n) ? "on" : "" }, h("img", { src: "data:image/png;base64," + png }), h("figcaption", {}, String(n)));
    const flag = h("button", { type: "button", className: "flagbox", title: t("Deseleziona"), "aria-label": t("Deseleziona") }, "✓");
    flag.onclick = e => { e.stopPropagation(); gray.pick.delete(n); f.classList.remove("on"); grayInfo(r.start, last); };
    f.onclick = () => { gray.pick.add(n); f.classList.add("on"); grayInfo(r.start, last); };
    f.append(flag);
    return f;
  }));
  grayInfo(r.start, last);
}
$("#grayopen").onclick = () => { if (!needPdf()) return; gray.pick.clear(); gray.start = 1; graydlg.showModal(); grayThumbs(); };
$("#grayprev").onclick = () => { gray.start = Math.max(1, gray.start - 24); grayThumbs(); };
$("#graynext").onclick = () => { if (gray.start + 24 <= gray.total) { gray.start += 24; grayThumbs(); } };
$("#grayall").onclick = () => { for (let n = 1; n <= gray.total; n++) gray.pick.add(n); grayThumbs(); };
$("#graynone").onclick = () => { gray.pick.clear(); grayThumbs(); };
$("#graycancel").onclick = () => graydlg.close();
$("#grayok").onclick = e => {
  e.preventDefault();
  if (!gray.pick.size) return toast(t("Seleziona le pagine"));
  push({ op: "gray", pages: ranges(gray.pick), at: 1, count: 1 });
  graydlg.close(); imp.selected.clear(); changed();
};
const GRIDS = ["#thumbs", "#sortgrid"]; // pannello laterale e finestra "Ordina pagine"
function tile(png, n) {
  const d = h("figure", { className: imp.selected.has(n) ? "on" : "" },
    h("img", { src: "data:image/png;base64," + png }), h("figcaption", {}, String(n)));
  // trascinamento: sposta la pagina prima o dopo quella di destinazione (metà sinistra/destra)
  d.draggable = true;
  d.ondragstart = e => e.dataTransfer.setData("text/plain", String(n));
  d.ondragover = e => {
    e.preventDefault();
    const r = d.getBoundingClientRect();
    d.dataset.side = e.clientX > r.left + r.width / 2 ? "after" : "before";
  };
  d.ondragleave = () => delete d.dataset.side;
  d.ondrop = e => {
    e.preventDefault();
    const from = Number(e.dataTransfer.getData("text/plain")), side = d.dataset.side;
    delete d.dataset.side;
    const at = n + (side === "after" ? 1 : 0);
    if (!from || at === from || at === from + 1) return; // stessa posizione
    push({ op: "move", pages: String(from), at, count: 1 });
    imp.selected.clear(); changed();
  };
  d.onclick = e => {
    if (e.shiftKey && imp.last) for (let i = Math.min(n, imp.last); i <= Math.max(n, imp.last); i++) imp.selected.add(i);
    else imp.selected.has(n) ? imp.selected.delete(n) : imp.selected.add(n);
    imp.last = n;
    paintSelection();
  };
  return d;
}
function paintSelection() {
  for (const g of GRIDS) for (const c of $(g).children) c.classList.toggle("on", imp.selected.has(Number(c.querySelector("figcaption").textContent)));
  $("#range").value = ranges(imp.selected);
  $("#sortrange").textContent = `${imp.start}-${imp.start + $("#thumbs").children.length - 1} di ${imp.total} · selezionate: ${imp.selected.size}`;
}
async function thumbs() {
  const token = ++imp.thumbToken;
  const r = await api("impose/thumbs", previewRequest({ start: imp.start }));
  if (token !== imp.thumbToken) return;
  Object.assign(imp, { total: r.total, start: r.start });
  for (const g of GRIDS) $(g).replaceChildren(...r.thumbs.map((png, k) => tile(png, r.start + k)));
  $("#thumbinfo").textContent = `${r.start}-${r.start + r.thumbs.length - 1} ${t("di")} ${r.total}`;
  paintSelection();
}
async function sheet() {
  const token = ++imp.token;
  $("#sheetinfo").textContent = t("Aggiorno…");
  try {
    const r = await api("impose/preview", previewRequest({ side: imp.side, zoom: previewZoom() }));
    if (token !== imp.token) return;
    Object.assign(imp, { side: r.side, sides: r.sides, info: r });
    $("#sheet").src = "data:image/png;base64," + r.png;
    showSheet();
    const face = r.duplex ? `${t("foglio")} ${Math.ceil(r.side / 2)} ${r.side % 2 ? t("fronte") : t("retro")}` : `${t("foglio")} ${r.side}`;
    const [sw, sh] = r.geo?.sheet || [];
    $("#sheetinfo").textContent = `${t("Facciata")} ${r.side}/${r.sides} · ${face} · ${r.pages} ${t("pagine")} ${fmt(r.w)}×${fmt(r.h)} ${unit()}` +
      ((val("preset") === AUTO || val("mode") === "none") && sw ? ` · ${t("foglio")} ${fmt(sw)}×${fmt(sh)} ${unit()}` : "");
    drawOverlay();
    $("#warnings").textContent = r.warnings.join("\n");
  } catch (e) {
    if (token !== imp.token) return;
    imp.info = null; $("#sheetbox").hidden = true; $("#sheetinfo").textContent = ""; $("#warnings").textContent = e.message;
  }
}
function modeFields() {
  syncBleed();
  markSections();
  for (const b of form.querySelectorAll("[data-align]")) b.setAttribute("aria-pressed", String(b.dataset.align === val("stamp_align")));
  for (const el of form.querySelectorAll("[data-scale]")) el.hidden = val("resize_mode") !== el.dataset.scale;
  const custom = val("preset") === CUSTOM, auto = val("preset") === AUTO;
  for (const el of form.querySelectorAll("[data-modes]")) {
    el.hidden = !el.dataset.modes.split(" ").includes(val("mode")) || ("custom" in el.dataset && !custom) || ("nocustom" in el.dataset && (custom || auto));
  }
}

function ranges(set) {
  const out = [];
  for (const n of [...set].sort((a, b) => a - b)) {
    const last = out.at(-1);
    if (last && n === last[1] + 1) last[1] = n; else out.push([n, n]);
  }
  return out.map(([a, b]) => (a === b ? a : `${a}-${b}`)).join(",");
}
const NAMES = { delete: "Elimina", keep: "Estrai", reverse: "Inverti sequenza pagine", rotate: "Ruota", insert_blank: "Pagine bianche",
  insert: "Inserisci file", duplicate: "Duplica", move: "Sposta", shuffle: "Riordina", interleave: "Fondi fronti/retri", trim: "Rifila e sposta", gray: "Bianco e nero", spot: "Tinta piatta", font: "Font" };
function describe(o) {
  const d = o.op === "interleave" ? (o.reverse ? t("retri al contrario") : "") : o.op === "shuffle" ? o.rule : ["insert_blank", "insert"].includes(o.op) ? `${t("in posizione")} ${o.at}`
    : o.op === "rotate" ? `${o.angle}° ${o.pages || t("tutte")}`
    : o.op === "duplicate" ? `${o.pages} ×${o.count} ${o.collate === false ? t("non fascicolato") : t("fascicolato")}`
    : o.op === "spot" ? `${o.from_name} → ${o.to_kind === "cmyk" ? "CMYK " + o.cmyk.join("/") : o.to_name} · ${o.pages || t("tutte")}`
    : o.op === "font" ? `${o.from_name} → ${o.to_name} · ${o.pages || t("tutte")}`
    : o.op === "trim" ? `${o.pages || t("tutte")}` : o.op === "move" ? `${o.pages} → ${t("prima di")} ${o.at}` : o.pages || t("tutte");
  return `${t(NAMES[o.op])} ${d}`;
}
// cronologia: ogni attività si rimuove (×); un clic su una voce riporta il lavoro a quel punto (le successive restano ripristinabili)
function syncLog() {
  imp.log = (imp.log || []).filter(e => !e.op || imp.ops.includes(e.op));
  for (const o of imp.ops) if (!imp.log.some(e => e.op === o)) imp.log.push({ op: o });
}
function undoEntry(e) {
  if (e.file) { form.elements.input_id.value = e.file.from; imp.ops = [...e.file.opsBefore]; imp.start = 1; imp.side = 1; }
  else if (e.op) { const k = imp.ops.indexOf(e.op); if (k >= 0) imp.ops.splice(k, 1); } else restoreSnap(e.set.from);
}
function listOps() {
  syncLog();
  const done = imp.log.map((e, i) => {
    const del = h("button", { type: "button", title: t("Rimuovi"), className: "icon" }, "×");
    del.onclick = async ev => {
      ev.stopPropagation();
      if (e.file) { // le attività successive riguardano le pagine nuove: tornano indietro con la divisione
        const later = imp.log.length - i - 1;
        if (later && !(await askYes(t("Annullando la divisione si perdono anche le attività successive. Continuare?")))) return;
        while (imp.log.length > i + 1) undoEntry(imp.log.pop());
        undoEntry(imp.log.pop()); imp.redo = []; imp.selected.clear(); changed(); return;
      }
      if (e.op) { const k = imp.ops.indexOf(e.op); if (k >= 0) imp.ops.splice(k, 1); }
      else { const cur = snap(), keys = diffKeys(e.set.from, e.set.to).filter(k => cur[k] === e.set.to[k]); restoreSnap(e.set.from, keys); }
      imp.log.splice(i, 1); imp.selected.clear(); changed();
    };
    const li = h("li", { title: t("Torna a questo punto"), className: e.set ? "set" : "" }, h("span", {}, e.file ? e.file.text : e.op ? describe(e.op) : e.set.text), del);
    li.onclick = () => { while (imp.log.length > i + 1) { const x = imp.log.pop(); undoEntry(x); imp.redo.push(x); } imp.selected.clear(); changed(); };
    return li;
  });
  const future = [...imp.redo].reverse().map((e, k) => {
    const li = h("li", { className: "future", title: t("Ripristina fino a qui") }, h("span", {}, e.file ? e.file.text : e.op ? describe(e.op) : e.set.text));
    li.onclick = () => { for (let n = 0; n <= k; n++) redoEntry(imp.redo.pop()); imp.selected.clear(); changed(); };
    return li;
  });
  $("#ops").replaceChildren(...done, ...future);
  $("#nohist").hidden = done.length + future.length > 0;
  $("#opcount").textContent = imp.log.length ? `(${imp.log.length})` : "";
  $("#undo").disabled = !imp.log.length; $("#redo").disabled = !imp.redo.length; $("#clearops").disabled = !imp.log.length;
}
$("#histtoggle").onclick = () => $("#history").classList.toggle("full");
function redoEntry(e) {
  if (e.file) { form.elements.input_id.value = e.file.to; imp.ops = []; imp.start = 1; imp.side = 1; }
  else if (e.op) imp.ops.push(e.op); else restoreSnap(e.set.to);
  imp.log.push(e);
}
for (const b of document.querySelectorAll("[data-op]")) {
  b.onclick = async () => {
    if (!val("input_id")) return toast(t("Scegli un PDF"));
    const op = b.dataset.op, pages = $("#range").value.trim();
    let at = Number($("#at").value) || 1;
    if (["delete", "keep", "duplicate", "move"].includes(op) && !pages) return toast(t("Seleziona le pagine"));
    if (op === "move") {
      const v = await ask(t("Sposta prima della pagina:"), String(at), { type: "number" });
      if (!v) return;
      at = Math.max(1, Math.floor(Number(v)) || 1);
    }
    const o = { op, pages, at, count: Number($("#count").value) || 1 };
    if (op === "insert_blank") o.pages = "";
    if (op === "rotate") {
      o.angle = Number($("#angle").value);
      const scope = $("#rotscope").value;
      o.pages = scope === "all" ? "" : scope === "sel" ? pages : $("#rotpages").value.trim();
      if (scope !== "all" && !o.pages) return toast(t(scope === "sel" ? "Seleziona le pagine da ruotare" : "Scrivi le pagine da ruotare"));
    }
    if (op === "insert") Object.assign(o, { input_id: $("#insert_id").value, pages: $("#insert_pages").value });
    if (op === "interleave") {
      o.reverse = $("#revback").checked; o.pages = "";
      if (b.hasAttribute("data-file")) { o.input_id = $("#insert_id").value; if (!o.input_id || o.input_id === val("input_id")) return toast(t("Scegli il file dei retri nel menu sopra")); }
    }
    if (op === "shuffle") { o.rule = $("#rule").value; o.pages = ""; if (!o.rule) return toast("Scrivi la regola, es. 4 1 2 3"); }
    push(o);
    imp.selected.clear(); $("#range").value = "";
    changed();
  };
}
// duplica pagine: copie (fascicolate o no) delle pagine scelte
$("#dupbox summary").addEventListener("click", e => { if (e.target.closest("input")) e.preventDefault(); });
$("#dupbtn").onclick = () => {
  if (!val("input_id")) return toast(t("Scegli un PDF"));
  const scope = $("#dupscope").value, pages = scopePages(scope, $("#duppages"));
  if (scope !== "all" && !pages) return toast(t(scope === "sel" ? "Seleziona le pagine" : "Scrivi le pagine"));
  push({ op: "duplicate", pages, count: Math.max(1, Number($("#dupcount").value) || 1), collate: document.querySelector("[name=dupmode]:checked").value === "collate" });
  imp.selected.clear(); $("#range").value = ""; $("#duppages").value = ""; changed();
};
// "Tutte · Selezione · Pagine": come in "Ruota pagine"; il campo di testo compare solo con «Pagine»
function scopePages(scope, input) { return scope === "all" ? "" : scope === "sel" ? $("#range").value.trim() : input.value.trim(); }
for (const [sel, inp] of [["#dupscope", "#duppages"], ["#trimscope", "#trimpages"]]) $(sel).onchange = () => { $(inp).hidden = $(sel).value !== "pages"; };
// rifila e sposta: vale solo per le pagine scelte; Applica aggiunge l'operazione e azzera i campi
const TRIM = ["trim_left", "trim_right", "trim_top", "trim_bottom", "shift_x", "shift_y"];
$("#trimapply").onclick = () => {
  if (!val("input_id")) return toast(t("Scegli un PDF"));
  const scope = $("#trimscope").value, o = { op: "trim", pages: scopePages(scope, $("#trimpages")) };
  if (scope !== "all" && !o.pages) return toast(t(scope === "sel" ? "Seleziona le pagine" : "Scrivi le pagine"));
  for (const n of TRIM) o[n] = num(n);
  if (TRIM.every(n => !o[n])) return toast(t("Scrivi almeno un valore"));
  push(o);
  for (const n of TRIM) form.elements[n].value = "0";
  changed();
};
$("#rotscope").onchange = () => { $("#rotpages").hidden = $("#rotscope").value !== "pages"; };
function push(o) { imp.redo = []; imp.ops.push(o); imp.log.push({ op: o }); }
function undo() { syncLog(); const e = imp.log.pop(); if (e) { undoEntry(e); imp.redo.push(e); } imp.selected.clear(); changed(); }
function redo() { if (imp.redo.length) redoEntry(imp.redo.pop()); imp.selected.clear(); changed(); }
$("#undo").onclick = undo;
$("#redo").onclick = redo;
$("#clearops").onclick = async () => {
  if (!(await askYes(t("Cancellando la cronologia il lavoro torna alle condizioni iniziali: tutte le operazioni e le impostazioni modificate saranno annullate. Continuare?")))) return;
  const firstSplit = imp.log.find(e => e.file);
  if (firstSplit) form.elements.input_id.value = firstSplit.file.from; // anche il file torna quello di partenza
  imp.ops = firstSplit ? [...firstSplit.file.opsBefore] : []; imp.redo = []; imp.log = []; imp.selected.clear();
  if (imp.initial) restoreSnap(imp.initial); // anche le impostazioni tornano com'erano all'apertura
  changed();
};
$("#thumbprev").onclick = () => { imp.start = Math.max(1, imp.start - 24); thumbs(); };
$("#thumbnext").onclick = () => { if (imp.start + 24 <= imp.total) { imp.start += 24; thumbs(); } };
// Anteprima accesa: immagine del foglio. Spenta: solo ingombro e numero di ogni pagina, disegnati sul foglio
function showSheet() {
  const on = $("#ipreview").classList.contains("on");
  $("#sheetbox").hidden = !imp.info;
  $("#sheetbox").classList.toggle("blank", !on);
  $("#sheet").style.visibility = on ? "" : "hidden";
  fitSheet(); drawOverlay();
}
$("#ipreview").onclick = e => {
  const on = e.currentTarget.classList.toggle("on");
  e.currentTarget.setAttribute("aria-pressed", on);
  showSheet();
};
// zoom: 100% = dimensione reale del foglio di destinazione (96 px per pollice); «fit» = tutto il foglio nella finestra
const zoom = { z: 1, fit: true, timer: 0 };
const PX_MM = 96 / 25.4, ZOOM_STEP = 25;
const fitZoom = ([sw, sh]) => {
  const pane = $("#stage"), px = Math.max(60, Math.min(pane.clientWidth - 40, (window.innerHeight - 330) * sw / sh));
  return px / (sw * PX_MM);
};
const previewZoom = () => Math.min(3, Math.max(1, zoom.z * PX_MM * (window.devicePixelRatio || 1) * (imp.info?.geo?.sheet[0] || 0) / 700 || 1));
function fitSheet() {
  const g = imp.info?.geo;
  if (!g) return;
  if (zoom.fit) zoom.z = fitZoom(g.sheet);
  $("#sheet").style.width = Math.round(g.sheet[0] * PX_MM * zoom.z) + "px";
  $("#izoom").value = Math.round(zoom.z * 100);
  drawRulers();
}
function setZoom(pct, fit = false) {
  zoom.fit = fit;
  zoom.z = Math.min(8, Math.max(0.1, pct / 100));
  fitSheet();
  clearTimeout(zoom.timer);
  if (imp.info) zoom.timer = setTimeout(sheet, 350);
}
// la lente porta al quarto più vicino (85% → 75% → 50%…), poi procede a passi di 25
const stepZoom = dir => {
  const cur = Math.round(zoom.z * 100), q = cur / ZOOM_STEP;
  const to = dir > 0 ? Math.floor(q + 1e-9) + 1 : (Number.isInteger(q) ? q - 1 : Math.floor(q));
  setZoom(Math.max(10, to * ZOOM_STEP));
};
$("#izoomin").onclick = () => stepZoom(1);
$("#izoomout").onclick = () => stepZoom(-1);
$("#izoom").onchange = e => setZoom(Number(e.target.value) || 100);
// clic su una facciata della striscia: pagina a tutto schermo
const showFit = n => { zoom.fit = true; return go(n); };
addEventListener("resize", fitSheet);
// Monitor sul foglio: rifilo, abbondanza, segni, margini e quote disegnati sopra l'anteprima, in mm
const LAYERS = (() => { try { return JSON.parse(localStorage.getItem("vdp-layers")) || {}; } catch { return {}; } })();
for (const c of document.querySelectorAll("#monmenu [data-layer]")) c.checked = LAYERS[c.dataset.layer] ?? true;
const layerOn = n => $(`#monmenu [data-layer=${n}]`).checked;
const NS = "http://www.w3.org/2000/svg";
const svgEl = (tag, a, parent) => {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(a)) e.setAttribute(k, v);
  parent?.append(e); return e;
};
function drawOverlay() {
  const svg = $("#overlay"), g = imp.info?.geo;
  const mon = $("#ibleedmap").classList.contains("on"), preview = $("#ipreview").classList.contains("on");
  svg.replaceChildren(); $("#slottip").hidden = true; $("#gapfields").replaceChildren(); drawRulers();
  svg.style.display = g ? "" : "none";
  if (!g) return;
  const [sw, sh] = g.sheet;
  svg.setAttribute("viewBox", `0 0 ${sw} ${sh}`);
  const rect = (b, cls, grow = 0) => svgEl("rect", { x: b[0] - grow, y: b[1] - grow, width: b[2] + 2 * grow, height: b[3] + 2 * grow, class: cls }, svg);
  if (mon && layerOn("margins")) {
    rect(g.block, "mon-margin");
    const bl = g.block, sl = g.slots;
    // interspazio: la parte del blocco non occupata dalle pagine
    const gap = svgEl("path", { class: "mon-gap", "fill-rule": "evenodd",
      d: `M${bl[0]} ${bl[1]}h${bl[2]}v${bl[3]}h${-bl[2]}z` + sl.map(s => `M${s.box[0]} ${s.box[1]}h${s.box[2]}v${s.box[3]}h${-s.box[2]}z`).join("") }, svg);
    gap.setAttribute("pointer-events", "none");
  }
  if (mon && layerOn("marks") && g.marks) rect(g.marks_box, "mon-marks");
  if (mon && layerOn("margins")) gapFields(g);
  for (const s of g.slots) {
    const [x, y, w, hh] = s.box;
    if (!preview) { // ingombro e numero della pagina
      rect(s.box, "slot-box");
      const size = Math.min(w, hh) * (String(s.page).length > 2 ? 0.3 : 0.45);
      const label = svgEl("text", { x: x + w / 2, y: y + hh / 2, "text-anchor": "middle", "dominant-baseline": "central", "font-size": size, class: "slot-num" }, svg);
      label.textContent = s.page;
      if (s.rot === 180) label.setAttribute("transform", `rotate(180 ${x + w / 2} ${y + hh / 2})`); // pagina capovolta: anche il numero
    }
    if (mon) {
      if (layerOn("bleed") && g.bleed) rect(s.box, "mon-bleed", g.bleed);
      if (layerOn("trim")) rect(s.box, "mon-trim");
      const hit = rect(s.box, "mon-hit");
      hit.onmousemove = e => slotTip(e, s, g);
      hit.onmouseleave = () => ($("#slottip").hidden = true);
    }
    // ruota la pagina di 180°
    const k = Math.max(3.5, Math.min(7, Math.min(w, hh) * 0.16)) / 24;
    const btn = svgEl("g", { class: "slot-rot", transform: `translate(${x + w - 24 * k - 1.5} ${y + 1.5}) scale(${k})` }, svg);
    svgEl("rect", { width: 24, height: 24, rx: 5, class: "rot-bg" }, btn);
    svgEl("path", { d: "M18 12a6 6 0 1 1-1.9-4.4M18 5v4h-4", class: "rot-ic" }, btn);
    svgEl("title", {}, btn).textContent = `${t("Ruota di 180°")} · ${t("Pagina")} ${s.page}`;
    btn.onclick = e => {
      e.stopPropagation();
      // pagina ripetuta (step & repeat): ruota solo questo riquadro; altrimenti la pagina nel file
      if (val("mode") === "step_repeat" || g.slots.filter(o => o.page === s.page).length > 1) {
        const key = `${g.side}:${s.k}`;
        if (imp.slotRot[key]) delete imp.slotRot[key]; else imp.slotRot[key] = 180;
        changed(); return;
      }
      push({ op: "rotate", pages: String(s.page), angle: 180, at: 1, count: 1 });
      imp.selected.clear(); changed();
    };
  }
}
// interspazio: un campo sul bordo del foglio per ogni coppia di pagine adiacenti; cambia solo il confine di quella coppia
function gapFields(g) {
  if (!["nup", "cut_stack", "step_repeat"].includes(val("mode"))) return;
  const [sw, sh] = g.sheet, eps = 0.01, seen = new Set(), host = $("#gapfields");
  const uniq = vals => [...new Set(vals.map(v => Math.round(v * 10)))].sort((a, b) => a - b);
  const colOf = x => uniq(g.slots.map(s => s.box[0])).indexOf(Math.round(x * 10));
  const rowOf = y => uniq(g.slots.map(s => s.box[1])).indexOf(Math.round(y * 10));
  const cols = Number(val("cols")) || 1, rows = Number(val("rows")) || 1;
  const current = (list, idx) => fromMm(list?.[idx] ?? toMm(form.elements.gap.value));
  const put = (cx, cy, axis, idx) => {
    const key = `${axis}${idx}/${Math.round(cx * 10)}/${Math.round(cy * 10)}`;
    if (seen.has(key)) return; seen.add(key);
    const i = h("input", { type: "number", step: "any", min: "0", className: "gapfield", value: current(axis === "h" ? imp.gapsX : imp.gapsY, idx), title: t("Interspazio") });
    i.style.left = `${cx / sw * 100}%`; i.style.top = `${cy / sh * 100}%`;
    i.onchange = () => {
      const mm = Math.max(0, toMm(i.value) || 0), base = toMm(form.elements.gap.value);
      if (!gapsSet()) { imp.gapBase = form.elements.gap.value; form.elements.gap.classList.add("overridden"); }
      imp.gapsX ??= Array(Math.max(cols - 1, 0)).fill(base);
      imp.gapsY ??= Array(Math.max(rows - 1, 0)).fill(base);
      (axis === "h" ? imp.gapsX : imp.gapsY)[idx] = mm;
      changed();
    };
    host.append(i);
  };
  const pairs = [];
  for (const s of g.slots) {
    const [x, y, w, hh] = s.box;
    for (const o of g.slots) {
      if (o === s) continue;
      const [ox, oy, ow, oh] = o.box;
      const sameRow = oy < y + hh - eps && oy + oh > y + eps, sameCol = ox < x + w - eps && ox + ow > x + eps;
      if (sameRow && ox >= x + w - eps && ox - (x + w) < Math.min(w, ow)) pairs.push({ axis: "h", pos: (x + w + ox) / 2, along: y, idx: colOf(x) });
      if (sameCol && oy >= y + hh - eps && oy - (y + hh) < Math.min(hh, oh)) pairs.push({ axis: "v", pos: (y + hh + oy) / 2, along: x, idx: rowOf(y) });
    }
  }
  // una coppia per campo; le coppie sulla stessa linea si alternano sui due bordi opposti del foglio
  const rank = new Map();
  for (const q of pairs.sort((a, b) => a.along - b.along)) {
    const k = `${q.axis}${Math.round(q.pos * 10)}`, n = rank.get(k) ?? 0; rank.set(k, n + 1);
    if (q.axis === "h") put(q.pos, n % 2 ? sh : 0, "h", q.idx); else put(n % 2 ? sw : 0, q.pos, "v", q.idx);
  }
}
// quote di una pagina: dimensioni, abbondanza e distanze dai bordi del foglio e dalle pagine vicine
function slotTip(e, s, g) {
  if (!layerOn("tips")) return;
  const [x, y, w, hh] = s.box, [sw, sh] = g.sheet, d = v => `${fmt(v)} ${unit()}`;
  const near = g.slots.filter(o => o !== s), eps = 0.01;
  const overlapY = o => o.box[1] < y + hh - eps && o.box[1] + o.box[3] > y + eps;
  const overlapX = o => o.box[0] < x + w - eps && o.box[0] + o.box[2] > x + eps;
  // distanza dal bordo del foglio solo per i lati esterni; verso un'altra pagina vale l'interspazio
  const side = (edge, dist, nb) => { const gap = nb.length ? Math.min(...nb.map(dist)) : null; return gap === null ? d(edge) : `${t("pagina vicina")} (${d(Math.max(gap, 0))})`; };
  const L = side(x, o => x - (o.box[0] + o.box[2]), near.filter(o => overlapY(o) && o.box[0] + o.box[2] <= x + eps));
  const R = side(sw - x - w, o => o.box[0] - (x + w), near.filter(o => overlapY(o) && o.box[0] >= x + w - eps));
  const T = side(y, o => y - (o.box[1] + o.box[3]), near.filter(o => overlapX(o) && o.box[1] + o.box[3] <= y + eps));
  const B = side(sh - y - hh, o => o.box[1] - (y + hh), near.filter(o => overlapX(o) && o.box[1] >= y + hh - eps));
  const lines = [`${t("Pagina")} ${s.page}`, `${t("Rifilo")}: ${d(w)} × ${d(hh)}`,
    `${t("Abbondanza")}: ${g.bleed ? d(g.bleed) : t("nessuna")}`,
    `${t("sx")}: ${L}`, `${t("dx")}: ${R}`, `${t("alto")}: ${T}`, `${t("basso")}: ${B}`];
  const tip = $("#slottip"), box = $("#sheetbox").getBoundingClientRect();
  tip.replaceChildren(...lines.map(l => h("div", {}, l)));
  tip.hidden = false;
  tip.style.left = Math.min(e.clientX - box.left + 14, box.width - 230) + "px";
  tip.style.top = e.clientY - box.top + 14 + "px";
}
// righelli: zero in alto a sinistra del foglio, nell'unità scelta nelle preferenze
const rulers = { on: false };
try { rulers.on = !!localStorage.getItem("impose-rulers"); } catch { /* facoltativo */ }
function drawRulers() {
  const rx = $("#rulerx"), ry = $("#rulery"), g = imp.info?.geo;
  $("#irulers").classList.toggle("on", rulers.on); $("#irulers").setAttribute("aria-pressed", rulers.on);
  $("#sheetbox").classList.toggle("rulers", rulers.on);
  rx.hidden = ry.hidden = !(rulers.on && g);
  if (rx.hidden) return;
  const [sw, sh] = g.sheet, box = $("#sheetbox").getBoundingClientRect();
  const inch = prefs.units === "in", u = inch ? 25.4 : 1;
  const draw = (el, len, px, horizontal) => {
    const pxPer = px / len;  // pixel per mm
    const steps = (inch ? [0.125, 0.25, 0.5, 1, 2, 5] : [1, 2, 5, 10, 20, 50, 100, 200]).map(v => v * u);
    const major = steps.find(v => v * pxPer >= 48) ?? steps.at(-1), minor = major / (major / u >= 1 || !inch ? 5 : 4);
    const kids = [];
    for (let v = 0; v <= len + 1e-6; v += minor) {
      const isMajor = Math.abs(v / major - Math.round(v / major)) < 1e-6;
      const t = h("i", { className: isMajor ? "tk major" : "tk" });
      t.style[horizontal ? "left" : "top"] = `${v / len * 100}%`;
      kids.push(t);
      if (isMajor) {
        const l = h("span", { className: "tl" }, fromMm(v));
        l.style[horizontal ? "left" : "top"] = `${v / len * 100}%`;
        kids.push(l);
      }
    }
    el.replaceChildren(...kids);
  };
  draw(rx, sw, box.width, true); draw(ry, sh, box.height, false);
}
$("#irulers").onclick = () => {
  rulers.on = !rulers.on;
  try { localStorage.setItem("impose-rulers", rulers.on ? "1" : ""); } catch { /* facoltativo */ }
  drawRulers();
};
$("#ibleedmap").onclick = e => {
  const on = e.currentTarget.classList.toggle("on");
  e.currentTarget.setAttribute("aria-pressed", on);
  drawOverlay();
};
$("#imonmenu").onclick = e => { e.stopPropagation(); $("#monmenu").hidden = !$("#monmenu").hidden; };
document.addEventListener("click", e => { if (!e.target.closest("#monmenu")) $("#monmenu").hidden = true; });
$("#monmenu").onchange = e => {
  LAYERS[e.target.dataset.layer] = e.target.checked;
  try { localStorage.setItem("vdp-layers", JSON.stringify(LAYERS)); } catch { /* facoltativo */ }
  if (!$("#ibleedmap").classList.contains("on")) $("#ibleedmap").click(); else drawOverlay();
};
// ---- prova colore -----------------------------------------------------------------------------------------
async function loadProfiles(selected) {
  const r = await api("profiles"), sel = $("#proofprofile"), keep = selected ?? sel.value;
  sel.replaceChildren(h("option", { value: "" }, t("Profilo del documento (OutputIntent)")), ...r.profiles.map(p => h("option", { value: p.id }, p.name)));
  sel.value = [...sel.options].some(o => o.value === keep) ? keep : "";
}
async function loadInks() {
  const sel = $("#proofchannel"), keep = sel.value || "K";
  let spots = [];
  try { spots = [...new Set((await pageInfo()).rows.flatMap(x => x.spots || []))]; } catch { /* senza PDF */ }
  sel.replaceChildren(...["C", "M", "Y", "K", ...spots].map(n => h("option", { value: n }, n)));
  sel.value = [...sel.options].some(o => o.value === keep) ? keep : "K";
}
const syncProof = () => { for (const l of document.querySelectorAll("#proofmenu [data-proof]")) l.hidden = l.dataset.proof !== $("#proofmode").value; };
$("#iproof").onclick = e => {
  const on = e.currentTarget.classList.toggle("on");
  e.currentTarget.setAttribute("aria-pressed", on);
  changed(true);
};
$("#iproofmenu").onclick = async e => {
  e.stopPropagation();
  const menu = $("#proofmenu");
  menu.hidden = !menu.hidden;
  if (!menu.hidden) { syncProof(); await Promise.all([loadProfiles(), loadInks()]); }
};
document.addEventListener("click", e => { if (!e.target.closest("#proofmenu, #iproofmenu")) $("#proofmenu").hidden = true; });
$("#proofmenu").onchange = async e => {
  if (e.target.id === "proofupload") {
    const f = e.target.files[0]; e.target.value = "";
    if (!f) return;
    const fd = new FormData(); fd.append("file", f);
    try {
      const before = new Set([...$("#proofprofile").options].map(o => o.value));
      const r = await api("profiles", fd);
      const added = r.profiles.find(p => !before.has(p.id));
      await loadProfiles(added?.id);
    } catch (err) { toast(err.message || err); return; }
  }
  syncProof();
  if (!$("#iproof").classList.contains("on")) $("#iproof").click(); else changed(true);
};
const go = n => { imp.side = Math.min(Math.max(1, n), imp.sides); $("#sideno").value = imp.side; sheet(); sideStrip(); };
$("#prev").onclick = () => go(imp.side - 1);
$("#next").onclick = () => go(imp.side + 1);
$("#sideno").onchange = e => go(Number(e.target.value));

$("#fill").onclick = () => {
  if (!imp.info) return toast(t("Attendi l'anteprima"));
  const reach = Math.max(num("bleed"), form.elements.marks.checked ? num("mark_offset") + num("mark_length") : 0);
  const fit = (sheetSize, page) => Math.max(1, Math.min(50, Math.floor((sheetSize - 2 * reach + num("gap") + 0.01) / (page + num("gap")))));
  form.elements.cols.value = fit(num("sheet_w"), imp.info.w);
  form.elements.rows.value = fit(num("sheet_h"), imp.info.h);
  changed();
};

// modelli impose salvati: restano nel browser dell'utente
function presets() { try { return JSON.parse(localStorage.getItem("vdp-presets")) || {}; } catch { return {}; } }
function listPresets() {
  $("#presets").replaceChildren(h("option", { value: "" }, "Modelli impose"), ...Object.keys(presets()).map(n => h("option", { value: n }, n)));
}
$("#savepreset").onclick = async () => {
  const name = await ask("Nome del modello");
  if (!name) return;
  const fields = Object.fromEntries([...form.elements].filter(e => e.name && !e.name.endsWith("_id"))
    .map(e => [e.name, e.type === "checkbox" ? e.checked : LENGTH.has(e.name) ? toMm(e.value) : e.value]));
  // le operazioni legate a un file specifico non sono riutilizzabili
  try { localStorage.setItem("vdp-presets", JSON.stringify({ ...presets(), [name]: { fields, ops: imp.ops.filter(o => o.op !== "insert") } })); }
  catch { return toast("Salvataggio non disponibile in questo browser"); }
  listPresets();
};
$("#presets").onchange = e => {
  const p = presets()[e.target.value];
  if (!p) return;
  for (const [k, v] of Object.entries(p.fields)) {
    const f = form.elements[k];
    if (f) f.type === "checkbox" ? (f.checked = v) : (f.value = LENGTH.has(k) ? fromMm(v) : v);
  }
  syncPreset();
  imp.ops = structuredClone(p.ops);
  changed();
};

form.onsubmit = async e => {
  e.preventDefault();
  if (!val("input_id")) return toast(t("Scegli un PDF"));
  const base = ($("#pdfname").textContent || "documento").replace(/\.pdf$/i, "") + "-imposto.pdf";
  try { await generateAndSave(async () => api("jobs", request({ kind: "impose" })), base); } catch (err) { toast(err.message || err); }
};
listPresets(); modeFields();

// ---- finestra "Ordina pagine": riusa le operazioni del pannello, senza duplicarne la logica
const sortdlg = $("#sortdlg");
let sortSnapshot = null;
$("#sortopen").onclick = () => {
  if (!val("input_id")) return toast(t("Scegli un PDF"));
  sortSnapshot = structuredClone(imp.ops);
  sortdlg.showModal();
  thumbs();
};
for (const b of document.querySelectorAll("[data-sort]")) b.onclick = () => {
  const op = b.dataset.sort, sel = ranges(imp.selected);
  if (!sel && op !== "reverse") return toast(t("Seleziona le pagine"));
  $("#range").value = sel;
  if (op === "rotate") $("#angle").value = "180";
  if (op === "insert_blank") $("#at").value = Math.min(...imp.selected) || 1;
  document.querySelector(`#ileft [data-op=${op}]`).click(); // stessa logica del pannello
};
$("#sortauto").onclick = () => { imp.ops = imp.ops.filter(o => !["move", "shuffle"].includes(o.op)); imp.redo = []; imp.selected.clear(); changed(); };
$("#sortundo").onclick = undo;
$("#sortredo").onclick = redo;
$("#sortprev").onclick = () => { imp.start = Math.max(1, imp.start - 24); thumbs(); };
$("#sortnext").onclick = () => { if (imp.start + 24 <= imp.total) { imp.start += 24; thumbs(); } };
$("#sortok").onclick = () => sortdlg.close();
$("#sortcancel").onclick = () => { imp.ops = sortSnapshot; imp.redo = []; changed(); sortdlg.close(); };
sortdlg.addEventListener("close", () => { imp.selected.clear(); $("#range").value = ""; });

// ---- "Abbondanza" nella barra pagine: stessi campi della barra impose, tenuti allineati
function syncBleed() { const pb = { v: $("#pbleed"), m: $("#pbleed_mode") }; pb.v.value = form.elements.bleed.value; pb.m.value = form.elements.bleed_mode.value; }
for (const [mine, theirs] of [[$("#pbleed"), "bleed"], [$("#pbleed_mode"), "bleed_mode"]])
  mine.onchange = () => { form.elements[theirs].value = mine.value; form.elements[theirs].dispatchEvent(new Event("change", { bubbles: true })); };
$("#pbleedread").onclick = async () => { await $("#bleedread").onclick(); syncBleed(); };

// allineamento del testo: tre icone al posto del menu (il select resta la fonte del valore)
form.querySelectorAll("[data-align]").forEach(b => b.onclick = () => {
  form.elements.stamp_align.value = b.dataset.align;
  form.elements.stamp_align.dispatchEvent(new Event("change", { bubbles: true }));
});
form.elements.marks.addEventListener("change", modeFields);

// barre laterali comprimibili (la scelta resta per la prossima apertura)
const iview = $("#iview");
function setBar(cls, btn, hiddenLabel, shownLabel, hide) {
  iview.classList.toggle(cls, hide);
  $(btn).textContent = hide ? hiddenLabel : shownLabel;
  try { localStorage.setItem("impose-" + cls, hide ? "1" : ""); } catch { /* facoltativo */ }
}
$("#togsettings").onclick = () => setBar("hide-settings", "#togsettings", "▶", "◀", !iview.classList.contains("hide-settings"));
$("#togpages").onclick = () => setBar("hide-pages", "#togpages", "◀", "▶", !iview.classList.contains("hide-pages"));
try {
  if (localStorage.getItem("impose-hide-settings")) setBar("hide-settings", "#togsettings", "▶", "◀", true);
  if (localStorage.getItem("impose-hide-pages")) setBar("hide-pages", "#togpages", "◀", "▶", true);
} catch { /* facoltativo */ }
