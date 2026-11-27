"use strict";

function studyChart(series) {
  const days = series || [];
  const max = Math.max(1, ...days.map((day) => day.minutes || 0));
  const bars = days.map((day) => `<div class="bar" title="${esc(day.date)}">
      <b>${day.minutes || 0}</b>
      <i style="height:${Math.round(((day.minutes || 0) / max) * 100)}%"></i>
      <span>${esc(day.label)}</span>
    </div>`).join("");
  return `<div class="chart">${bars || '<p class="muted">Belum ada data.</p>'}</div>`;
}

function recordsTable(records) {
  if (!records.length) {
    return `<div class="empty">Belum ada progres. Catat topik pertamamu.</div>`;
  }
  return `<table><thead><tr><th>Topik</th><th>Tingkat</th><th>Skor</th><th>Durasi</th><th>Diperbarui</th></tr></thead><tbody>
    ${records.map((record) => `<tr>
      <td>${esc(record.topic)}</td>
      <td><span class="badge muted">${esc(record.mastery_label || record.mastery_level)}</span></td>
      <td>${record.score ?? "-"}</td>
      <td>${fmtMinutes((record.duration_seconds || 0) / 60)}</td>
      <td class="muted small">${fmtDate(record.updated_at)}</td>
    </tr>`).join("")}
  </tbody></table>`;
}

function quizHtml(quiz) {
  if (!quiz) {
    return `<div class="empty">Belum ada kuis aktif. Buat kuis dari topik yang sedang dipelajari.</div>`;
  }
  const questions = quiz.questions.map((question, index) => `
    <div class="card mt" data-question="${index}">
      <p><strong>${index + 1}. ${esc(question.q)}</strong></p>
      ${question.options.map((option, optionIndex) => `
        <label class="quiz-option" data-option="${optionIndex}">
          <input type="radio" name="q${index}" value="${optionIndex}">
          <span>${esc(option)}</span>
        </label>`).join("")}
      <p class="muted small hidden" data-explanation>${esc(question.explanation || "")}</p>
    </div>`).join("");
  return `<div class="row between"><p class="muted small">Topik: ${esc(quiz.topic)} · ${quiz.questions.length} soal</p>
      <button class="btn small primary" id="submit-quiz">Periksa jawaban</button></div>
    <div id="quiz-questions">${questions}</div>
    <div id="quiz-result" class="mt"></div>`;
}

async function submitQuiz() {
  const quiz = State.quiz;
  if (!quiz) return;
  let correct = 0;
  quiz.questions.forEach((question, index) => {
    const selected = document.querySelector(`input[name="q${index}"]:checked`);
    const value = selected ? Number(selected.value) : -1;
    const card = document.querySelector(`[data-question="${index}"]`);
    if (!card) return;
    $$(".quiz-option", card).forEach((label) => {
      const option = Number(label.dataset.option);
      label.classList.remove("correct", "wrong");
      if (option === question.answer) label.classList.add("correct");
      if (value === option && value !== question.answer) label.classList.add("wrong");
    });
    const explanation = card.querySelector("[data-explanation]");
    if (explanation) explanation.classList.remove("hidden");
    if (value === question.answer) correct += 1;
  });
  try {
    const data = await api("POST", "/api/learning/quiz/submit", {
      topic: quiz.topic,
      total: quiz.questions.length,
      correct,
    });
    const result = data.result;
    $("#quiz-result").innerHTML = `<div class="card">
      <h3>Hasil: ${correct}/${quiz.questions.length} (${result.score}%)</h3>
      <p class="muted">Tingkat penguasaan tercatat: <span class="badge">${esc(result.mastery)}</span></p>
      <button class="btn small" id="new-quiz">Buat kuis lain</button>
    </div>`;
    const button = $("#new-quiz");
    if (button) button.addEventListener("click", () => { State.quiz = null; PAGES.learning(); });
  } catch (error) {
    toast(error.message, "error");
  }
}

