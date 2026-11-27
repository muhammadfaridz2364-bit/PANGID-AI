"use strict";

const INSPIRATIONS = [
  "Belajar sedikit setiap hari lebih baik daripada menunda sampai sempurna.",
  "Kode yang jelas lebih berharga daripada kode yang pintar.",
  "Pahami masalahnya dulu, baru tulis solusinya.",
  "Kesalahan adalah data, bukan kegagalan.",
  "Konsistensi mengalahkan motivasi sesaat.",
  "Dokumentasikan apa yang kamu pelajari hari ini.",
];

// Tampilan ringkas awal; widget lain tersedia lewat "Atur widget".
const DASHBOARD_DEFAULT = ["welcome", "continue", "ai", "schedule", "quick"];

const WIDGET_LABELS = {
  welcome: "Sambutan",
  clock: "Jam WIB",
  ai: "Status AI",
  system: "Monitor sistem",
  progress: "Progres belajar",
  analytics: "Analitik belajar",
  continue: "Lanjut belajar",
  schedule: "Jadwal hari ini",
  quick: "Aksi cepat",
  activity: "Aktivitas terbaru",
  inspiration: "Inspirasi harian",
};

function widgetWelcome(data) {
  const name = State.settings.greeting_name || "";
  const date = new Intl.DateTimeFormat("id-ID", {
    timeZone: "Asia/Jakarta", weekday: "long", day: "2-digit", month: "long", year: "numeric",
  }).format(new Date());
  return `<h2>Sambutan</h2>
    <div class="welcome-body">
      <div class="welcome-copy">
        <p class="greeting">${greeting(name)}</p>
        <p class="muted">${esc(date)} · ${esc(data.model)} · data tetap di perangkat ini.</p>
      </div>
      <div class="welcome-visual" data-logo3d aria-hidden="true"></div>
    </div>`;
}

function widgetClock() {
  return `<h2>Waktu</h2>
    <div class="big-time" data-live-clock>--:--:--</div>
    <p class="muted small" data-live-date>WIB</p>`;
}

function widgetAI(data) {
  const ai = data.ollama || {};
  const models = (ai.models || []).map((model) => `<span class="badge muted">${esc(model)}</span>`).join(" ") || `<span class="muted small">Tidak ada model terdeteksi</span>`;
  return `<div class="widget-head"><h2>Status AI</h2>
      <span class="badge ${ai.online ? (ai.model_available ? "" : "warn") : "off"}">${ai.online ? (ai.model_available ? "Siap" : "Model belum ada") : "Offline"}</span></div>
    <dl class="kv">
      <div><dt>Model aktif</dt><dd>${esc(data.model)}</dd></div>
      <div><dt>Provider</dt><dd>${ai.provider === "gemini" ? "Gemini (online)" : "Ollama lokal"}</dd></div>
      <div><dt>Status</dt><dd>${ai.online ? "aktif" : "tidak aktif"}</dd></div>
      <div><dt>Model terpasang</dt><dd>${models}</dd></div>
    </dl>
    <div class="row gap mt"><button class="btn small primary" data-goto="chat">Buka chat</button>
      <button class="btn small ghost" id="refresh-ai">Periksa ulang</button></div>`;
}

function widgetSystem(system) {
  const ram = system.ram || {};
  const disk = system.disk || {};
  const percent = ram.available ? Math.min(100, Math.max(0, ram.percent)) : 0;
  return `<h2>Monitor Sistem</h2>
    <dl class="kv">
      <div><dt>RAM terpakai</dt><dd>${ram.available ? `${ram.used_gb} GB / ${ram.total_gb} GB` : "tidak terbaca"}</dd></div>
    </dl>
    <div class="progress mt"><i style="width:${percent}%"></i></div>
    <dl class="kv mt">
      <div><dt>Disk bebas</dt><dd>${disk.free_gb ?? "-"} GB</dd></div>
      <div><dt>Uptime server</dt><dd>${countUp(Math.floor((system.uptime_seconds || 0) / 60))} menit</dd></div>
      <div><dt>Generasi AI aktif</dt><dd>${countUp(system.active_generations ?? 0)}</dd></div>
    </dl>`;
}

