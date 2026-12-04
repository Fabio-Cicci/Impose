// Vista "Impose e pagine": miniature a sinistra, foglio al centro, impostazioni a destra.
const imp = { ops: [], redo: [], selected: new Set(), start: 1, total: 0, side: 1, sides: 1, info: null, token: 0, thumbToken: 0 };
const form = $("#impose");
const val = name => form.elements[name].value;
const num = name => Number(val(name)) || 0;

const SHEETS = { "320x450": "SRA3 verticale", "450x320": "SRA3 orizzontale", "297x420": "A3 verticale",
  "420x297": "A3 orizzontale", "330x488": "13×19\" verticale", "210x297": "A4 verticale", "": "Personalizzato" };
form.elements.preset.replaceChildren(...Object.entries(SHEETS).map(([v, t]) => h("option", { value: v }, t)));
form.elements.preset.onchange = () => {
  const [w, hh] = val("preset").split("x");
  if (hh) { form.elements.sheet_w.value = w; form.elements.sheet_h.value = hh; changed(); }
};

function params() {
  const p = { ops: imp.ops };
  for (const n of ["mode", "bleed_mode"]) p[n] = val(n);
  for (const n of ["sheet_w", "sheet_h", "cols", "rows", "gap", "signature", "creep", "overlap", "margin", "bleed",
    "mark_length", "mark_width", "mark_offset", "trim_left", "trim_right", "trim_top", "trim_bottom",
    "shift_x", "shift_y", "resize_w", "resize_h"]) p[n] = num(n);
  for (const n of ["duplex", "marks", "fold_marks"]) p[n] = form.elements[n].checked;
  p.stamps = val("stamp_text") ? [{ text: val("stamp_text"), pages: val("stamp_pages"), x: num("stamp_x"), y: num("stamp_y"),
    size: num("stamp_size"), start: num("stamp_start"), pad: num("stamp_pad"), align: val("stamp_align"),
    font: val("stamp_font") }] : [];
  p.masks = num("mask_w") && num("mask_h") ? [{ pages: val("mask_pages"), x: num("mask_x"), y: num("mask_y"), w: num("mask_w"), h: num("mask_h") }] : [];
  p.overlays = val("overlay_id") ? [{ input_id: val("overlay_id"), pages: val("overlay_pages"), x: num("overlay_x"), y: num("overlay_y"), scale: num("overlay_scale") || 1 }] : [];
  return p;
}
const request = extra => ({ input_id: val("input_id"), params: params(), ...extra });

// la scelta dell'utente sopravvive agli aggiornamenti dell'elenco file
function fillFiles(assets) {
  const files = assets.filter(a => a.kind === "pdf" || a.kind === "output");
  for (const [name, empty] of [["input_id", null], ["overlay_id", "Nessuna"], ["insert_id", null]]) {
    const s = form.elements[name] || $("#" + name), keep = s.value;
    s.replaceChildren(...(empty ? [h("option", { value: "" }, empty)] : []),
      ...files.map(a => h("option", { value: a.id }, a.name)));
    if (files.some(a => a.id === keep) || (empty && !keep)) s.value = keep;
  }
  if (!imp.info && !$("#iview").hidden) changed();
}

function resetImpose() {
  Object.assign(imp, { ops: [], redo: [], start: 1, total: 0, side: 1, sides: 1, info: null });
  imp.selected.clear();
  $("#sheet").hidden = true;
  for (const g of ["#thumbs", "#sortgrid", "#ops", "#warnings"]) $(g).replaceChildren();
}

let timer;
function changed() { clearTimeout(timer); timer = setTimeout(update, 400); }
form.onchange = e => {
  if (e.target.name === "input_id") Object.assign(imp, { ops: [], selected: new Set(), start: 1, side: 1 });
  if (e.target.name === "sheet_w" || e.target.name === "sheet_h") form.elements.preset.value = "";
  changed();
};

