"use strict";

const LANGUAGES = [["python", "Python"], ["javascript", "JavaScript"], ["html", "HTML"], ["css", "CSS"], ["java", "Java"], ["c", "C"], ["cpp", "C++"]];

async function selectProject(projectId) {
  State.coding.projectId = projectId;
  State.coding.fileId = null;
  const data = await api("GET", `/api/coding/projects/${projectId}/files`);
  const files = data.files || [];
  const list = $("#file-list");
  if (!list) return;
  list.innerHTML = files.length
    ? files.map((file) => `<div class="file-item ${State.coding.fileId === file.id ? "active" : ""}" data-file="${file.id}">
        <span>⌘ ${esc(file.name)}</span>
        <button type="button" title="Hapus" data-delete-file="${file.id}">×</button>
      </div>`).join("")
    : `<div class="empty">Belum ada file.</div>`;
  $$("[data-file]").forEach((item) => item.addEventListener("click", (event) => {
    if (event.target.closest("[data-delete-file]")) return;
    openFile(item.dataset.file);
  }));
  $$("[data-delete-file]").forEach((button) => button.addEventListener("click", async (event) => {
    event.stopPropagation();
    if (!await confirmAction("Hapus file?", "Isi file akan hilang.")) return;
    try {
      await api("DELETE", `/api/coding/files/${button.dataset.deleteFile}`);
      selectProject(projectId);
    } catch (error) { toast(error.message, "error"); }
  }));
  if (files.length) await openFile(files[0].id);
}

async function openFile(fileId) {
  const data = await api("GET", `/api/coding/files/${fileId}`);
  const file = data.file;
  State.coding.fileId = file.id;
  const editor = $("#code-editor");
  const nameInput = $("#file-name");
  if (editor) editor.value = file.content;
  if (nameInput) nameInput.value = file.name;
  const language = $("#code-language");
  if (language) language.value = file.language;
  $$("[data-file]").forEach((node) => node.classList.toggle("active", node.dataset.file === file.id));
  $("#coding-output").innerHTML = "";
}

async function saveFile() {
  if (!State.coding.projectId) { toast("Pilih proyek dulu.", "error"); return; }
  const name = val("file-name").trim();
  if (!name) { toast("Nama file wajib diisi.", "error"); return; }
  try {
    const data = await api("POST", "/api/coding/files", {
      project_id: State.coding.projectId,
      name,
      language: val("code-language"),
      content: $("#code-editor").value,
    });
    State.coding.fileId = data.file.id;
    toast("File disimpan.");
    await selectProject(State.coding.projectId);
  } catch (error) { toast(error.message, "error"); }
}

