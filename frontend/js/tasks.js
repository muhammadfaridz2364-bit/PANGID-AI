"use strict";

let timerInterval = null;

function timerLabel() {
  if (!State.timer) return "00:00:00";
  const seconds = Math.max(0, Math.floor((Date.now() - State.timer.startedAt) / 1000));
  return [Math.floor(seconds / 3600), Math.floor((seconds % 3600) / 60), seconds % 60]
    .map((part) => String(part).padStart(2, "0")).join(":");
}

function startTimerUi() {
  if (timerInterval) clearInterval(timerInterval);
  timerInterval = setInterval(() => {
    const display = $("#timer-display");
    if (display) display.textContent = timerLabel();
  }, 1000);
}

function taskHtml(task, today) {
  const overdue = task.due_at && task.due_at.slice(0, 10) < today && task.status !== "selesai";
  return `<div class="task ${task.status === "selesai" ? "done" : ""}">
    <input type="checkbox" data-toggle-task="${task.id}" ${task.status === "selesai" ? "checked" : ""} title="Selesai">
    <div class="grow">
      <div class="task-title">${esc(task.title)}</div>
      <div class="task-meta">
        <span>${task.due_at ? fmtDate(task.due_at) : "tanpa tenggat"}</span>
        <span class="badge ${overdue ? "off" : "muted"}">${overdue ? "lewat tenggat" : esc(task.priority)}</span>
      </div>
    </div>
    <button class="btn small danger" data-delete-task="${task.id}">Hapus</button>
  </div>`;
}

PAGES.tasks = async function () {
  const data = await api("GET", "/api/tasks");
  const tasks = data.tasks || [];
  const briefing = data.briefing || {};
  const today = briefing.date || new Date().toISOString().slice(0, 10);
  const open = tasks.filter((task) => task.status !== "selesai");
  const done = tasks.filter((task) => task.status === "selesai");
  const dailyPercent = Math.min(100, Math.round(((briefing.minutes_today || 0) / Math.max(1, briefing.daily_goal_minutes || 60)) * 100));
  const weeklyPercent = Math.min(100, Math.round(((briefing.minutes_week || 0) / Math.max(1, briefing.weekly_goal_minutes || 300)) * 100));

  setView(`
    <div class="grid grid-2">
      <section class="card">
        <h2>Daily Briefing</h2>
        <p>${esc(briefing.text || "Belum ada data briefing.")}</p>
        <div class="mt">
          <div class="row between"><span class="small">Target harian</span><span class="muted small">${briefing.minutes_today || 0}/${briefing.daily_goal_minutes || 60} menit</span></div>
          <div class="progress"><i style="width:${dailyPercent}%"></i></div>
        </div>
        <div class="mt">
          <div class="row between"><span class="small">Target mingguan</span><span class="muted small">${briefing.minutes_week || 0}/${briefing.weekly_goal_minutes || 300} menit</span></div>
          <div class="progress"><i style="width:${weeklyPercent}%"></i></div>
        </div>
        <button class="btn small ghost mt" data-goto="settings">Ubah target</button>
      </section>

      <section class="card">
        <h2>Timer Belajar</h2>
        <label class="field">Topik<input id="timer-topic" maxlength="120" value="${esc(State.timer ? State.timer.topic : "")}" placeholder="mis. Latihan sorting"></label>
        <p class="timer-display mt" id="timer-display">${timerLabel()}</p>
        <div class="row gap mt">
          <button class="btn primary" id="timer-toggle">${State.timer ? "Stop & simpan" : "Mulai"}</button>
          <span class="muted small">${State.timer ? `Mulai ${fmtDate(new Date(State.timer.startedAt).toISOString())}` : "Durasi dicatat ke database saat berhenti."}</span>
        </div>
      </section>
    </div>

    <section class="card mt">
      <h2>Tambah tugas</h2>
      <form id="task-form" class="form-grid">
        <label class="field grow">Judul<input id="task-title" maxlength="200" required placeholder="mis. Tugas basis data"></label>
        <label class="field">Tenggat<input id="task-due" type="datetime-local"></label>
        <label class="field">Prioritas<select id="task-priority">
          <option value="normal">Normal</option><option value="tinggi">Tinggi</option><option value="rendah">Rendah</option>
        </select></label>
        <button class="btn primary" type="submit">Tambah</button>
      </form>
    </section>

    <section class="card mt">
      <h2>Tugas aktif (${open.length})</h2>
      ${open.length ? open.map((task) => taskHtml(task, today)).join("") : '<div class="empty">Tidak ada tugas aktif.</div>'}
    </section>

    <section class="card mt">
      <h2>Selesai (${done.length})</h2>
      ${done.length ? done.slice(0, 20).map((task) => taskHtml(task, today)).join("") : '<div class="empty">Belum ada tugas selesai.</div>'}
    </section>`);

  $("#task-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    let due = val("task-due");
    if (due) {
      const date = new Date(due);
      due = `${due}:00+07:00`;
    }
    try {
      await api("POST", "/api/tasks", {
        title: val("task-title"),
        due_at: due,
        priority: val("task-priority"),
      });
      toast("Tugas ditambahkan.");
      PAGES.tasks();
    } catch (error) { toast(error.message, "error"); }
  });

  $$("[data-toggle-task]").forEach((checkbox) => checkbox.addEventListener("change", async () => {
    try {
      await api("PATCH", `/api/tasks/${checkbox.dataset.toggleTask}`, {
        status: checkbox.checked ? "selesai" : "terbuka",
      });
      PAGES.tasks();
    } catch (error) { toast(error.message, "error"); }
  }));

  $$("[data-delete-task]").forEach((button) => button.addEventListener("click", async () => {
    if (!await confirmAction("Hapus tugas?", "Tugas dihapus permanen.")) return;
    try {
      await api("DELETE", `/api/tasks/${button.dataset.deleteTask}`);
      PAGES.tasks();
    } catch (error) { toast(error.message, "error"); }
  }));

  $("#timer-toggle").addEventListener("click", async () => {
    if (State.timer) {
      const seconds = Math.floor((Date.now() - State.timer.startedAt) / 1000);
      const topic = State.timer.topic;
      State.timer = null;
      if (timerInterval) { clearInterval(timerInterval); timerInterval = null; }
      if (seconds < 5) {
        toast("Sesi terlalu singkat; tidak disimpan.", "warn");
        PAGES.tasks();
        return;
      }
      try {
        await api("POST", "/api/study/sessions", {
          topic, seconds,
          started_at: new Date(Date.now() - seconds * 1000).toISOString(),
        });
        toast(`Sesi ${fmtMinutes(seconds / 60)} disimpan.`);
        PAGES.tasks();
      } catch (error) { toast(error.message, "error"); }
    } else {
      const topic = val("timer-topic").trim() || "Belajar";
      State.timer = { startedAt: Date.now(), topic };
      PAGES.tasks();
      toast("Timer berjalan.");
    }
  });

  startTimerUi();
};
