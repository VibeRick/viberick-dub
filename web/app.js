import { LANG } from "./langs.js?v=1";

// Recorded review mode stays local: no Firebase SDK, listeners or generation requests.
const LOCAL = window.LOCAL_JOB || null;
const reviewParam = new URLSearchParams(location.search).get("review");
const recordedMode = Boolean(LOCAL || reviewParam);
let db, doc, collection, query, where, orderBy, onSnapshot, getDocs, getDoc, limit;
if (!recordedMode) {
  const {
    initializeApp
  } = await import("https://www.gstatic.com/firebasejs/11.0.2/firebase-app.js");
  const firestore = await import("https://www.gstatic.com/firebasejs/11.0.2/firebase-firestore.js");
  ({
    doc,
    collection,
    query,
    where,
    orderBy,
    onSnapshot,
    getDocs,
    getDoc,
    limit
  } = firestore);
  // Public web config (identifies the project; access is governed by firestore.rules).
  const app = initializeApp({
    apiKey: "AIzaSyD5X1nhzZRX4CSpOErW8QiWogfZWWx8hD0",
    authDomain: "viberick-84abf.firebaseapp.com",
    projectId: "viberick",
    storageBucket: "viberick.firebasestorage.app",
    messagingSenderId: "533986569528",
    appId: "1:533986569528:web:f6a5a786be2468192a65cd",
  });
  db = firestore.getFirestore(app);
}

const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;"
} [c]));
const mmss = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2,"0")}`;
// Presenter key: open the site once with ?key=… and later requests skip the shared daily caps.
const DEMO_KEY = (() => {
  try {
    const q = new URLSearchParams(location.search), k = q.get("key");
    if (k) {
      localStorage.setItem("dub-demo-key", k);
      q.delete("key");
      history.replaceState({}, "", location.pathname + (q.toString() ? "?" + q : "") + location.hash);
    }
    return localStorage.getItem("dub-demo-key") || "";
  } catch { return ""; }
})();
const demoHeaders = () => DEMO_KEY ? {"X-Demo-Key": DEMO_KEY} : {};
const safeUrl = value => {
  if (typeof value !== "string" || !value.trim()) return "";
  try {
    const u = new URL(value, location.href);
    return ["http:", "https:"].includes(u.protocol) ? u.href : "";
  } catch {
    return "";
  }
};
const motion = () => matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
let userScrolled = 0;
let unsub = [],
  generation = 0,
  mediaGeneration = 0,
  wantedTime = 0,
  wantedPlaying = false;
let state = {
  job: null,
  events: [],
  lines: {},
  track: "orig",
  lineLang: null,
  selected: 0
};

function lineChanges(row) {
  const actions = row.actions || [];
  const recovered = row.ok === true && actions.some(action => action.do === "check" && action.ok === false);
  return {
    recovered,
    timing: actions.some(action => ["shorten", "lengthen"].includes(action.do)),
    rewritten: actions.some(action => ["shorten", "lengthen"].includes(action.do) && action.kept),
    translation: !recovered && actions.some(action => action.do === "retranslate")
  };
}

function timelineChange(row, original) {
  if (original) return {
    className: "",
    label: ""
  };
  const change = lineChanges(row);
  return {
    className: change.recovered || change.rewritten ? "repaired" : change.timing ? "refined" : "",
    label: [change.recovered ? "failed check recovered" : "", change.rewritten ? "rewritten to fit" : change.timing ? "timing refined" : "", change.translation ? "translation revised" : ""].filter(Boolean).join(", ")
  };
}
const repaired = r => lineChanges(r).recovered || (r.actions || []).some(a => ["lengthen", "shorten"].includes(a.do) && a.kept);
// Native engine (DUB_ENGINE=native): Gemini makes the lines, the code measures and rewrites; there is no listening check.
const isNative = () => state.events.some(e => e.kind === "directed") || Boolean(state.job?.report?.langs?.some(x => x.engine === "native"));
const pct = x => `${Math.round(100 * x)}%`;
const activeLang = () => state.track !== "orig" && state.lines[state.track] ? state.track : state.lineLang || Object.keys(state.lines)[0];
const rows = l => state.lines[l]?.rows || [];
const duration = () => state.job?.report?.duration || Math.max(0, ...Object.values(state.lines).flatMap(x => (x.rows || []).map(r => r.source_end ?? r.end ?? r.start + r.slot))) || 180;
const sourceStart = r => r.source_start ?? r.start;
const sourceEnd = r => r.source_end ?? r.end ?? r.start + r.slot;
const timed = r => Number.isFinite(r.source_start) && Number.isFinite(r.dub_start ?? r.start) && Number.isFinite(r.dub_end ?? r.end);
const interval = (r, original = false) => original || !timed(r) ? [sourceStart(r), sourceEnd(r)] : [r.dub_start ?? r.start, r.dub_end ?? r.end];

function tokenFor(id) {
  try {
    return localStorage.getItem(`dub-token:${id}`) || "";
  } catch {
    return "";
  }
}
const PENDING_CREATE_KEY = "dub:pending-create:v1";

function canonicalCreateBody(url, langs, context = "") {
  const body = { url: url.trim(), langs: [...new Set(langs)].sort() };
  const note = context.trim().replace(/\s+/g, " ");
  if (note) body.context = note;
  return JSON.stringify(body);
}

function parsePendingCreate(raw) {
  try {
    const pending = JSON.parse(raw);
    if (!pending || typeof pending.body !== "string" || typeof pending.key !== "string" || !/^[a-f0-9]{64}$/.test(pending.ownerToken)) return null;
    const body = JSON.parse(pending.body);
    if (typeof body.url !== "string" || !Array.isArray(body.langs) || !body.langs.length || body.langs.some(lang => typeof lang !== "string")) return null;
    if (canonicalCreateBody(body.url, body.langs) !== pending.body) return null;
    return pending;
  } catch {
    return null;
  }
}

function makePendingCreate(body, existing, uuid, randomBytes) {
  if (existing?.body === body) return existing;
  return {
    body,
    key: uuid(),
    ownerToken: Array.from(randomBytes(), byte => byte.toString(16).padStart(2, "0")).join("")
  };
}
let pendingCreate = null;
try {
  pendingCreate = parsePendingCreate(localStorage.getItem(PENDING_CREATE_KEY));
} catch {}
let creating = false;

function currentCreateBody() {
  return canonicalCreateBody($("#url").value, [...document.querySelectorAll("#langs input:checked")].map(x => x.value), $("#context").value);
}

function renderPendingCreate() {
  $("#pending-create").hidden = recordedMode || !pendingCreate;
  if (pendingCreate) {
    const body = JSON.parse(pendingCreate.body);
    $("#pending-create-description").textContent = `Saved request: ${body.url} (${body.langs.map(lang=>LANG[lang]||lang).join(", ")})`;
  }
  $("#resume-create").disabled = creating;
  if (!creating) $("#go").textContent = pendingCreate ? (currentCreateBody() === pendingCreate.body ? "Resume this request" : "Start different dub") : "Start dubbing";
}
async function createFromBody(requestBody) {
  if (recordedMode || creating) return;
  const err = $("#err");
  err.hidden = true;
  creating = true;
  $("#go").disabled = true;
  $("#go").textContent = "Starting…";
  try {
    const saved = makePendingCreate(requestBody, pendingCreate, () => crypto.randomUUID(), () => crypto.getRandomValues(new Uint8Array(32)));
    // Persist recovery material before dispatch. Storage failure must not create an unrecoverable job.
    try {
      localStorage.setItem(PENDING_CREATE_KEY, JSON.stringify(saved));
    } catch {
      throw Error("Browser storage is unavailable. Enable it before creating a dub so this request can be recovered.");
    }
    pendingCreate = saved;
    renderPendingCreate();
    const response = await fetch("/api/jobs", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...demoHeaders(),
        "Idempotency-Key": saved.key,
        "X-Job-Token": saved.ownerToken
      },
      body: saved.body
    });
    const body = await response.json();
    if (!response.ok) throw Error(typeof body.detail === "string" ? body.detail : "Could not start the job. Resume the saved request to try again.");
    if (!body.id) throw Error("The server response did not contain a job. Resume the saved request to recover it.");
    // Keep pending recovery intact until durable owner access has been saved.
    localStorage.setItem(`dub-token:${body.id}`, body.owner_token || saved.ownerToken);
    localStorage.removeItem(PENDING_CREATE_KEY);
    pendingCreate = null;
    history.pushState({}, "", `?job=${encodeURIComponent(body.id)}`);
    open(body.id);
  } catch (error) {
    err.textContent = error.message;
    err.hidden = false;
  } finally {
    creating = false;
    $("#go").disabled = false;
    renderPendingCreate();
  }
}
// Upload: the API signs a PUT URL, the browser sends the file straight to the bucket, and the job then uses
// the returned gs:// source in place of a link.
const MAX_UPLOAD = 2 * 1024 ** 3;
const size = n => n >= 1024 ** 3 ? `${(n / 1024 ** 3).toFixed(1)} GB` : n >= 1024 ** 2 ? `${Math.round(n / 1024 ** 2)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
let uploadXhr = null;
function clearFile() {
  uploadXhr?.abort();
  uploadXhr = null;
  $("#src").dataset.mode = "";
  $("#filecard").hidden = true;
  $("#url").value = "";
  $("#file").value = "";
  $("#go").disabled = false;
}
async function uploadFile(file) {
  const status = $("#upload-status"), fill = $("#fc-fill");
  const audio = file.type.startsWith("audio/") || /\.(mp3|wav|m4a|aac|flac|ogg|opus)$/i.test(file.name);
  $("#err").hidden = true;
  if (!audio && !file.type.startsWith("video/") && !/\.(mp4|mov|m4v|webm|mkv|avi)$/i.test(file.name)) {
    $("#err").textContent = "That is not a video or audio file.";
    $("#err").hidden = false;
    return;
  }
  if (file.size > MAX_UPLOAD) {
    $("#err").textContent = `That file is ${size(file.size)}. The limit is 2 GB.`;
    $("#err").hidden = false;
    return;
  }
  uploadXhr?.abort();
  $("#src").dataset.mode = "file";
  $("#filecard").hidden = false;
  $("#filecard").dataset.state = "up";
  $("#fc-kind").textContent = audio ? "Audio" : "Video";
  $("#fc-name").textContent = file.name;
  $("#url").value = "";
  fill.style.width = "0%";
  status.textContent = `Uploading · ${size(file.size)}`;
  $("#go").disabled = true;
  try {
    const type = file.type || "application/octet-stream";
    const r = await fetch("/api/uploads", {method: "POST", headers: {"Content-Type": "application/json", ...demoHeaders()},
      body: JSON.stringify({filename: file.name, content_type: type, size: file.size})});
    const u = await r.json().catch(() => ({}));
    if (!r.ok) throw Error(typeof u.detail === "string" ? u.detail : "Could not start the upload.");
    await new Promise((resolve, reject) => {
      const x = uploadXhr = new XMLHttpRequest();
      x.open("PUT", u.upload_url);
      x.setRequestHeader("Content-Type", u.content_type);
      // The signed URL covers these headers (the approved size), so the PUT must send them back unchanged.
      Object.entries(u.headers || {}).forEach(([k, v]) => { if (!/^(host|content-type)$/i.test(k)) x.setRequestHeader(k, v); });
      x.upload.onprogress = e => { if (!e.lengthComputable) return; const pct = Math.round(e.loaded / e.total * 100); fill.style.width = pct + "%"; status.textContent = `Uploading · ${pct}% of ${size(file.size)}`; };
      x.onload = () => x.status < 300 ? resolve() : reject(Error(`Upload failed (${x.status}).`));
      x.onerror = () => reject(Error("Upload failed. Check the connection and try again."));
      x.onabort = () => reject(Error("aborted"));
      x.send(file);
    });
    $("#url").value = u.source;
    fill.style.width = "100%";
    $("#filecard").dataset.state = "ok";
    status.textContent = `Uploaded · ${size(file.size)}. Choose languages and start dubbing.`;
    $("#go").disabled = false;
  } catch (error) {
    if (error.message === "aborted") return;
    $("#filecard").dataset.state = "err";
    status.textContent = error.message;
    $("#go").disabled = false;
  } finally {
    renderPendingCreate();
  }
}
$("#file").addEventListener("change", e => { if (e.target.files[0]) uploadFile(e.target.files[0]); });
$("#fc-remove").addEventListener("click", () => { clearFile(); $("#url").focus(); });
// Drop anywhere on the page: a file dragged onto the browser should never navigate away from the form.
let dragDepth = 0;
const hasFiles = e => [...(e.dataTransfer?.types || [])].includes("Files");
addEventListener("dragenter", e => { if (!hasFiles(e) || $("#landing").hidden) return; e.preventDefault(); dragDepth++; document.body.classList.add("dragging"); });
addEventListener("dragover", e => { if (hasFiles(e)) e.preventDefault(); });
addEventListener("dragleave", e => { if (!hasFiles(e)) return; if (--dragDepth <= 0) { dragDepth = 0; document.body.classList.remove("dragging"); } });
addEventListener("drop", e => {
  if (!hasFiles(e)) return;
  e.preventDefault();
  dragDepth = 0;
  document.body.classList.remove("dragging");
  if ($("#landing").hidden || recordedMode) return;
  const file = e.dataTransfer.files[0];
  if (!file) return;
  $("#try").scrollIntoView({behavior: "smooth", block: "center"});
  uploadFile(file);
});
const MAX_LANGS = 10;
function addLangOption(code, checked) {
  let input = document.querySelector(`#langs input[value="${CSS.escape(code)}"]`);
  if (!input) {
    const label = document.createElement("label");
    label.innerHTML = `<input type="checkbox" value="${esc(code)}"><span lang="${esc(code)}">${esc(LANG[code] || code)}</span>`;
    $("#lang-add").before(label);
    input = label.querySelector("input");
  }
  input.checked = checked;
}
// "More languages": type a name in any script or in English ("spanish", "Español", "es"); up to 8 matches show.
const englishName = (() => { try { const d = new Intl.DisplayNames(["en"], { type: "language" }); return c => { try { return d.of(c) || ""; } catch { return ""; } }; } catch { return () => ""; } })();
const ALL_LANGS = Object.keys(LANG).map(c => ({ c, n: LANG[c], e: englishName(c) }));
let langActive = 0, langItems = [];
function renderLangList() {
  const box = $("#more-langs"), list = $("#lang-list"), q = box.value.trim().toLowerCase();
  const chosen = c => Boolean(document.querySelector(`#langs input[type=checkbox][value="${CSS.escape(c)}"]`));   // already a chip
  langItems = ALL_LANGS.filter(x => !chosen(x.c) && (!q || x.n.toLowerCase().includes(q) || x.e.toLowerCase().includes(q) || x.c.toLowerCase() === q)).slice(0, 8);
  langActive = Math.min(langActive, Math.max(0, langItems.length - 1));
  list.innerHTML = langItems.length ? langItems.map((x, i) => `<li role="option" id="lang-opt-${i}" data-c="${esc(x.c)}" aria-selected="${i === langActive}"><span lang="${esc(x.c)}">${esc(x.n)}</span>${x.e && x.e !== x.n ? `<small>${esc(x.e)}</small>` : ""}</li>`).join("") : '<li class="none">No language matches</li>';
  list.hidden = false;
  box.setAttribute("aria-expanded", "true");
  box.setAttribute("aria-activedescendant", langItems.length ? `lang-opt-${langActive}` : "");
}
function closeLangList() { $("#lang-list").hidden = true; $("#more-langs").setAttribute("aria-expanded", "false"); }
function pickLang(code) {
  addLangOption(code, true);
  $("#more-langs").value = "";
  langActive = 0;
  closeLangList();
  renderPendingCreate();
}
$("#more-langs").addEventListener("focus", renderLangList);
$("#more-langs").addEventListener("input", () => { langActive = 0; renderLangList(); });
$("#more-langs").addEventListener("blur", () => setTimeout(closeLangList, 120));
$("#more-langs").addEventListener("keydown", e => {
  if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); langActive = (langActive + (e.key === "ArrowDown" ? 1 : -1) + langItems.length) % Math.max(1, langItems.length); renderLangList(); $("#lang-list [aria-selected=true]")?.scrollIntoView({ block: "nearest" }); }
  else if (e.key === "Enter") { e.preventDefault(); if (langItems[langActive]) pickLang(langItems[langActive].c); }
  else if (e.key === "Escape") { e.target.value = ""; closeLangList(); }
});
$("#lang-list").addEventListener("mousedown", e => { const li = e.target.closest("li[data-c]"); if (li) { e.preventDefault(); pickLang(li.dataset.c); } });
$("#new").addEventListener("submit", e => {
  e.preventDefault();
  if (recordedMode) return;
  const body = currentCreateBody();
  const count = JSON.parse(body).langs.length;
  if (!count || count > MAX_LANGS) {
    $("#err").textContent = count ? `Pick up to ${MAX_LANGS} languages per video.` : "Pick at least one language.";
    $("#err").hidden = false;
    return;
  }
  savePrefs(JSON.parse(body).langs);
  createFromBody(body);
});
// Remember the last languages and caption choice on this browser only.
function savePrefs(langs) {
  if (!langs) try { langs = JSON.parse(localStorage.getItem("dub-prefs") || "{}").langs; } catch {}
  try { localStorage.setItem("dub-prefs", JSON.stringify({ langs, captions: $("#caption-mode")?.value, source: $("#source-subs")?.checked })); } catch {}
}
(function loadPrefs() {
  let p = null;
  try { p = JSON.parse(localStorage.getItem("dub-prefs") || "null"); } catch {}
  if (!p) return;
  if (Array.isArray(p.langs) && p.langs.length) {
    document.querySelectorAll("#langs input[type=checkbox]").forEach(input => input.checked = false);
    p.langs.filter(code => LANG[code]).slice(0, MAX_LANGS).forEach(code => addLangOption(code, true));
  }
  if (p.captions && $("#caption-mode")) $("#caption-mode").value = p.captions;
  if (typeof p.source === "boolean" && $("#source-subs")) $("#source-subs").checked = p.source;
})();
$("#resume-create").onclick = () => {
  if (!pendingCreate || creating) return;
  const body = JSON.parse(pendingCreate.body);
  $("#url").value = body.url;
  $("#context").value = body.context || "";
  document.querySelectorAll("#langs input[type=checkbox]").forEach(input => input.checked = false);
  body.langs.forEach(code => addLangOption(code, true));
  createFromBody(pendingCreate.body);
};
$("#new").addEventListener("input", renderPendingCreate);
$("#new").addEventListener("change", renderPendingCreate);
renderPendingCreate();

