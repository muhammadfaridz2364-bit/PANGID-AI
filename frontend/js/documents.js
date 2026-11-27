"use strict";

let selectedDocument = null;

function documentRow(document) {
  const statusClass = document.status === "terbaca" ? "" : document.status === "sebagian" ? "warn" : "off";
  return `<tr data-doc="${document.id}" style="cursor:pointer">
    <td>${esc(document.title)}<div class="muted small">${esc(document.kind.toUpperCase())} · ${document.pages ?? "?"} halaman</div></td>
    <td><span class="badge ${statusClass}">${esc(document.status)}</span></td>
    <td class="muted small">${fmtDate(document.created_at)}</td>
  </tr>`;
}

function documentDetail(document) {
  if (!document) {
    return `<div class="empty">Pilih dokumen untuk membaca isi dan meminta ringkasan.</div>`;
  }
  const mapped = Number(document.mapped) === 1;
  const pageOptions = Array.from({ length: document.pages || 0 }, (_, index) =>
    `<option value="${index + 1}">Halaman ${index + 1}</option>`).join("");
  return `<h2>${esc(document.title)}</h2>
    <p class="muted small">${esc(document.kind.toUpperCase())} · ${document.pages ?? "?"} halaman ·
      ${mapped ? "pemetaan halaman tersedia" : "pemetaan halaman tidak tersedia"} ·
      status: ${esc(document.status)}</p>
    ${mapped ? "" : `<div class="notice">Ekstraksi halaman tidak lengkap. Rujukan halaman tidak dapat dijamin untuk dokumen ini.</div>`}
    <div class="doc-content mt">${esc(document.content || "Tidak ada teks terbaca.")}</div>

    <div class="form-grid mt">
      <label class="field">Cakupan<select id="summary-page"><option value="">Seluruh dokumen</option>${pageOptions}</select></label>
      <label class="field grow">Permintaan<input id="summary-instruction" placeholder="mis. ringkas per bab" maxlength="200"></label>
      <button class="btn primary" id="summarize-doc">Ringkas</button>
      <button class="btn" id="doc-cards">Buat flashcard</button>
      <button class="btn danger" id="delete-doc">Hapus</button>
    </div>
    <div id="summary-output" class="mt"></div>`;
}

async function openDocument(documentId) {
  const data = await api("GET", `/api/documents/${documentId}`);
  selectedDocument = data.document;
  $("#document-detail").innerHTML = documentDetail(selectedDocument);
  bindDocumentDetail();
}

function bindDocumentDetail() {
  const summarize = $("#summarize-doc");
  if (summarize) {
    summarize.addEventListener("click", async () => {
      if (!selectedDocument) return;
      summarize.disabled = true;
      summarize.innerHTML = '<span class="spinner"></span>Merangkum…';
      try {
        const page = val("summary-page");
        const result = await api("POST", `/api/documents/${selectedDocument.id}/summarize`, {
          page: page ? Number(page) : null,
          instruction: val("summary-instruction"),
        });
        $("#summary-output").innerHTML = `<div class="card"><h3>Ringkasan</h3><div class="md">${md(result.reply)}</div></div>`;
      } catch (error) {
        toast(error.message, "error");
      } finally {
        summarize.disabled = false;
        summarize.textContent = "Ringkas";
      }
    });
  }

  const cards = $("#doc-cards");
  if (cards) {
    cards.addEventListener("click", async () => {
      if (!selectedDocument) return;
      cards.disabled = true;
      cards.innerHTML = '<span class="spinner"></span>Membuat…';
      try {
        const result = await api("POST", `/api/documents/${selectedDocument.id}/flashcards`, { count: 5 });
        toast(`${result.flashcards.length} flashcard dibuat.`);
        $("#summary-output").innerHTML = `<div class="card"><h3>Flashcard baru</h3>
          <ul class="list">${result.flashcards.map((card) => `<li><strong>${esc(card.front)}</strong><div class="muted small">${esc(card.back)}</div></li>`).join("")}</ul></div>`;
      } catch (error) {
        toast(error.message, "error");
      } finally {
        cards.disabled = false;
        cards.textContent = "Buat flashcard";
      }
    });
  }

  const remove = $("#delete-doc");
  if (remove) {
    remove.addEventListener("click", async () => {
      if (!selectedDocument) return;
      if (!await confirmAction("Hapus dokumen?", "File dan teks tersimpan akan dihapus.")) return;
      try {
        await api("DELETE", `/api/documents/${selectedDocument.id}`);
        selectedDocument = null;
        PAGES.documents();
      } catch (error) { toast(error.message, "error"); }
    });
  }
}

async function uploadDocument(file) {
  if (!file) return;
  const buffer = await file.arrayBuffer();
  const bytes = new Uint8Array(buffer);
  let binary = "";
  const chunk = 0x8000;
  for (let index = 0; index < bytes.length; index += chunk) {
    binary += String.fromCharCode.apply(null, bytes.subarray(index, index + chunk));
  }
  toast("Mengunggah dan mengekstrak dokumen…");
  try {
    const result = await api("POST", "/api/documents/upload", {
      filename: file.name,
      data: btoa(binary),
    });
    toast("Dokumen diunggah.");
    PAGES.documents().then(() => openDocument(result.document.id));
  } catch (error) {
    toast(error.message, "error");
  }
}

PAGES.documents = async function () {
  const data = await api("GET", "/api/documents");
  const documents = data.documents || [];

  setView(`
    <div class="grid grid-2">
      <section class="card">
        <h2>Unggah dokumen</h2>
        <p class="muted small">PDF, PPTX, TXT, atau MD. Diproses lokal; tidak dikirim ke layanan online.</p>
        <input type="file" id="doc-file" accept=".pdf,.pptx,.txt,.md" class="mt">
        <div class="notice mt">PDF kompleks atau hasil pindai gambar mungkin tidak terbaca. Halaman yang gagal diekstrak ditandai.</div>
      </section>

      <section class="card">
        <h2>Dokumen tersimpan</h2>
        ${documents.length ? `<table><thead><tr><th>Dokumen</th><th>Status</th><th>Diunggah</th></tr></thead>
          <tbody>${documents.map(documentRow).join("")}</tbody></table>` : `<div class="empty">Belum ada dokumen.</div>`}
      </section>
    </div>

    <section class="card mt" id="document-detail">
      ${documentDetail(selectedDocument)}
    </section>`);

  $("#doc-file").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    event.target.value = "";
    await uploadDocument(file);
  });

  $$("[data-doc]").forEach((row) => row.addEventListener("click", () => openDocument(row.dataset.doc)));
  bindDocumentDetail();
};
