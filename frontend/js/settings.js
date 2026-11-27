"use strict";

const SETTINGS_TABS = [
  ["appearance", "Tampilan"],
  ["ai", "AI & Model"],
  ["security", "Keamanan"],
  ["memory", "Memori & Data"],
  ["backup", "Backup"],
  ["network", "Jaringan"],
  ["performance", "Performa"],
  ["about", "Tentang"],
];

function settingsTabs(active) {
  return `<div class="tabs">${SETTINGS_TABS.map(([id, label]) =>
    `<button class="tab ${id === active ? "active" : ""}" data-settings-tab="${id}" type="button">${label}</button>`).join("")}</div>`;
}

function appearanceTab(settings) {
  return `<section class="card">
    <h2>Tampilan</h2>
    <form id="appearance-form" class="stack">
      <div class="form-grid">
        <label class="field">Tema<select id="set-theme">
          <option value="matrix" ${settings.theme === "matrix" ? "selected" : ""}>Matrix Cyber</option>
          <option value="dark" ${settings.theme === "dark" ? "selected" : ""}>Dark Professional</option>
          <option value="light" ${settings.theme === "light" ? "selected" : ""}>Light Clean</option>
        </select></label>
        <label class="field">Gaya font<select id="set-font">
          <option value="classic" ${settings.font_style === "classic" || !settings.font_style ? "selected" : ""}>Classic — Fraunces + Inter</option>
          <option value="modern" ${settings.font_style === "modern" ? "selected" : ""}>Modern — Space Grotesk + Inter</option>
          <option value="serif" ${settings.font_style === "serif" ? "selected" : ""}>Literary — Source Serif penuh</option>
        </select></label>
        <label class="field">Nama sapaan<input id="set-name" maxlength="60" value="${esc(settings.greeting_name || "")}"></label>
        <label class="field">Target harian (menit)<input id="set-daily-goal" type="number" min="0" max="10080" value="${settings.daily_goal_minutes}"></label>
        <label class="field">Target mingguan (menit)<input id="set-weekly-goal" type="number" min="0" max="10080" value="${settings.weekly_goal_minutes}"></label>
      </div>
      <div class="font-preview" id="font-preview" data-font="${settings.font_style || "classic"}" aria-live="polite">
        <div class="font-preview-head"><span>Pratinjau font</span><span id="font-preview-note">Pratinjau langsung</span></div>
        <p class="fp-title">Belajar dengan arah, bukan sekadar sibuk.</p>
        <p class="fp-body">PANGID AI merangkum progresmu, mengingat konteks, dan menemanimu belajar setiap hari.</p>
        <code class="fp-code">def fokus(): return "15 menit sehari"</code>
      </div>
      <label class="row gap"><input type="checkbox" id="set-reduced-motion" ${settings.reduced_motion ? "checked" : ""}> Kurangi animasi (reduced motion)</label>
      <label class="row gap"><input type="checkbox" id="set-notifications" ${settings.notifications ? "checked" : ""}> Tampilkan jadwal dan briefing harian di dashboard</label>
      <div class="row gap wrap">
        <button class="btn primary" type="submit">Simpan pengaturan</button>
        <button class="btn ghost" type="button" id="reset-widgets">Reset layout dashboard</button>
        <button class="btn ghost" type="button" id="restart-onboarding">Jalankan onboarding lagi</button>
      </div>
    </form>
  </section>`;
}

