const $ = s => document.querySelector(s);
let PX = 96 / 25.4; // pixel per mm, in base allo zoom
const state = { pdf: null, me: null, jobIds: [] };
let isDesk = false; // app desktop: un solo lavoro alla volta, salvataggio con dialogo nativo
const hashParams = new URLSearchParams(location.hash.slice(1));
const invite = hashParams.get("invite");

// textContent/value ovunque: nomi di colonne e file sono input non fidati
function h(tag, props = {}, ...kids) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids);
  return e;
}
// Sostituti di prompt() e confirm(): stessa finestra dell'app su server e desktop
function ask(message, value = "", { type = "text", input = true } = {}) {
  const d = $("#askdlg"), i = d.querySelector("input");
  d.querySelector("p").textContent = message;
  i.hidden = !input; i.type = type; i.value = value;
  d.returnValue = "";
  return new Promise(resolve => {
    d.onclose = () => resolve(d.returnValue === "ok" ? (input ? i.value : true) : null);
    d.showModal();
    if (input) i.select();
  });
}
const askYes = async message => (await ask(message, "", { input: false })) === true;
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg; t.hidden = false;
  clearTimeout(t.timer);
  t.timer = setTimeout(() => (t.hidden = true), 6000);
}
async function api(url, body, method) {
  const form = body instanceof FormData;
  const r = await fetch("/api/" + url, {
    method: method || (body ? "POST" : "GET"),
    headers: { "X-Requested-With": "vdp", ...(body && !form ? { "Content-Type": "application/json" } : {}) },
    body: form ? body : body && JSON.stringify(body),
  });
  if (!r.ok) {
    const e = (await r.json().catch(() => ({}))).error || "Errore " + r.status;
    if (r.status === 401 && url !== "login") showAuth();
    if (r.status === 401 && url === "me") throw new Error(e); // verifica di sessione all'avvio: niente avviso
    if (r.status === 402) checkLicense(); // licenza scaduta o revocata durante la sessione
    if (!url.startsWith("impose/")) toast(e); // l'anteprima mostra l'errore sul posto
    throw new Error(e);
  }
  return r.headers.get("content-type").startsWith("image/") ? r.blob() : r.json();
}

function authMode(mode) { $("#auth").hidden = mode !== "login"; }
let setupMode = false; // desktop, primo avvio: nessun cliente locale ancora
async function probeSetup() {
  const r = await fetch("/api/desktop/setup");
  return r.ok && (await r.json()).needed;
}
async function showAuth() {
  $("#app").hidden = true; $("#wizard").hidden = true;
  setupMode = await probeSetup();
  authMode("login");
  $("#company").hidden = !(invite || setupMode);
  $("#auth button").textContent = setupMode ? "Crea l'account" : invite ? "Registrati con l'invito" : "Entra";
}
$("#auth").onsubmit = async e => {
  e.preventDefault();
  const b = Object.fromEntries(new FormData(e.target));
  if (setupMode) { await api("desktop/setup", b); setupMode = false; return start(); }
  await api(invite ? "register" : "login", { ...b, token: invite });
  if (invite) location.href = "/"; else start();
};

