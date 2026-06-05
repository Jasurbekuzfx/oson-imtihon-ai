"use strict";

const state = {
  subjects: [],
  currentId: null,
};

const $ = (sel) => document.querySelector(sel);

async function api(path, options = {}) {
  const res = await fetch(path, options);
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Xatolik (${res.status})`);
  }
  return data;
}

// ---------------------------------------------------------------------------
// Status
// ---------------------------------------------------------------------------
async function loadStatus() {
  try {
    const s = await api("/api/status");
    const el = $("#ai-status");
    if (s.has_llm) {
      el.textContent = "AI yoqilgan · " + s.generation_model;
      el.className = "text-xs px-3 py-1 rounded-full bg-emerald-600";
    } else {
      el.textContent = "Kalitsiz rejim (keyword qidiruv)";
      el.className = "text-xs px-3 py-1 rounded-full bg-amber-600";
    }
  } catch (e) {
    $("#ai-status").textContent = "Holat noma'lum";
  }
}

// ---------------------------------------------------------------------------
// Subjects
// ---------------------------------------------------------------------------
async function loadSubjects() {
  state.subjects = await api("/api/subjects");
  renderSubjects();
}

function renderSubjects() {
  const list = $("#subject-list");
  list.innerHTML = "";
  if (state.subjects.length === 0) {
    list.innerHTML = '<li class="text-sm text-slate-400">Hozircha fan yo\'q</li>';
    return;
  }
  for (const sub of state.subjects) {
    const li = document.createElement("li");
    const active = sub.id === state.currentId;
    li.className =
      "px-3 py-2 rounded-lg text-sm cursor-pointer flex justify-between items-center " +
      (active ? "bg-slate-900 text-white" : "hover:bg-slate-100");
    li.innerHTML = `<span class="truncate">${escapeHtml(sub.name)}</span>
      <span class="text-xs ${active ? "text-slate-300" : "text-slate-400"}">${sub.num_files}</span>`;
    li.onclick = () => selectSubject(sub.id);
    list.appendChild(li);
  }
}

async function addSubject() {
  const input = $("#new-subject");
  const name = input.value.trim();
  if (!name) return;
  try {
    const sub = await api("/api/subjects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    });
    input.value = "";
    await loadSubjects();
    selectSubject(sub.id);
  } catch (e) {
    alert(e.message);
  }
}

function currentSubject() {
  return state.subjects.find((s) => s.id === state.currentId) || null;
}

async function selectSubject(id) {
  state.currentId = id;
  renderSubjects();
  const sub = currentSubject();
  if (!sub) return;
  $("#empty-state").classList.add("hidden");
  $("#subject-panel").classList.remove("hidden");
  $("#subject-title").textContent = sub.name;
  $("#answer").classList.add("hidden");
  $("#question").value = "";
  updateSubjectMeta();
  await loadFiles();
}

function updateSubjectMeta() {
  const sub = currentSubject();
  if (!sub) return;
  $("#subject-meta").textContent =
    `${sub.num_files} fayl · ${sub.num_chunks} bo'lak indekslangan`;
}

async function deleteSubject() {
  const sub = currentSubject();
  if (!sub) return;
  if (!confirm(`"${sub.name}" fani va uning barcha materiallari o'chirilsinmi?`)) return;
  await api(`/api/subjects/${sub.id}`, { method: "DELETE" });
  state.currentId = null;
  $("#subject-panel").classList.add("hidden");
  $("#empty-state").classList.remove("hidden");
  await loadSubjects();
}

// ---------------------------------------------------------------------------
// Files
// ---------------------------------------------------------------------------
async function loadFiles() {
  const sub = currentSubject();
  if (!sub) return;
  const files = await api(`/api/subjects/${sub.id}/files`);
  const list = $("#file-list");
  list.innerHTML = "";
  if (files.length === 0) {
    list.innerHTML = '<li class="text-sm text-slate-400 py-2">Hali fayl yuklanmagan</li>';
    return;
  }
  for (const f of files) {
    const li = document.createElement("li");
    li.className = "py-2 flex items-center justify-between text-sm";
    li.innerHTML = `<div class="min-w-0">
        <p class="truncate font-medium">${escapeHtml(f.filename)}</p>
        <p class="text-xs text-slate-400">${f.filetype} · ${f.num_chunks} bo'lak</p>
      </div>`;
    const btn = document.createElement("button");
    btn.className = "text-red-500 hover:underline text-xs ml-3 shrink-0";
    btn.textContent = "o'chirish";
    btn.onclick = async () => {
      await api(`/api/subjects/${sub.id}/files/${f.id}`, { method: "DELETE" });
      await refreshCurrent();
    };
    li.appendChild(btn);
    list.appendChild(li);
  }
}