// Saran model Gemini diambil dari /api/settings/gemini-models (models.list
// Google) agar tidak perlu diperbarui tiap Google merilis model baru.
function aiTab(settings, status, system) {
  const models = (status.ollama && status.ollama.models) || [];
  const savedModel = settings.ollama_model || "";
  const modelChoices = savedModel && !models.includes(savedModel) ? [savedModel, ...models] : models;
  const provider = settings.ai_provider === "gemini" ? "gemini" : "ollama";
  const keySet = Boolean(settings.gemini_key_set);
  const secured = Boolean(settings.gemini_key_secured);
  // Daftar model hanya bermakna saat provider Ollama; saat Gemini aktif,
  // status.ollama berisi model Gemini, bukan model lokal.
  const ollamaField = provider === "ollama" ? `<label class="field">Model Ollama (gratis, lokal)<select id="ollama-model">
        <option value="" ${savedModel ? "" : "selected"}>Otomatis — model bawaan aplikasi</option>
        ${modelChoices.map((model) => `<option value="${esc(model)}" ${savedModel === model ? "selected" : ""}>${esc(model)}</option>`).join("")}
      </select></label>
      <p class="muted small">Model Ollama gratis dan tetap di perangkat ini. Pilihan ringan: <code>gemma3:1b</code> atau <code>llama3.2:1b</code>. Pasang lewat terminal (<code>ollama pull llama3.2:1b</code>) lalu klik <strong>Periksa ulang</strong>.</p>` : "";
  return `<section class="card">
    <h2>Provider AI</h2>
    <form id="ai-provider-form" class="stack">
      <label class="field">Sumber jawaban<select id="ai-provider">
        <option value="ollama" ${provider === "ollama" ? "selected" : ""}>Ollama lokal — offline, data tidak keluar</option>
        <option value="gemini" ${provider === "gemini" ? "selected" : ""}>Google Gemini — online, butuh API key sendiri</option>
      </select></label>
      ${ollamaField}
      <label class="field">Model Gemini<input id="gemini-model" maxlength="80" list="gemini-model-options" value="${esc(settings.gemini_model || "")}" placeholder="pilih atau ketik nama model">
        <datalist id="gemini-model-options">${settings.gemini_model ? `<option value="${esc(settings.gemini_model)}"></option>` : ""}</datalist>
      </label>
      <p class="muted small">Saran model diambil langsung dari Google setelah API key tersimpan, jadi model baru muncul tanpa memperbarui aplikasi. Kalau kunci belum ada atau Google tidak terjangkau, dipakai saran cadangan.</p>
      <p class="notice" id="gemini-model-warning" hidden><strong>Model 2.5 dibatasi Google.</strong> Model ini hanya dilayani untuk pengguna lama, jadi project/API key baru bisa mendapat 404. Kalau jawaban gagal, pilih model Flash-Lite dari daftar.</p>
      <div class="notice">Jika Gemini dipilih, isi percakapan dan lampiran dokumen dikirim ke server Google untuk diproses. Pilih Ollama bila ingin semuanya tetap di perangkat ini.</div>
      <div class="row gap wrap">
        <button class="btn primary" type="submit">Simpan provider</button>
        <span class="muted small">Model aktif sekarang: ${esc(status.model)}</span>
      </div>
    </form>
  </section>
  <section class="card">
    <h2>API Key Gemini</h2>
    <p class="muted small">Status: ${keySet ? `<span class="badge">tersimpan</span> ${secured ? "terenkripsi Windows (DPAPI)" : "tersimpan sebagai file lokal (DPAPI tidak tersedia)"}` : '<span class="badge muted">belum ada</span>'} · kunci tidak pernah dikirim ke browser.</p>
    <form id="gemini-key-form" class="stack">
      <label class="field">API key baru<input id="gemini-key" type="password" autocomplete="off" spellcheck="false" placeholder="AIza..."></label>
      <div class="row gap wrap">
        <button class="btn primary" type="submit">Simpan kunci</button>
        <button class="btn" type="button" id="gemini-test">Uji kunci</button>
        ${keySet ? '<button class="btn danger" type="button" id="gemini-delete">Hapus kunci</button>' : ""}
      </div>
      <p class="muted small">Buat kunci di Google AI Studio, lalu tempel di sini. Kunci disimpan lokal dan hanya dipakai untuk permintaan ke Gemini.</p>
    </form>
  </section>
  <section class="card">
    <h2>AI Lokal (Ollama)</h2>
    <dl class="kv">
      <div><dt>Model aktif</dt><dd>${esc(status.model)}</dd></div>
      <div><dt>Status Ollama</dt><dd><span class="badge ${status.ollama.online ? "" : "off"}">${status.ollama.online ? "aktif" : "tidak aktif"}</span></dd></div>
      <div><dt>Model tersedia</dt><dd>${models.map((model) => `<span class="badge muted">${esc(model)}</span>`).join(" ") || "tidak ada"}</dd></div>
      <div><dt>Generasi aktif</dt><dd>${system.active_generations ?? 0}</dd></div>
    </dl>
    <div class="row gap mt">
      <button class="btn" id="ai-refresh">Periksa ulang</button>
      <button class="btn danger" id="ai-unload">Lepas model dari RAM</button>
    </div>
  </section>
  </section>`;
}