function open(id) {
  unsub.forEach(u => u());
  unsub = [];
  const gen = ++generation;
  mediaGeneration++;
  state = {
    job: null,
    events: [],
    lines: {},
    track: "orig",
    lineLang: null,
    selected: 0
  };
  wantedTime = 0;
  wantedPlaying = false;
  $("#studio").hidden = false;
  document.body.classList.add("in-studio");
  heroPause();
  openStages = null;
  renderLog();
  $("#j-title").textContent = "Opening…";
  $("#j-status").textContent = "Connecting";
  $("#ph-text").textContent = "Starting a worker";
  $("#line-dock").prepend($("#line-detail"));
  $("#tx").innerHTML = '<li class="muted pad">The script appears here once the video has been transcribed and translated.</li>';
  $("#inspector").innerHTML = "";
  $("#studio").dataset.phase = "working";
  setTab("agent");
  tabChosen = false;
  ["#lines-wrap", "#timeline-wrap"].forEach(s => $(s).hidden = true);
  ["#stats", "#tracks", "#downloads", "#result-summary"].forEach(s => $(s).innerHTML = "");
  const v = $("#video");
  v.pause();
  v.removeAttribute("src");
  delete v.dataset.url;
  v.innerHTML = "";
  v.load();
  $("#ph").hidden = false;
  $("#review-context").hidden = true;
  $("#speaker-legend").hidden = true;
  $("#stats-provenance").hidden = true;
  $("#caption-target").textContent = "Captions appear here during playback.";
  $("#caption-source").textContent = "";
  window.scrollTo({top: 0});
  const ref = doc(db, "jobs", id);
  const failed = () => {
    $("#j-status").textContent = "Could not load job data. Reload to try again.";
  };
  unsub.push(onSnapshot(ref, snap => {
    if (gen !== generation) return;
    if (!snap.exists()) {
      $("#j-title").textContent = "Job not found";
      $("#j-status").textContent = "Check the link, or open a finished dub.";
      $("#ph-text").textContent = "There is no job at this link";
      $("#ph-why").innerHTML = '<a href="/#examples" style="color:#fff">Open a finished dub</a> or <a href="/#try" style="color:#fff">dub a video</a>.';
      $("#studio").dataset.phase = "missing";
      return;
    }
    state.job = {
      id,
      ...snap.data()
    };
    renderJob();
  }, failed));
  unsub.push(onSnapshot(query(collection(ref, "events"), orderBy("t")), snap => {
    if (gen !== generation) return;
    state.events = snap.docs.map(d => d.data());
    renderSteps();
    renderInspector();
  }, failed));
  unsub.push(onSnapshot(collection(ref, "lines"), snap => {
    if (gen !== generation) return;
    state.lines = Object.fromEntries(snap.docs.map(d => [d.id, d.data()]));
    renderContent();
    renderJob();
    restoreOwnerPreview(id, gen);
  }, failed));
}

function mergeRecoveredPreview(draft, editId, edit) {
  // A text-only local draft must not hide a server-side active preview after reload.
  if (draft?.id && draft.id !== editId && ["queued", "running", "ready", "error"].includes(draft.preview?.status)) return null;
  return {
    ...draft,
    text: edit.text,
    revision: edit.revision,
    id: editId,
    preview: edit,
    submitting: false,
    restored: true
  };
}

function restoreOwnerPreview(id, gen) {
  if (!tokenFor(id) || state.editListener) return;
  state.editListener = true;
  unsub.push(onSnapshot(query(collection(db, "jobs", id, "edits"), orderBy("created", "desc"), limit(1)), snap => {
    if (gen !== generation) return;
    const latest = snap.docs[0];
    if (!latest) return;
    const edit = latest.data();
    if (!["queued", "running", "ready", "error"].includes(edit.status)) return;
    const key = `${id}:${edit.lang}:${edit.line_id}`;
    const merged = mergeRecoveredPreview(edits.get(key), latest.id, edit);
    if (!merged) return;
    edits.set(key, merged);
    state.lineLang = edit.lang;
    state.track = edit.lang;
    const index = rows(edit.lang).findIndex(r => r.id === edit.line_id);
    if (index >= 0) state.selected = index;
    renderJob();
  }, () => {}));
}

function openLocal(L) {
  state = {
    job: L.job,
    events: L.events,
    lines: L.lines,
    track: "en",
    lineLang: null,
    selected: 0
  };
  $(".hero").hidden = true;
  $("#examples").hidden = true;
  $("#how").hidden = true;
  document.querySelectorAll('.bar nav a').forEach(link => link.hidden = true);
  $("#studio").hidden = false;
  document.body.classList.add("in-studio");
  renderJob();
  renderLog();
  renderSteps();
  renderContent();
}

function renderJob() {
  const j = state.job;
  if (!j) return;
  $("#worker-check").hidden = recordedMode || !tokenFor(j.id) || !looksStalled(j);
  $("#j-title").textContent = j.title || j.report?.title || j.url;
  $("#source-caption-note").textContent = j.source_captioned === false ?
    "Caption-free source. Choose below-video or on-video captions without overlapping the original speech captions." :
    "Text burned into the original video cannot be removed by this player. For a clean dub, use a source without burned-in captions.";
  // Uploads have no public source page; other links are named for what they are.
  const yt = /^https:\/\/(www\.)?(youtube\.com|youtu\.be)\//.test(j.url || ""), web = /^https?:\/\//.test(j.url || "");
  $("#j-yt").hidden = !web;
  $("#j-yt").textContent = yt ? "Source on YouTube" : "Source link";
  if (web) $("#j-yt").href = safeUrl(j.url);
  const context = [],
    concise = [];
  if (j.source_interval && Number.isFinite(j.source_interval.start) && Number.isFinite(j.source_interval.end)) concise.push(`${Math.round(j.source_interval.end-j.source_interval.start)}-second excerpt`);
  const people = Object.values(j.report?.speakers || j.speakers || {});
  if (people.length && people.every(person => person?.voice_type === "preset")) concise.push("AI preset voices");
  if (j.source_interval && Number.isFinite(j.source_interval.start) && Number.isFinite(j.source_interval.end)) concise.push(`Source ${mmss(j.source_interval.start)}–${mmss(j.source_interval.end)}`);
  if (j.voice_disclosure) context.push(j.voice_disclosure);
  if (j.alignment_provenance) context.push(`Source alignment: ${j.alignment_provenance}.`);
  if (j.validation_scope === "prepared_source_turns") context.push("Generation validation from prepared speaker turns. This sample does not demonstrate automatic transcription or speaker identification.");
  $("#review-context").hidden = !context.length && !concise.length;
  $("#review-context").innerHTML = `${concise.length?`<p class="review-summary">${esc(concise.join(" · "))}</p>`:""}${context.length?`<details><summary>Sample details</summary><div>${context.map(text=>`<p>${esc(text)}</p>`).join("")}</div></details>`:""}`;
  const running = !recordedMode && ["running", "queued"].includes(j.status);
  $("#j-status").textContent = ({
    done: "Finished",
    partial: "Partially finished · review failed languages",
    error: "Job failed",
    queued: liveStatus(j),
    running: liveStatus(j)
  })[j.status] || j.status;
  $("#activity-mode").textContent = running ? "Live. Each step fills in as the agent finishes it, and a language becomes playable as soon as it is mixed." : j.status === "error" ? "This job stopped before the end. Here is how far the agent got." : "What the agent did on this video, step by step. Open a step to see the detail.";
  $("#live-dot").classList.toggle("live", running);
  if (recordedMode) {
    $("#j-status").textContent = "Recorded local run · Review mode";
    $("#activity-mode").textContent = "Archived events from the supplied run. This view does not start generation or connect to live job data.";
  }
  const hasLines = Object.keys(state.lines).length > 0;
  $("#studio").dataset.phase = running ? (hasLines ? "partial" : "working") : j.status === "error" && !hasLines ? "failed" : "done";
  if (!tabChosen) setTab(hasLines && !running ? "script" : "agent");
  $("#ph-why").textContent = running ? stageWhy(j.stage) : "";
  const thumb = safeUrl(j.thumbnail || "");
  $("#ph-img").hidden = !thumb;   // uploads have no thumbnail; never show a broken image
  if (thumb) $("#ph-img").src = thumb; else $("#ph-img").removeAttribute("src");
  $("#ph-text").textContent = j.status === "error" ? "This job failed. Please create a new job." :
    !j.stage || j.stage === "Queued" ? "Starting a worker" : j.stage;
  if (j.outputs) {
    renderTracks();
    renderStats();
  }
  renderSteps();
  renderOutcome();
}