const LICENSE_TEXT = {
  none: "Inserisci la chiave di licenza per attivare l'app.",
  trial: "Versione di prova.",
  expired: "Periodo di prova terminato: app in sola lettura. Inserisci la chiave di licenza per continuare.",
  invalid: "Licenza non valida: reinserisci la chiave.",
  readonly: "Licenza non verificabile da oltre 60 giorni: app in sola lettura. Connettiti a internet per rinnovarla.",
};
// Solo nella versione desktop: sul server l'endpoint non esiste e il banner resta nascosto
async function checkLicense() {
  const r = await fetch("/api/desktop/license");
  if (!r.ok) return;
  const { state, days_left } = await r.json();
  const box = $("#license");
  // finché l'app non è in produzione (versione 0.x) l'avviso di scadenza della prova non si mostra
  const { production } = await fetch("/api/version").then(v => v.json()).catch(() => ({ production: true }));
  box.hidden = state === "active" || (state === "trial" && !production);
  box.querySelector("p").textContent = state === "trial"
    ? `Versione di prova: ${days_left === 1 ? "ultimo giorno" : `ancora ${days_left} giorni`}. Inserisci la chiave per attivare la licenza.`
    : LICENSE_TEXT[state] || "";
  box.querySelector("form").hidden = state === "readonly";
  box.classList.toggle("trial", state === "trial");
  setReadOnly(!["active", "trial"].includes(state));
}
// Sola lettura: disattiva i comandi di scrittura (.wr) e il contenuto dell'area di lavoro
function setReadOnly(on) {
  document.body.classList.toggle("readonly", on);
  document.querySelectorAll("#app header .wr").forEach(e => (e.inert = on));
  document.querySelectorAll("#app > *:not(header):not(#license)").forEach(e => (e.inert = on));
}
$("#licform").onsubmit = async e => {
  e.preventDefault();
  const key = e.target.key.value.trim();
  try { await api("desktop/license/activate", { key }); e.target.reset(); await checkLicense(); toast("Licenza attivata"); }
  catch { /* errore già mostrato da api() */ }
};
// ---- Condizioni d'uso (solo desktop). Il server rifiuta comunque le scritture finché non sono accettate.
async function showTerms(mustAccept) {
  const box = $("#terms"), text = $("#terms-text");
  if (!text.childElementCount) text.innerHTML = await (await fetch("/static/termini.html")).text(); // file nostro
  const boxes = ["#terms-ok", "#terms-risk", "#terms-specific"].map(id => $(id));
  for (const b of boxes) { b.checked = false; b.disabled = true; }
  $("#terms-accept").disabled = true;
  for (const id of ["#terms-accept-box", "#terms-hint", "#terms-decline", "#terms-accept"]) $(id).hidden = !mustAccept;
  $("#terms-close").hidden = mustAccept;
  text.scrollTop = 0;
  box.hidden = false;
  text.focus();
  // le caselle si attivano solo dopo aver scorso tutto il testo
  const read = () => {
    if (text.scrollTop + text.clientHeight < text.scrollHeight - 8) return;
    for (const b of boxes) b.disabled = false;
    $("#terms-hint").textContent = "Spunta tutte e tre le caselle per accettare.";
  };
  text.onscroll = read;
  read(); // finestra abbastanza alta da mostrare tutto
  const all = () => ($("#terms-accept").disabled = !boxes.every(b => b.checked));
  for (const b of boxes) b.onchange = all;
  $("#terms-copy").onclick = async () => {
    const r = await window.pywebview?.api?.save_terms?.();
    if (r?.error) toast(r.error); else if (r?.saved) toast("Copia salvata in " + r.saved);
  };
  return new Promise(resolve => {
    $("#terms-close").onclick = () => { box.hidden = true; resolve(); };
    $("#terms-accept").onclick = async () => {
      const { version } = await (await fetch("/api/desktop/terms")).json();
      await api("desktop/terms", { version, risk: $("#terms-risk").checked, specific: $("#terms-specific").checked });
      box.hidden = true; resolve();
    };
    $("#terms-decline").onclick = () => {
      if (window.pywebview?.api?.quit) return window.pywebview.api.quit();
      $("#terms-hint").textContent = "Senza accettare le condizioni non è possibile usare Impose.";
    };
  });
}
async function ensureTerms() {
  const r = await fetch("/api/desktop/terms");
  if (r.ok && !(await r.json()).accepted) await showTerms(true);
}
// menu sul nome dell'app: Preferenze e Condizioni d'uso
const appMenu = (open) => { $("#appmenulist").hidden = !open; $("#appmenubtn").setAttribute("aria-expanded", String(open)); };
$("#appmenubtn").onclick = e => { e.stopPropagation(); appMenu($("#appmenulist").hidden); };
document.addEventListener("click", () => appMenu(false));
document.addEventListener("keydown", e => { if (e.key === "Escape") appMenu(false); });
$("#termsmenu").onclick = () => showTerms(false);
$("#termsbtn").onclick = () => { $("#prefsdlg").close(); showTerms(false); }; // il dialogo modale coprirebbe le condizioni

async function start() {
  state.me = await api("me");
  await checkLicense();
  $("#auth").hidden = true; $("#app").hidden = false;
  const desk = await fetch("/api/desktop/setup").then(r => r.ok ? r.json() : null).catch(() => null);
  isDesk = !!desk;
  document.body.classList.toggle("desk", isDesk);
  if (isDesk) await ensureTerms(); // prima di qualunque operazione sui file
  // ogni avvio parte pulito: lo stato dell'editor non sopravvive alla chiusura, i file rimasti sarebbero orfani
  if (isDesk) await api("desktop/close", {});
  // desktop di prova senza credenziali: un solo utente locale, niente inviti né uscita
  for (const id of ["#logout", "#wz-logout"]) $(id).hidden = !!desk?.auto;
  $("#invite").hidden = state.me.role !== "owner" || !!desk?.auto;
  $("#fontrow").hidden = state.me.role !== "owner";
  quota(); loadJobs();
  fillFonts($("#impose [name=stamp_font]"), state.me.fonts.includes("DejaVuSans") ? "DejaVuSans" : state.me.fonts[0]);
  await loadPrefs();
  await loadAssets();
  updateButtons();
  openWizard();
}
$("#up-font").onchange = async e => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  const f = new FormData();
  f.append("file", file);
  try {
    const r = await api("fonts", f);
    state.me.fonts = r.fonts;
    fillFonts($("#impose [name=stamp_font]"), $("#impose [name=stamp_font]").value);
    toast(`Font caricato: ${r.font}`);
  } catch (err) { toast(err); }
};
function fillFonts(select, selected) {
  select.replaceChildren(...state.me.fonts.map(f => h("option", { value: f }, f)));
  select.value = selected;
}
function quota() {
  const m = state.me;
  $("#quota").textContent = `${m.name} · ${m.used_pages}/${m.month_pages} pagine · ${Math.round(m.used_storage / 1048576)} MB`;
}