async function uploadFiles(fileList) {
  const sub = currentSubject();
  if (!sub || !fileList.length) return;
  const fd = new FormData();
  for (const f of fileList) fd.append("files", f);
  const status = $("#upload-status");
  status.innerHTML = '<span class="text-slate-500">Yuklanmoqda va indekslanmoqda…</span>';
  try {
    const res = await api(`/api/subjects/${sub.id}/upload`, { method: "POST", body: fd });
    const lines = res.files
      .map((f) => {
        const ok = f.num_chunks > 0;
        const color = ok ? "text-emerald-600" : "text-amber-600";
        return `<div class="${color}">${ok ? "✓" : "⚠"} ${escapeHtml(f.filename)} — ${f.status}</div>`;
      })
      .join("");
    status.innerHTML = lines;
    await refreshCurrent();
  } catch (e) {
    status.innerHTML = `<span class="text-red-600">${e.message}</span>`;
  }
}

async function refreshCurrent() {
  await loadSubjects();
  renderSubjects();
  updateSubjectMeta();
  await loadFiles();
}

// ---------------------------------------------------------------------------
// Ask
// ---------------------------------------------------------------------------
async function ask() {
  const sub = currentSubject();
  if (!sub) return;
  const question = $("#question").value.trim();
  if (!question) return;
  const mode = $("#mode-select").value;
  const btn = $("#ask-btn");
  const answerEl = $("#answer");
  btn.disabled = true;
  btn.textContent = "Qidirilmoqda…";
  answerEl.classList.remove("hidden");
  answerEl.innerHTML = '<p class="text-slate-500 text-sm">Fan bazasidan javob qidirilmoqda…</p>';
  try {
    const res = await api(`/api/subjects/${sub.id}/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, mode }),
    });
    const srcLine = res.sources.length
      ? `<div class="mt-3 text-xs text-slate-400">Manbalar: ${res.sources.map(escapeHtml).join(", ")}</div>`
      : "";
    const badge = res.used_llm
      ? '<span class="text-xs bg-emerald-100 text-emerald-700 px-2 py-0.5 rounded-full">AI javobi</span>'
      : '<span class="text-xs bg-amber-100 text-amber-700 px-2 py-0.5 rounded-full">Keyword rejim</span>';
    answerEl.innerHTML = `
      <div class="flex items-center gap-2 mb-2">
        <h4 class="font-semibold">Javob</h4>${badge}
      </div>
      <div class="answer-box text-sm leading-relaxed">${escapeHtml(res.answer)}</div>
      ${srcLine}`;
  } catch (e) {
    answerEl.innerHTML = `<p class="text-red-600 text-sm">${e.message}</p>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Javob topish";
  }
}

// ---------------------------------------------------------------------------
// Helpers & wiring
// ---------------------------------------------------------------------------
function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function wire() {
  $("#add-subject").onclick = addSubject;
  $("#new-subject").addEventListener("keydown", (e) => {
    if (e.key === "Enter") addSubject();
  });
  $("#delete-subject").onclick = deleteSubject;
  $("#ask-btn").onclick = ask;

  const dz = $("#dropzone");
  const input = $("#file-input");
  dz.onclick = () => input.click();
  input.onchange = () => {
    uploadFiles(Array.from(input.files));
    input.value = "";
  };
  dz.addEventListener("dragover", (e) => {
    e.preventDefault();
    dz.classList.add("border-slate-500", "bg-slate-50");
  });
  dz.addEventListener("dragleave", () => dz.classList.remove("border-slate-500", "bg-slate-50"));
  dz.addEventListener("drop", (e) => {
    e.preventDefault();
    dz.classList.remove("border-slate-500", "bg-slate-50");
    uploadFiles(Array.from(e.dataTransfer.files));
  });
}

(async function init() {
  wire();
  await loadStatus();
  await loadSubjects();
})();