// Mirrors the server's stale rule (server/app.py: QUEUE_TIMEOUT_SEC 600, LEASE_SEC 180).
let tabChosen = false;
function setTab(name) {
  $("#studio").dataset.tab = name;
  document.querySelectorAll(".sheet-tabs [role=tab]").forEach(b => b.setAttribute("aria-selected", b.dataset.tab === name));
}
document.querySelectorAll(".sheet-tabs [role=tab]").forEach(b => b.onclick = () => {
  tabChosen = true;
  setTab(b.dataset.tab);
});
// One plain sentence about what the agent is doing right now, so a wait reads as work.
function stageWhy(stage) {
  const s = String(stage || "").toLowerCase();
  const table = [
    ["download", "Fetching the first three minutes of the video."],
    ["transcrib", "Chirp 3 is timing every word and telling the speakers apart."],
    ["separat", "Lifting the voice off the music, so the music can stay under the dub."],
    ["proofread", "Gemini listens to the audio and corrects names and jargon in the transcript."],
    ["brief", "Gemini writes the brief every translation follows: topic, tone, and how each term is rendered."],
    ["translat", "Each sentence is rewritten to fit the time the speaker actually took."],
    ["generat", "Speaking every line in the matched voice."],
    ["speech", "Speaking every line in the matched voice."],
    ["check", "Gemini listens to each spoken line and sends back the ones that are wrong."],
    ["mix", "Placing the lines on the original timeline over the music."],
  ];
  return (table.find(([k]) => s.includes(k)) || [0, "A Cloud Run worker starts just for this video, usually within seconds (up to a minute and a half right after an update)."])[1];
}

function looksStalled(j) {
  const now = Date.now() / 1000;
  if (j.status === "queued") return now > (j.created || now) + 600;
  if (j.status === "running") return now > (j.lease_until || (j.heartbeat || j.started || now) + 180);
  return false;
}
// Elapsed time and the stalled check change without a Firestore update.
setInterval(() => {
  const j = state.job;
  if (recordedMode || !j || !["queued", "running"].includes(j.status)) return;
  $("#j-status").textContent = liveStatus(j);
  $("#worker-check").hidden = !tokenFor(j.id) || !looksStalled(j);
}, 1000);
function liveStatus(j) {
  const stage = j.stage && j.stage !== "Queued" ? j.stage : "Starting a worker";
  return `${stage} · ${mmss(Math.max(0, Date.now() / 1000 - (j.created || Date.now() / 1000)))}`;
}

$("#worker-check").onclick = async () => {
  const j = state.job,
    button = $("#worker-check"),
    message = $("#worker-check-status");
  if (recordedMode || !j || !tokenFor(j.id)) return;
  button.disabled = true;
  message.hidden = false;
  message.textContent = "Checking worker status…";
  try {
    const response = await fetch(`/api/jobs/${encodeURIComponent(j.id)}/reconcile`, {
      method: "POST",
      headers: {
        "X-Job-Token": tokenFor(j.id)
      }
    });
    if (!response.ok) throw Error("Could not check this worker. Reload and try again.");
    message.textContent = "Worker status checked. Expired processing is marked failed; a failed preview can be discarded.";
  } catch (error) {
    message.textContent = error.message;
  } finally {
    button.disabled = false;
  }
};

function languageOutcome(job, language, lineData) {
  const output = job.outputs || {};
  const available = Boolean(output[`video.${language}.mp4`] || output[`dub.${language}.m4a`]);
  const report = (job.report?.langs || []).find(item => item.lang === language) || job.language_reports?.[language];
  const rows = lineData?.rows;
  const flags = rows?.length ? rows.filter(row => row.ok !== true).length :
    Number.isFinite(report?.lines) && Number.isFinite(report?.ok) ? Math.max(0, report.lines - report.ok) : null;
  const failed = (job.report?.failures || []).some(item => item.lang === language);
  const running = ["queued", "running"].includes(job.status);
  return { available, flags, label: available ? flags > 0 ? "Needs attention" : flags === 0 ? "Checks passed" : "Checks unavailable" : failed || !running ? "Unavailable" : "Processing" };
}

function renderOutcome() {
  const j = state.job;
  if (!j) return;
  const source = j.report?.src || j.src;
  const languages = [...new Set([...(j.langs || []), ...(j.report?.langs || []).map(item => item.lang), ...Object.keys(state.lines)])].filter(lang => lang !== source);
  const results = languages.map(lang => languageOutcome(j, lang, state.lines[lang]));
  document.querySelectorAll(".download-status[data-language]").forEach(element => {
    const result = languageOutcome(j, element.dataset.language, state.lines[element.dataset.language]);
    element.textContent = result.label;
    element.classList.toggle("flagged", result.flags > 0);
  });
  const ready = results.filter(item => item.available).length;
  const flags = results.reduce((total, item) => total + (item.flags || 0), 0);
  const unavailable = results.filter(item => item.label === "Unavailable").length;
  const pending = results.filter(item => item.label === "Processing").length;
  const unknown = results.filter(item => item.available && item.flags === null).length;
  const notes = [];
  if (ready) notes.push(`${ready} language version${ready === 1 ? "" : "s"} available.`);
  if (flags) notes.push(`${flags} line${flags === 1 ? " needs" : "s need"} attention. Open quality checks before using affected tracks.`);
  if (unavailable) notes.push(`${unavailable} language version${unavailable === 1 ? " is" : "s are"} unavailable.`);
  if (pending) notes.push(`${pending} still processing.`);
  if (unknown) notes.push("Some outputs have no loaded quality results yet.");
  if (ready && !flags && !unavailable && !unknown) notes.push("Switch languages to listen, then download. Automated checks are not a human quality guarantee.");
  $("#result-summary").textContent = notes.join(" ") || "Your language versions will appear here as they finish.";
  $("#result-summary").classList.toggle("needs-attention", flags > 0 || unavailable > 0);
}

function renderTracks() {
  const j = state.job;
  if (!j?.outputs) return;
  const focusedTrack = $("#tracks").contains(document.activeElement) ? document.activeElement.dataset.l : null;
  const out = j.outputs;
  const available = Object.keys(out).filter(k => /^video\..+\.mp4$/.test(k)).map(k => k.slice(6, -4));
  const requested = [...new Set([...(j.langs || []), ...(j.report?.langs || []).map(l => l.lang), ...Object.keys(state.lines), ...available.filter(x => x !== "orig")])].filter(l => l !== (j.report?.src || j.src));
  if (!state.trackChosen && state.track === "orig") {
    const firstDub = ["en", "ja", "zh-Hans", "ko"].find(l => l !== (j.report?.src || j.src) && available.includes(l));
    if (firstDub) state.track = state.lineLang = firstDub;
  }
  if (!available.includes(state.track) && available.length) state.track = available.includes("orig") ? "orig" : available[0];
  $("#tracks").innerHTML = ["orig", ...requested].map(l => {
    const ready = available.includes(l);
    const ls = j.language_states?.[l] || (j.completed_langs?.includes(l) ? "Finished" : j.language_reports?.[l]?.status || j.status);
    return `<button data-l="${esc(l)}" aria-pressed="${l===state.track}" ${ready?"":"disabled"}>${esc(l==="orig"?"Original · "+(LANG[j.report?.src||j.src]||"source"):LANG[l]||l)}${ready?"":`<small>${esc(typeof ls==="string"?ls:ls?.status||"Pending")}</small>`}</button>`;
  }).join("");
  $("#tracks").querySelectorAll("button").forEach(b => b.onclick = () => selectTrack(b.dataset.l));
  if (available.includes(state.track)) {
    $("#ph").hidden = true;
    setVideo(out[`video.${state.track}.mp4`], out[`subs.${state.track==="orig"?(j.report?.src||j.src):state.track}.vtt`]);
  }
  $("#downloads").innerHTML = requested.map(l => {
    const audio = safeUrl(out[`dub.${l}.m4a`]);
    const sub = safeUrl(out[`subs.${l}.srt`]);
    const video = safeUrl(out[`video.${l}.mp4`]);
    const quality = languageOutcome(j, l, state.lines[l]);
    return audio || sub || video ? `<div class="download-language"><b>${esc(LANG[l]||l)}</b><span data-language="${esc(l)}" class="download-status ${quality.flags > 0 ? "flagged" : ""}">${esc(quality.label)}</span><div>${video?`<a href="${esc(video)}" download aria-label="Download ${esc(LANG[l]||l)} video">Video</a>`:""}${audio?`<a href="${esc(audio)}" download aria-label="Download ${esc(LANG[l]||l)} audio">Audio</a>`:""}${sub?`<a href="${esc(sub)}" download aria-label="Download ${esc(LANG[l]||l)} subtitles">Subtitles</a>`:""}</div></div>` : "";
  }).join("");
  renderContent();
  if (focusedTrack) [...$("#tracks").querySelectorAll("button")].find(button => button.dataset.l === focusedTrack)?.focus({preventScroll:true});
}

function selectTrack(l) {
  state.track = l;
  state.trackChosen = true;
  if (l !== "orig") state.lineLang = l;
  renderTracks();
  renderStats();
}

// O flips between the original and the last dub at the same moment.
let lastDub = null;
addEventListener("keydown", e => {
  if (e.key.toLowerCase() !== "o" || e.metaKey || e.ctrlKey || e.altKey || $("#studio").hidden) return;
  if (/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName) || document.activeElement?.isContentEditable) return;
  const out = state.job?.outputs || {};
  if (state.track !== "orig") { if (!out["video.orig.mp4"]) return; lastDub = state.track; selectTrack("orig"); }
  else { const l = lastDub || state.lineLang; if (!l || !out[`video.${l}.mp4`]) return; selectTrack(l); }
});

function setVideo(url, vtt) {
  const v = $("#video");
  url = safeUrl(url);
  if (!url || v.dataset.url === url) return;
  const version = ++mediaGeneration;
  wantedTime = v.readyState >= 1 ? v.currentTime : wantedTime;
  wantedPlaying = v.readyState >= 1 ? !v.paused : wantedPlaying;
  v.dataset.url = url;
  v.innerHTML = vtt ? `<track kind="subtitles" label="Selected language" srclang="${esc(state.track==="orig"?state.job.report?.src||state.job.src||"ko":state.track)}" src="${esc(safeUrl(vtt))}">` : "";
  v.src = url;
  v.onloadedmetadata = () => {
    if (version !== mediaGeneration) return;
    v.currentTime = Math.min(wantedTime, Math.max(0, v.duration - .1));
    applySubs();
    if (wantedPlaying) v.play().catch(() => {});
  };
}

function seek(t) {
  const v = $("#video");
  wantedTime = Math.max(0, t);
  if (v.readyState >= 1) v.currentTime = wantedTime;
  highlight();
}

function choose(l, i) {
  state.picked = !(state.picked && state.selected === i && (l === state.track || l === activeLang()));
  state.selected = i;
  userScrolled = Date.now() + 20000;
  if (l !== state.track) selectTrack(l);
  const r = rows(l === "orig" ? activeLang() : l)[i];
  if (r) seek(interval(r, l === "orig")[0]);
  renderTranscript();
  renderInspector();
  renderTimeline();
  if (state.picked) {
    tabChosen = true;
    setTab("script");
    const li = $("#tx").querySelector("li.open");
    if (li) $("#tx").scrollTop = li.offsetTop - $("#tx").offsetTop - 6;
  }
}

function applySubs() {
  const mode = $("#caption-mode").value;
  // "On video" is drawn by the page so the source line can sit under the dub line.
  [...$("#video").textTracks].forEach(t => t.mode = "hidden");
  $("#caption-display").hidden = mode !== "below";
  $("#caption-overlay").hidden = mode !== "overlay";
  highlight();
}
$("#caption-mode").onchange = () => { applySubs(); savePrefs(); };
$("#source-subs").onchange = () => { highlight(); savePrefs(); };
$("#timeline-seek").oninput = e => seek(+e.target.value);
$("#tx").onwheel = () => userScrolled = Date.now();
$("#tx").ontouchmove = () => userScrolled = Date.now();