function securityTab(me, devices, audit) {
  const deviceRows = (devices.devices || []).map((device) => `<tr>
      <td>${esc(device.name)}<div class="muted small">${esc(device.last_ip || "-")}</div></td>
      <td><span class="badge ${device.approved ? "" : "warn"}">${device.approved ? "disetujui" : "menunggu"}</span></td>
      <td class="muted small">${fmtDate(device.last_seen)}</td>
      <td>${device.approved
        ? `<button class="btn small danger" data-revoke-device="${device.id}">Cabut</button>`
        : `<button class="btn small primary" data-approve-device="${device.id}">Setujui</button>`}</td>
    </tr>`).join("");
  const auditRows = (audit.logs || []).map((log) => `<li>
      <strong>${esc(log.action)}</strong> <span class="muted small">${fmtDate(log.created_at)}</span>
      ${log.detail ? `<div class="muted small">${esc(log.detail)}</div>` : ""}
    </li>`).join("");

  return `<section class="card">
    <h2>Password Perangkat</h2>
    <p class="muted small">${me.password_set ? "Password aktif. Diperlukan untuk login dari HP/LAN." : "Belum ada password. Akses LAN tidak dapat diaktifkan."}</p>
    <form id="password-form" class="stack">
      ${me.password_set ? '<label class="field">Password saat ini<input id="pw-current" type="password" autocomplete="current-password"></label>' : ""}
      <div class="form-grid">
        <label class="field">Password baru<input id="pw-new" type="password" minlength="8" autocomplete="new-password"></label>
        <label class="field">Ulangi password<input id="pw-confirm" type="password" minlength="8" autocomplete="new-password"></label>
      </div>
      <div class="row gap">
        <button class="btn primary" type="submit">${me.password_set ? "Ganti password" : "Atur password"}</button>
        ${me.password_set ? '<button class="btn danger" type="button" id="remove-password">Hapus password</button>' : ""}
      </div>
    </form>
  </section>
  <section class="card">
    <h2>Perangkat</h2>
    ${deviceRows ? `<table><thead><tr><th>Perangkat</th><th>Status</th><th>Terakhir</th><th>Aksi</th></tr></thead><tbody>${deviceRows}</tbody></table>`
      : `<div class="empty">Belum ada perangkat terdaftar.</div>`}
  </section>
  <section class="card">
    <h2>Sesi</h2>
    <p class="muted small">Cabut semua sesi lain jika ada perangkat yang tidak dikenal.</p>
    <button class="btn danger" id="revoke-sessions">Cabut semua sesi</button>
  </section>
  <section class="card">
    <h2>Izin &amp; Batas Keamanan</h2>
    <ul class="list">
      <li> Dokumen: diproses lokal; tidak dikirim ke layanan online.</li>
      <li> Memori permanen: hanya setelah persetujuan pengguna.</li>
      <li> Eksekusi kode: <strong>nonaktif</strong> (belum ada sandbox teruji).</li>
      <li> Akses LAN: wajib password, login, dan persetujuan perangkat.</li>
      <li> Tindakan berisiko (hapus data, restore, lepas model) memakai konfirmasi eksplisit.</li>
      <li> API key Gemini (opsional) disimpan lokal terenkripsi Windows DPAPI, tidak pernah dikirim ke browser atau dicatat di log.</li>
    </ul>
  </section>
  <section class="card">
    <h2>Audit Log</h2>
    ${auditRows ? `<ul class="list">${auditRows}</ul>` : `<div class="empty">Belum ada aktivitas tercatat.</div>`}
  </section>`;
}

