// Nuovo lavoro: 1) PDF  2) Excel/CSV  3) editor. Il lavoro aperto resta intatto fino al passo 3.
let draft = {};

function openWizard() {
  draft = { elements: [] };
  $("#wizard").hidden = false;
  $("#wz-cancel").hidden = !(state.pdf && state.data);
  $("#wz-tpl").value = "";
  step(1);
}
function step(n) {
  $("#step1").hidden = n !== 1;
  $("#step2").hidden = n !== 2;
  for (const li of document.querySelectorAll(".steps li")) {
    li.className = Number(li.dataset.step) === n ? "now" : Number(li.dataset.step) < n ? "done" : "";
  }
  if (n !== 2) return;
  $("#wz-thumb").src = `/api/assets/${draft.pdf.id}/page/1`;
  $("#wz-name").textContent = draft.pdf.name;
  const p = draft.pdf.meta.pages[0];
  $("#wz-size").textContent = `${draft.pdf.meta.pages.length} pag. · ${p.trim[2].toFixed(1)} × ${p.trim[3].toFixed(1)} mm`;
}

async function receive(zone, file) {
  if (!file || zone.classList.contains("busy")) return;
  const kind = zone.dataset.kind, owner = draft;
  zone.classList.add("busy");
  try {
    const body = new FormData();
    body.append("file", file);
    const result = await api("upload/" + kind, body);
    if (owner !== draft) return; // procedura annullata durante il caricamento
    draft[kind] = result;
    loadAssets();
    kind === "pdf" ? step(2) : openJob();
  } catch { /* il messaggio è già mostrato da api() */ }
  finally { zone.classList.remove("busy"); }
}

function openJob() {
  Object.assign(state, { pdf: draft.pdf, data: draft.data, images: null, elements: draft.elements, selected: null });
  $("#page").value = $("#record").value = 1;
  $("#wizard").hidden = true;
  view("vdp"); // visibile prima di calcolare lo zoom "adatta"
  columns(); files(); showPage(); draw();
  const names = new Set(["numeratore", ...state.data.meta.columns.map(c => c.name)]);
  const missing = new Set(state.elements.flatMap(e => e.type === "image" ? [e.source]
    : [...(e.content || `<<${e.source || "numeratore"}>>`).matchAll(/<<([^<>]+)>>/g)].map(m => m[1].trim()))
    .filter(n => !names.has(n)));
  if (missing.size) toast("Colonne del modello assenti nel file: " + [...missing].join(", "));
}

for (const zone of document.querySelectorAll(".drop")) {
  const input = zone.querySelector("input");
  input.onchange = () => { receive(zone, input.files[0]); input.value = ""; };
  zone.ondragover = e => { e.preventDefault(); zone.classList.add("over"); };
  zone.ondragleave = () => zone.classList.remove("over");
  zone.ondrop = e => { e.preventDefault(); zone.classList.remove("over"); receive(zone, e.dataTransfer.files[0]); };
}
// un file lasciato fuori dal riquadro non deve far uscire dall'applicazione
for (const type of ["dragover", "drop"]) $("#wizard").addEventListener(type, e => e.preventDefault());

$("#wz-tpl").onchange = () => {
  const t = saved.find(t => t.id === $("#wz-tpl").value);
  if (!t) return;
  const pdf = known.find(a => a.id === t.pdf_id);
  if (!pdf) return toast("Il PDF del modello è scaduto");
  draft = { pdf, elements: structuredClone(t.spec.elements) };
  step(2);
};
$("#wz-back").onclick = openWizard;
$("#wz-cancel").onclick = () => ($("#wizard").hidden = true);
$("#wz-impose").onclick = () => { $("#wizard").hidden = true; view("impose"); };
$("#wz-logout").onclick = () => $("#logout").click();
// desktop: il nuovo lavoro chiude quello aperto (uno solo in memoria); sul server si può tornare indietro
$("#newjob").onclick = () => (isDesk && (state.pdf || state.jobIds.length) ? closeWork() : openWizard());
document.querySelector("[data-view=vdp]").addEventListener("click", () => {
  if (!state.pdf || !state.data) openWizard(); else showPage();
});
let resizing;
addEventListener("resize", () => {
  clearTimeout(resizing);
  resizing = setTimeout(() => { if ($("#zoom").value === "fit" && !$("#main").hidden) { showPage(); draw(); } }, 200);
});

// avvio: dopo il caricamento di tutti gli script
if (invite) showAuth(); else start().catch(() => {});
