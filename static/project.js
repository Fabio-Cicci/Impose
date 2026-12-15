// File di lavoro .impose (solo app desktop): Salva e Apri con i dialoghi di sistema.
// I file sono riferimenti {$asset: id}: l'app li copia nello ZIP e all'apertura li reimporta con nuovi id.
const desk = () => window.pywebview?.api;
const ref = a => (a ? { $asset: a.id } : null);
const idOf = v => (v && typeof v === "object" ? v.id : v) || "";

const packOp = o => (o.op === "insert" ? { ...o, input_id: { $asset: o.input_id } } : o);
const unpackOp = o => (o.op === "insert" ? { ...o, input_id: idOf(o.input_id) } : o);

function projectState() {
  const fields = {};
  for (const el of form.elements) {
    if (!el.name) continue;
    fields[el.name] = el.type === "checkbox" ? el.checked : LENGTH.has(el.name) ? toMm(el.value) : el.value; // misure sempre in mm
  }
  for (const n of ["input_id", "overlay_id"]) fields[n] = fields[n] ? { $asset: fields[n] } : "";
  syncLog(); // la cronologia salvata è completa: operazioni, impostazioni e voci ripristinabili
  const packSnap = sn => Object.fromEntries(Object.entries(sn).map(([k, v]) => [k, LENGTH.has(k) && v !== "" ? toMm(v) : v]));
  const packSet = x => ({ text: x.text, from: packSnap(x.from), to: packSnap(x.to) });
  const history = {
    log: imp.log.filter(e => e.op || e.set).map(e => (e.op ? { op: imp.ops.indexOf(e.op) } : { set: packSet(e.set) })),
    redo: imp.redo.filter(e => e.op || e.set).map(e => (e.op ? { op: packOp(e.op) } : { set: packSet(e.set) })),
    initial: imp.initial ? packSnap(imp.initial) : null, // condizioni di partenza: "Cancella tutto" ci riporta lì
  };
  return {
    impose: { fields, ops: imp.ops.map(packOp), history,
      gaps: { x: imp.gapsX, y: imp.gapsY, rot: imp.slotRot, base: imp.gapBase } },
  };
}

async function restoreProject(p) {
  Object.assign(state, { pdf: null, jobIds: [] });
  await loadAssets(); // le opzioni dei menu file devono esistere prima di sceglierle
  for (const [name, v] of Object.entries(p.impose?.fields || {})) {
    const el = form.elements[name];
    if (!el) continue;
    if (el.type === "checkbox") el.checked = !!v; else el.value = LENGTH.has(name) ? fromMm(v) : idOf(v);
  }
  if (!("creep_kind" in (p.impose?.fields || {}))) { // lavoro salvato prima di formato foglio e scorrimento a menu
    form.elements.creep_kind.value = "custom";
    if (form.elements.mode.value === "none") form.elements.preset.value = AUTO;
  }
  if (!["none", "percent", "fit", "fill"].includes(form.elements.resize_mode.value)) form.elements.resize_mode.value = "none"; // vecchio «centra»
  imp.ops = (p.impose?.ops || []).map(unpackOp);
  const g = p.impose?.gaps || {};
  Object.assign(imp, { gapsX: g.x ?? null, gapsY: g.y ?? null, slotRot: g.rot || {}, gapBase: g.base ?? imp.gapBase });
  form.elements.gap.classList.toggle("overridden", gapsSet());
  syncPreset(); modeFields();
  // cronologia: stesse voci e stesso ordine del salvataggio (i lavori vecchi la ricostruiscono dalle operazioni)
  const unSnap = sn => Object.fromEntries(Object.entries(sn).map(([k, v]) => [k, LENGTH.has(k) && v !== "" ? fromMm(v) : v]));
  const unSet = x => ({ set: { text: x.text, from: unSnap(x.from), to: unSnap(x.to) } });
  const hist = p.impose?.history;
  imp.base = snap(); imp.lastPdf = val("input_id");
  imp.log = hist ? hist.log.map(e => (e.op !== undefined ? { op: imp.ops[e.op] } : unSet(e.set))).filter(e => e.set || e.op) : [];
  imp.initial = hist?.initial ? unSnap(hist.initial) : (imp.log.find(e => e.set)?.set.from || imp.base);
  imp.redo = hist ? hist.redo.map(e => (e.op ? { op: unpackOp(e.op) } : unSet(e.set))) : [];
  $("#wizard").hidden = true;
  fillFiles(known);
  changed();
}

async function saveProject() {
  if (!desk()) return toast("Salvataggio del lavoro disponibile nell'app desktop");
  if (!val("input_id")) return toast("Niente da salvare: carica prima un PDF");
  const r = await desk().save_project(projectState(), form.elements.input_id.selectedOptions[0]?.textContent || "Lavoro");
  if (r.error) toast(r.error); else if (r.saved) toast("Lavoro salvato in " + r.saved);
}

// lavoro .impose trascinato (o scelto) dove va un PDF: stessa apertura di "Apri…", ma da contenuto del file
async function openProjectFile(file) {
  if ((state.jobIds.length || val("input_id")) && !(await askYes("Aprire un altro lavoro? Quello aperto verrà chiuso e i PDF non esportati andranno persi."))) return;
  toast("Apertura del lavoro…");
  const body = new FormData();
  body.append("file", file);
  try {
    const r = await api("project/open", body);
    if (isDesk) await api("desktop/close", {});
    Object.assign(state, { pdf: null, jobIds: [] });
    form.elements.input_id.value = "";
    resetImpose();
    await restoreProject(r.project);
    toast("Lavoro aperto: " + r.name);
  } catch { /* messaggio già mostrato da api() */ }
}
const isProject = f => f && /\.impose$/i.test(f.name);
// ovunque si lasci un .impose nella finestra, si apre il lavoro
for (const type of ["dragover", "drop"]) document.addEventListener(type, e => {
  if (![...(e.dataTransfer?.items || [])].some(i => i.kind === "file")) return;
  e.preventDefault();
  if (type === "drop" && isProject(e.dataTransfer.files[0])) openProjectFile(e.dataTransfer.files[0]);
});

async function openProject() {
  if (!desk()) return toast("Apertura dei lavori disponibile nell'app desktop");
  if ((state.jobIds.length || val("input_id")) && !(await askYes("Aprire un altro lavoro? Quello aperto verrà chiuso e i PDF non esportati andranno persi."))) return;
  const picked = await desk().pick_project(); // prima la scelta: annullando, il lavoro aperto resta com'è
  if (!picked.path) return;
  await api("desktop/close", {});
  Object.assign(state, { pdf: null, jobIds: [] });
  form.elements.input_id.value = "";
  resetImpose();
  toast("Apertura del lavoro…");
  const r = await desk().open_project();
  if (r.error) { toast(r.error); await loadAssets(); return openWizard(); }
  await restoreProject(r.project);
  toast("Lavoro aperto: " + r.name);
}

$("#saveproject").onclick = saveProject;
for (const b of document.querySelectorAll(".openproject")) b.onclick = openProject;