function widgetProgress(data) {
  const learning = data.learning || {};
  const records = learning.records || [];
  const counts = {};
  records.forEach((record) => { counts[record.mastery_level] = (counts[record.mastery_level] || 0) + 1; });
  const mastered = counts.menguasai || 0;
  return `<h2>Progres Belajar</h2>
    <dl class="kv">
      <div><dt>Kursus</dt><dd>${countUp((learning.courses || []).length)}</dd></div>
      <div><dt>Topik tercatat</dt><dd>${countUp(records.length)}</dd></div>
      <div><dt>Dikuasai</dt><dd>${countUp(mastered)}</dd></div>
      <div><dt>Total belajar</dt><dd>${fmtMinutes(learning.study_minutes || 0)}</dd></div>
    </dl>
    <button class="btn small mt" data-goto="learning">Buka Learning Center</button>`;
}

function widgetAnalytics(data) {
  const series = (data.analytics && data.analytics.series) || [];
  const max = Math.max(1, ...series.map((day) => day.minutes || 0));
  const bars = series.map((day) => `<div class="bar" title="${esc(day.date)}">
      <b>${day.minutes || 0}</b>
      <i style="height:${Math.round(((day.minutes || 0) / max) * 100)}%"></i>
      <span>${esc(day.label)}</span>
    </div>`).join("");
  const streak = (data.analytics && data.analytics.streak_days) || 0;
  return `<div class="widget-head"><h2>Analitik Belajar (7 hari)</h2><span class="badge muted">${streak} hari beruntun</span></div>
    <div class="chart">${bars || '<p class="muted">Belum ada sesi belajar.</p>'}</div>`;
}

function widgetContinue(data) {
  const records = (data.learning && data.learning.records) || [];
  const latest = records[0];
  if (!latest) {
    return `<h2>Lanjut Belajar</h2><div class="empty">Belum ada topik. Mulai dari Learning Center atau catat progres pertamamu.</div>`;
  }
  return `<h2>Lanjut Belajar</h2>
    <p><strong>${esc(latest.topic)}</strong> · <span class="badge muted">${esc(latest.mastery_label || latest.mastery_level)}</span></p>
    <p class="muted small">Terakhir diperbarui ${fmtDate(latest.updated_at)}</p>
    <button class="btn small primary" data-goto="learning">Lanjutkan</button>`;
}

function widgetSchedule(data) {
  const briefing = data.briefing || {};
  const tasks = [...(briefing.overdue_tasks || []), ...(briefing.today_tasks || [])].slice(0, 3);
  const items = tasks.map((task) => `<li>${esc(task.title)} <span class="badge ${task.due_at && task.due_at.slice(0, 10) < briefing.date ? "off" : "muted"}">${task.due_at ? fmtDate(task.due_at) : "tanpa tenggat"}</span></li>`).join("");
  return `<div class="widget-head"><h2>Jadwal Hari Ini</h2><span class="badge muted">${(briefing.today_tasks || []).length} tugas</span></div>
    <p class="muted small">${esc(briefing.text || "Belum ada briefing.")}</p>
    ${items ? `<ul class="list mt">${items}</ul>` : `<div class="empty mt">Tidak ada tugas jatuh tempo hari ini.</div>`}
    <button class="btn small mt" data-goto="tasks">Kelola tugas</button>`;
}

function widgetQuick() {
  return `<h2>Aksi Cepat</h2>
    <div class="quick-grid">
      <button class="btn" data-goto="chat">◈ Chat AI</button>
      <button class="btn" data-goto="learning">▤ Kuis</button>
      <button class="btn" data-goto="documents">▧ Unggah dokumen</button>
      <button class="btn" data-goto="tasks">◷ Timer belajar</button>
    </div>`;
}

function widgetActivity(data) {
  const recent = data.recent || [];
  if (!recent.length) {
    return `<h2>Aktivitas Terbaru</h2><div class="empty">Belum ada percakapan. Mulai dari AI Assistant.</div>`;
  }
  const items = recent.map((item) => `<li><strong>${item.role === "user" ? "Kamu" : "PANGID"}:</strong> ${esc(String(item.content).slice(0, 110))}${String(item.content).length > 110 ? "…" : ""} <span class="muted">· ${fmtDate(item.created_at)}</span></li>`).join("");
  return `<h2>Aktivitas Terbaru</h2><ul class="activity">${items}</ul>`;
}

