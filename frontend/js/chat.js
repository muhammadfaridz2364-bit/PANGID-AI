"use strict";

const SLASH_COMMANDS = [
  ["/help", "Daftar perintah"],
  ["/learn", "Buka Learning Center"],
  ["/quiz", "Buat kuis"],
  ["/code", "Buka Coding Lab"],
  ["/doc", "Buka Document Tutor"],
  ["/ml", "Buka ML Analyst"],
  ["/memory", "Buka memori"],
  ["/remember", "Simpan ke memori"],
  ["/clear", "Percakapan baru"],
  ["/new", "Percakapan baru"],
  ["/time", "Waktu WIB"],
  ["/status", "Status AI"],
  ["/model", "Daftar model"],
  ["/backup", "Buat backup"],
  ["/history", "Riwayat chat"],
];

let chatDocs = [];

function conversationItem(conversation) {
  return `<button class="conv-item ${State.chat.conversationId === conversation.id ? "active" : ""}" data-conv="${conversation.id}">
      <span>${esc(conversation.title)}</span>
      <small>${fmtDate(conversation.updated_at, false)}</small>
    </button>`;
}

function messageActions(message) {
  if (message.role === "user") {
    return `<button type="button" data-msg-action="edit" data-id="${message.id}">Edit</button>`;
  }
  const feedback = message.feedback
    ? `<button type="button" class="${message.feedback === "up" ? "on" : ""}" data-msg-action="up" data-id="${message.id}">▲</button>
       <button type="button" class="${message.feedback === "down" ? "on" : ""}" data-msg-action="down" data-id="${message.id}">▼</button>`
    : `<button type="button" data-msg-action="up" data-id="${message.id}">▲</button>
       <button type="button" data-msg-action="down" data-id="${message.id}">▼</button>`;
  return `${feedback}<button type="button" data-msg-action="regen" data-id="${message.id}">Ulangi</button>`;
}

function messageHtml(message) {
  const role = message.role === "user" ? "user" : "ai";
  return `<div class="msg ${role}" data-message="${message.id}">
      <div class="bubble"><div class="md">${md(message.content)}</div></div>
      <div class="meta">
        <span>${role === "user" ? "Kamu" : "PANGID AI"} · ${fmtDate(message.created_at)}</span>
        <span class="actions">${messageActions(message)}</span>
      </div>
    </div>`;
}

function scrollChat() {
  const log = $("#chat-log");
  if (log) log.scrollTop = log.scrollHeight;
}

function setChatStatus(text) {
  const status = $("#chat-status");
  if (status) status.textContent = text;
}

function setStreamingUi(streaming) {
  State.chat.streaming = streaming;
  const send = $("#send-btn");
  const stop = $("#stop-btn");
  if (send) send.disabled = streaming;
  if (stop) stop.classList.toggle("hidden", !streaming);
  setChatStatus(streaming ? "PANGID AI sedang menulis…" : "");
}

async function loadMessages(conversationId) {
  if (!conversationId) return;
  const data = await api("GET", `/api/conversations/${conversationId}/messages`);
  const log = $("#chat-log");
  if (!log) return;
  const messages = data.messages || [];
  log.innerHTML = messages.length
    ? messages.map(messageHtml).join("")
    : `<div class="empty">Percakapan masih kosong. Tulis pesan pertama.</div>`;
  scrollChat();
  const conversation = (State.bootstrap && State.bootstrap.conversations || []).find((item) => item.id === conversationId);
  if (conversation) {
    const modeSelect = $("#chat-mode");
    if (modeSelect) modeSelect.value = conversation.mode;
  }
}

async function refreshConversationList(query = "") {
  const data = await api("GET", `/api/conversations${query ? `?q=${encodeURIComponent(query)}` : ""}`);
  const list = $("#conv-list");
  if (!list) return;
  list.innerHTML = (data.conversations || []).map(conversationItem).join("") ||
    `<div class="empty">Belum ada riwayat.</div>`;
}

function showSlashMenu() {
  const menu = $("#slash-menu");
  const input = $("#chat-text");
  if (!menu || !input) return;
  const value = input.value;
  if (!value.startsWith("/") || value.includes(" ") || value.length > 20) {
    menu.classList.add("hidden");
    return;
  }
  const matches = SLASH_COMMANDS.filter(([command]) => command.startsWith(value.toLowerCase()));
  if (!matches.length) {
    menu.classList.add("hidden");
    return;
  }
  menu.innerHTML = matches.map(([command, description]) =>
    `<button type="button" data-slash="${esc(command)}"><strong>${esc(command)}</strong> <span class="muted small">${esc(description)}</span></button>`).join("");
  menu.classList.remove("hidden");
}

function hideSlashMenu() {
  const menu = $("#slash-menu");
  if (menu) menu.classList.add("hidden");
}