async function update() {
  listOps(); modeFields();
  if (!val("input_id") || $("#iview").hidden) return;
  await Promise.allSettled([thumbs(), sheet()]);
}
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
  const r = await api("impose/thumbs", request({ start: imp.start }));
  if (token !== imp.thumbToken) return;
  Object.assign(imp, { total: r.total, start: r.start });
  for (const g of GRIDS) $(g).replaceChildren(...r.thumbs.map((png, k) => tile(png, r.start + k)));
  $("#thumbinfo").textContent = `${r.start}-${r.start + r.thumbs.length - 1} di ${r.total}`;
  paintSelection();
}
async function sheet() {
  const token = ++imp.token;
  $("#sheetinfo").textContent = "Aggiorno…";
  try {
    const r = await api("impose/preview", request({ side: imp.side }));
    if (token !== imp.token) return;
    Object.assign(imp, { side: r.side, sides: r.sides, info: r });
    $("#sheet").src = "data:image/png;base64," + r.png;
    $("#sheet").hidden = false;
    const face = r.duplex ? `foglio ${Math.ceil(r.side / 2)} ${r.side % 2 ? "fronte" : "retro"}` : `foglio ${r.side}`;
    $("#sheetinfo").textContent = `Facciata ${r.side}/${r.sides} · ${face} · ${r.pages} pagine ${r.w.toFixed(1)}×${r.h.toFixed(1)} mm`;
    $("#warnings").textContent = r.warnings.join("\n");
  } catch (e) {
    if (token !== imp.token) return;
    $("#sheet").hidden = true; $("#sheetinfo").textContent = ""; $("#warnings").textContent = e.message;
  }
}
function modeFields() {
  for (const el of form.querySelectorAll("[data-modes]")) el.hidden = !el.dataset.modes.split(" ").includes(val("mode"));
}

function ranges(set) {
  const out = [];
  for (const n of [...set].sort((a, b) => a - b)) {
    const last = out.at(-1);
    if (last && n === last[1] + 1) last[1] = n; else out.push([n, n]);
  }
  return out.map(([a, b]) => (a === b ? a : `${a}-${b}`)).join(",");
}
const NAMES = { delete: "Elimina", keep: "Estrai", reverse: "Inverti", rotate: "Ruota", insert_blank: "Pagine bianche",
  insert: "Inserisci file", duplicate: "Duplica", move: "Sposta", shuffle: "Riordina" };
function listOps() {
  $("#ops").replaceChildren(...imp.ops.map((o, i) => {
    const del = h("button", { type: "button", title: "Rimuovi" }, "×");
    del.onclick = () => { imp.ops.splice(i, 1); imp.selected.clear(); changed(); };
    const detail = o.op === "shuffle" ? o.rule : ["insert_blank", "insert"].includes(o.op) ? `in posizione ${o.at}`
      : o.op === "rotate" ? `${o.angle}° ${o.pages || "tutte"}` : o.op === "move" ? `${o.pages} → prima di ${o.at}` : o.pages || "tutte";
    return h("li", {}, `${NAMES[o.op]} ${detail} `, del);
  }));
}
for (const b of document.querySelectorAll("[data-op]")) {
  b.onclick = () => {
    if (!val("input_id")) return toast("Scegli un PDF");
    const op = b.dataset.op, pages = $("#range").value.trim(), at = Number($("#at").value) || 1;
    if (["delete", "keep", "duplicate", "move"].includes(op) && !pages) return toast("Seleziona o scrivi le pagine");
    const o = { op, pages, at, count: Number($("#count").value) || 1 };
    if (op === "insert_blank") o.pages = "";
    if (op === "rotate") o.angle = Number($("#angle").value);
    if (op === "insert") Object.assign(o, { input_id: $("#insert_id").value, pages: $("#insert_pages").value });
    if (op === "shuffle") { o.rule = $("#rule").value; o.pages = ""; if (!o.rule) return toast("Scrivi la regola, es. 4 1 2 3"); }
    push(o);
    imp.selected.clear(); $("#range").value = "";
    changed();
  };
}
function push(o) { imp.redo = []; imp.ops.push(o); }
function undo() { if (imp.ops.length) imp.redo.push(imp.ops.pop()); imp.selected.clear(); changed(); }
function redo() { if (imp.redo.length) imp.ops.push(imp.redo.pop()); imp.selected.clear(); changed(); }
$("#undo").onclick = undo;
$("#thumbprev").onclick = () => { imp.start = Math.max(1, imp.start - 24); thumbs(); };
$("#thumbnext").onclick = () => { if (imp.start + 24 <= imp.total) { imp.start += 24; thumbs(); } };
const go = n => { imp.side = Math.min(Math.max(1, n), imp.sides); $("#sideno").value = imp.side; sheet(); };
$("#prev").onclick = () => go(imp.side - 1);
$("#next").onclick = () => go(imp.side + 1);
$("#sideno").onchange = e => go(Number(e.target.value));