PAGES.learning = async function () {
  const data = await api("GET", "/api/learning");
  const learning = data.learning || {};
  const analytics = data.analytics || {};
  const flashcards = data.flashcards || [];
  const records = learning.records || [];
  const courses = learning.courses || [];
  const attempts = learning.attempts || [];

  const courseOptions = courses.map((course) => `<option value="${course.id}">${esc(course.title)}</option>`).join("");
  const masteryOptions = (learning.mastery_levels || []).map((level) =>
    `<option value="${level}">${esc((learning.mastery_labels || {})[level] || level)}</option>`).join("");

  setView(`
    <div class="grid grid-2">
      <section class="card">
        <div class="row between"><h2>Kursus</h2><button class="btn small primary" id="new-course">+ Kursus</button></div>
        ${courses.length ? `<ul class="list">${courses.map((course) => `<li>
            <div class="row between gap"><div><strong>${esc(course.title)}</strong><div class="muted small">${esc(course.subject)}</div></div>
            <button class="btn small danger" data-delete-course="${course.id}">Hapus</button></div>
            ${course.description ? `<p class="muted small">${esc(course.description)}</p>` : ""}
          </li>`).join("")}</ul>` : `<div class="empty">Belum ada kursus. Tambahkan mata pelajaran atau topik besar.</div>`}
      </section>

      <section class="card">
        <h2>Catat Progres</h2>
        <form id="progress-form" class="stack">
          <label class="field">Topik<input id="progress-topic" maxlength="200" required placeholder="mis. Struktur data: Stack"></label>
          <div class="form-grid">
            <label class="field">Tingkat<select id="progress-mastery">${masteryOptions}</select></label>
            <label class="field">Kursus<select id="progress-course"><option value="">—</option>${courseOptions}</select></label>
            <label class="field">Durasi (menit)<input id="progress-minutes" type="number" min="0" max="1440" value="0"></label>
          </div>
          <label class="field">Catatan<textarea id="progress-notes" rows="2" maxlength="1000"></textarea></label>
          <button class="btn primary" type="submit">Simpan progres</button>
        </form>
      </section>
    </div>

    <section class="card mt">
      <div class="row between"><h2>Flashcard</h2>
        <div class="row gap"><button class="btn small" id="add-card">+ Manual</button>
          <button class="btn small primary" id="generate-cards">Buat dengan AI</button></div></div>
      ${flashcards.length ? `<div class="grid grid-auto">${flashcards.map((card) => `
        <div class="card flashcard" data-card="${card.id}">
          <p class="front"><strong>${esc(card.front)}</strong></p>
          <p class="back">${esc(card.back)}</p>
          <div class="row between"><span class="muted small">Klik untuk membalik</span>
            <button class="btn small danger" data-delete-card="${card.id}">Hapus</button></div>
        </div>`).join("")}</div>` : `<div class="empty">Belum ada flashcard.</div>`}
    </section>

    <section class="card mt">
      <div class="row between"><h2>Kuis</h2>
        <button class="btn small primary" id="new-quiz-button">Buat kuis</button></div>
      <div id="quiz-area">${quizHtml(State.quiz)}</div>
    </section>

    <section class="card mt">
      <h2>Analitik 7 Hari</h2>
      ${studyChart(analytics.series)}
      <p class="muted small">Total ${fmtMinutes(analytics.total_minutes || 0)} · ${analytics.streak_days || 0} hari beruntun.</p>
    </section>

    <section class="card mt">
      <h2>Riwayat Progres</h2>
      ${recordsTable(records)}
    </section>

    <section class="card mt">
      <h2>Percobaan Kuis</h2>
      ${attempts.length ? `<table><thead><tr><th>Topik</th><th>Skor</th><th>Benar</th><th>Waktu</th></tr></thead><tbody>
        ${attempts.map((attempt) => `<tr><td>${esc(attempt.topic)}</td><td>${attempt.score}%</td>
          <td>${attempt.correct}/${attempt.total}</td><td class="muted small">${fmtDate(attempt.created_at)}</td></tr>`).join("")}
      </tbody></table>` : `<div class="empty">Belum ada percobaan kuis.</div>`}
    </section>`);

  const addCourse = $("#new-course");
  addCourse.addEventListener("click", async () => {
    const confirmed = await openModal({
      title: "Kursus baru",
      body: `<label class="field">Judul<input id="course-title" maxlength="120" required></label>
        <label class="field">Mata pelajaran<input id="course-subject" value="Informatika" maxlength="80"></label>
        <label class="field">Deskripsi<textarea id="course-description" rows="3" maxlength="1000"></textarea></label>`,
      confirmText: "Simpan",
    });
    if (!confirmed) return;
    try {
      await api("POST", "/api/learning/courses", {
        title: val("course-title"),
        subject: val("course-subject"),
        description: val("course-description"),
      });
      toast("Kursus ditambahkan.");
      PAGES.learning();
    } catch (error) { toast(error.message, "error"); }
  });

  $$("[data-delete-course]").forEach((button) => button.addEventListener("click", async () => {
    if (!await confirmAction("Hapus kursus?", "Flashcard dan progres terkait juga dihapus.")) return;
    try {
      await api("DELETE", `/api/learning/courses/${button.dataset.deleteCourse}`);
      PAGES.learning();
    } catch (error) { toast(error.message, "error"); }
  }));

  $("#progress-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("POST", "/api/learning/progress", {
        topic: val("progress-topic"),
        mastery_level: val("progress-mastery"),
        duration_seconds: Math.round(Number(val("progress-minutes") || 0) * 60),
        notes: val("progress-notes"),
        course_id: val("progress-course") || null,
      });
      toast("Progres disimpan.");
      PAGES.learning();
    } catch (error) { toast(error.message, "error"); }
  });

  $$(".flashcard").forEach((card) => card.addEventListener("click", (event) => {
    if (event.target.closest("[data-delete-card]")) return;
    card.classList.toggle("flipped");
  }));

  $$("[data-delete-card]").forEach((button) => button.addEventListener("click", async (event) => {
    event.stopPropagation();
    if (!await confirmAction("Hapus flashcard?", "Tindakan ini permanen.")) return;
    try {
      await api("DELETE", `/api/learning/flashcards/${button.dataset.deleteCard}`);
      PAGES.learning();
    } catch (error) { toast(error.message, "error"); }
  }));

  $("#add-card").addEventListener("click", async () => {
    const confirmed = await openModal({
      title: "Flashcard manual",
      body: `<label class="field">Pertanyaan<input id="card-front" maxlength="500"></label>
        <label class="field">Jawaban<textarea id="card-back" rows="3" maxlength="2000"></textarea></label>`,
      confirmText: "Simpan",
    });
    if (!confirmed) return;
    try {
      await api("POST", "/api/learning/flashcards", {
        front: val("card-front"), back: val("card-back"),
      });
      PAGES.learning();
    } catch (error) { toast(error.message, "error"); }
  });

  $("#generate-cards").addEventListener("click", async () => {
    const confirmed = await openModal({
      title: "Buat flashcard dengan AI",
      body: `<label class="field">Topik<input id="gen-topic" placeholder="mis. Basis data relasional"></label>
        <label class="field">Jumlah<input id="gen-count" type="number" min="1" max="12" value="5"></label>`,
      confirmText: "Buat",
    });
    if (!confirmed) return;
    const topic = val("gen-topic");
    if (!topic.trim()) { toast("Topik wajib diisi.", "error"); return; }
    toast("AI membuat flashcard…");
    try {
      await api("POST", "/api/learning/flashcards/generate", {
        topic, count: Number(val("gen-count") || 5),
      });
      toast("Flashcard dibuat.");
      PAGES.learning();
    } catch (error) { toast(error.message, "error"); }
  });

  const quizButton = $("#new-quiz-button");
  quizButton.addEventListener("click", async () => {
    const confirmed = await openModal({
      title: "Buat kuis",
      body: `<label class="field">Topik<input id="quiz-topic" placeholder="mis. Algoritma sorting"></label>
        <label class="field">Jumlah soal<input id="quiz-count" type="number" min="1" max="10" value="5"></label>
        <p class="muted small">Jawaban benar ditampilkan setelah kamu memeriksa jawaban.</p>`,
      confirmText: "Buat",
    });
    if (!confirmed) return;
    const topic = val("quiz-topic");
    if (!topic.trim()) { toast("Topik wajib diisi.", "error"); return; }
    quizButton.disabled = true;
    quizButton.innerHTML = '<span class="spinner"></span>Membuat…';
    try {
      const result = await api("POST", "/api/learning/quiz", {
        topic, count: Number(val("quiz-count") || 5),
      });
      State.quiz = { topic, questions: result.questions };
      PAGES.learning();
    } catch (error) {
      toast(error.message, "error");
      quizButton.disabled = false;
      quizButton.textContent = "Buat kuis";
    }
  });

  const submit = $("#submit-quiz");
  if (submit) submit.addEventListener("click", submitQuiz);
};