function appendUserBubble(text, attachmentName) {
  const log = $("#chat-log");
  if (!log) return;
  const empty = log.querySelector(".empty");
  if (empty) empty.remove();
  const wrapper = document.createElement("div");
  wrapper.className = "msg user";
  wrapper.innerHTML = `<div class="bubble"><div class="md">${md(text)}</div>
      ${attachmentName ? `<p class="muted small">Lampiran: ${esc(attachmentName)}</p>` : ""}</div>
    <div class="meta"><span>Kamu</span></div>`;
  log.appendChild(wrapper);
  scrollChat();
}

function appendStreamBubble() {
  const log = $("#chat-log");
  const wrapper = document.createElement("div");
  wrapper.className = "msg ai";
  wrapper.innerHTML = `<div class="bubble"><div class="md" data-stream>…</div></div>
    <div class="meta"><span>PANGID AI · menulis…</span></div>`;
  log.appendChild(wrapper);
  scrollChat();
  return wrapper;
}

function setBusy(button, busy, label) {
  if (!button) return;
  if (busy) {
    button.dataset.label = button.textContent;
    button.disabled = true;
    button.innerHTML = `<span class="spinner"></span>${esc(label || "Memproses…")}`;
  } else {
    button.disabled = false;
    button.textContent = button.dataset.label || label || "Kirim";
  }
}

async function readStream(response, onEvent) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let index;
    while ((index = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, index);
      buffer = buffer.slice(index + 1);
      if (!line.trim()) continue;
      let event;
      try { event = JSON.parse(line); } catch (error) { continue; }
      onEvent(event);
    }
  }
}

async function streamRequest(url, payload, { mode = "send" } = {}) {
  const token = crypto.randomUUID ? crypto.randomUUID() : `req-${Date.now()}-${Math.random().toString(16).slice(2)}`;
  payload.request_id = token;
  State.chat.requestId = token;
  const controller = new AbortController();
  State.chat.controller = controller;
  setStreamingUi(true);

  const bubble = appendStreamBubble();
  const content = bubble.querySelector("[data-stream]");
  let text = "";
  let failed = false;

  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: controller.signal,
    });

    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(data.error || `HTTP ${response.status}`);
    }

    await readStream(response, (event) => {
      if (event.type === "meta") {
        if (event.conversation_id) State.chat.conversationId = event.conversation_id;
        if (event.user_message) {
          const lastUser = $$("#chat-log .msg.user").pop();
          if (lastUser) {
            lastUser.dataset.message = event.user_message.id;
            const actions = lastUser.querySelector(".meta");
            if (actions) actions.insertAdjacentHTML("beforeend", `<span class="actions">${messageActions(event.user_message)}</span>`);
          }
        }
      } else if (event.type === "delta") {
        text += event.text;
        content.innerHTML = md(text);
        scrollChat();
      } else if (event.type === "done") {
        if (event.message) {
          bubble.dataset.message = event.message.id;
          bubble.querySelector(".bubble").innerHTML = `<div class="md">${md(event.message.content)}</div>`;
          bubble.querySelector(".meta").innerHTML =
            `<span>PANGID AI · ${fmtDate(event.message.created_at)}</span><span class="actions">${messageActions(event.message)}</span>`;
        }
        if (event.stopped) {
          bubble.querySelector(".meta").insertAdjacentHTML("beforeend", `<span class="muted small">dihentikan</span>`);
        }
      } else if (event.type === "error") {
        failed = true;
        bubble.querySelector(".bubble").innerHTML = `<p class="muted">${esc(event.message)}</p>`;
      }
    });
  } catch (error) {
    failed = true;
    if (error.name === "AbortError") {
      if (content) content.innerHTML = md(text || "_(dihentikan)_");
      setChatStatus("Dihentikan.");
    } else {
      bubble.querySelector(".bubble").innerHTML = `<p class="muted">${esc(error.message)}</p>`;
      toast(error.message, "error");
    }
  } finally {
    setStreamingUi(false);
    State.chat.controller = null;
    refreshConversationList().catch(() => {});
    if (mode === "regenerate" || failed) {
      setTimeout(() => { if (State.chat.conversationId) loadMessages(State.chat.conversationId).catch(() => {}); }, 700);
    }
    if (!failed && !State.chat.streaming) {
      setTimeout(() => { if (State.chat.conversationId) loadMessages(State.chat.conversationId).catch(() => {}); }, 400);
    }
  }
}

