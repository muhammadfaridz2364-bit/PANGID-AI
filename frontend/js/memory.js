"use strict";

async function loadMemory(query = "", layer = "") {
  const params = new URLSearchParams();
  if (query) params.set("q", query);
  if (layer) params.set("layer", layer);
  const data = await api("GET", `/api/memory${params.toString() ? `?${params}` : ""}`);
  const memories = data.memories || [];
  const labels = {
    working: "Working", personal: "Personal", knowledge: "Knowledge", progress: "Progress",
  };
  const list = $("#memory-list");
  if (!list) return;
  list.innerHTML = memories.length
    ? memories.map((memory) => `<li data-memory="${memory.id}">
        <div class="row between gap">
          <div><span class="badge muted">${labels[memory.layer] || memory.layer}</span>
            <span class="muted small"> · ${fmtDate(memory.updated_at)}</span></div>
          <div class="row gap">
            <button class="btn small" data-edit-memory="${memory.id}">Edit</button>
            <button class="btn small danger" data-delete-memory="${memory.id}">Hapus</button>
          </div>
        </div>
        <p class="mt">${esc(memory.content)}</p>
      </li>`).join("")
    : `<div class="empty">Belum ada memori tersimpan.</div>`;

  const pauseButton = $("#memory-pause");
  if (pauseButton) {
    pauseButton.textContent = data.paused ? "Aktifkan memori" : "Jeda memori";
    pauseButton.dataset.paused = data.paused ? "1" : "0";
    pauseButton.className = `btn small ${data.paused ? "primary" : "ghost"}`;
  }
  State.memory = memories;

  $$("[data-edit-memory]").forEach((button) => button.addEventListener("click", async () => {
    const memory = (State.memory || []).find((item) => item.id === button.dataset.editMemory);
    if (!memory) return;
    const confirmed = await openModal({
      title: "Edit memori",
      body: `<label class="field">Lapisan<select id="memory-layer">
          ${Object.entries(labels).map(([value, label]) => `<option value="${value}" ${memory.layer === value ? "selected" : ""}>${label}</option>`).join("")}
        </select></label>
        <label class="field">Isi<textarea id="memory-content" rows="4" maxlength="2000">${esc(memory.content)}</textarea></label>`,
      confirmText: "Simpan",
    });
    if (!confirmed) return;
    try {
      await api("PATCH", `/api/memory/${memory.id}`, {
        content: val("memory-content"), layer: val("memory-layer"),
      });
      toast("Memori diperbarui.");
      loadMemory(val("memory-search"), val("memory-layer-filter"));
    } catch (error) { toast(error.message, "error"); }
  }));

  $$("[data-delete-memory]").forEach((button) => button.addEventListener("click", async () => {
    if (!await confirmAction("Hapus memori?", "Memori yang dihapus tidak dapat dikembalikan.")) return;
    try {
      await api("DELETE", `/api/memory/${button.dataset.deleteMemory}`);
      toast("Memori dihapus.");
      loadMemory(val("memory-search"), val("memory-layer-filter"));
    } catch (error) { toast(error.message, "error"); }
  }));
}

PAGES.memory = async function () {
  const data = await api("GET", "/api/memory");
  const labels = {
    working: "Working Memory", personal: "Personal Memory",
    knowledge: "Knowledge Memory", progress: "Progress Memory",
  };

  setView(`
    <div class="grid grid-2">
      <section class="card">
        <h2>Tambah memori</h2>
        <p class="muted small">Memori permanen hanya disimpan setelah kamu menekan Simpan atau memakai /remember.</p>
        <form id="memory-form" class="stack">
          <label class="field">Lapisan<select id="memory-new-layer">
            ${Object.entries(labels).map(([value, label]) => `<option value="${value}">${label}</option>`).join("")}
          </select></label>
          <label class="field">Isi<textarea id="memory-new-content" rows="3" maxlength="2000" required placeholder="Preferensi, pengetahuan, atau progres yang ingin diingat…"></textarea></label>
          <button class="btn primary" type="submit">Simpan memori</button>
        </form>
        <div class="row between mt">
          <span class="muted small">${data.paused ? "Memori sedang dijeda." : "Memori aktif."}</span>
          <button class="btn small ghost" id="memory-pause" data-paused="${data.paused ? 1 : 0}">
            ${data.paused ? "Aktifkan memori" : "Jeda memori"}
          </button>
        </div>
      </section>

      <section class="card">
        <h2>Cari memori</h2>
        <div class="form-grid">
          <label class="field grow">Kata kunci<input id="memory-search" placeholder="Cari isi memori…"></label>
          <label class="field">Lapisan<select id="memory-layer-filter">
            <option value="">Semua</option>
            ${Object.entries(labels).map(([value, label]) => `<option value="${value}">${label}</option>`).join("")}
          </select></label>
        </div>
        <p class="muted small mt">Konten yang tampak seperti password atau API key ditolak. Data sensitif tidak disimpan otomatis.</p>
      </section>
    </div>

    <section class="card mt">
      <h2>Memori tersimpan</h2>
      <ul class="list" id="memory-list"></ul>
    </section>`);

  $("#memory-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("POST", "/api/memory", {
        content: val("memory-new-content"),
        layer: val("memory-new-layer"),
      });
      toast("Memori disimpan.");
      PAGES.memory();
    } catch (error) { toast(error.message, "error"); }
  });

  $("#memory-pause").addEventListener("click", async (event) => {
    const paused = event.currentTarget.dataset.paused !== "1";
    try {
      await api("POST", "/api/memory/pause", { paused });
      toast(paused ? "Memori dijeda." : "Memori aktif kembali.");
      PAGES.memory();
    } catch (error) { toast(error.message, "error"); }
  });

  let searchTimer = null;
  $("#memory-search").addEventListener("input", (event) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => loadMemory(event.target.value, val("memory-layer-filter")), 250);
  });
  $("#memory-layer-filter").addEventListener("change", () => {
    loadMemory(val("memory-search"), val("memory-layer-filter"));
  });

  await loadMemory();
};