function renderContent() {
  if (!state.lineLang || !state.lines[state.lineLang]) state.lineLang = Object.keys(state.lines)[0];
  renderOutcome();
  renderSpeakers();
  renderTranscript();
  renderLines();
  renderTimeline();
  renderInspector();
  highlight();
}

function speakerIdentity(row, speakers) {
  const id = row.spk == null ? "" : String(row.spk);
  if (!id) return null;
  const entry = Array.isArray(speakers) ? speakers.find(s => String(s.spk ?? s.id) === id) : speakers?.[id];
  // Diarization ids ("0:1") mean nothing to a viewer; number speakers in the order the cast lists them.
  const order = (Array.isArray(speakers) ? speakers.map(s => String(s.spk ?? s.id)) : Object.keys(speakers || {})).indexOf(id);
  const label = order >= 0 ? `Speaker ${order + 1}` : `Speaker ${id}`;
  if (typeof entry === "string") return {
    id,
    name: entry,
    voice: "",
    voiceType: ""
  };
  return {
    id,
    name: entry?.name || entry?.label || label,
    voice: entry?.voice || "",
    voiceType: entry?.voice_type || ""
  };
}

function speakerIds() {
  const count = new Map();
  const first = Object.values(state.lines)[0]?.rows || [];
  first.forEach(row => row.spk != null && count.set(String(row.spk), (count.get(String(row.spk)) || 0) + 1));
  // A one-line "speaker" in a long script is a diarization sliver, not a second person.
  return [...count].filter(([, n]) => n > 1 || first.length < 8).map(([id]) => id).sort();
}

function speakerFor(row) {
  const person = speakerIdentity(row, state.job?.report?.speakers || state.job?.speakers || {});
  const n = person ? speakerIds().indexOf(person.id) : -1;
  return person && n >= 0 && person.name === `Speaker ${person.id}` ? { ...person, name: `Speaker ${n + 1}` } : person;
}

function speakerColor(id) {
  const ids = speakerIds();
  return ["var(--spk-0)", "var(--spk-1)", "var(--spk-2)", "var(--spk-3)"][Math.max(0, ids.indexOf(id)) % 4];
}

function multiSpeaker() {
  return speakerIds().length > 1;
}

function speakerBadge(row) {
  const person = multiSpeaker() ? speakerFor(row) : null;
  return person ? `<span class="speaker-badge" style="--speaker:${speakerColor(person.id)}">${esc(person.name)}</span>` : "";
}

function renderSpeakers() {
  const seen = new Map();
  Object.values(state.lines).forEach(data => (data.rows || []).forEach(row => {
    const person = speakerFor(row);
    if (person && speakerIds().includes(person.id)) seen.set(person.id, person);
  }));
  const host = $("#speaker-legend");
  host.hidden = seen.size < 2;
  host.innerHTML = [...seen.values()].map(person => `<span>${speakerBadge({spk:person.id})}${person.voiceType==="preset"?'<small>AI preset voice</small>':person.voiceType==="clone"?'<small>Consented cloned voice</small>':""}</span>`).join("");
}

function renderTranscript() {
  const l = activeLang(), rs = rows(l);
  if (!rs.length) return;
  const tx = $("#tx"), dubbed = state.track !== "orig";
  $("#line-dock").prepend($("#line-detail"));
  const fixedCount = rs.filter(r => !r.ok || repaired(r)).length;
  $("#only-label").textContent = `Fixed in ${l === "orig" ? "this track" : LANG[l] || l} · ${fixedCount}`;
  const only = $("#only-fixed").checked;
  tx.innerHTML = rs.map((r, i) => {
    if (only && r.ok && !repaired(r) && !(state.picked && i === state.selected)) return "";
    const change = lineChanges(r);
    const mark = !r.ok ? '<i class="mark flag">Needs you</i>' : change.recovered ? '<i class="mark fix">Fixed by the agent</i>' : change.rewritten ? '<i class="mark fix">Rewritten to fit</i>' : change.timing ? '<i class="mark">Retimed</i>' : change.translation ? '<i class="mark">Rewritten</i>' : "";
    const open = state.picked && i === state.selected;
    return `<li data-i="${i}" class="${open?"open":""} ${!r.ok?"flagged":change.recovered?"fixed":""}"><button type="button" data-i="${i}" aria-expanded="${open}"><time>${mmss(interval(r,!dubbed)[0])}</time><span class="cue">${speakerBadge(r)}${dubbed?`<span class="dubtext">${esc(r.text)}</span>`:""}<span class="srctext">${esc(r.src)}</span></span>${mark}</button></li>`;
  }).join("") || '<li class="muted pad">Nothing needed fixing in this language.</li>';
  tx.querySelectorAll("button").forEach(b => b.onclick = () => choose(state.track, +b.dataset.i));
  if (state.picked) tx.querySelector(`li[data-i="${state.selected}"]`)?.append($("#line-detail"));
}

// Same rule as the SRT writer (dub/subs.py): split at punctuation up to a readable width, then at spaces.
function captionPieces(text) {
  const wide = /[\u3040-\u9fff\uac00-\ud7af]/.test(text), limit = wide ? 26 : 52;
  if (text.length <= limit) return [text];
  const out = [];
  let cur = "";
  for (const p of text.split(/(?<=[.!?。！？,，、;:])\s*/).filter(Boolean)) {
    if (cur && cur.length + p.length > limit) { out.push(cur); cur = p; }
    else cur = cur && !/^[\u3040-\u9fff]/.test(p) ? `${cur} ${p}` : cur + p;
  }
  out.push(cur);
  return out.flatMap(c => {
    const parts = [];
    while (c.length > limit * 1.3) {
      const sp = c.lastIndexOf(" ", limit), cut = sp > limit * .4 ? sp : limit;
      parts.push(c.slice(0, cut).trim());
      c = c.slice(cut).trim();
    }
    return [...parts, c];
  }).filter(Boolean);
}
function captionPiece(text, progress) {
  if (!text) return "";
  const ps = captionPieces(text), total = ps.reduce((n, p) => n + p.length, 0) || 1;
  let acc = 0;
  for (const p of ps) { acc += p.length; if (progress < acc / total) return p; }
  return ps[ps.length - 1];
}
function highlight() {
  drawFit();
  const v = $("#video"),
    t = v.readyState >= 1 ? v.currentTime : wantedTime;
  const rs = rows(activeLang());
  const idx = rs.findIndex(r => {
    const [a, b] = interval(r, state.track === "orig");
    return t >= a && t < b;
  });
  $("#tx").querySelectorAll("li").forEach((li, i) => li.classList.toggle("now", i === idx));
  const r = rs[idx];
  const spoken = x => String(x || "").replace(/\[[^\]]*\]\s*/g, "").trim();  // drop [laughter]-style tags
  // One readable piece of the line at a time: long lines are cut at punctuation and shown by their share of the line's time.
  const [la, lb] = r ? interval(r, state.track === "orig") : [0, 1];
  const piece = x => captionPiece(spoken(x), lb > la ? (t - la) / (lb - la) : 0);
  $("#caption-target").textContent = r ? piece(state.track === "orig" ? r.src : r.text) : "";
  $("#caption-source").hidden = !$("#source-subs").checked || state.track === "orig";
  $("#caption-source").textContent = piece(r?.src);
  $("#ov-target").textContent = $("#caption-target").textContent;
  $("#ov-source").textContent = $("#caption-source").textContent;
  $("#ov-source").hidden = $("#caption-source").hidden || !r;
  $("#caption-overlay").classList.toggle("empty", !r);
  $("#timeline-seek").value = t;
  $("#timeline-clock").textContent = mmss(t) + " / " + mmss(duration());
  document.querySelectorAll(".playhead").forEach(x => x.style.left = `${Math.min(100,t/duration()*100)}%`);
  if (idx !== state.txNow) {
    state.txNow = idx;
    const li = $("#tx").querySelector(`li[data-i="${idx}"]`);
    if (li && !state.picked && Date.now() - userScrolled > 4000) $("#tx").scrollTop = li.offsetTop - $("#tx").clientHeight / 3;
  }
}
$("#video").addEventListener("timeupdate", highlight);
$("#video").addEventListener("seeked", highlight);
$("#video").addEventListener("error", () => {
  $("#ph").hidden = false;
  $("#ph-text").textContent = "Media could not load. Select another ready language or reload.";
});

// A finished job on a laptop: shrink the player until the page ends at the bottom of the screen (no scrolling for
// the player, script, timeline and line-by-line view). The CSS sizes it from the screen height; this trims what that misses
// (more language lanes, a wrapped control row).
function fitStudio() {
  const st = $("#studio");
  // On a laptop the caption controls sit in the script header, so the player column keeps its height for the picture.
  const cc = $(".caption-controls"), wide = st && !st.hidden && st.dataset.phase === "done" && innerWidth >= 1000;
  if (cc && wide && cc.parentElement !== $(".sheet-tabs")) $(".sheet-tabs").insertBefore(cc, $(".sheet-tabs .only"));
  if (cc && !wide && cc.parentElement !== $(".player")) $("#caption-display").after(cc);
  if (!st || st.hidden || st.dataset.phase !== "done" || innerWidth < 1000) { st?.style.removeProperty("--vid-w"); return; }
  st.style.removeProperty("--vid-w");
  if (Object.keys(state.lines).length > 4) return;   // many languages: keep a watchable player and let the page scroll
  for (let k = 0; k < 4; k++) {
    const over = document.documentElement.scrollHeight - innerHeight;
    if (over <= 0) break;
    const w = $(".frame").getBoundingClientRect().width, nw = Math.max(400, Math.floor(w - over * 16 / 9) - 2);
    if (nw >= w - 1) break;
    st.style.setProperty("--vid-w", `${nw}px`);
  }
  drawFit();
}
let fitTimer = 0;
const fitSoon = () => { clearTimeout(fitTimer); fitTimer = setTimeout(fitStudio, 60); };
addEventListener("resize", fitSoon);

function renderTimeline() {
  const want = state.job?.langs || [];
  const ls = Object.keys(state.lines).sort((a, b) => ((want.indexOf(a) + 1) || 99) - ((want.indexOf(b) + 1) || 99));
  if (!ls.length) return;
  $("#timeline-wrap").hidden = false;
  const d = duration();
  $("#timeline-seek").max = d;
  const exact = ls.every(l => rows(l).every(timed));
  $("#timing-note").textContent = (exact ? "Where each line is spoken, original against every dub. " : "Source timing for each line. ") + (isNative() ? "Green is a line Gemini 4 rewrote after its first take was measured. " : "Red is a line the agent fixed. ") + "Click a block to open it.";
  $("#ruler").innerHTML = Array.from({
    length: 7
  }, (_, i) => `<span style="left:${i/6*100}%">${mmss(d*i/6)}</span>`).join("");
  $("#lanes").innerHTML = ["orig", ...ls].map(l => `<div class="timeline-lane"><div class="lane-name">${esc(l==="orig"?"Original":LANG[l]||l)}<small>${l==="orig"?"Source speech":rows(l).every(timed)?"Measured placement":"Source intervals"}</small></div><div class="lane-slots">${rows(l==="orig"?ls[0]:l).map((r,i)=>{const [a,b]=interval(r,l==="orig");const change=timelineChange(r,l==="orig");const person=speakerFor(r);return `<button class="interval ${l} ${change.className} ${state.selected===i&&state.track===l?"selected":""}" style="${person&&multiSpeaker()?`--speaker:${speakerColor(person.id)};border-top:3px solid var(--speaker);`:""}left:${Math.max(0,a/d*100)}%;width:${Math.max(.2,(Math.min(d,b)-a)/d*100)}%" data-l="${esc(l)}" data-i="${i}" aria-label="${esc(l==="orig"?"Original":LANG[l]||l)} line ${i+1}${person?", "+esc(person.name):""}, ${mmss(a)}${change.label?", "+change.label:""}">${b-a>5&&person&&multiSpeaker()?esc(person.name.split(" ")[0])+" · ":""}${b-a>3?i+1:""}</button>`;}).join("")}<div class="playhead"></div></div></div>`).join("");
  $("#lanes").querySelectorAll("button").forEach(b => b.onclick = () => choose(b.dataset.l, +b.dataset.i));
  $("#lanes").classList.toggle("many", ls.length > 3); $("#studio").classList.toggle("many", ls.length > 3 && innerWidth >= 1000); $("#studio").classList.toggle("lots", ls.length > 4);
  highlight();
  fitSoon();
}