async function sendChat() {
  if (State.chat.streaming) return;
  const input = $("#chat-text");
  const message = input.value.trim();
  if (!message) return;
  const mode = val("chat-mode");
  State.chat.mode = mode;
  const attachment = State.chat.attachment;

  input.value = "";
  hideSlashMenu();
  appendUserBubble(message, attachment ? attachment.title : "");

  if (message.startsWith("/")) {
    try {
      const data = await api("POST", "/api/chat", {
        message,
        mode,
        conversation_id: State.chat.conversationId,
      });
      if (data.conversation_id) State.chat.conversationId = data.conversation_id;
      const log = $("#chat-log");
      if (data.assistant_message) {
        log.insertAdjacentHTML("beforeend", messageHtml(data.assistant_message));
        scrollChat();
      }
      if (data.action && data.action.type === "navigate") {
        setTimeout(() => navigate(data.action.page), 500);
      } else if (data.action && data.action.type === "new_chat") {
        State.chat.conversationId = null;
        await refreshConversationList();
      } else if (data.action && data.action.type === "history") {
        navigate("chat");
      }
      refreshConversationList().catch(() => {});
    } catch (error) {
      toast(error.message, "error");
    }
    return;
  }

  await streamRequest("/api/chat", {
    message,
    mode,
    conversation_id: State.chat.conversationId,
    document_id: attachment ? attachment.id : null,
  });
  if (attachment) {
    State.chat.attachment = null;
    updateAttachmentChip();
  }
}

function updateAttachmentChip() {
  const chip = $("#attachment-chip");
  if (!chip) return;
  if (State.chat.attachment) {
    chip.classList.remove("hidden");
    chip.innerHTML = `▧ ${esc(State.chat.attachment.title)} <button type="button" class="btn small ghost" id="clear-attachment">×</button>`;
    const clear = $("#clear-attachment");
    if (clear) clear.addEventListener("click", () => {
      State.chat.attachment = null;
      updateAttachmentChip();
    });
  } else {
    chip.classList.add("hidden");
    chip.innerHTML = "";
  }
}

async function handleMessageAction(action, id) {
  if (action === "edit") {
    const bubble = document.querySelector(`.msg[data-message="${id}"] .md`);
    const current = bubble ? bubble.textContent : "";
    const confirmed = await openModal({
      title: "Edit pesan",
      body: `<label class="field">Isi pesan<textarea id="edit-message-text" rows="6">${esc(current)}</textarea></label>
        <p class="muted small">Pesan setelah pesan ini akan dihapus agar percakapan tetap konsisten.</p>`,
      confirmText: "Simpan",
    });
    if (!confirmed) return;
    const content = val("edit-message-text").trim();
    if (!content) { toast("Pesan tidak boleh kosong.", "error"); return; }
    try {
      await api("PATCH", `/api/messages/${id}`, { content });
      await loadMessages(State.chat.conversationId);
      toast("Pesan diperbarui.");
    } catch (error) {
      toast(error.message, "error");
    }
    return;
  }

  if (action === "up" || action === "down") {
    try {
      await api("POST", `/api/messages/${id}/feedback`, { value: action });
      toast("Feedback disimpan.");
      const button = document.querySelector(`[data-msg-action="${action}"][data-id="${id}"]`);
      if (button) button.classList.add("on");
    } catch (error) {
      toast(error.message, "error");
    }
    return;
  }

  if (action === "regen") {
    if (!State.chat.conversationId) return;
    const bubbles = $$("#chat-log .msg.ai");
    if (bubbles.length) bubbles[bubbles.length - 1].remove();
    await streamRequest("/api/chat/regenerate", {
      conversation_id: State.chat.conversationId,
      mode: val("chat-mode"),
      document_id: State.chat.attachment ? State.chat.attachment.id : null,
    }, { mode: "regenerate" });
  }
}

async function uploadChatFile(file) {
  if (!file) return;
  const buffer = await file.arrayBuffer();
  const bytes = new Uint8Array(buffer);
  let binary = "";
  const chunk = 0x8000;
  for (let index = 0; index < bytes.length; index += chunk) {
    binary += String.fromCharCode.apply(null, bytes.subarray(index, index + chunk));
  }
  const data = btoa(binary);
  toast("Mengunggah dokumen…");
  try {
    const result = await api("POST", "/api/documents/upload", { filename: file.name, data });
    State.chat.attachment = result.document;
    updateAttachmentChip();
    toast("Dokumen siap dilampirkan.");
  } catch (error) {
    toast(error.message, "error");
  }
}