function widgetInspiration() {
  const index = new Date().getDate() % INSPIRATIONS.length;
  return `<h2>Inspirasi Harian</h2><p class="quote">${esc(INSPIRATIONS[index])}</p>`;
}

const DASHBOARD_BUILDERS = {
  welcome: (data) => widgetWelcome(data),
  clock: () => widgetClock(),
  ai: (data) => widgetAI(data),
  system: (data) => widgetSystem(data.system || {}),
  progress: (data) => widgetProgress(data),
  analytics: (data) => widgetAnalytics(data),
  continue: (data) => widgetContinue(data),
  schedule: (data) => widgetSchedule(data),
  quick: () => widgetQuick(),
  activity: (data) => widgetActivity(data),
  inspiration: () => widgetInspiration(),
};

async function saveWidgets(order) {
  try {
    const data = await api("PUT", "/api/settings", { dashboard_widgets: order });
    applySettings(data.settings);
  } catch (error) {
    toast(error.message, "error");
  }
}

async function openWidgetConfig() {
  const current = State.settings.dashboard_widgets || DASHBOARD_DEFAULT;
  const body = `<p class="muted small">Pilih widget yang ditampilkan. Drag kartu di dashboard untuk mengubah urutan.</p>
    <div class="stack">${Object.entries(WIDGET_LABELS).map(([id, label]) => `
      <label class="row gap"><input type="checkbox" class="widget-toggle" value="${id}" ${current.includes(id) ? "checked" : ""}> ${esc(label)}</label>`).join("")}
    </div>`;
  const confirmed = await openModal({ title: "Atur widget", body, confirmText: "Simpan" });
  if (!confirmed) return;
  const selected = $$(".widget-toggle").filter((input) => input.checked).map((input) => input.value);
  const ordered = [...current.filter((id) => selected.includes(id)), ...selected.filter((id) => !current.includes(id))];
  await saveWidgets(ordered);
  PAGES.dashboard();
}

function bindDashboard() {
  const configButton = $("#widget-config");
  if (configButton) configButton.addEventListener("click", openWidgetConfig);

  const refresh = $("#refresh-ai");
  if (refresh) {
    refresh.addEventListener("click", async () => {
      await refreshStatus();
      toast("Status AI diperbarui.");
      PAGES.dashboard();
    });
  }

  const grid = $("#widget-grid");
  if (!grid) return;
  let dragged = null;
  $$(".widget", grid).forEach((widget) => {
    widget.addEventListener("dragstart", () => { dragged = widget; widget.classList.add("dragging"); });
    widget.addEventListener("dragend", () => { widget.classList.remove("dragging"); dragged = null; });
    widget.addEventListener("dragover", (event) => {
      event.preventDefault();
      if (!dragged || dragged === widget) return;
      const rect = widget.getBoundingClientRect();
      const after = event.clientY > rect.top + rect.height / 2;
      grid.insertBefore(dragged, after ? widget.nextSibling : widget);
    });
    widget.addEventListener("drop", async (event) => {
      event.preventDefault();
      const order = $$(".widget", grid).map((item) => item.dataset.widget);
      await saveWidgets(order);
      toast("Urutan widget disimpan.");
    });
  });
}

PAGES.dashboard = async function () {
  const data = await api("GET", "/api/bootstrap");
  State.bootstrap = data;
  State.ollama = data.ollama || {};
  applySettings(data.settings);

  const widgets = (data.settings.dashboard_widgets || DASHBOARD_DEFAULT)
    .filter((id) => DASHBOARD_BUILDERS[id])
    .filter((id) => id !== "schedule" || Boolean(data.settings.notifications));
  const cards = widgets.map((id) => {
    const builder = DASHBOARD_BUILDERS[id];
    return `<section class="card widget" draggable="true" data-widget="${id}">${builder(data)}</section>`;
  }).join("");

  setView(`<div class="widget-toolbar">
      <span class="muted small">Tampilan ringkas. Tambah atau susun kartu lewat "Atur widget"; semua data berasal dari database dan Ollama yang nyata.</span>
      <button class="btn ghost small" id="widget-config">Atur widget</button>
    </div>
    <div class="widget-grid" id="widget-grid">${cards || '<div class="empty">Semua widget disembunyikan.</div>'}</div>`);
  bindDashboard();
};