// "Line by line": the original voice, the dub voice and the background as waveforms (peaks.*.json, 20 values a
// second, 0-100), and under them each line at the speaker's place, filled by how long its dub runs: dub seconds /
// the speaker's seconds, green from 90%. The window follows the player; click a line to open it, anywhere else to seek.
const fitPeaks = {};
const voiceName = v => !v ? "" : /^voice_/.test(v) ? "the creator's own voice" : `Gemini voice ${v}`;
function loadPeaks(key) {
  const url = safeUrl(state.job?.outputs?.[key]);
  if (!url || key in fitPeaks) return fitPeaks[key];
  fitPeaks[key] = null;
  fetch(url).then(r => r.ok ? r.json() : null).then(d => { fitPeaks[key] = d; drawFit(); }).catch(() => {});
  return null;
}
const fitShare = r => (r.dur ?? ((r.dub_end ?? r.end) - (r.dub_start ?? r.start))) / Math.max(.1, sourceEnd(r) - sourceStart(r));
const fitOk = r => fitShare(r) >= .9 && fitShare(r) <= 1.12;
let fitHits = [];

function drawFit() {
  const wrap = $("#fit-wrap"), c = $("#fit");
  const l = activeLang(), rs = rows(l);
  if (!c || !rs.length || !rs.every(timed)) { if (wrap) wrap.hidden = true; return; }
  wrap.hidden = false;
  const src = loadPeaks("peaks.src.json"), dub = loadPeaks(`peaks.${l}.json`);
  const sepEv = state.events.find(e => e.kind === "separated");
  $("#fit-lang").textContent = LANG[l] || l;
  const good = rs.filter(r => r.text && fitOk(r)).length, spoken = rs.filter(r => r.text).length;
  $("#fit-note").textContent = `${good} of ${spoken} lines have a line length of 90–112% of the speaker's. ` + (src || dub ? "" : "Waveforms appear on jobs run from Nov 28.") + (state.events.find(e => e.kind === "directed")?.tone ? ` Tone from Gemini 4: ${state.events.find(e => e.kind === "directed").tone}.` : "");
  const cs = getComputedStyle(document.documentElement), col = n => cs.getPropertyValue(n).trim();
  const W = c.clientWidth, H = (innerHeight < 900 || $("#studio").classList.contains("many")) && W >= 640 ? 148 : 168, Y = H - 168, R = devicePixelRatio || 1;
  if (c.width !== W * R || c.height !== H * R) { c.width = W * R; c.height = H * R; }
  const x = c.getContext("2d");
  x.setTransform(R, 0, 0, R, 0, 0); x.clearRect(0, 0, W, H);
  const v = $("#video"), t = v.readyState >= 1 ? v.currentTime : wantedTime || 0, d = duration();
  const WIN = W < 640 ? 12 : 22, t0 = Math.max(0, Math.min(d - WIN, t - WIN * .3)), X = s => (s - t0) / WIN * W;
  const wave = (pk, hop, y, h, color) => {
    if (!pk?.length) return false;
    x.fillStyle = color;
    for (let px = 0; px < W; px += 2) {
      const i = Math.floor((t0 + px / W * WIN) / hop), m = Math.max(pk[i] || 0, pk[i + 1] || 0) / 100 * h / 2;
      x.fillRect(px, y + h / 2 - m, 1.5, Math.max(1, 2 * m));
    }
    return true;
  };
  x.font = `500 11px ${col("--ui") || "sans-serif"}`;
  const label = (text, y, color) => { x.fillStyle = col("--s1"); const w = x.measureText(text).width + 10; x.globalAlpha = .85; x.fillRect(0, y, w, 16); x.globalAlpha = 1; x.fillStyle = color; x.fillText(text, 5, y + 12); };
  // source lines as faint bands behind the original, dub lines behind the dub
  for (const r of rs) {
    const [a, b] = [sourceStart(r), sourceEnd(r)], [p, q] = interval(r);
    x.fillStyle = col("--s2"); if (X(b) > 0 && X(a) < W) x.fillRect(X(a), 4, X(b) - X(a), 40);
    if (X(q) > 0 && X(p) < W) x.fillRect(X(p), 48, X(q) - X(p), 40);
  }
  wave(src?.voice, src?.hop || .05, 4, 40, col("--ink-3"));
  wave(dub?.voice, dub?.hop || .05, 48, 40, col("--spk-0"));
  const bedOn = src?.bed_used !== false && sepEv?.bed !== false;
  if (!Y) wave(src?.bed, src?.hop || .05, 92, 16, bedOn ? col("--ink-3") : col("--line-2"));
  label("Original voice", 4, col("--ink-2"));
  label(`Dub voice · ${LANG[l] || l}`, 48, col("--spk-0"));
  if (!Y) label(!src ? "Background" : bedOn ? "Background, kept under the dub" : `Background: not used${Number.isFinite(sepEv?.bed_gap_db) ? ` (${Math.round(sepEv.bed_gap_db)} dB under the voice)` : ""}`, 92, col("--ink-2"));
  // one bar per line at the speaker's place: the fill is the dub's length against the speaker's
  fitHits = [];
  rs.forEach((r, i) => {
    const a = X(sourceStart(r)), w = X(sourceEnd(r)) - a;
    if (a > W || a + w < 0 || !r.text) return;
    const share = fitShare(r), ok = fitOk(r), sel = state.selected === i;
    x.fillStyle = col("--s3"); x.fillRect(a, 112 + Y, w - 1, 22);
    x.fillStyle = ok ? col("--pass") : col("--flag"); x.fillRect(a, 112 + Y, Math.max(1, Math.min(w - 1, w * Math.min(share, 1))), 22);
    if (share > 1) { x.fillStyle = col("--bad"); x.fillRect(a + w - 1, 112 + Y, Math.min(6, w * (share - 1)), 22); }
    if (sel) { x.strokeStyle = col("--ink"); x.lineWidth = 2; x.strokeRect(a + 1, 111 + Y, w - 2, 24); }
    const person = speakerFor(r);
    x.fillStyle = "#fff";
    const pc = `${Math.round(share * 100)}%`, who = person?.name || "Speaker 1";
    const txt = [`${pc} · ${who}${r.voice ? " → " + voiceName(r.voice) : ""}`, `${pc} · ${who}`, pc].find(s => x.measureText(s).width <= w - 12) || pc;
    if (w > 30) { x.save(); x.beginPath(); x.rect(a, 112 + Y, w - 2, 22); x.clip(); x.fillText(txt, Math.max(a, 0) + 5, 127 + Y); x.restore(); }
    if (person && multiSpeaker()) { x.fillStyle = speakerColor(person.id).startsWith("var(") ? col(speakerColor(person.id).slice(4, -1)) : speakerColor(person.id); x.fillRect(a, 108 + Y, w - 1, 3); }
    fitHits.push([a, a + w, i]);
  });
  x.fillStyle = col("--ink-3");
  const step = W < 640 ? 3 : 2;
  for (let s = Math.ceil(t0 / step) * step; s < t0 + WIN; s += step) x.fillText(mmss(s), X(s) + 2, 156 + Y);
  x.fillStyle = col("--accent"); x.fillRect(X(t) - 1, 0, 2, 140 + Y);
  // the line under the playhead, in words
  const k = rs.findIndex(r => t >= sourceStart(r) && t < sourceEnd(r)), r = rs[k];
  const person = r && speakerFor(r);
  $("#fit-now").innerHTML = r ? `<b>Line ${k + 1}</b> · ${esc(person?.name || "Speaker 1")}${r.voice ? ` → <b>${esc(voiceName(r.voice))}</b>` : ""} · dub ${(r.dur ?? 0).toFixed(1)} s for the speaker's ${(sourceEnd(r) - sourceStart(r)).toFixed(1)} s <b class="${fitOk(r) ? "ok" : "off"}">${Math.round(fitShare(r) * 100)}%</b><span>${esc(r.text || "")}</span>${r.style ? `<em>Voice direction from Gemini 4: ${esc(r.style)}</em>` : ""}` : `<span class="muted">Between lines.</span>`;
  c.onclick = e => {
    const px = e.offsetX, hit = e.offsetY > 104 + (c.height / (devicePixelRatio || 1) - 168) && e.offsetY < 140 + (c.height / (devicePixelRatio || 1) - 168) && fitHits.find(([a, b]) => px >= a && px < b);
    if (hit) return choose(l, hit[2]);
    seek(t0 + px / W * WIN);
  };
}
let fitRaf = 0;
$("#video").addEventListener("play", () => { const loop = () => { drawFit(); if (!$("#video").paused) fitRaf = requestAnimationFrame(loop); }; cancelAnimationFrame(fitRaf); loop(); });
$("#video").addEventListener("seeked", () => drawFit());
addEventListener("resize", () => drawFit());

// The director's result while the job runs: Gemini 4's lines, who says each, and the voice it cast and why.
function renderDirector() {
  const el = $("#director"), j = state.job;
  const dir = state.events.find(e => e.kind === "directed"), cast = state.events.find(e => e.kind === "cast");
  const running = !recordedMode && (!j || ["queued", "running"].includes(j.status));
  if (!dir || !running) { el.hidden = true; return; }
  el.hidden = false;
  const sig = `${dir.t}|${cast?.t || ""}`;
  if (el.dataset.sig === sig) return;
  el.dataset.sig = sig;
  const people = Object.entries(dir.people || {});
  const final = Object.fromEntries((cast?.speakers || []).map(c => [c.spk, c]));
  const ids = [...new Set((dir.units || []).map(u => u.spk))];
  const hue = s => `var(--spk-${Math.max(0, ids.indexOf(s)) % 4})`;
  const who = s => `Speaker ${Math.max(0, ids.indexOf(s)) + 1}`;
  const cards = (people.length ? people : ids.map(s => [s, {}])).map(([s, p]) => {
    const f = final[s], voice = f?.voice || p.voice, clone = f?.why?.startsWith("creator");
    return `<li style="--speaker:${hue(s)}"><b>${esc(who(s))}</b><span class="dv">${clone ? "the creator's own voice" : voice ? esc(voiceName(voice)) : "choosing…"}${!f && voice ? " <small>director's pick</small>" : ""}</span><small>${esc(clone ? f.why : p.why || f?.why || "")}</small></li>`;
  }).join("");
  const lines = (dir.units || []).map((u, i) => `<li style="--speaker:${hue(u.spk)}"><time>${mmss(u.s)}</time><span class="dk">${esc(who(u.spk))}</span><span>${esc(u.t)}</span></li>`).join("");
  el.innerHTML = `<h3 id="director-title">Gemini 4 watched the video</h3>
    <p class="dt">${dir.lines} lines, each a complete thought.${dir.tone ? ` Tone: ${esc(dir.tone)}.` : ""}${dir.context ? ` <span>${esc(dir.context)}</span>` : ""}</p>
    ${cards ? `<ul class="dpeople">${cards}</ul>` : ""}
    ${lines ? `<ol class="dlines">${lines}</ol>` : ""}`;
}

function failedAudioAttempts(row, outputs) {
  return (row.actions || []).filter(action => action.do === "check")
    .map((action, index) => ({
      action,
      attempt: index + 1
    }))
    .filter(({
      action
    }) => action.ok === false && typeof action.audio_key === "string" && typeof outputs?.[action.audio_key] === "string");
}

function renderFailedAuditions(row) {
  const host = $("#failed-auditions");
  const attempts = failedAudioAttempts(row, state.job?.outputs)
    .map(item => ({
      ...item,
      url: safeUrl(state.job.outputs[item.action.audio_key])
    })).filter(item => item.url);
  if (!attempts.length) return;
  host.innerHTML = '<h4>Listen to the failed attempts</h4><p class="caption-note">These are saved audio clips from actual failed checks. The main player keeps its position.</p>' + attempts.map(({
    action,
    attempt,
    url
  }) => `<div class="failed-attempt"><p><b>Failed attempt ${attempt}</b>${action.issue?`<span>${esc(action.issue)}</span>`:""}</p>${action.text?`<p class="attempt-text">Expected text: ${esc(action.text)}</p>`:""}<audio controls preload="metadata" src="${esc(url)}" aria-label="Failed attempt ${attempt}"></audio></div>`).join("");
}

// A/B listening never overlaps the source, an archived failure or an edit preview.
document.addEventListener("play", event => {
  if (!["AUDIO", "VIDEO"].includes(event.target.tagName)) return;
  document.querySelectorAll("audio,video").forEach(media => {
    if (media !== event.target) media.pause();
  });
}, true);

function lineActionLabel(action) {
  switch (action.do) {
    case "check":
      return action.ok ? "Listening check passed" : "Check flagged: " + (action.issue || "needs review");
    case "resynth":
      return "Generated this line again";
    case "retranslate":
      return "Re-translated: " + (action.text || "");
    case "shorten":
      return "Shortened to fit the slot: " + (action.text || "");
    case "lengthen":
      return "Expanded the translation to reduce silence: " + (action.text || "");
    case "translation_flag":
      return "Translation needs review: " + (action.issue || "validation failed");
    case "flag":
      return "Flagged for human review: " + (action.issue || "automatic repair could not resolve this line");
    case "synth":
      return "Generated speech";
    default:
      return action.do || "Recorded action";
  }
}

function canAcceptPreview(preview, acknowledged) {
  return preview?.status === "ready" && (preview.row?.ok === true || acknowledged === true);
}

