"use strict";

/* ------------------------------------------------------------------ state */

const State = {
  bootstrap: null,
  settings: {},
  themes: ["matrix", "dark", "light"],
  page: "dashboard",
  ollama: {},
  chat: {
    conversationId: null,
    mode: "mentor",
    attachment: null,
    requestId: null,
    controller: null,
    streaming: false,
  },
  quiz: null,
  timer: null,
  coding: { projectId: null, fileId: null },
  devices: [],
};

const PAGES = {};

const PAGE_META = {
  dashboard: ["Dashboard", "Ringkasan harian, progres, dan status sistem."],
  chat: ["AI Assistant", "Percakapan lokal dengan Ollama dan slash command."],
  learning: ["Learning Center", "Mentor, progres, flashcard, dan kuis."],
  coding: ["Coding Lab", "Editor file, pemindai keamanan, dan penjelasan kode."],
  documents: ["Document Tutor", "PDF, PPTX, dan teks dengan rujukan halaman."],
  ml: ["ML Analyst", "Analisis Mobile Legends dengan catatan patch milikmu."],
  memory: ["Memory", "Memori pribadi dengan persetujuan dan pencarian."],
  progress: ["My Progress", "Statistik belajar dan penguasaan materi."],
  tasks: ["Tasks & Schedule", "Tugas, jadwal, target, dan timer belajar."],
  settings: ["Settings", "Tampilan, AI, keamanan, backup, dan jaringan."],
};

const NAV_ORDER = ["dashboard", "chat", "tasks", "learning", "documents", "progress", "coding", "ml", "memory", "settings"];

// Halaman yang dilipat di dalam grup "Perkakas" agar menu utama tetap pendek.
const NAV_FOLDED = ["coding", "ml", "memory"];

/* ------------------------------------------------------------------ helper */

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
const val = (id) => {
  const element = document.getElementById(id);
  return element ? element.value : "";
};

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[char]));
}

function fmtDate(iso, withTime = true) {
  if (!iso) return "-";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso);
  return date.toLocaleString("id-ID", {
    timeZone: "Asia/Jakarta",
    day: "2-digit", month: "short", year: "numeric",
    ...(withTime ? { hour: "2-digit", minute: "2-digit", hour12: false } : {}),
  });
}

function fmtMinutes(minutes) {
  const total = Math.max(0, Math.round(Number(minutes) || 0));
  if (total < 60) return `${total} mnt`;
  return `${Math.floor(total / 60)} j ${total % 60} m`;
}

// Angka yang dihitung naik oleh motion.js. Satuan ditulis di luar span agar
// motion.js hanya perlu menulis angkanya. Tanpa JS tetap tampil normal.
function countUp(value) {
  const number = Number(value);
  if (!Number.isInteger(number)) return esc(value);
  return `<span data-count="${number}">${number}</span>`;
}

function greeting(name) {
  const hour = Number(new Intl.DateTimeFormat("id-ID", {
    timeZone: "Asia/Jakarta", hour: "2-digit", hour12: false,
  }).format(new Date()));
  const part = hour < 11 ? "Selamat pagi" : hour < 15 ? "Selamat siang" : hour < 19 ? "Selamat sore" : "Selamat malam";
  return `${part}${name ? ", " + esc(name) : ""}.`;
}

function toast(message, kind = "") {
  const element = $("#toast");
  if (!element) return;
  element.textContent = message;
  element.className = `toast ${kind}`.trim();
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => element.classList.add("hidden"), 4200);
}

