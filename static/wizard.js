// Nuovo lavoro: si sceglie il PDF (o se ne crea uno di prova), poi si lavora nel pannello di imposizione.
function openWizard() {
  $("#wizard").hidden = false;
  $("#wz-cancel").hidden = !(state.pdf || state.jobIds.length || val("input_id"));
}

async function receive(zone, file) {
  if (isProject(file)) { $("#wizard").hidden = true; return openProjectFile(file); }
  if (!file || zone.classList.contains("busy")) return;
  zone.classList.add("busy");
  try {
    const body = new FormData();
    body.append("file", file);
    const pdf = await uploadPdf(body);
    resetImpose(); // nuovo lavoro: valori di fabbrica
    await usePdf(pdf);
    $("#wizard").hidden = true;
  } catch { /* il messaggio è già mostrato da api() */ }
  finally { zone.classList.remove("busy"); }
}

for (const zone of document.querySelectorAll(".drop")) {
  const input = zone.querySelector("input");
  input.onchange = () => { receive(zone, input.files[0]); input.value = ""; };
  zone.ondragover = e => { e.preventDefault(); zone.classList.add("over"); };
  zone.ondragleave = () => zone.classList.remove("over");
  zone.ondrop = e => { e.preventDefault(); e.stopPropagation(); zone.classList.remove("over"); receive(zone, e.dataTransfer.files[0]); };
}
// un file lasciato fuori dal riquadro non deve far uscire dall'applicazione
for (const type of ["dragover", "drop"]) $("#wizard").addEventListener(type, e => e.preventDefault());

$("#wz-cancel").onclick = () => ($("#wizard").hidden = true);
$("#wz-logout").onclick = () => $("#logout").click();
// desktop: il nuovo lavoro chiude quello aperto (uno solo in memoria); sul server si può tornare indietro
$("#newjob").onclick = () => (isDesk && (state.pdf || state.jobIds.length || val("input_id")) ? closeWork() : openWizard());

// avvio: dopo il caricamento di tutti gli script
if (invite) showAuth(); else start().catch(() => {});