PAGES.coding = async function () {
  const data = await api("GET", "/api/coding/projects");
  const projects = data.projects || [];
  const run = data.run || { available: false, reason: "" };

  const projectOptions = projects.map((project) =>
    `<option value="${project.id}">${esc(project.name)} (${esc(project.language)})</option>`).join("");
  const languageOptions = LANGUAGES.map(([value, label]) =>
    `<option value="${value}">${label}</option>`).join("");

  setView(`
    <div class="notice">Eksekusi kode: <strong>${run.available ? "aktif" : "belum tersedia"}</strong> — ${esc(run.reason)}</div>

    <div class="split mt">
      <section class="card">
        <div class="row between"><h2>Proyek</h2><button class="btn small primary" id="new-project">+ Proyek</button></div>
        <select id="project-select" class="block"><option value="">— pilih proyek —</option>${projectOptions}</select>
        <div class="row gap mt">
          <button class="btn small" id="new-file" ${projects.length ? "" : "disabled"}>+ File</button>
          <button class="btn small danger" id="delete-project" ${projects.length ? "" : "disabled"}>Hapus proyek</button>
        </div>
        <div class="file-list mt" id="file-list"><div class="empty">Pilih proyek.</div></div>
      </section>

      <section class="card">
        <div class="row gap wrap">
          <label class="field grow">Nama file<input id="file-name" value="main.py" maxlength="120"></label>
          <label class="field">Bahasa<select id="code-language">${languageOptions}</select></label>
        </div>
        <textarea id="code-editor" class="editor mt" spellcheck="false" placeholder="Tulis kode di sini…"></textarea>
        <div class="row gap wrap mt">
          <button class="btn primary" id="save-file">Simpan</button>
          <button class="btn" id="scan-code">Pindai keamanan</button>
          <button class="btn" id="explain-code">Jelaskan</button>
          <button class="btn" id="run-code" disabled title="${esc(run.reason)}">Run (nonaktif)</button>
          <span class="muted small">Eksekusi dinonaktifkan sampai sandbox teruji.</span>
        </div>
        <div id="coding-output" class="mt"></div>
      </section>
    </div>`);

  const projectSelect = $("#project-select");
  const createProject = async () => {
    const confirmed = await openModal({
      title: "Proyek baru",
      body: `<label class="field">Nama<input id="project-name" maxlength="120"></label>
        <label class="field">Bahasa<select id="project-language">${languageOptions}</select></label>`,
      confirmText: "Buat",
    });
    if (!confirmed) return;
    try {
      const result = await api("POST", "/api/coding/projects", {
        name: val("project-name"), language: val("project-language"),
      });
      await selectProject(result.project.id);
      PAGES.coding();
    } catch (error) { toast(error.message, "error"); }
  };
  $("#new-project").addEventListener("click", createProject);

  if (projects.length) {
    projectSelect.value = State.coding.projectId && projects.some((p) => p.id === State.coding.projectId)
      ? State.coding.projectId : projects[0].id;
    await selectProject(projectSelect.value);
  }

  projectSelect.addEventListener("change", async () => {
    if (!projectSelect.value) return;
    await selectProject(projectSelect.value);
  });

  $("#new-file").addEventListener("click", async () => {
    if (!State.coding.projectId) return;
    const confirmed = await openModal({
      title: "File baru",
      body: `<label class="field">Nama file<input id="new-file-name" placeholder="mis. app.py" maxlength="120"></label>`,
      confirmText: "Buat",
    });
    if (!confirmed) return;
    try {
      const result = await api("POST", "/api/coding/files", {
        project_id: State.coding.projectId,
        name: val("new-file-name"),
        content: "",
        language: val("code-language"),
      });
      await selectProject(State.coding.projectId);
      await openFile(result.file.id);
    } catch (error) { toast(error.message, "error"); }
  });

  $("#delete-project").addEventListener("click", async () => {
    if (!State.coding.projectId) return;
    if (!await confirmAction("Hapus proyek?", "Semua file di dalam proyek ikut dihapus.")) return;
    try {
      await api("DELETE", `/api/coding/projects/${State.coding.projectId}`);
      State.coding.projectId = null;
      PAGES.coding();
    } catch (error) { toast(error.message, "error"); }
  });

  $("#save-file").addEventListener("click", saveFile);

  $("#scan-code").addEventListener("click", async () => {
    try {
      const result = await api("POST", "/api/coding/scan", { code: $("#code-editor").value });
      const findings = result.result.findings || [];
      $("#coding-output").innerHTML = `<div class="card">
        <h3>Pemindaian keamanan</h3>
        <p class="muted small">${esc(result.result.summary)}</p>
        ${findings.map((finding) => `<div class="scan-finding ${esc(finding.severity)}">
          <strong>Baris ${finding.line} · ${esc(finding.severity)}</strong>
          <div>${esc(finding.message)}</div>
          <code>${esc(finding.snippet)}</code>
        </div>`).join("") || '<div class="empty">Tidak ada pola berisiko terdeteksi.</div>'}
      </div>`;
    } catch (error) { toast(error.message, "error"); }
  });

  $("#explain-code").addEventListener("click", async () => {
    const button = $("#explain-code");
    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span>Menjelaskan…';
    try {
      const result = await api("POST", "/api/coding/explain", {
        code: $("#code-editor").value,
        language: val("code-language"),
      });
      $("#coding-output").innerHTML = `<div class="card"><h3>Penjelasan</h3><div class="md">${md(result.reply)}</div></div>`;
    } catch (error) {
      toast(error.message, "error");
    } finally {
      button.disabled = false;
      button.textContent = "Jelaskan";
    }
  });

  $("#code-language").addEventListener("change", () => {
    const name = val("file-name");
    if (name && State.coding.fileId) {
      const map = { javascript: "js", python: "py", html: "html", css: "css", java: "java", c: "c", cpp: "cpp" };
      const base = name.includes(".") ? name.slice(0, name.lastIndexOf(".")) : name;
      $("#file-name").value = `${base}.${map[val("code-language")] || "txt"}`;
    }
  });
};