async function api(method, path, body) {
  const init = { method, headers: {} };
  if (body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  const response = await fetch(path, init);
  const type = response.headers.get("content-type") || "";
  const data = type.includes("json") ? await response.json() : await response.text();
  if (!response.ok) {
    const message = (data && data.error) || `Permintaan gagal (HTTP ${response.status}).`;
    const error = new Error(message);
    error.status = response.status;
    error.data = data;
    throw error;
  }
  return data;
}

function setView(html) {
  $("#view").innerHTML = html;
}

function errorCard(error) {
  return `<div class="card">
    <h2>Terjadi masalah</h2>
    <p>${esc(error.message || error)}</p>
    <button class="btn primary" data-action="reload">Muat ulang</button>
  </div>`;
}

function loadingCard(text = "Memuat…") {
  return `<div class="card"><span class="spinner"></span>${esc(text)}</div>`;
}

/* ------------------------------------------------------------------- tema */

function applyTheme(theme) {
  const value = State.themes.includes(theme) ? theme : "matrix";
  document.documentElement.dataset.theme = value;
  const quick = $("#theme-quick");
  if (quick) quick.value = value;
  // Dropdown Tema di Settings harus ikut tema aktif, agar Simpan berikutnya
  // tidak menulis balik nilai lama.
  const settingsSelect = $("#set-theme");
  if (settingsSelect) settingsSelect.value = value;
}

function applySettings(settings) {
  State.settings = settings || {};
  applyTheme(State.settings.theme || "matrix");
  document.documentElement.dataset.font = State.settings.font_style || "classic";
  document.documentElement.classList.toggle("reduced-motion", Boolean(State.settings.reduced_motion));
  const signature = `${State.settings.theme || "matrix"}|${State.settings.reduced_motion ? 1 : 0}`;
  if (signature !== matrixSignature) {
    matrixSignature = signature;
    startMatrixRain();
  }
  const name = State.settings.greeting_name || "";
  document.title = name ? `PANGID AI · ${name}` : "PANGID AI";
}

async function saveTheme(theme) {
  applyTheme(theme);
  try {
    const data = await api("PUT", "/api/settings", { theme });
    applySettings(data.settings);
  } catch (error) {
    toast(error.message, "error");
  }
}

/* ------------------------------------------------------------- markdown */

function highlight(code, lang) {
  let safe = esc(code);
  safe = safe.replace(/(&quot;[^\n]*?&quot;|&#39;[^\n]*?&#39;)/g, '<span class="tok-str">$1</span>');
  if (!["css", "html"].includes(lang)) {
    safe = safe.replace(/(\/\/[^\n]*|#[^\n]*)/g, '<span class="tok-com">$1</span>');
  }
  safe = safe.replace(/\b(def|class|return|if|else|elif|for|while|import|from|as|try|except|finally|with|lambda|const|let|var|function|async|await|new|throw|catch|True|False|None|true|false|null|public|private|static|void|int|String|print)\b/g, '<span class="tok-kw">$1</span>');
  return safe;
}

function inline(text) {
  let out = esc(text);
  out = out.replace(/`([^`]+)`/g, "<code>$1</code>");
  out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  out = out.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
  return out;
}

function md(text) {
  const source = String(text ?? "");
  const out = [];
  let inCode = false, codeLines = [], codeLang = "", list = null, para = [];

  const flushPara = () => {
    if (para.length) { out.push(`<p>${inline(para.join(" "))}</p>`); para = []; }
  };
  const flushList = () => {
    if (list) {
      out.push(`<${list.tag}>${list.items.map((item) => `<li>${item}</li>`).join("")}</${list.tag}>`);
      list = null;
    }
  };

  for (const raw of source.split("\n")) {
    const line = raw.replace(/\s+$/, "");
    if (!inCode && line.trim().startsWith("```")) {
      flushPara(); flushList();
      inCode = true; codeLang = line.trim().slice(3).trim(); codeLines = [];
      continue;
    }
    if (inCode) {
      if (line.trim().startsWith("```")) {
        inCode = false;
        out.push(`<pre class="code-block"><button class="copy-code" data-copy type="button">Salin</button><code>${highlight(codeLines.join("\n"), codeLang)}</code></pre>`);
      } else {
        codeLines.push(raw);
      }
      continue;
    }
    if (!line.trim()) { flushPara(); flushList(); continue; }
    const heading = line.match(/^(#{1,4})\s+(.*)$/);
    if (heading) {
      flushPara(); flushList();
      const level = Math.min(6, heading[1].length + 2);
      out.push(`<h${level}>${inline(heading[2])}</h${level}>`);
      continue;
    }
    const bullet = line.match(/^\s*[-*]\s+(.*)$/);
    if (bullet) {
      flushPara();
      if (!list || list.tag !== "ul") { flushList(); list = { tag: "ul", items: [] }; }
      list.items.push(inline(bullet[1]));
      continue;
    }
    const numbered = line.match(/^\s*\d+[.)]\s+(.*)$/);
    if (numbered) {
      flushPara();
      if (!list || list.tag !== "ol") { flushList(); list = { tag: "ol", items: [] }; }
      list.items.push(inline(numbered[1]));
      continue;
    }
    flushList();
    para.push(line.trim());
  }
  if (inCode && codeLines.length) {
    out.push(`<pre class="code-block"><code>${highlight(codeLines.join("\n"), codeLang)}</code></pre>`);
  }
  flushPara(); flushList();
  return out.join("");
}

/* ------------------------------------------------------------------ modal */

let modalResolver = null;

function openModal({ title, body, confirmText = "Lanjut", danger = false, hideConfirm = false }) {
  $("#modal-title").textContent = title;
  $("#modal-body").innerHTML = body;
  const confirm = $("#modal-confirm");
  confirm.textContent = confirmText;
  confirm.className = `btn ${danger ? "danger" : "primary"}`;
  confirm.classList.toggle("hidden", hideConfirm);
  $("#modal").classList.remove("hidden");
  const first = $("#modal-body input, #modal-body textarea, #modal-body select");
  if (first) setTimeout(() => first.focus(), 30);
  return new Promise((resolve) => { modalResolver = resolve; });
}

function closeModal(result) {
  $("#modal").classList.add("hidden");
  if (modalResolver) { modalResolver(result); modalResolver = null; }
}

async function confirmAction(title, message, confirmText = "Lanjut", danger = true) {
  return openModal({ title, body: `<p>${esc(message)}</p>`, confirmText, danger });
}

/* ------------------------------------------------------------------ routing */

function navigate(page, options = {}) {
  if (location.hash !== `#/${page}`) {
    location.hash = `#/${page}`;
  } else if (!options.silent) {
    route();
  }
  const sidebar = $("#sidebar");
  if (sidebar) sidebar.classList.remove("open");
}

async function route() {
  const page = (location.hash.replace(/^#\/?/, "") || "dashboard").split("?")[0];
  const target = PAGES[page] ? page : "dashboard";
  State.page = target;
  document.body.dataset.page = target;
  const [title, subtitle] = PAGE_META[target] || PAGE_META.dashboard;
  $("#page-title").textContent = title;
  $("#page-subtitle").textContent = subtitle;
  $$("#nav .nav-item").forEach((item) => item.classList.toggle("active", item.dataset.page === target));
  setNavGroupOpen(NAV_FOLDED.includes(target));
  setView(loadingCard());
  try {
    await PAGES[target]();
  } catch (error) {
    if (error.status === 401) { showLogin(); return; }
    setView(errorCard(error));
  }
  $("#sidebar").classList.remove("open");
}

function startClock() {
  const timeFormat = new Intl.DateTimeFormat("id-ID", {
    timeZone: "Asia/Jakarta", hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
  });
  const dateFormat = new Intl.DateTimeFormat("id-ID", {
    timeZone: "Asia/Jakarta", weekday: "long", day: "2-digit", month: "long", year: "numeric",
  });
  const tick = () => {
    const now = new Date();
    const clock = $("#clock");
    if (clock) clock.textContent = timeFormat.format(now);
    const date = $("#clock-date");
    if (date) date.textContent = dateFormat.format(now);
    $$("[data-live-clock]").forEach((element) => { element.textContent = timeFormat.format(now); });
    $$("[data-live-date]").forEach((element) => { element.textContent = dateFormat.format(now); });
  };
  tick();
  setInterval(tick, 1000);
}

async function refreshStatus() {
  try {
    const status = await api("GET", "/api/status");
    State.ollama = status.ollama || {};
    const online = Boolean(State.ollama.online);
    const dot = $("#ollama-dot");
    if (dot) dot.className = `dot ${online ? (State.ollama.model_available ? "online" : "offline") : "offline"}`;
    const text = $("#ollama-text");
    if (text) {
      text.textContent = online
        ? (State.ollama.model_available ? "Ollama siap" : "Model belum ada")
        : "Ollama tidak aktif";
    }
  } catch (error) {
    const text = $("#ollama-text");
    if (text) text.textContent = "Server tidak merespons";
  }
}

/* -------------------------------------------------------- latar matrix */

const MATRIX_GLYPHS = "アイウエオカキクケコサシスセソタチツテトナニヌネノ0123456789ABCDEF<>{}[]/*+-=:".split("");

let matrixFrame = null;
let matrixDrops = [];
let matrixSignature = "";

function hexToRgb(hex) {
  const clean = String(hex || "").replace("#", "").trim();
  if (clean.length === 3) {
    return clean.split("").map((char) => parseInt(char + char, 16));
  }
  if (clean.length >= 6) {
    return [0, 2, 4].map((index) => parseInt(clean.slice(index, index + 2), 16));
  }
  return [8, 12, 10];
}

function stopMatrixRain() {
  if (matrixFrame) cancelAnimationFrame(matrixFrame);
  matrixFrame = null;
  matrixDrops = [];
  const canvas = $("#matrix-rain");
  const context = canvas ? canvas.getContext("2d") : null;
  if (canvas && context) context.clearRect(0, 0, canvas.width, canvas.height);
}

function startMatrixRain() {
  stopMatrixRain();
  if (State.settings && State.settings.reduced_motion) return;
  const canvas = $("#matrix-rain");
  const context = canvas ? canvas.getContext("2d") : null;
  if (!canvas || !context) return;

  const styles = getComputedStyle(document.documentElement);
  const [ar, ag, ab] = hexToRgb(styles.getPropertyValue("--accent"));
  const [br, bg, bb] = hexToRgb(styles.getPropertyValue("--bg"));
  const fontSize = 15;
  const step = fontSize * 1.6;
  let columns = 0;

  const resize = () => {
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.max(1, Math.floor(window.innerWidth * ratio));
    canvas.height = Math.max(1, Math.floor(window.innerHeight * ratio));
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    columns = Math.ceil(window.innerWidth / step);
    matrixDrops = Array.from({ length: columns }, () => Math.random() * -60);
    context.fillStyle = `rgb(${br}, ${bg}, ${bb})`;
    context.fillRect(0, 0, window.innerWidth, window.innerHeight);
  };
  resize();
  context.font = `${fontSize}px "Cascadia Mono", Consolas, monospace`;

  const drawStep = () => {
    context.fillStyle = `rgba(${br}, ${bg}, ${bb}, 0.16)`;
    context.fillRect(0, 0, window.innerWidth, window.innerHeight);
    for (let index = 0; index < matrixDrops.length; index += 1) {
      const glyph = MATRIX_GLYPHS[Math.floor(Math.random() * MATRIX_GLYPHS.length)];
      const x = index * step;
      const y = matrixDrops[index] * step;
      if (y > 0) {
        context.fillStyle = `rgba(${ar}, ${ag}, ${ab}, 0.85)`;
        context.fillText(glyph, x, y);
      }
      matrixDrops[index] += 1;
      if (y > window.innerHeight && Math.random() > 0.972) {
        matrixDrops[index] = Math.random() * -20;
      }
    }
  };

  // Isi awal supaya latar tidak kosong sebelum frame pertama.
  for (let warmup = 0; warmup < 28; warmup += 1) drawStep();

  let last = 0;
  const frame = (time) => {
    matrixFrame = requestAnimationFrame(frame);
    if (time - last < 45) return;
    last = time;
    drawStep();
  };
  matrixFrame = requestAnimationFrame(frame);
}

/* ------------------------------------------------------------------- login */

function showLogin() {
  $("#login").classList.remove("hidden");
  const password = $("#login-password");
  if (password) setTimeout(() => password.focus(), 60);
}

async function submitLogin(event) {
  event.preventDefault();
  const message = $("#login-message");
  message.textContent = "Memeriksa…";
  try {
    await api("POST", "/api/auth/login", {
      password: val("login-password"),
      device_name: val("login-device"),
    });
    sessionStorage.setItem("pangid_login_message", "Login berhasil.");
    location.reload();
  } catch (error) {
    message.textContent = error.message;
  }
}

/* --------------------------------------------------------------- onboarding */

const ONBOARDING = [
  {
    title: "Selamat datang di PANGID AI",
    body: `<p>Asisten pribadi offline-first untuk belajar, coding, dokumen, dan analisis.</p>
      <p class="muted small">Semua data disimpan lokal di SQLite. AI berjalan melalui Ollama di perangkat ini.</p>`,
  },
  {
    title: "Pemeriksaan perangkat",
    body: `<div id="onboarding-check"><span class="spinner"></span>Memeriksa RAM, disk, dan Ollama…</div>`,
  },
  {
    title: "Tampilan dan sapaan",
    body: `<div class="stack">
      <label class="field">Nama panggilan<input id="ob-name" maxlength="60" placeholder="mis. Farid"></label>
      <label class="field">Tema<select id="ob-theme">
        <option value="matrix">Matrix Cyber</option>
        <option value="dark">Dark Professional</option>
        <option value="light">Light Clean</option>
      </select></label>
    </div>`,
  },
  {
    title: "Privasi dan izin",
    body: `<ul class="list">
      <li>Dokumen dan memori diproses lokal. Data hanya keluar jika kamu sendiri memilih provider Gemini di Settings.</li>
      <li>Penyimpanan memori permanen memerlukan persetujuanmu.</li>
      <li>Eksekusi kode belum aktif sampai sandbox teruji tersedia.</li>
      <li>Akses LAN memerlukan password dan persetujuan perangkat.</li>
    </ul>`,
  },
];

let onboardingStep = 0;

function onboardingRender() {
  const step = ONBOARDING[onboardingStep];
  $("#onboarding-body").innerHTML = `<h2>${esc(step.title)}</h2>${step.body}`;
  $("#onboarding-next").textContent = onboardingStep >= ONBOARDING.length - 1 ? "Masuk dashboard" : "Lanjut";
  if (onboardingStep === 1) {
    fillOnboardingCheck();
  }
  if (State.settings.theme) {
    const themeSelect = $("#ob-theme");
    if (themeSelect) themeSelect.value = State.settings.theme;
  }
  if (State.settings.greeting_name) {
    const nameInput = $("#ob-name");
    if (nameInput) nameInput.value = State.settings.greeting_name;
  }
}

async function fillOnboardingCheck() {
  const box = $("#onboarding-check");
  if (!box) return;
  try {
    const data = await api("GET", "/api/system");
    const status = await api("GET", "/api/status");
    const ram = data.system.ram || {};
    const disk = data.system.disk || {};
    box.innerHTML = `<dl class="kv">
      <div><dt>RAM</dt><dd>${ram.available ? `${ram.used_gb} / ${ram.total_gb} GB (${ram.percent}%)` : "tidak terbaca"}</dd></div>
      <div><dt>Disk bebas</dt><dd>${disk.free_gb ?? "-"} GB</dd></div>
      <div><dt>Ollama</dt><dd>${status.ollama.online ? "aktif" : "tidak aktif"}</dd></div>
      <div><dt>Model</dt><dd>${esc(status.model)} ${status.ollama.model_available ? "(tersedia)" : "(belum ada)"}</dd></div>
    </dl>`;
  } catch (error) {
    box.innerHTML = `<p class="muted">Pemeriksaan gagal: ${esc(error.message)}</p>`;
  }
}

async function finishOnboarding() {
  const name = $("#ob-name") ? val("ob-name") : "";
  const theme = $("#ob-theme") ? val("ob-theme") : State.settings.theme;
  try {
    const payload = { setup_done: 1, onboarding_step: 10 };
    if (name) payload.greeting_name = name;
    if (theme) payload.theme = theme;
    const data = await api("PUT", "/api/settings", payload);
    applySettings(data.settings);
    await api("POST", "/api/onboarding/complete");
  } catch (error) {
    toast(error.message, "error");
  }
  $("#onboarding").classList.add("hidden");
  toast("Onboarding selesai.");
  route();
}

function maybeOnboarding() {
  if (!State.bootstrap) return;
  if (Number(State.settings.setup_done) === 1) return;
  onboardingStep = 0;
  onboardingRender();
  $("#onboarding").classList.remove("hidden");
}

/* ------------------------------------------------------- menu otomatis */

const SIDEBAR_IDLE_MS = 6000;
let sidebarTimer = null;

const desktopMenu = () => window.matchMedia("(min-width: 861px)").matches;

function setNavGroupOpen(open) {
  const list = $("#nav-more");
  const toggle = $("#nav-more-toggle");
  if (!list || !toggle) return;
  list.hidden = !open;
  toggle.setAttribute("aria-expanded", String(open));
}

function expandSidebar() {
  document.documentElement.classList.remove("side-collapsed");
}

function collapseSidebar() {
  if (!desktopMenu()) return;
  document.documentElement.classList.add("side-collapsed");
}

function scheduleSidebarCollapse() {
  clearTimeout(sidebarTimer);
  if (!desktopMenu()) return;
  sidebarTimer = setTimeout(collapseSidebar, SIDEBAR_IDLE_MS);
}

function initAutoSidebar() {
  const sidebar = $("#sidebar");
  const handle = $("#sidebar-handle");
  if (!sidebar || !handle) return;

  const keepOpen = () => {
    clearTimeout(sidebarTimer);
    expandSidebar();
  };

  sidebar.addEventListener("mouseenter", keepOpen);
  sidebar.addEventListener("focusin", keepOpen);
  sidebar.addEventListener("mouseleave", scheduleSidebarCollapse);
  sidebar.addEventListener("focusout", scheduleSidebarCollapse);
  handle.addEventListener("mouseenter", keepOpen);
  handle.addEventListener("click", () => {
    keepOpen();
    sidebar.querySelector(".nav-item")?.focus();
    scheduleSidebarCollapse();
  });
  window.addEventListener("resize", () => {
    if (!desktopMenu()) expandSidebar();
  });

  // Sentuh tepi kiri layar untuk memunculkan menu lagi.
  document.addEventListener("mousemove", (event) => {
    if (event.clientX <= 8 && document.documentElement.classList.contains("side-collapsed")) {
      keepOpen();
      scheduleSidebarCollapse();
    }
  });

  scheduleSidebarCollapse();
}

function initShell() {
  $("#server-host").textContent = location.host;
  $("#theme-quick").addEventListener("change", (event) => saveTheme(event.target.value));
  $("#menu-toggle").addEventListener("click", () => $("#sidebar").classList.toggle("open"));
  $("#nav-more-toggle").addEventListener("click", () => {
    setNavGroupOpen($("#nav-more").hidden);
    clearTimeout(sidebarTimer);
    scheduleSidebarCollapse();
  });
  initAutoSidebar();
  $("#login-form").addEventListener("submit", submitLogin);
  $("#onboarding-next").addEventListener("click", async () => {
    if (onboardingStep < ONBOARDING.length - 1) {
      onboardingStep += 1;
      onboardingRender();
    } else {
      await finishOnboarding();
    }
  });
  $("#onboarding-skip").addEventListener("click", finishOnboarding);
  $("#modal-cancel").addEventListener("click", () => closeModal(false));
  $("#modal-confirm").addEventListener("click", () => closeModal(true));

  document.addEventListener("click", (event) => {
    const copy = event.target.closest("[data-copy]");
    if (copy) {
      const code = copy.parentElement ? copy.parentElement.querySelector("code") : null;
      if (code) {
        navigator.clipboard.writeText(code.textContent || "").then(
          () => toast("Kode disalin."),
          () => toast("Gagal menyalin.", "error"),
        );
      }
      return;
    }
    const goto = event.target.closest("[data-goto]");
    if (goto) {
      navigate(goto.dataset.goto);
      return;
    }
    if (event.target.closest('[data-action="reload"]')) {
      route();
    }
  });

  window.addEventListener("hashchange", route);

  let resizeTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(startMatrixRain, 250);
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stopMatrixRain();
    else startMatrixRain();
  });
}

async function boot() {
  initShell();
  const loginMessage = sessionStorage.getItem("pangid_login_message");
  if (loginMessage) {
    sessionStorage.removeItem("pangid_login_message");
    toast(loginMessage);
  }

  try {
    const me = await api("GET", "/api/auth/me");
    if (!me.local && !me.authenticated) {
      showLogin();
      return;
    }
  } catch (error) {
    showLogin();
    return;
  }

  try {
    const bootstrap = await api("GET", "/api/bootstrap");
    State.bootstrap = bootstrap;
    applySettings(bootstrap.settings);
  } catch (error) {
    if (error.status === 401) { showLogin(); return; }
    setView(errorCard(error));
  }

  startClock();
  refreshStatus();
  setInterval(refreshStatus, 20000);
  route();
  maybeOnboarding();
}

document.addEventListener("DOMContentLoaded", boot);