PAGES.chat = async function () {
  const [conversations, documents] = await Promise.all([
    api("GET", "/api/conversations"),
    api("GET", "/api/documents"),
  ]);
  chatDocs = documents.documents || [];
  State.bootstrap = State.bootstrap || {};
  State.bootstrap.conversations = conversations.conversations || [];

  const docOptions = chatDocs.map((doc) => `<option value="${doc.id}">${esc(doc.title)}</option>`).join("");
  const modes = [
    ["mentor", "Mentor"], ["chat", "Ngobrol"], ["learn", "Belajar"],
    ["code", "Coding"], ["ml", "ML Analyst"], ["document", "Dokumen"],
  ].map(([value, label]) => `<option value="${value}" ${State.chat.mode === value ? "selected" : ""}>${label}</option>`).join("");

  setView(`<div class="chat-layout">
    <section class="card">
      <div class="row between"><h2>Riwayat</h2><button class="btn small primary" id="new-chat">+ Baru</button></div>
      <input id="conv-search" placeholder="Cari percakapan…" autocomplete="off">
      <div class="conv-list mt" id="conv-list">
        ${(conversations.conversations || []).map(conversationItem).join("") || '<div class="empty">Belum ada riwayat.</div>'}
      </div>
      <p class="muted small mt">Model: ${esc(State.bootstrap.model || "")}</p>
    </section>

    <section class="card chat-panel">
      <div class="chat-toolbar">
        <label class="muted small">Mode <select id="chat-mode">${modes}</select></label>
        <label class="muted small">Dokumen <select id="chat-doc"><option value="">Tanpa lampiran</option>${docOptions}</select></label>
        <button class="btn small ghost" id="chat-upload" type="button">Unggah berkas</button>
        <input type="file" id="chat-file" class="hidden" accept=".pdf,.pptx,.txt,.md">
        <span class="grow"></span>
        <button class="btn small danger hidden" id="stop-btn" type="button">Stop</button>
      </div>
      <span class="attachment-chip hidden" id="attachment-chip"></span>
      <div class="chat-log" id="chat-log">
        ${State.chat.conversationId ? "" : '<div class="empty">Mulai percakapan. Ketik /help untuk daftar perintah.</div>'}
      </div>
      <div class="chat-input">
        <div class="slash-wrap">
          <textarea id="chat-text" placeholder="Tulis pesan… (Enter untuk kirim, Shift+Enter untuk baris baru)" rows="3"></textarea>
          <div id="slash-menu" class="slash-menu hidden"></div>
        </div>
        <div class="row gap">
          <span id="chat-status" class="muted small"></span>
          <span class="grow"></span>
          <button class="btn primary" id="send-btn" type="button">Kirim</button>
        </div>
      </div>
    </section>
  </div>`);

  const log = $("#chat-log");
  log.addEventListener("click", (event) => {
    const button = event.target.closest("[data-msg-action]");
    if (button) handleMessageAction(button.dataset.msgAction, button.dataset.id);
  });

  $("#conv-list").addEventListener("click", async (event) => {
    const item = event.target.closest("[data-conv]");
    if (!item) return;
    State.chat.conversationId = item.dataset.conv;
    await loadMessages(State.chat.conversationId);
    $$(".conv-item").forEach((node) => node.classList.toggle("active", node.dataset.conv === State.chat.conversationId));
    const conversation = State.bootstrap.conversations.find((entry) => entry.id === State.chat.conversationId);
    if (conversation) $("#chat-mode").value = conversation.mode;
  });

  $("#new-chat").addEventListener("click", () => {
    State.chat.conversationId = null;
    State.chat.attachment = null;
    updateAttachmentChip();
    $("#chat-log").innerHTML = '<div class="empty">Percakapan baru. Tulis pesan pertama.</div>';
    $("#chat-text").focus();
  });

  let searchTimer = null;
  $("#conv-search").addEventListener("input", (event) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => refreshConversationList(event.target.value).catch(() => {}), 250);
  });

  $("#chat-doc").addEventListener("change", (event) => {
    const id = event.target.value;
    State.chat.attachment = id ? chatDocs.find((doc) => doc.id === id) : null;
    updateAttachmentChip();
    event.target.value = "";
  });

  $("#chat-upload").addEventListener("click", () => $("#chat-file").click());
  $("#chat-file").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    event.target.value = "";
    await uploadChatFile(file);
  });

  $("#send-btn").addEventListener("click", sendChat);

  $("#stop-btn").addEventListener("click", async () => {
    if (!State.chat.requestId) return;
    try {
      await api("POST", "/api/chat/stop", { request_id: State.chat.requestId });
    } catch (error) {
      toast(error.message, "error");
    }
    if (State.chat.controller) State.chat.controller.abort();
  });

  const textarea = $("#chat-text");
  textarea.addEventListener("input", showSlashMenu);
  textarea.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendChat();
    } else if (event.key === "Escape") {
      hideSlashMenu();
    }
  });

  $("#slash-menu").addEventListener("click", (event) => {
    const button = event.target.closest("[data-slash]");
    if (!button) return;
    textarea.value = button.dataset.slash + " ";
    textarea.focus();
    hideSlashMenu();
  });

  updateAttachmentChip();
  if (State.chat.conversationId) {
    await loadMessages(State.chat.conversationId);
  }
};