function lineStory(hist) {
  const out = [];
  let takes = 0;
  for (const a of hist) {
    if (a.do === "synth") { takes++; out.push(["", takes === 1 ? "First take spoken" : "Spoken again"]); }
    else if (a.do === "resynth") { takes++; out.push(["fix", a.pace ? `Spoken again at a ${a.pace} pace with the rest of the dub` : "Spoken again", Number.isFinite(a.dur) ? `${a.dur.toFixed(1)} s` : ""]); }
    else if (a.do === "check") out.push(a.ok ? ["ok", takes > 1 || out.some(x => x[0] === "bad") ? "Gemini listened again: correct" : "Gemini listened: correct"] : ["bad", "Gemini heard a problem", a.issue || "needs review"]);
    else if (a.do === "retranslate") out.push(["fix", "Rewritten", a.text ? `“${a.text}”` : ""]);
    else if (["shorten", "lengthen"].includes(a.do) && "kept" in a) out.push([a.kept ? "fix" : "", `${a.do === "shorten" ? "Ran long" : "Left the speaker talking alone"}, rewritten ${a.do === "shorten" ? "shorter" : "longer"}: ${Number(a.dur).toFixed(1)} s, ${a.kept ? "kept" : "not closer, dropped"}`, a.text ? `“${a.text}”` : ""]);
    else if (a.do === "shorten") out.push(["fix", "Ran long, rewritten shorter", a.text ? `“${a.text}”` : ""]);
    else if (a.do === "lengthen") out.push(["fix", "Left a gap, rewritten longer", a.text ? `“${a.text}”` : ""]);
    else if (a.do === "flag" || a.do === "translation_flag") out.push(["bad", "Left for you", a.issue || "the agent could not fix this line"]);
  }
  return out;
}

function renderInspector() {
  const l = activeLang(),
    rs = rows(l);
  if (!rs.length) return;
  state.selected = Math.min(state.selected, rs.length - 1);
  const r = rs[state.selected];
  $("#inspect-label").textContent = `Line ${state.selected+1} · ${LANG[l]||l}`;
  const actions = state.events.filter(a => a.kind === "line" && a.lang === l && a.id === (r.id ?? state.selected));
  const hist = actions.length ? actions : r.actions || [];
  const story = lineStory(hist);
  const eventful = story.some(x => x[0] === "bad" || x[0] === "fix");
  const nat = isNative() && "fill" in r;
  const slot = nat ? sourceEnd(r) - sourceStart(r) : Number(r.slot || 0), dur = Number(r.dur || 0), tempo = Number(r.tempo || 1);
  const fit = slot > 0 ? `<div class="fit"><div class="fit-bar"><i style="width:${Math.min(100, dur / slot * 100).toFixed(1)}%"></i></div><span><b>${dur.toFixed(1)} s</b> spoken ${nat ? "for" : "in"} the <b>${slot.toFixed(1)} s</b> the speaker ${nat ? "talks" : "took"}${Math.abs(tempo - 1) > .005 ? ` · ${tempo > 1 ? "sped up" : "slowed"} ${Math.round(Math.abs(tempo - 1) * 100)}%` : ""}</span></div>` : "";
  $("#inspector").innerHTML = `${fit}${eventful ? `<ol class="story">${story.map(([c, t, d]) => `<li class="${c}"><b>${esc(t)}</b>${d ? `<span>${esc(d)}</span>` : ""}</li>`).join("")}</ol>` : ""}${nat ? `<p class="verdict ${r.issue ? "flag" : "pass"}">${r.issue ? `Still off after two rewrites: ${esc(r.issue)}` : eventful ? "Rewritten by the agent, now on time" : "On time on the first take"}</p>` : `<p class="verdict ${r.ok?"pass":"flag"}">${r.ok ? eventful ? "Fixed by the agent, then passed the listening check" : "Passed the listening check on the first take" : "Needs you"}${r.issue?": "+esc(r.issue):""}</p>`}<div id="failed-auditions"></div><div id="line-editor"></div><p class="caption-note">${nat ? "Every take is measured automatically. Listen yourself before you publish." : "The listening check is automatic. Listen yourself before you publish."}</p>`;
  renderFailedAuditions(r);
  renderEditor(r, l);
}
const edits = new Map();

function renderEditor(r, l) {
  const j = state.job,
    token = tokenFor(j?.id),
    host = $("#line-editor");
  if (recordedMode || !j?.can_regenerate || !token || !["done", "partial"].includes(j.status)) return;
  const lineId = r.id ?? state.selected;
  const stillSelected = () => state.job?.id === j.id && activeLang() === l && (rows(l)[state.selected]?.id ?? state.selected) === lineId;
  const key = `${j.id}:${l}:${lineId}`;
  const draft = edits.get(key) || {
    text: r.text,
    revision: j.revision || 0
  };
  edits.set(key, draft);
  const busy = draft.submitting || ["queued", "running"].includes(draft.preview?.status);
  const ready = draft.preview?.status === "ready";
  const failed = draft.preview?.status === "error";
  const status = draft.message || (busy ? "Generating a draft preview. The published track stays unchanged." : ready ? "Preview is ready. Listen before accepting this change." : "");
  host.innerHTML = `<form class="edit-form"><label for="edit-text">Say it differently</label><textarea id="edit-text" ${busy||ready||failed?"disabled":""}>${esc(draft.text)}</textarea><p class="caption-note">Type a new line and hear it in the same voice before it replaces anything. ${j.edits_remaining??5} tries left on this job.</p><button type="submit" ${busy||ready||failed||j.edits_remaining===0?"disabled":""}>${busy?"Speaking it…":"Hear it"}</button><p class="edit-status" role="status">${esc(status)}</p>${ready?'<p class="label">Current audio</p><audio id="current-audio" aria-label="Current published language audio" controls preload="metadata"></audio><p class="label">New take</p><audio id="preview-audio" aria-label="Draft edited language preview" controls preload="metadata"></audio><button type="button" id="preview-accept">Use the new take</button> <button type="button" id="preview-discard">Keep the current one</button>':failed?'<button type="button" id="preview-discard">Discard failed preview</button>':""}</form>`;
  host.querySelector("textarea").oninput = e => draft.text = e.target.value;
  const post = async (path, body) => {
    const res = await fetch(path, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...demoHeaders(),
        "X-Job-Token": token
      },
      body: JSON.stringify(body)
    });
    const data = await res.json();
    if (!res.ok) throw Error(typeof data.detail === "string" ? data.detail : "Request failed. Reload the job and try again.");
    return data;
  };
  host.querySelector("form").onsubmit = async e => {
    e.preventDefault();
    if (!draft.text.trim()) {
      draft.message = "Enter the translated text first.";
      renderEditor(r, l);
      return;
    }
    draft.submitting = true;
    draft.message = "";
    draft.revision = j.revision || 0;
    renderEditor(r, l);
    try {
      const out = await post(`/api/jobs/${encodeURIComponent(j.id)}/lines/${encodeURIComponent(l)}/${r.id??state.selected}/regenerate`, {
        text: draft.text,
        revision: draft.revision
      });
      draft.id = out.edit_id;
      draft.preview = {
        status: out.status
      };
      const jobId = j.id;
      unsub.push(onSnapshot(doc(db, "jobs", j.id, "edits", out.edit_id), snap => {
        if (!snap.exists()) return;
        draft.preview = snap.data();
        draft.message = draft.preview.status === "error" ? "Preview failed. Your published track is unchanged." : "";
        if (state.job?.id === jobId && activeLang() === l && rows(l)[state.selected]?.id === r.id) renderEditor(r, l);
      }, () => {
        draft.message = "Could not read preview status. Reload this job to try again.";
        if (stillSelected()) renderEditor(r, l);
      }));
    } catch (x) {
      draft.message = x.message;
    } finally {
      draft.submitting = false;
      if (stillSelected()) renderEditor(r, l);
    }
  };
  if (ready) {
    const passed = draft.preview.row?.ok === true;
    const verdict = document.createElement("div");
    verdict.className = "preview-verdict";
    verdict.innerHTML = `<p class="verdict ${passed?"pass":"flag"}"><b>${passed?"Preview passed automated checks":"Preview needs review"}</b>${draft.preview.row?.issue?": "+esc(draft.preview.row.issue):passed?"":". Automated checks failed or no passing verdict is available."}</p>${passed?"":'<label class="accept-override"><input type="checkbox" id="accept-override"> Accept despite failed automated checks</label>'}`;
    host.querySelector("#preview-audio").before(verdict);
    const accept = host.querySelector("#preview-accept");
    accept.disabled = !canAcceptPreview(draft.preview, false);
    const override = host.querySelector("#accept-override");
    if (override) override.onchange = () => {
      accept.disabled = !canAcceptPreview(draft.preview, override.checked);
    };
  }
  if (ready || failed) {
    const current = host.querySelector("#current-audio");
    const audio = host.querySelector("#preview-audio");
    if (current) {
      current.src = safeUrl(j.outputs?.[`dub.${l}.m4a`]);
      current.onloadedmetadata = () => {
        current.currentTime = Math.min(r.dub_start ?? r.start, current.duration);
      };
      current.onplay = () => {
        audio?.pause();
        $("#video").pause();
      };
    }
    if (audio) audio.onplay = () => {
      current?.pause();
      $("#video").pause();
    };
    if (audio) audio.src = safeUrl(draft.preview.outputs?.[`dub.${l}.m4a`]);
    if (audio) audio.onloadedmetadata = () => {
      audio.currentTime = Math.min(draft.preview.row?.dub_start ?? draft.preview.row?.start ?? r.start, audio.duration);
    };
    for (const action of (ready ? ["accept", "discard"] : ["discard"])) {
      host.querySelector(`#preview-${action}`).onclick = async () => {
        if (action === "accept" && !canAcceptPreview(draft.preview, host.querySelector("#accept-override")?.checked)) return;
        host.querySelectorAll("button").forEach(b => b.disabled = true);
        try {
          await post(`/api/jobs/${encodeURIComponent(j.id)}/edits/${encodeURIComponent(draft.id)}/${action}`, {
            revision: draft.revision
          });
          draft.preview = null;
          draft.message = action === "accept" ? "Preview accepted. The updated track is being loaded." : "Preview discarded. The published track is unchanged.";
          if (action === "accept") {
            draft.revision++;
            delete $("#video").dataset.url;
            renderJob();
          }
        } catch (x) {
          draft.message = x.message;
        }
        if (stillSelected()) renderEditor(r, l);
      };
    }
  }
}

