// File di lavoro .vdp (solo app desktop): Salva e Apri con i dialoghi di sistema.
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
    view: $("#iview").hidden ? "vdp" : "impose",
    editor: {
      pdf: ref(state.pdf), data: ref(state.data), images: ref(state.images), elements: state.elements,
      columnTypes: state.data?.meta.columns.map(c => c.type) ?? [],
      page: pageNo(), record: Number($("#record").value) || 1,
    },
    impose: { fields, ops: imp.ops.map(o => (o.op === "insert" ? { ...o, input_id: { $asset: o.input_id } } : o)) },
  };
}

async function restoreProject(p) {
  const e = p.editor || {};
  Object.assign(state, { pdf: e.pdf, data: e.data, images: e.images, elements: e.elements || [], selected: null, jobIds: [] });
  e.columnTypes?.forEach((t, i) => state.data?.meta.columns[i] && (state.data.meta.columns[i].type = t));
  await loadAssets(); // le opzioni dei menu file devono esistere prima di sceglierle
  for (const [name, v] of Object.entries(p.impose?.fields || {})) {
    const el = form.elements[name];
    if (!el) continue;
    if (el.type === "checkbox") el.checked = !!v; else el.value = LENGTH.has(name) ? fromMm(v) : idOf(v);
  }
  imp.ops = (p.impose?.ops || []).map(o => (o.op === "insert" ? { ...o, input_id: idOf(o.input_id) } : o));
  imp.redo = [];
  syncPreset();
  $("#wizard").hidden = true;
  const editor = state.pdf && state.data;
  view(p.view === "impose" || !editor ? "impose" : "vdp");
  if (editor) {
    $("#page").value = e.page || 1; $("#record").value = e.record || 1;
    columns(); showPage(); draw();
  }
  files();
  changed();
}

async function saveProject() {
  if (!desk()) return toast("Salvataggio del lavoro disponibile nell'app desktop");
  if (!state.pdf && !val("input_id")) return toast("Niente da salvare: carica prima un PDF");
  const r = await desk().save_project(projectState(), state.pdf?.name || "Lavoro");
  if (r.error) toast(r.error); else if (r.saved) toast("Lavoro salvato in " + r.saved);
}

async function openProject() {
  if (!desk()) return toast("Apertura dei lavori disponibile nell'app desktop");
  if ((state.pdf || state.jobIds.length) && !(await askYes("Aprire un altro lavoro? Quello aperto verrà chiuso e i PDF non esportati andranno persi."))) return;
  const picked = await desk().pick_project(); // prima la scelta: annullando, il lavoro aperto resta com'è
  if (!picked.path) return;
  await api("desktop/close", {});
  Object.assign(state, { pdf: null, data: null, images: null, elements: [], selected: null, jobIds: [] });
  resetImpose();
  toast("Apertura del lavoro…");
  const r = await desk().open_project();
  if (r.error) { toast(r.error); await loadAssets(); return openWizard(); }
  await restoreProject(r.project);
  toast("Lavoro aperto: " + r.name);
}

$("#saveproject").onclick = saveProject;
for (const b of document.querySelectorAll(".openproject")) b.onclick = openProject;