// PDF protetto: chiede la password e riprova. Non viene memorizzata né salvata nel browser.
async function uploadPdf(f) {
  for (let pw = "", i = 0; ; i++) {
    f.set("password", pw);
    try { return await api("upload/pdf", f); }
    catch (err) {
      if (!/protetto/.test(err.message) || i === 2) throw err;
      pw = (await ask("PDF protetto da password. Inserisci la password:", "", { type: "password" })) ?? "";
      if (!pw) throw err;
    }
  }
}
function queued({ id }) { state.jobIds.push(id); toast("PDF in preparazione: poi premi Esporta PDF"); refresh(); }

// Genera e salva: desktop = percorso chiesto subito, file copiato a fine lavoro; browser = download a fine lavoro
async function generateAndSave(makeJob, baseName) {
  const desk = window.pywebview?.api;
  let dest = null;
  if (desk) {
    const r = await desk.pick_pdf_path(baseName);
    if (!r.path) return;
    dest = r.path;
  }
  const { id } = await makeJob();
  state.jobIds.push(id);
  const btn = document.querySelector("#impose > .primary");
  if (btn) btn.disabled = true;
  try {
    for (;;) {
      await sleep(1200);
      await loadJobs();
      const j = lastJobs.find(x => x.id === id);
      if (!j) continue;
      if (btn) btn.textContent = j.status === "running" ? `${t("Genero il PDF")} ${Math.round(100 * j.done / j.pages)}%` : t("Genero il PDF");
      if (j.status === "failed") return toast(j.error || "Generazione non riuscita");
      if (j.status === "done" && j.output_id) {
        if (desk) {
          const r = await desk.save_pdf_to(j.output_id, dest);
          toast(r.error || "PDF salvato in " + r.saved);
        } else savePdf(j.output_id);
        return;
      }
    }
  } finally { if (btn) { btn.disabled = false; btn.textContent = t("Genera PDF imposto"); } }
}
const sleep = ms => new Promise(r => setTimeout(r, ms));

let known = [];
async function loadAssets() {
  known = await api("assets");
  fillFiles(known);
}
let outputs = 0, lastJobs = [];
// desktop: solo i PDF del lavoro aperto
const currentJobs = () => (isDesk ? lastJobs.filter(j => state.jobIds.includes(j.id)) : lastJobs);
async function loadJobs() {
  lastJobs = await api("jobs");
  const jobs = currentJobs();
  const list = jobs.map(j => {
    const label = { queued: "in coda", running: `${Math.round(100 * j.done / j.pages)}%`, done: "pronto", failed: "errore" }[j.status];
    const d = h("div", { className: "job" }, `${j.kind} · ${j.pages} pag. · ${label} `);
    if (j.output_id) {
      const b = h("button", { type: "button", className: "link" }, isDesk ? "Esporta…" : "Scarica");
      b.dataset.save = j.output_id; // delega: i nodi sono clonati nei due pannelli
      d.append(b);
    }
    if (j.error) d.append("\n" + j.error);
    return d;
  });
  for (const box of document.querySelectorAll(".jobs")) box.replaceChildren(...list.map(d => d.cloneNode(true)));
  const n = jobs.filter(j => j.output_id).length;
  if (n !== outputs) { outputs = n; loadAssets(); }
}
async function refresh() { loadJobs(); state.me = await api("me"); quota(); }
setInterval(() => !$("#app").hidden && !document.hidden && loadJobs(), 3000);

$("#invite").onclick = async () => {
  const email = await ask("Email da invitare", "", { type: "email" });
  if (!email) return;
  const { token } = await api("invites", { email });
  await ask("Copia e invia questo link (valido 7 giorni)", `${location.origin}/#invite=${token}`);
};
$("#logout").onclick = async () => { await api("logout", {}); showAuth(); };

// Salva: nel desktop un dialogo nativo sceglie dove; un link di download sostituirebbe la pagina (WKWebView)
async function savePdf(id) {
  const desk = window.pywebview?.api;
  if (!desk) return h("a", { href: `/api/assets/${id}/download`, download: "" }).click();
  const r = await desk.save_pdf(id);
  if (r.error) toast(r.error); else if (r.saved) toast("PDF salvato in " + r.saved);
}
document.addEventListener("click", e => {
  const b = e.target.closest("[data-save]");
  if (b) savePdf(b.dataset.save);
});
$("#savepdf").onclick = async () => {
  await loadJobs();
  const j = currentJobs()[0]; // il più recente
  if (!j) return toast("Genera prima il PDF");
  if (j.status === "failed") return toast(j.error || "Generazione non riuscita");
  if (!j.output_id) return toast("PDF in preparazione: attendi qualche secondo");
  savePdf(j.output_id);
};
// Chiudi: un solo lavoro in memoria. Nel desktop cancella i file del lavoro; sul server azzera solo la vista
async function closeWork() {
  if ((state.jobIds.length || val("input_id")) && !(await askYes("Chiudere il lavoro? I PDF non esportati andranno persi."))) return;
  if (isDesk) await api("desktop/close", {});
  Object.assign(state, { pdf: null, jobIds: [] });
  form.elements.input_id.value = "";
  resetImpose();
  await loadAssets(); loadJobs();
  openWizard();
}
$("#closejob").onclick = closeWork;

