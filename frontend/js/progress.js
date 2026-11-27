"use strict";

PAGES.progress = async function () {
  const data = await api("GET", "/api/learning");
  const learning = data.learning || {};
  const analytics = data.analytics || {};
  const records = learning.records || [];
  const attempts = learning.attempts || [];
  const labels = learning.mastery_labels || {};
  const levels = learning.mastery_levels || [];

  const counts = {};
  records.forEach((record) => { counts[record.mastery_level] = (counts[record.mastery_level] || 0) + 1; });
  const total = Math.max(1, records.length);
  const distribution = levels.map((level) => {
    const count = counts[level] || 0;
    return `<div class="mt">
      <div class="row between"><span class="small">${esc(labels[level] || level)}</span>
        <span class="muted small">${count}</span></div>
      <div class="progress"><i style="width:${Math.round((count / total) * 100)}%"></i></div>
    </div>`;
  }).join("");

  const goal = Number((State.settings || {}).daily_goal_minutes || 60);
  const todayMinutes = analytics.series && analytics.series.length
    ? analytics.series[analytics.series.length - 1].minutes : 0;
  const goalPercent = Math.min(100, Math.round((todayMinutes / Math.max(1, goal)) * 100));

  setView(`
    <div class="grid grid-3">
      <section class="card"><h2>Total belajar</h2><p class="big-time">${fmtMinutes(analytics.total_minutes || 0)}</p><p class="muted small">Dari sesi timer yang tersimpan.</p></section>
      <section class="card"><h2>Rentetan</h2><p class="big-time">${countUp(analytics.streak_days || 0)} hari</p><p class="muted small">Hari berurutan dengan sesi belajar.</p></section>
      <section class="card"><h2>Topik tercatat</h2><p class="big-time">${countUp(records.length)}</p><p class="muted small">${learning.flashcards || 0} flashcard · ${attempts.length} percobaan kuis terakhir.</p></section>
    </div>

    <section class="card mt">
      <h2>Target Hari Ini</h2>
      <div class="row between"><span>${fmtMinutes(todayMinutes)} dari ${fmtMinutes(goal)}</span><span class="muted small">${countUp(goalPercent)}%</span></div>
      <div class="progress mt"><i style="width:${goalPercent}%"></i></div>
      <div class="row gap mt"><button class="btn small" data-goto="tasks">Mulai timer belajar</button>
        <button class="btn small ghost" data-goto="settings">Ubah target</button></div>
    </section>

    <div class="grid grid-2 mt">
      <section class="card"><h2>Belajar 7 Hari</h2>${studyChart(analytics.series)}</section>
      <section class="card"><h2>Distribusi Penguasaan</h2>${distribution || '<div class="empty">Belum ada data.</div>'}</section>
    </div>

    <section class="card mt"><h2>Riwayat Progres</h2>${recordsTable(records)}</section>

    <section class="card mt">
      <h2>Percobaan Kuis</h2>
      ${attempts.length ? `<table><thead><tr><th>Topik</th><th>Skor</th><th>Benar</th><th>Waktu</th></tr></thead><tbody>
        ${attempts.map((attempt) => `<tr><td>${esc(attempt.topic)}</td><td>${attempt.score}%</td>
          <td>${attempt.correct}/${attempt.total}</td><td class="muted small">${fmtDate(attempt.created_at)}</td></tr>`).join("")}
      </tbody></table>` : `<div class="empty">Belum ada percobaan kuis.</div>`}
    </section>`);
};