function evText(e) {
  const L = e.lang ? `${LANG[e.lang] || e.lang}: ` : "";
  switch (e.kind) {
    case "start":
      return ["stage", `Fetched “${e.title}” · ${mmss(e.duration)}`];
    case "voice":
      return ["stage", e.voice === "pending_verification" || e.verification_pending ?"Voice: consent recorded; speaker verification is pending" : e.consent ? "Voice: channel consent recorded; final voice selection requires a speaker match" : "Voice: preset Gemini voice (no channel consent on file)"];
    case "separated":
      if (e.bed === false) return ["stage", `Separated speech. No real music under it (the rest sits ${Math.round(e.bed_gap_db)} dB below the voice), so the dub gets clean room tone, not separation residue`];
      return ["stage", "Separated speech from music and effects"];
    case "cast":
      return ["stage", "Voices: " + (e.speakers || []).filter(c => !(c.seconds < 2)).map((c, i) =>
        `speaker ${i + 1} → ${c.why?.startsWith("creator") ? `the creator's own voice (match ${Number(c.match).toFixed(2)})` : `${c.voice}, the closest stock voice`}`).join(" · ")];
    case "transcribed":
      return ["stage", `Chirp 3: ${e.words} words with timestamps`];
    case "proofread":
      return ["stage", `Gemini listened and corrected the transcript → ${e.cues} lines (${LANG[e.src] || e.src})`];
    case "brief":
      return ["stage", `Brief: ${e.terms} term rules · ${String(e.summary).split(". ")[0]}.`];
    case "directed":
      return ["stage", `Gemini 4 watched the video and made ${e.lines} lines, one complete thought each · tone: ${e.tone}`];
    case "retranslate":
      return ["stage", `${L}Gemini answered ${e.have} of ${e.lines} lines; asked again for the rest`];
    case "native_fallback":
      return ["stage", `${L}the classic engine took over${e.stage ? " (" + e.stage + ")" : ""}`];
    case "translated":
      if (e.engine === "native") return ["stage", `${L}${e.lines} lines translated once, each knowing how long the speaker talks`];
      return ["stage", e.timing === "v2" ? `${L}${e.lines} lines, phrase by phrase, one phrase per pause the speaker made` : `${L}${e.lines} lines, each fitted to its time`];
    case "voiced":
      if (e.engine === "native") return ["stage", `${L}${e.pace === "normal" ? "normal pace" : `whole dub spoken again at a ${e.pace} pace`} · ${e.rewritten} lines rewritten from their measured seconds`];
      if (e.rate) return ["stage", `${L}${e.lines} lines spoken · ${e.off_band} ran off the speaker's timing, ${e.revised} rewritten and spoken again`];
      return ["stage", e.para_lines > 0 ? `${L}prepared ${e.para_lines}/${e.lines} lines from paragraph takes` : `${L}prepared per-line speech synthesis for ${e.lines} lines`];
    case "timing_fallback":
      return ["stage", `${L}phrase timing unavailable for this language; used sentence timing`];
    case "language_done":
      if (e.engine === "native") return ["stage", `${L}mixed over the original music · ${e.on_time} of ${e.lines} lines on time · line length ${pct(e.fill)} of the speaker's`];
      return ["stage", `${L}mixed over the original music · ${e.ok} of ${e.lines} lines passed${Number.isFinite(e.late_p95) ? ` · 95% start within ${Number(e.late_p95).toFixed(2)} s of the speaker` : ""}`];
    case "done":
      return ["stage", `Finished in ${mmss(e.sec_total)}`];
    case "line":
      if (["lengthen", "translation_flag", "flag"].includes(e.do)) return [e.do === "lengthen" ? "fix" : "bad", L + lineActionLabel(e)];
      if (e.do === "shorten") return ["fix", `${L}ran long → rewrote shorter: “${e.text}”`];
      if (e.do === "resynth") return ["fix", `${L}re-synthesizing`];
      if (e.do === "retranslate") return ["fix", `${L}re-translated: “${e.text}”`];
      if (e.do === "check") return e.ok ? ["good", `${L}✓ Gemini listened: correct`] : ["bad", `${L}Gemini heard a problem: ${e.issue}`];
      if (e.do === "synth" && !e.pre) return ["", `${L}synthesized ${e.dur}s for a ${e.slot}s slot`];
      return null;
    default:
      return null;
  }
}


const STAGES = [
  ["Start a worker", "A Cloud Run worker starts just for this video, usually within seconds (up to a minute and a half right after an update)."],
  ["Get the video", "Fetching the first three minutes of the video."],
  ["Listen", "Chirp 3 times every word and tells the speakers apart. The voice is lifted off the music, and Gemini corrects names and jargon by ear."],
  ["Translate to fit", "Each sentence is rewritten to fit the time the speaker actually took, pauses included."],
  ["Speak", "Every line is spoken in the matched voice, then measured against the speaker's timing."],
  ["Listen back and redo", "Gemini listens to each spoken line and sends back the ones that are wrong."],
  ["Mix and finish", "The lines go back on the original timeline, over the original music."]
];
const STAGES_NATIVE = [
  STAGES[0], STAGES[1],
  ["Listen and watch", "Chirp 3 times every word and the voice is lifted off the music. Gemini 4 watches the video and groups the words into lines, one complete thought each, with names spelled from what it sees."],
  ["Translate", "For each language Gemini 4 writes a director's note, then translates every line once, knowing how many seconds the speaker talks."],
  ["Speak and measure", "Every line is spoken in the matched voice and measured. If the whole dub runs fast or slow, all of it is spoken again at one other pace."],
  ["Rewrite what misses", "Lines still off their time go back to Gemini with the measured seconds. A new take is kept only if it lands closer. Two rounds at most."],
  STAGES[6]
];
const STAGE_OF = { directed: 2, native_fallback: 2, fetched: 1, start: 1, voice: 1, transcribed: 2, separated: 2, cast: 2, proofread: 2, brief: 2, translated: 3, timing_fallback: 3, voiced: 4, language_done: 6, done: 6 };
let openStages = null;

function lineProblems() {
  const map = new Map();
  for (const e of state.events) {
    if (e.kind !== "line" || e.do === "synth") continue;
    const key = `${e.lang}:${e.id}`;
    const p = map.get(key) || { lang: e.lang, id: e.id, checks: 0, bad: false, issue: "", lastOk: null, fixes: 0 };
    if (e.do === "check") { p.checks++; p.lastOk = e.ok === true; if (e.ok === false) { p.bad = true; p.issue = p.issue || e.issue || ""; } }
    else if (["flag", "translation_flag"].includes(e.do)) { p.bad = true; p.lastOk = false; p.issue = p.issue || e.issue || ""; }
    else { p.fixes++; if (e.do === "shorten") p.issue = p.issue || "Ran longer than the speaker's time."; if (e.do === "lengthen") p.issue = p.issue || "Left too long a silence."; }
    map.set(key, p);
  }
  return [...map.values()];
}

function renderLog() {
  const j = state.job, ev = state.events;
  const t0 = j?.started || j?.created || ev[0]?.t || 0;
  const running = !recordedMode && (!j || ["queued", "running"].includes(j.status));
  const nat = isNative(), stages = nat ? STAGES_NATIVE : STAGES;
  const groups = STAGES.map(() => []);
  ev.forEach(e => { const s = e.kind === "line" ? (e.do === "synth" ? 4 : 5) : nat && e.kind === "voiced" ? 5 : STAGE_OF[e.kind]; if (s != null) groups[s].push(e); });
  const langs = j?.langs?.length || new Set(ev.filter(e => e.lang).map(e => e.lang)).size || 1;
  const of = (s, kind) => groups[s].filter(e => e.kind === kind);
  const sum = (list, key) => list.reduce((n, e) => n + (Number(e[key]) || 0), 0);
  const reached = groups.reduce((m, g, i) => g.length ? i : m, ev.length ? 0 : -1);
  const closed = [ev.length > 0, of(1, "start").length > 0, (nat ? of(2, "directed").length > 0 || of(3, "translated").length > 0 : of(2, "brief").length > 0), of(3, "translated").length >= langs, nat ? of(5, "voiced").length >= langs : of(4, "voiced").length >= langs, of(6, "language_done").length >= langs, of(6, "done").length > 0];
  const cur = reached < 0 ? 0 : closed[reached] ? reached + 1 : reached;
  const problems = lineProblems(), sentBack = problems.filter(p => p.bad), redone = sentBack.filter(p => p.lastOk), trimmed = problems.filter(p => !p.bad && p.fixes).length;
  const cast = of(2, "cast")[0]?.speakers || [], own = cast.find(c => c.why?.startsWith("creator"));
  const lineEv = (s, f) => groups[s].filter(e => e.kind === "line" && (!f || f(e)));
  const rewrites = lineEv(5, e => ["lengthen", "shorten"].includes(e.do));
  const factsNative = [
    null, null,
    () => [of(2, "transcribed")[0] && `${of(2, "transcribed")[0].words} words timed`, of(2, "directed")[0] && `Gemini 4 made ${of(2, "directed")[0].lines} lines`, of(2, "directed")[0]?.tone && `tone: ${of(2, "directed")[0].tone}`].filter(Boolean).join(" · "),
    () => of(3, "translated").length ? `${of(3, "translated").length} of ${langs} languages` : "",
    () => groups[4].length ? `${lineEv(4).length} takes spoken and measured` : "",
    () => rewrites.length || of(5, "voiced").length ? `${new Set(rewrites.filter(e => e.kept).map(e => `${e.lang}:${e.id}`)).size} lines rewritten (${rewrites.filter(e => e.kept).length} of ${rewrites.length} takes kept)${of(5, "voiced").some(e => e.pace && e.pace !== "normal") ? " · pace changed for the whole dub" : ""}` : "",
    null
  ];
  const facts = [
    () => ev.length ? "Ready" : "",
    () => of(1, "start")[0] ? `${mmss(of(1, "start")[0].duration)} of video` : "",
    () => [of(2, "transcribed")[0] && `${of(2, "transcribed")[0].words} words timed`, of(2, "proofread")[0] && `${of(2, "proofread")[0].cues} lines`, own ? `the creator's voice matched ${Number(own.match).toFixed(2)}` : cast.length ? `${cast.filter(c => !(c.seconds < 2)).length} voice${cast.filter(c => !(c.seconds < 2)).length === 1 ? "" : "s"} cast` : ""].filter(Boolean).join(" · "),
    () => of(3, "translated").length ? `${of(3, "translated").length} of ${langs} languages` : "",
    () => of(4, "voiced").length ? `${sum(of(4, "voiced"), "lines")} lines spoken${sum(of(4, "voiced"), "revised") ? ` · ${sum(of(4, "voiced"), "revised")} rewritten to fit the timing` : ""}` : groups[4].length ? `${groups[4].length} lines spoken` : "",
    () => problems.length ? `${problems.length - sentBack.length} passed first time · ${sentBack.length} sent back · ${redone.length} redone and passed${trimmed ? ` · ${trimmed} trimmed to fit` : ""}` : "",
    () => of(6, "done")[0] ? `Finished in ${mmss(of(6, "done")[0].sec_total)}` : of(6, "language_done").length ? `${of(6, "language_done").length} of ${langs} languages mixed` : ""
  ];
  if (nat) factsNative.forEach((f, i) => { if (f) facts[i] = f; });
  if (!openStages || !state.stageTouched) openStages = new Set(running ? [cur] : sentBack.length || (nat && rewrites.length) ? [5] : []);
  const body = i => {
    if (i === 5 && nat) {
      if (!rewrites.length) return "";
      const idx = e => { const k = rows(e.lang).findIndex(r => r.id === e.id); return k >= 0 ? k : Number(e.id) || 0; };
      return `<ol class="stg-ev fixes">${rewrites.slice(-40).map(e => `<li><button type="button" data-l="${esc(e.lang)}" data-id="${esc(e.id)}"><span class="who">${esc(LANG[e.lang] || e.lang)} · line ${idx(e) + 1}</span><span class="what">${e.do === "shorten" ? "Ran long" : "Ran short"} → ${Number(e.dur).toFixed(1)} s for ${Number(e.slot).toFixed(1)} s · “${esc(e.text)}”</span><i class="mark ${e.kept ? "fix" : ""}">${e.kept ? "Kept" : "Dropped"}</i></button></li>`).join("")}</ol><p class="stg-note">Each rewrite was spoken and measured; only takes that landed closer were kept.</p>`;
    }
    if (i === 5) {
      if (!problems.length) return "";
      const idx = p => { const i = rows(p.lang).findIndex(r => r.id === p.id); return i >= 0 ? i : Number(p.id) || 0; };
      return `<ol class="stg-ev fixes">${sentBack.map(p => `<li><button type="button" data-l="${esc(p.lang)}" data-id="${esc(p.id)}"><span class="who">${esc(LANG[p.lang] || p.lang)} · line ${idx(p) + 1}</span><span class="what">${esc(p.issue || "Sent back by the listening check.")}</span><i class="mark ${p.lastOk || running ? "fix" : "flag"}">${p.lastOk ? "Redone, passed" : running ? "Redoing" : "Needs you"}</i></button></li>`).join("")}</ol><p class="stg-note">${problems.length - sentBack.length} lines passed on the first listen.${sentBack.length ? " Click a line to open it in the script." : ""}</p>`;
    }
    const list = groups[i].filter(e => e.kind !== "line").map(e => { const label = evText(e); return label ? `<li><time>${mmss(Math.max(0, e.t - t0))}</time><span>${esc(label[1])}</span></li>` : ""; }).join("");
    return list ? `<ol class="stg-ev">${list}</ol>` : "";
  };
  const ol = $("#log"), top = ol.scrollTop;
  ol.innerHTML = stages.map(([name, why], i) => {
    const st = !running ? (j?.status === "error" && i > reached ? "todo" : j?.status === "error" && i === reached && !closed[i] ? "stopped" : "done") : i < cur ? "done" : i === cur ? "now" : "todo";
    const last = groups[i][groups[i].length - 1];
    const open = openStages.has(i);
    return `<li class="stg ${st} ${open ? "open" : ""}"><button type="button" class="stg-h" data-s="${i}" aria-expanded="${open}"><i class="tick"></i><span class="stg-n">${name}</span><span class="stg-f">${esc(st === "todo" ? "" : facts[i]() || (st === "now" ? "Working…" : ""))}</span><time>${last && st !== "now" ? mmss(Math.max(0, last.t - t0)) : ""}</time></button>${open ? `<div class="stg-b"><p class="stg-why">${why}</p>${body(i)}</div>` : ""}</li>`;
  }).join("");
  ol.scrollTop = top;
  ol.querySelectorAll(".stg-h").forEach(b => b.onclick = () => {
    const i = +b.dataset.s;
    state.stageTouched = true;
    openStages.has(i) ? openStages.delete(i) : openStages.add(i);
    renderLog();
  });
  ol.querySelectorAll(".fixes button").forEach(b => b.onclick = () => {
    const i = rows(b.dataset.l).findIndex(r => String(r.id) === b.dataset.id);
    if (i < 0) return;
    state.picked = false;
    choose(b.dataset.l, i);
  });
  $("#log-count").textContent = running ? `step ${Math.min(cur + 1, 7)} of 7` : "";
}

function renderSteps() {
  $("#steps").hidden = true;
  renderLog();
  renderBoard();
  renderDirector();
}
// One card per target language while the job runs: where that language is in translate, speak, check, mix.
function renderBoard() {
  const j = state.job, el = $("#board");
  const running = !recordedMode && (!j || ["queued", "running"].includes(j.status));
  const langs = j?.langs || [];
  if (!running || !langs.length) { el.innerHTML = ""; return; }
  const ev = state.events, problems = lineProblems();
  const scriptReady = ev.some(e => e.kind === (isNative() ? "directed" : "brief"));
  el.innerHTML = langs.map(l => {
    const tr = ev.find(e => e.kind === "translated" && e.lang === l), vo = ev.find(e => e.kind === "voiced" && e.lang === l), done = ev.find(e => e.kind === "language_done" && e.lang === l);
    const mine = problems.filter(p => p.lang === l), back = mine.filter(p => p.bad), fixed = back.filter(p => p.lastOk).length;
    const lines = Number(vo?.lines || tr?.lines) || 0;
    const step = done ? 4 : vo ? 2 : tr ? 1 : 0;
    const ready = done && j.outputs?.[`video.${l}.mp4`];
    if (isNative()) {
      const mineEv = ev.filter(e => e.kind === "line" && e.lang === l), spoken = new Set(mineEv.filter(e => e.do === "synth").map(e => e.id)).size;
      const rw = mineEv.filter(e => ["lengthen", "shorten"].includes(e.do)), stepN = done ? 4 : vo ? 3 : rw.length ? 2 : tr ? 1 : 0;
      const textN = done ? `${done.on_time} of ${done.lines} lines on time · line length ${pct(done.fill)} of the speaker's.${ready ? "" : " Mixing over the music."}` :
        vo ? `${vo.rewritten} lines rewritten to fit. Mixing over the music.` :
        rw.length ? `Rewriting lines that missed: <em>${rw.filter(e => e.kept).length} of ${rw.length} kept</em>.` :
        tr ? `Speaking and measuring: ${spoken} of ${tr.lines} lines.` :
        scriptReady ? "Writing a director's note, then every line once." : "Waiting for Gemini 4 to finish watching the video.";
      const labelN = done ? (ready ? "Ready" : "Mixing") : vo ? "Mixing" : rw.length ? "Rewriting" : tr ? "Speaking" : scriptReady ? "Translating" : "Waiting";
      return `<div class="lb ${ready ? "ready" : ""}"><div class="lb-h"><b lang="${esc(l)}">${esc(LANG[l] || l)}</b><span>${labelN}</span></div><div class="lb-steps">${[0, 1, 2, 3].map(i => `<i class="${i < stepN ? "on" : i === stepN && (scriptReady || i > 0) ? "now" : ""}"></i>`).join("")}</div><p>${textN}</p>${ready ? `<button type="button" data-l="${esc(l)}">Play ${esc(LANG[l] || l)}</button>` : ""}</div>`;
    }
    const text = done ? `${lines} lines, all heard back.${back.length ? ` <em>${fixed} redone by the agent.</em>` : ""}${ready ? "" : " Mixing over the music."}` :
      vo ? `Listening back: ${mine.filter(p => p.lastOk).length} of ${lines} checked.${back.length ? ` <em>${back.length} sent back.</em>` : ""}` :
      tr ? `${lines} lines rewritten to fit. Speaking them now.` :
      scriptReady ? "Rewriting each line to fit the seconds it was said in." : "Waiting for the script. The agent is still listening to the original.";
    const label = done ? (ready ? "Ready" : "Mixing") : vo ? "Checking" : tr ? "Speaking" : scriptReady ? "Translating" : "Waiting";
    return `<div class="lb ${ready ? "ready" : ""}"><div class="lb-h"><b lang="${esc(l)}">${esc(LANG[l] || l)}</b><span>${label}</span></div><div class="lb-steps">${[0, 1, 2, 3].map(i => `<i class="${i < step ? "on" : i === step && (scriptReady || i > 0) ? "now" : ""}"></i>`).join("")}</div><p>${text}</p>${ready ? `<button type="button" data-l="${esc(l)}">Play ${esc(LANG[l] || l)}</button>` : ""}</div>`;
  }).join("");
  el.querySelectorAll("button").forEach(b => b.onclick = () => { selectTrack(b.dataset.l); $("#video").play?.().catch(() => {}); });
}


// Share of the original's speech time (line by line) during which the dub is also speaking.
function timingMatch(l) {
  const rs = rows(l);
  if (!rs.length || !rs.every(timed)) return null;
  const merge = xs => xs.filter(([a, b]) => b > a).sort((p, q) => p[0] - q[0]).reduce((m, [a, b]) => {
    const last = m[m.length - 1];
    if (last && a <= last[1]) last[1] = Math.max(last[1], b); else m.push([a, b]);
    return m;
  }, []);
  const src = merge(rs.map(r => interval(r, true))), dub = merge(rs.map(r => interval(r)));
  const total = src.reduce((n, [a, b]) => n + b - a, 0);
  if (!total) return null;
  let both = 0;
  for (const [a, b] of src) for (const [c, d] of dub) both += Math.max(0, Math.min(b, d) - Math.max(a, c));
  return Math.round(100 * both / total);
}

function renderStats() {
  const r = state.job?.report;
  if (!r?.langs?.length) return;
  const all = r.langs.reduce((n, l) => n + l.lines, 0),
    ok = r.langs.reduce((n, l) => n + l.ok, 0),
    first = r.langs.reduce((n, l) => n + l.first_pass_ok, 0);
  const serialValidation = Boolean(r.validation && r.timing_provenance);
  const preparedSource = state.job.validation_scope === "prepared_source_turns";
  const provenance = $("#stats-provenance");
  provenance.hidden = !r.timing_provenance && !preparedSource;
  provenance.textContent = preparedSource ? (r.timing_provenance || "Recorded local validation time. This is not an end-to-end pipeline benchmark.") : serialValidation ? "Local serial validation, measured from artifact timestamps. This is not concurrent job processing time or Cloud Run latency." : r.timing_provenance || "";
  const fixed = Object.values(state.lines).reduce((n, d) => n + (d.rows || []).filter(repaired).length, 0);
  const recovered = Number.isFinite(first) ? ok - first : fixed;
  const nat = r.langs.some(x => x.engine === "native");
  const cur = r.langs.find(x => x.lang === activeLang()) || r.langs[0];
  $("#stats").innerHTML = (nat ? [
    ...(() => {  // same rule as Line by line: dub seconds within 90–112% of the speaker's
      const rs = Object.keys(state.lines).flatMap(l => rows(l)).filter(x => x.text && timed(x));
      return rs.length ? [[`${rs.filter(fitOk).length}/${rs.length}`, "lines within 90–112% of the speaker's time"]]
        : [[`${r.langs.reduce((n, x) => n + (x.on_time ?? x.lines), 0)}/${all}`, "lines on time, all languages"]];
    })(),
    [`${r.langs.reduce((n, x) => n + (x.rewritten || 0), 0)}`, "lines Gemini 4 rewrote to fit"],
    ...(Number.isFinite(cur?.fill) ? [[pct(cur.fill), `line length vs the speaker, ${LANG[cur.lang] || cur.lang}`]] : []),
    [mmss(r.sec_total), "start to finish"]
  ] : [
    [`${ok}/${all}`, "lines passed the listening check"],
    [`${recovered}`, "fixed by the agent, all languages"],
    [`${all-ok}`, "need you"],
    ...(() => { const l = activeLang(), m = l && l !== "orig" ? timingMatch(l) : null; return m == null ? [] : [[`${m}%`, `timing match, ${LANG[l] || l}`]]; })(),
    [mmss(r.sec_total), preparedSource ? "local validation" : serialValidation ? "serial validation" : "start to finish"]
  ]).map(([n, l], i) => i === 1 && fixed ? `<button type="button" class="stat go" id="show-fixed" title="Show the lines the agent fixed"><b>${esc(n)}</b><span>${l} · <u>show</u></span></button>` : `<div class="stat"><b>${esc(n)}</b><span>${l}</span></div>`).join("");
  const go = $("#show-fixed");
  if (go) go.onclick = () => {
    const withFixes = Object.keys(state.lines).filter(lang => rows(lang).some(repaired));
    const lang = withFixes.includes(state.track) ? state.track : withFixes[0];
    $("#only-fixed").checked = true;
    state.picked = false;
    choose(lang, rows(lang).findIndex(repaired));
  };
}

function renderLines() {}
$("#only-fixed").onchange = renderTranscript;

// The landing showcase lives in showcase.js; the studio only needs to silence it.
function heroPause() {
  window.showcasePause?.();
}
const FEATURED_JOB = "ObxjRToDAa0-e27c347aee8fa874";
async function loadExamples() {
  const snap = await getDocs(query(collection(db, "jobs"), where("demo", "==", true), limit(12)));
  const jobs = snap.docs.map(d => ({
    id: d.id,
    ...d.data()
  })).sort((a, b) => (b.created || 0) - (a.created || 0));
  // The landing's reference job (the panels, run log and line-length numbers come from it) leads the cards.
  if (!jobs.some(j => j.id === FEATURED_JOB)) {
    const f = await getDoc(doc(db, "jobs", FEATURED_JOB)).catch(() => null);
    if (f?.exists() && f.data().status === "done") jobs.unshift({ id: f.id, ...f.data(), featured: true });
  } else jobs.find(j => j.id === FEATURED_JOB).featured = true;
  const cards = $("#cards");
  const sampleButton = $("#sample-open");
  const featured = jobs.find(j => j.featured === true) || jobs.find(j => j.report?.src === "ko" && j.report.duration <= 180 && j.report.langs?.length >= 3) || jobs[0];
  if (featured) {
    sampleButton.disabled = false;
    sampleButton.textContent = "Open the studio";
    sampleButton.hidden = false;
    sampleButton.onclick = () => {
      history.pushState({}, "", `?job=${encodeURIComponent(featured.id)}`);
      open(featured.id);
    };
  } else {
    sampleButton.textContent = "No samples yet";
  }
  cards.innerHTML = "";
  if (featured) jobs.sort((a, b) => (b === featured) - (a === featured));  // the creator's own-voice sample leads
  for (const j of jobs) {
    const c = $("#t-card").content.cloneNode(true);
    const a = c.querySelector("a");
    a.href = `?job=${encodeURIComponent(j.id)}`;
    a.onclick = e => {
      e.preventDefault();
      history.pushState({}, "", a.href);
      open(j.id);
    };
    c.querySelector("img").src = safeUrl(j.thumbnail);
    c.querySelector("b").textContent = j.title || "Dubbed sample";
    const names = (j.report?.langs || []).map(l => LANG[l.lang] || l.lang);
    c.querySelector("span").textContent = names.length > 4 ? `${names.length} languages · ${names.slice(0, 3).join(" / ")} …` : names.join(" / ");
    cards.appendChild(c);
  }
  if (!jobs.length) cards.innerHTML = '<p class="muted">No finished samples are available yet.</p>';
  return jobs;
}
window.addEventListener("popstate", () => {
  if (recordedMode) {
    location.reload();
    return;
  }
  const id = new URLSearchParams(location.search).get("job");
  if (id) open(id);
  else {
    generation++;
    mediaGeneration++;
    unsub.forEach(stop => stop());
    unsub = [];
    wantedPlaying = false;
    wantedTime = 0;
    const video = $("#video");
    video.pause();
    video.removeAttribute("src");
    delete video.dataset.url;
    video.load();
    $("#studio").hidden = true;
    document.body.classList.remove("in-studio");
    state = {job:null,events:[],lines:{},track:"orig",lineLang:null,selected:0};
  }
});
async function loadRecordedManifest(reference) {
  const url = new URL(reference, location.href);
  const directory = new URL("./review/", location.href).pathname;
  if (url.origin !== location.origin || !url.pathname.startsWith(directory) || !url.pathname.endsWith(".json") || url.username || url.password || url.search || url.hash) throw Error("Choose a JSON manifest inside this site's review directory.");
  const response = await fetch(url, {
    credentials: "same-origin"
  });
  if (!response.ok) throw Error("The recorded review manifest could not load.");
  const data = await response.json();
  if (!data.job || !data.lines || typeof data.lines !== "object" || !Array.isArray(data.events)) throw Error("The review manifest needs job, lines and events.");
  const asset = value => {
    const u = new URL(value, url);
    if (u.origin !== location.origin || !u.pathname.startsWith(directory) || u.username || u.password) throw Error("Review media must stay inside this site's review directory.");
    return u.href;
  };
  data.job.outputs = Object.fromEntries(Object.entries(data.job.outputs || {}).map(([key, value]) => [key, asset(value)]));
  if (data.job.thumbnail) data.job.thumbnail = asset(data.job.thumbnail);
  data.job.can_regenerate = false;
  openLocal(data);
}
const initial = new URLSearchParams(location.search).get("job");
if (LOCAL) openLocal(LOCAL);
else if (reviewParam) {
  loadRecordedManifest(reviewParam).catch(error => {
    $(".hero").hidden = true;
    $("#examples").hidden = true;
    $("#how").hidden = true;
    $("#studio").hidden = false;
    document.querySelectorAll('.bar nav a').forEach(link => link.hidden = true);
    $("#j-title").textContent = "Recorded review unavailable";
    $("#j-status").textContent = error.message;
  });
} else {
  if (initial) open(initial);
  loadExamples().catch(() => {
    $("#cards").innerHTML = '<p class="muted">Samples could not load. Reload to try again.</p>';
    $("#sample-open").textContent = "Samples unavailable";
  });
}