$("#fill").onclick = () => {
  if (!imp.info) return toast("Attendi l'anteprima");
  const reach = Math.max(num("bleed"), form.elements.marks.checked ? num("mark_offset") + num("mark_length") : 0);
  const fit = (sheetSize, page) => Math.max(1, Math.min(50, Math.floor((sheetSize - 2 * reach + num("gap") + 0.01) / (page + num("gap")))));
  form.elements.cols.value = fit(num("sheet_w"), imp.info.w);
  form.elements.rows.value = fit(num("sheet_h"), imp.info.h);
  changed();
};

// sequenze salvate: restano nel browser dell'utente
function presets() { try { return JSON.parse(localStorage.getItem("vdp-presets")) || {}; } catch { return {}; } }
function listPresets() {
  $("#presets").replaceChildren(h("option", { value: "" }, "Sequenze salvate"), ...Object.keys(presets()).map(n => h("option", { value: n }, n)));
}
$("#savepreset").onclick = async () => {
  const name = await ask("Nome della sequenza");
  if (!name) return;
  const fields = Object.fromEntries([...form.elements].filter(e => e.name && !e.name.endsWith("_id"))
    .map(e => [e.name, e.type === "checkbox" ? e.checked : e.value]));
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
    if (f) f.type === "checkbox" ? (f.checked = v) : (f.value = v);
  }
  imp.ops = structuredClone(p.ops);
  changed();
};

form.onsubmit = async e => {
  e.preventDefault();
  if (!val("input_id")) return toast("Scegli un PDF");
  queued(await api("jobs", request({ kind: "impose" })));
};
function view(name) {
  $("#iview").hidden = name !== "impose";
  for (const s of ["#left", "#main", "#right"]) $(s).hidden = name === "impose";
  for (const b of document.querySelectorAll("[data-view]")) b.classList.toggle("primary", b.dataset.view === name);
  for (const s of ["#save", "#generate", "#toimpose", "#tpl", "#up-data", "#up-images"]) {
    const el = $(s).closest("label") || $(s);
    el.hidden = name === "impose";
  }
  $("#pdfbtn").hidden = name !== "impose"; // nell'editor il PDF si sceglie con "Nuovo lavoro"
  if (name === "impose") changed();
}
for (const b of document.querySelectorAll("[data-view]")) b.onclick = () => view(b.dataset.view);
listPresets(); modeFields();

// ---- finestra "Ordina pagine": riusa le operazioni del pannello, senza duplicarne la logica
const sortdlg = $("#sortdlg"), bleeddlg = $("#impbleeddlg");
let sortSnapshot = null;
$("#sortopen").onclick = () => {
  if (!val("input_id")) return toast("Scegli un PDF");
  sortSnapshot = structuredClone(imp.ops);
  sortdlg.showModal();
  thumbs();
};
for (const b of document.querySelectorAll("[data-sort]")) b.onclick = () => {
  const op = b.dataset.sort, sel = ranges(imp.selected);
  if (!sel && op !== "reverse") return toast("Seleziona le pagine");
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

// ---- "Abbondanze" dalla vista impose: stessi campi delle impostazioni
$("#impbleedopen").onclick = () => {
  bleeddlg.querySelector("[name=bmm]").value = num("bleed");
  bleeddlg.querySelector("[name=bmethod]").value = val("bleed_mode");
  bleeddlg.showModal();
};
$("#impbleedok").onclick = e => {
  e.preventDefault();
  form.elements.bleed.value = bleeddlg.querySelector("[name=bmm]").value;
  form.elements.bleed_mode.value = bleeddlg.querySelector("[name=bmethod]").value;
  bleeddlg.close(); changed();
};
$("#impbleedcancel").onclick = () => bleeddlg.close();