function memoryTab(memory) {
  return `<section class="card">
    <h2>Memori</h2>
    <dl class="kv">
      <div><dt>Status</dt><dd>${memory.paused ? "dijeda" : "aktif"}</dd></div>
      <div><dt>Memori tersimpan</dt><dd>${(memory.memories || []).length}</dd></div>
    </dl>
    <div class="row gap mt">
      <button class="btn primary" id="settings-memory-pause">${memory.paused ? "Aktifkan memori" : "Jeda memori"}</button>
      <button class="btn ghost" data-goto="memory">Kelola memori</button>
    </div>
  </section>
  <section class="card">
    <h2>Data &amp; Privasi</h2>
    <ul class="list">
      <li>Database: SQLite lokal di folder data. Tidak ada sinkronisasi cloud.</li>
      <li>Dokumen disimpan di folder data/documents dan diproses lokal.</li>
      <li>Memori permanen hanya disimpan setelah persetujuanmu.</li>
      <li>Password disimpan sebagai hash PBKDF2, bukan teks biasa.</li>
      <li>Backup menyertakan database; simpan file backup di tempat aman.</li>
    </ul>
  </section>`;
}

function backupTab(backups) {
  const rows = (backups.backups || []).map((backup) => `<tr>
      <td>${esc(backup.path.split(/[\\\\/]/).pop())}<div class="muted small">${fmtDate(backup.created_at)}</div></td>
      <td>${Math.round(backup.size_bytes / 1024)} KB</td>
      <td><span class="badge ${backup.status === "terverifikasi" ? "" : "off"}">${esc(backup.status)}</span></td>
      <td class="row gap">
        ${backup.exists ? `<a class="btn small" href="/api/backups/${backup.id}/download">Unduh</a>` : '<span class="muted small">file hilang</span>'}
        <button class="btn small danger" data-restore-backup="${backup.id}">Restore</button>
      </td>
    </tr>`).join("");
  return `<section class="card">
    <h2>Backup Database</h2>
    <p class="muted small">Backup memakai API SQLite yang aman saat database aktif dan diverifikasi integritasnya. Backup harian otomatis dibuat saat aplikasi dijalankan jika belum ada dalam 24 jam.</p>
    <button class="btn primary" id="create-backup">Buat backup sekarang</button>
    ${rows ? `<table class="mt"><thead><tr><th>File</th><th>Ukuran</th><th>Status</th><th>Aksi</th></tr></thead><tbody>${rows}</tbody></table>`
      : `<div class="empty mt">Belum ada backup.</div>`}
    <div class="notice mt">Restore akan membuat backup pra-restore lebih dulu. Data setelah titik backup akan hilang.</div>
  </section>`;
}

