"use strict";

PAGES.ml = async function () {
  const data = await api("GET", "/api/ml/knowledge");
  const records = data.records || [];
  const topics = data.topics || {};
  const topicOptions = Object.entries(topics).map(([value, description]) =>
    `<option value="${value}" title="${esc(description)}">${esc(value)}</option>`).join("");

  setView(`
    <div class="notice">Tidak ada koneksi ke API statistik resmi Moonton. Analisis memakai catatan yang kamu simpan dan pengetahuan umum; angka win rate tidak akan dikarang.</div>

    <div class="grid grid-2 mt">
      <section class="card">
        <h2>Analisis</h2>
        <form id="ml-form" class="stack">
          <div class="form-grid">
            <label class="field">Jenis<select id="ml-topic">${topicOptions}</select></label>
            <label class="field">Hero<input id="ml-hero" maxlength="60" placeholder="mis. Fanny"></label>
            <label class="field">Role<input id="ml-role" maxlength="40" placeholder="mis. jungler"></label>
            <label class="field">Rank<input id="ml-rank" maxlength="40" placeholder="mis. Legend"></label>
          </div>
          <label class="field">Pertanyaan<textarea id="ml-question" rows="3" placeholder="Situasi draft, matchup, atau hal spesifik…"></textarea></label>
          <button class="btn primary" type="submit">Analisis</button>
        </form>
        <div id="ml-result" class="mt"></div>
      </section>

      <section class="card">
        <h2>Catatan Patch &amp; Meta</h2>
        <p class="muted small">Tambahkan ringkasan patch resmi atau catatan meta beserta sumber dan versinya. AI akan mencantumkan sumber ini.</p>
        <form id="ml-knowledge-form" class="stack">
          <div class="form-grid">
            <label class="field">Jenis<select id="kn-kind">
              <option value="patch">patch</option><option value="meta">meta</option>
              <option value="hero">hero</option><option value="build">build</option>
            </select></label>
            <label class="field">Hero<input id="kn-hero" maxlength="60"></label>
            <label class="field">Patch<input id="kn-patch" maxlength="40" placeholder="mis. 1.9.44"></label>
            <label class="field">Sumber<input id="kn-source" maxlength="200" placeholder="URL / nama sumber"></label>
          </div>
          <label class="field">Isi catatan<textarea id="kn-content" rows="3" maxlength="5000" required></textarea></label>
          <button class="btn primary" type="submit">Simpan catatan</button>
        </form>
      </section>
    </div>

    <section class="card mt">
      <h2>Catatan tersimpan (${records.length})</h2>
      ${records.length ? `<ul class="list">${records.map((record) => `<li>
        <div class="row between gap"><div>
          <strong>${esc(record.hero || "Umum")}</strong> · <span class="badge muted">${esc(record.kind)}</span>
          ${record.patch_version ? `<span class="badge muted">patch ${esc(record.patch_version)}</span>` : ""}
        </div>
        <button class="btn small danger" data-delete-kn="${record.id}">Hapus</button></div>
        <p class="small">${esc(record.content)}</p>
        <p class="muted small">Sumber: ${esc(record.source || "tidak dicatat")} · ${fmtDate(record.created_at)}</p>
      </li>`).join("")}</ul>` : `<div class="empty">Belum ada catatan. Analisis tetap berjalan, tetapi akan menyatakan keterbatasan data.</div>`}
    </section>`);

  $("#ml-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = event.target.querySelector("button[type=submit]");
    button.disabled = true;
    button.innerHTML = '<span class="spinner"></span>Menganalisis…';
    try {
      const result = await api("POST", "/api/ml/analyze", {
        topic: val("ml-topic"),
        hero: val("ml-hero"),
        role: val("ml-role"),
        rank: val("ml-rank"),
        question: val("ml-question"),
      });
      const analysis = result.result;
      $("#ml-result").innerHTML = `<div class="card">
        <h3>Hasil analisis</h3>
        <div class="md">${md(analysis.reply)}</div>
        <p class="muted small mt">${esc(analysis.note)}</p>
        ${analysis.sources.length ? `<ul class="source-list mt">${analysis.sources.map((source) =>
          `<li>Sumber: ${esc(source.source || "tidak dicatat")} · patch ${esc(source.patch_version || "tidak dicatat")} · ${esc(source.hero || "umum")}</li>`).join("")}</ul>`
          : `<p class="muted small">Tidak ada catatan patch resmi yang dipakai.</p>`}
      </div>`;
    } catch (error) {
      toast(error.message, "error");
    } finally {
      button.disabled = false;
      button.textContent = "Analisis";
    }
  });

  $("#ml-knowledge-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("POST", "/api/ml/knowledge", {
        kind: val("kn-kind"),
        hero: val("kn-hero"),
        patch_version: val("kn-patch"),
        source: val("kn-source"),
        content: val("kn-content"),
      });
      toast("Catatan disimpan.");
      PAGES.ml();
    } catch (error) { toast(error.message, "error"); }
  });

  $$("[data-delete-kn]").forEach((button) => button.addEventListener("click", async () => {
    if (!await confirmAction("Hapus catatan?", "Catatan ini tidak dapat dikembalikan.")) return;
    try {
      await api("DELETE", `/api/ml/knowledge/${button.dataset.deleteKn}`);
      PAGES.ml();
    } catch (error) { toast(error.message, "error"); }
  }));
};
