// File di lavoro .impose (solo app desktop): Salva e Apri con i dialoghi di sistema.
// I file sono riferimenti {$asset: id}: l'app li copia nello ZIP e all'apertura li reimporta con nuovi id.
const desk = () => window.pywebview?.api;
const ref = a => (a ? { $asset: a.id } : null);
const idOf = v => (v && typeof v === "object" ? v.id : v) || "";

function projectState() {
  const fields = {};
  for (const el of form.elements) {
    if (!el.name) continue;
    fields[el.name] = el.type === "checkbox" ? el.checked : LENGTH.has(el.name) ? toMm(el.value) : el.value; // misure sempre in mm
  }
  for (const n of ["input_id", "overlay_id"]) fields[n] = fields[n] ? { $asset: fields[n] } : "";
  return {
    impose: { fields, ops: imp.ops.map(o => (o.op === "insert" ? { ...o, input_id: { $asset: o.input_id } } : o)) },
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
  if (!["none", "percent", "fit", "fill"].includes(form.elements.resize_mode.value)) form.elements.resize_mode.value = "none"; // vecchio «centra»
  imp.ops = (p.impose?.ops || []).map(o => (o.op === "insert" ? { ...o, input_id: idOf(o.input_id) } : o));
  imp.redo = [];
  syncPreset(); modeFields();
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