function networkTab(me, settings, system) {
  const ip = system.local_ip || "127.0.0.1";
  const port = location.port || "8000";
  return `<section class="card">
    <h2>Akses HP melalui LAN</h2>
    <dl class="kv">
      <div><dt>Alamat laptop</dt><dd>http://127.0.0.1:${port}</dd></div>
      <div><dt>Alamat HP (setelah aktif)</dt><dd>http://${esc(ip)}:${port}</dd></div>
      <div><dt>Password</dt><dd>${me.password_set ? '<span class="badge">aktif</span>' : '<span class="badge warn">belum diatur</span>'}</dd></div>
      <div><dt>Status LAN</dt><dd>${settings.lan_enabled ? '<span class="badge">aktif</span>' : '<span class="badge muted">nonaktif</span>'}</dd></div>
    </dl>
    <label class="row gap mt"><input type="checkbox" id="lan-toggle" ${settings.lan_enabled ? "checked" : ""}> Izinkan akses dari perangkat di Wi-Fi yang sama</label>
    <div class="row gap mt">
      <button class="btn primary" id="save-lan">Simpan</button>
      <span class="muted small">Perubahan binding memerlukan restart aplikasi.</span>
    </div>
    <div class="notice mt">Server tidak membuka port ke internet. Perangkat baru harus login dan disetujui pemilik sebelum mendapat sesi. HTTPS lokal belum tersedia; gunakan hanya di jaringan Wi-Fi tepercaya.</div>
  </section>`;
}

function performanceTab(system) {
  const ram = system.ram || {};
  return `<section class="card">
    <h2>Sumber Daya</h2>
    <dl class="kv">
      <div><dt>RAM</dt><dd>${ram.available ? `${ram.used_gb} / ${ram.total_gb} GB (${ram.percent}%)` : "tidak terbaca"}</dd></div>
      <div><dt>Disk bebas</dt><dd>${(system.disk || {}).free_gb ?? "-"} GB</dd></div>
      <div><dt>Uptime</dt><dd>${Math.floor((system.uptime_seconds || 0) / 60)} menit</dd></div>
      <div><dt>Generasi AI aktif</dt><dd>${system.active_generations ?? 0}</dd></div>
      <div><dt>PID</dt><dd>${system.pid ?? "-"}</dd></div>
    </dl>
    <div class="row gap wrap mt">
      <button class="btn" id="cleanup-temp">Bersihkan file sementara</button>
      <button class="btn danger" id="stop-ai">Hentikan semua generasi AI</button>
      <button class="btn danger" id="unload-model">Lepas model dari RAM</button>
    </div>
    <p class="muted small mt">PANGID AI hanya mengelola resource miliknya sendiri. Menutup aplikasi tidak menjamin seluruh RAM Windows kosong.</p>
  </section>`;
}

function aboutTab(status) {
  return `<section class="card">
    <h2>Tentang PANGID AI</h2>
    <dl class="kv">
      <div><dt>Arsitektur</dt><dd>Modular monolith · Python Standard Library</dd></div>
      <div><dt>Database</dt><dd>SQLite (WAL, foreign key, migrasi)</dd></div>
      <div><dt>Model aktif</dt><dd>${esc(status.model)}</dd></div>
      <div><dt>Provider AI</dt><dd>${status.provider === "gemini" ? "Google Gemini (online)" : "Ollama (localhost)"}</dd></div>
    </dl>
    <h3 class="mt">Keterbatasan yang masih ada</h3>
    <ul class="list">
      <li>Eksekusi kode belum aktif karena sandbox teruji belum tersedia.</li>
      <li>Secara default semua jawaban dari Ollama lokal. Provider Gemini hanya aktif bila kamu menyimpan API key sendiri.</li>
      <li>Data meta Mobile Legends bergantung pada catatan yang kamu simpan.</li>
      <li>PDF hasil pindai/gambar dan beberapa PDF kompleks tidak terbaca.</li>
      <li>Server ini sendiri hanya HTTP di jaringan lokal. HTTPS dan akses publik baru tersedia lewat reverse proxy (Caddy) seperti di <code>deploy/</code> dan <code>docs/DEPLOY-FREE.md</code>.</li>
    </ul>
    <h3 class="mt">Dokumentasi</h3>
    <p class="muted small">README.md · docs/USAGE.md · docs/DEVELOPMENT.md · docs/TROUBLESHOOTING.md · docs/TESTING.md</p>
  </section>`;
}

PAGES.settings = async function () {
  const tab = State.settingsTab && SETTINGS_TABS.some(([id]) => id === State.settingsTab)
    ? State.settingsTab : "appearance";
  const [settingsData, systemData, devices, audit, backups, me, memory, status] = await Promise.all([
    api("GET", "/api/settings"),
    api("GET", "/api/system"),
    api("GET", "/api/devices"),
    api("GET", "/api/audit?limit=20"),
    api("GET", "/api/backups"),
    api("GET", "/api/auth/me"),
    api("GET", "/api/memory"),
    api("GET", "/api/status"),
  ]);
  State.settings = settingsData.settings;
  const settings = settingsData.settings;
  const system = systemData.system;

  let body = "";
  if (tab === "appearance") body = appearanceTab(settings);
  else if (tab === "ai") body = aiTab(settings, status, system);
  else if (tab === "security") body = securityTab(me, devices, audit);
  else if (tab === "memory") body = memoryTab(memory);
  else if (tab === "backup") body = backupTab(backups);
  else if (tab === "network") body = networkTab(me, settings, system);
  else if (tab === "performance") body = performanceTab(system);
  else body = aboutTab(status);

  setView(`${settingsTabs(tab)}<div class="tab-body" id="settings-body">${body}</div>`);

  $$("[data-settings-tab]").forEach((button) => button.addEventListener("click", () => {
    State.settingsTab = button.dataset.settingsTab;
    PAGES.settings();
  }));

  if (tab === "appearance") {
    const fontSelect = $("#set-font");
    const fontPreview = $("#font-preview");
    const FONT_LABELS = { classic: "Classic — Fraunces + Inter", modern: "Modern — Space Grotesk + Inter", serif: "Literary — Source Serif penuh" };
    const syncFontPreview = () => {
      fontPreview.dataset.font = fontSelect.value;
      $("#font-preview-note").textContent = FONT_LABELS[fontSelect.value] || "Pratinjau langsung";
    };
    fontSelect.addEventListener("change", syncFontPreview);
    syncFontPreview();

    $("#appearance-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      try {
        const data = await api("PUT", "/api/settings", {
          theme: val("set-theme"),
          font_style: val("set-font"),
          greeting_name: val("set-name"),
          daily_goal_minutes: Number(val("set-daily-goal") || 0),
          weekly_goal_minutes: Number(val("set-weekly-goal") || 0),
          reduced_motion: $("#set-reduced-motion").checked ? 1 : 0,
          notifications: $("#set-notifications").checked ? 1 : 0,
        });
        applySettings(data.settings);
        toast("Pengaturan disimpan.");
      } catch (error) { toast(error.message, "error"); }
    });
    $("#reset-widgets").addEventListener("click", async () => {
      if (!await confirmAction("Reset layout dashboard?", "Dashboard kembali ke tampilan ringkas (5 kartu utama).")) return;
      try {
        const data = await api("PUT", "/api/settings", {
          dashboard_widgets: ["welcome", "continue", "ai", "schedule", "quick"],
        });
        applySettings(data.settings);
        toast("Layout dashboard direset.");
      } catch (error) { toast(error.message, "error"); }
    });
    $("#restart-onboarding").addEventListener("click", async () => {
      if (!await confirmAction("Jalankan onboarding lagi?", "Wizard onboarding akan ditampilkan ulang. Data tidak dihapus.")) return;
      try {
        const data = await api("PUT", "/api/settings", { setup_done: 0 });
        applySettings(data.settings);
        location.reload();
      } catch (error) { toast(error.message, "error"); }
    });
  }

  if (tab === "ai") {
    const geminiList = $("#gemini-model-options");
    if (geminiList) {
      api("GET", "/api/settings/gemini-models")
        .then((data) => {
          const list = data.models && data.models.length ? data.models : (data.fallback || []);
          geminiList.innerHTML = list.map((model) => `<option value="${esc(model)}"></option>`).join("");
        })
        .catch(() => {});
    }
    const geminiWarning = $("#gemini-model-warning");
    const geminiInput = $("#gemini-model");
    const syncGeminiWarning = () => {
      geminiWarning.hidden = !geminiInput.value.trim().startsWith("gemini-2.5");
    };
    syncGeminiWarning();
    geminiInput.addEventListener("input", syncGeminiWarning);

    $("#ai-provider-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const choice = val("ai-provider");
      if (choice === "gemini" && !settings.gemini_key_set && !val("gemini-key")) {
        toast("Simpan API key Gemini dulu sebelum memilih provider Gemini.", "error");
        return;
      }
      const model = val("gemini-model").trim();
      if (!model) { toast("Pilih atau ketik nama model Gemini dulu.", "error"); return; }
      try {
        const payload = {
          ai_provider: choice,
          gemini_model: model,
        };
        if ($("#ollama-model")) payload.ollama_model = val("ollama-model");
        const data = await api("PUT", "/api/settings", payload);
        applySettings(data.settings);
        State.settings = data.settings;
        toast(choice === "gemini" ? "Provider Gemini aktif." : "Provider Ollama aktif.");
        PAGES.settings();
      } catch (error) { toast(error.message, "error"); }
    });

    $("#gemini-key-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const key = val("gemini-key").trim();
      if (!key) { toast("Tempel API key terlebih dahulu.", "error"); return; }
      try {
        await api("POST", "/api/settings/gemini-key", { key });
        toast("API key Gemini disimpan.");
        PAGES.settings();
      } catch (error) { toast(error.message, "error"); }
    });

    $("#gemini-test").addEventListener("click", async () => {
      const typed = val("gemini-key").trim();
      try {
        const data = await api("POST", "/api/settings/gemini-test", {
          key: typed || null,
          model: val("gemini-model").trim() || null,
        });
        toast(`Kunci valid: ${data.result.display_name || data.result.model}`);
      } catch (error) { toast(error.message, "error"); }
    });

    const deleteKey = $("#gemini-delete");
    if (deleteKey) deleteKey.addEventListener("click", async () => {
      if (!await confirmAction("Hapus API key Gemini?", "Kunci dihapus dari perangkat dan provider kembali ke Ollama lokal.")) return;
      try {
        await api("DELETE", "/api/settings/gemini-key");
        toast("API key dihapus. Provider kembali ke Ollama.");
        PAGES.settings();
      } catch (error) { toast(error.message, "error"); }
    });

    $("#ai-refresh").addEventListener("click", () => PAGES.settings());
    $("#ai-unload").addEventListener("click", async () => {
      if (!await confirmAction("Lepas model?", "Model akan dikeluarkan dari RAM. Permintaan berikutnya memuat ulang model.")) return;
      try {
        await api("POST", "/api/system/unload-model");
        toast("Model dilepas dari RAM.");
        PAGES.settings();
      } catch (error) { toast(error.message, "error"); }
    });
  }

  if (tab === "security") {
    $("#password-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const current = me.password_set ? val("pw-current") : "";
      const next = val("pw-new");
      if (next !== val("pw-confirm")) { toast("Konfirmasi password tidak sama.", "error"); return; }
      try {
        await api("POST", "/api/security/password", { password: next, current });
        toast("Password diperbarui.");
        PAGES.settings();
      } catch (error) { toast(error.message, "error"); }
    });

    const remove = $("#remove-password");
    if (remove) remove.addEventListener("click", async () => {
      const confirmed = await openModal({
        title: "Hapus password",
        body: `<p>Password akan dihapus dan semua sesi dicabut. Akses LAN otomatis nonaktif.</p>
          <label class="field">Password saat ini<input id="remove-password-current" type="password"></label>`,
        confirmText: "Hapus password",
        danger: true,
      });
      if (!confirmed) return;
      try {
        await api("POST", "/api/security/password/remove", { current: val("remove-password-current") });
        toast("Password dihapus.");
        PAGES.settings();
      } catch (error) { toast(error.message, "error"); }
    });

    $$("[data-approve-device]").forEach((button) => button.addEventListener("click", async () => {
      try {
        await api("POST", `/api/devices/${button.dataset.approveDevice}/approve`);
        toast("Perangkat disetujui.");
        PAGES.settings();
      } catch (error) { toast(error.message, "error"); }
    }));
    $$("[data-revoke-device]").forEach((button) => button.addEventListener("click", async () => {
      if (!await confirmAction("Cabut perangkat?", "Sesi perangkat ini akan dihapus.")) return;
      try {
        await api("POST", `/api/devices/${button.dataset.revokeDevice}/revoke`);
        toast("Perangkat dicabut.");
        PAGES.settings();
      } catch (error) { toast(error.message, "error"); }
    }));
    $("#revoke-sessions").addEventListener("click", async () => {
      if (!await confirmAction("Cabut semua sesi?", "Perangkat LAN harus login ulang.")) return;
      try {
        await api("POST", "/api/sessions/revoke-all");
        toast("Sesi lain dicabut.");
      } catch (error) { toast(error.message, "error"); }
    });
  }

  if (tab === "memory") {
    $("#settings-memory-pause").addEventListener("click", async () => {
      try {
        await api("POST", "/api/memory/pause", { paused: !memory.paused });
        toast(memory.paused ? "Memori diaktifkan." : "Memori dijeda.");
        PAGES.settings();
      } catch (error) { toast(error.message, "error"); }
    });
  }

  if (tab === "backup") {
    $("#create-backup").addEventListener("click", async (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      button.innerHTML = '<span class="spinner"></span>Membuat…';
      try {
        const result = await api("POST", "/api/backups", { label: "manual" });
        toast(`Backup terverifikasi: ${result.backup.path.split(/[\\\\/]/).pop()}`);
        PAGES.settings();
      } catch (error) {
        toast(error.message, "error");
        button.disabled = false;
        button.textContent = "Buat backup sekarang";
      }
    });
    $$("[data-restore-backup]").forEach((button) => button.addEventListener("click", async () => {
      if (!await confirmAction("Restore backup?", "Database saat ini diganti dengan isi backup. Backup pra-restore dibuat otomatis.")) return;
      try {
        await api("POST", `/api/backups/${button.dataset.restoreBackup}/restore`);
        toast("Restore selesai dan terverifikasi.");
        PAGES.settings();
      } catch (error) { toast(error.message, "error"); }
    }));
  }

  if (tab === "network") {
    $("#save-lan").addEventListener("click", async () => {
      try {
        const data = await api("PUT", "/api/settings", {
          lan_enabled: $("#lan-toggle").checked ? 1 : 0,
        });
        applySettings(data.settings);
        toast(data.restart_required ? "Tersimpan. Restart aplikasi untuk menerapkan." : "Tersimpan.");
      } catch (error) { toast(error.message, "error"); }
    });
  }

  if (tab === "performance") {
    $("#cleanup-temp").addEventListener("click", async () => {
      try {
        const result = await api("POST", "/api/system/cleanup-temp");
        toast(`${result.removed} file sementara dibersihkan.`);
      } catch (error) { toast(error.message, "error"); }
    });
    $("#stop-ai").addEventListener("click", async () => {
      try {
        const result = await api("POST", "/api/system/stop-ai");
        toast(`${result.cancelled} generasi dihentikan.`);
      } catch (error) { toast(error.message, "error"); }
    });
    $("#unload-model").addEventListener("click", async () => {
      if (!await confirmAction("Lepas model?", "Model dikeluarkan dari RAM; permintaan berikutnya memuat ulang.")) return;
      try {
        await api("POST", "/api/system/unload-model");
        toast("Model dilepas.");
        PAGES.settings();
      } catch (error) { toast(error.message, "error"); }
    });
  }
};
