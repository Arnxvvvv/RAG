const state = {
  documents: [],
  sources: [],
  activeSource: null,
  busy: false,
  provider: "extractive",
  toastTimer: null,
};

const ICONS = {
  file: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M7 3h7l4 4v14H7z"/><path d="M14 3v5h5"/><path d="M9.5 12h5M9.5 16h5"/></svg>`,
  trash: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9 7V5h6v2M7 7l1 13h8l1-13"/><path d="M10 11v5M14 11v5"/></svg>`,
  logo: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M5 5.5A2.5 2.5 0 0 1 7.5 3H17a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H7.5A2.5 2.5 0 0 1 5 18.5z"/><path d="M9 8h6M9 12h6M9 16h3"/></svg>`,
};

const els = {};

function cacheElements() {
  Object.assign(els, {
    providerPill: document.getElementById("provider-pill"),
    providerLabel: document.getElementById("provider-label"),
    docCount: document.getElementById("doc-count"),
    chunkCount: document.getElementById("chunk-count"),
    docList: document.getElementById("doc-list"),
    dropZone: document.getElementById("drop-zone"),
    fileInput: document.getElementById("file-input"),
    uploadBtn: document.getElementById("upload-btn"),
    demoBtn: document.getElementById("demo-btn"),
    chatForm: document.getElementById("chat-form"),
    question: document.getElementById("question"),
    sendBtn: document.getElementById("send-btn"),
    chat: document.getElementById("chat"),
    welcome: document.getElementById("welcome"),
    messages: document.getElementById("messages"),
    suggestions: document.getElementById("suggestions"),
    sourcesPanel: document.getElementById("sources-panel"),
    sourcesToggle: document.getElementById("sources-toggle"),
    closeSources: document.getElementById("close-sources"),
    sourcesEmpty: document.getElementById("sources-empty"),
    sourcesList: document.getElementById("sources-list"),
    menuBtn: document.getElementById("menu-btn"),
    sidebar: document.getElementById("sidebar"),
    scrim: document.getElementById("scrim"),
    clearChat: document.getElementById("clear-chat"),
    sourceModal: document.getElementById("source-modal"),
    modalClose: document.getElementById("modal-close"),
    modalTitle: document.getElementById("modal-title"),
    modalMeta: document.getElementById("modal-meta"),
    modalText: document.getElementById("modal-text"),
    modalCopy: document.getElementById("modal-copy"),
    toast: document.getElementById("toast"),
  });
}

async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new Error("Could not reach the server. Is Notes Copilot running?");
  }

  if (response.status === 204) {
    return null;
  }

  const contentType = response.headers.get("content-type") || "";
  let data = null;
  if (contentType.includes("application/json")) {
    try {
      data = await response.json();
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    const detail = data && data.detail;
    throw new Error(
      typeof detail === "string" ? detail : `Request failed (${response.status}).`
    );
  }

  return data;
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => {
    const map = {
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    };
    return map[character];
  });
}

function renderInline(value) {
  let text = value;
  text = text.replace(/`([^`]+)`/g, "<code>$1</code>");
  text = text.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  text = text.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>");
  text = text.replace(
    /\[S(\d+)\]/g,
    '<button type="button" class="citation" data-source="S$1">S$1</button>'
  );
  return text;
}

function renderMarkdown(raw) {
  const escaped = escapeHtml(raw || "");
  const lines = escaped.split("\n");
  const html = [];
  let listType = null;
  let inCode = false;
  let codeLines = [];

  const closeList = () => {
    if (listType) {
      html.push(`</${listType}>`);
      listType = null;
    }
  };

  for (const line of lines) {
    const trimmed = line.trim();

    if (trimmed.startsWith("```")) {
      if (inCode) {
        html.push(`<pre><code>${codeLines.join("\n")}</code></pre>`);
        inCode = false;
        codeLines = [];
      } else {
        closeList();
        inCode = true;
        codeLines = [];
      }
      continue;
    }

    if (inCode) {
      codeLines.push(line);
      continue;
    }

    if (!trimmed) {
      closeList();
      continue;
    }

    const bullet = trimmed.match(/^[-*•]\s+(.+)$/);
    if (bullet) {
      if (listType !== "ul") {
        closeList();
        html.push("<ul>");
        listType = "ul";
      }
      html.push(`<li>${renderInline(bullet[1])}</li>`);
      continue;
    }

    const numbered = trimmed.match(/^\d+[.)]\s+(.+)$/);
    if (numbered) {
      if (listType !== "ol") {
        closeList();
        html.push("<ol>");
        listType = "ol";
      }
      html.push(`<li>${renderInline(numbered[1])}</li>`);
      continue;
    }

    closeList();

    const heading = trimmed.match(/^#{1,4}\s+(.+)$/);
    if (heading) {
      html.push(`<p><strong>${renderInline(heading[1])}</strong></p>`);
      continue;
    }

    html.push(`<p>${renderInline(trimmed)}</p>`);
  }

  if (inCode && codeLines.length) {
    html.push(`<pre><code>${codeLines.join("\n")}</code></pre>`);
  }
  closeList();
  return html.join("");
}

function formatBytes(bytes) {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function modeLabel(mode) {
  const labels = {
    anthropic: "Claude",
    openai: "OpenAI",
    ollama: "Ollama",
    extractive: "Extractive",
    "extractive-fallback": "Excerpt fallback",
    retrieval: "No match",
  };
  return labels[mode] || mode;
}

function providerLabel(provider) {
  const labels = {
    anthropic: "Claude connected",
    openai: "OpenAI connected",
    ollama: "Ollama connected",
    extractive: "Extractive mode",
    offline: "Server offline",
  };
  return labels[provider] || provider;
}

function showToast(message, type = "info") {
  window.clearTimeout(state.toastTimer);
  els.toast.textContent = message;
  els.toast.className = `toast show${type === "error" ? " error" : ""}`;
  state.toastTimer = window.setTimeout(() => {
    els.toast.className = "toast";
  }, 3800);
}

function scrollToBottom(behavior = "smooth") {
  els.chat.scrollTo({ top: els.chat.scrollHeight, behavior });
}

function autoGrow() {
  els.question.style.height = "auto";
  els.question.style.height = `${Math.min(els.question.scrollHeight, 160)}px`;
}

function updateComposerState() {
  const hasDocuments = state.documents.length > 0;
  els.sendBtn.disabled = state.busy || !hasDocuments;
  els.question.placeholder = hasDocuments
    ? "Ask something from your notes..."
    : "Upload notes or load the sample notes to begin...";
}

function setBusy(value) {
  state.busy = value;
  updateComposerState();
}

async function refreshDocuments() {
  try {
    const documents = await api("/api/documents");
    state.documents = Array.isArray(documents) ? documents : [];
    renderDocuments();
  } catch (error) {
    showToast(error.message, "error");
  }
}

async function refreshStats() {
  try {
    const stats = await api("/api/stats");
    els.docCount.textContent = stats.documents;
    els.chunkCount.textContent = stats.chunks;
    state.provider = stats.provider;
    els.providerLabel.textContent = providerLabel(stats.provider);
    els.providerPill.classList.toggle("offline", false);
  } catch {
    els.providerLabel.textContent = providerLabel("offline");
    els.providerPill.classList.add("offline");
  }
}

function renderDocuments() {
  els.docList.replaceChildren();

  if (!state.documents.length) {
    const empty = document.createElement("div");
    empty.className = "doc-empty";
    empty.textContent = "No documents yet. Add notes or load the samples.";
    els.docList.append(empty);
    updateComposerState();
    return;
  }

  for (const document of state.documents) {
    const item = document.createElement("div");
    item.className = "doc-item";

    const icon = document.createElement("div");
    icon.className = "doc-icon";
    icon.innerHTML = ICONS.file;

    const info = document.createElement("div");
    info.className = "doc-info";

    const name = document.createElement("span");
    name.className = "doc-name";
    name.textContent = document.name;
    name.title = document.name;

    const meta = document.createElement("span");
    meta.className = "doc-meta";
    meta.textContent = `${formatBytes(document.size)} · ${document.chunk_count} chunks`;

    info.append(name, meta);

    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "doc-delete";
    remove.dataset.delete = document.id;
    remove.title = `Delete ${document.name}`;
    remove.setAttribute("aria-label", `Delete ${document.name}`);
    remove.innerHTML = ICONS.trash;

    item.append(icon, info, remove);
    els.docList.append(item);
  }

  updateComposerState();
}

async function uploadFile(file) {
  if (!file) return;

  const extension = `.${file.name.split(".").pop().toLowerCase()}`;
  const supported = [".pdf", ".txt", ".md", ".markdown", ".docx"];
  if (!supported.includes(extension)) {
    showToast("Use a PDF, DOCX, MD, or TXT file.", "error");
    return;
  }
  if (file.size > 15 * 1024 * 1024) {
    showToast("That file is larger than 15 MB.", "error");
    return;
  }

  els.dropZone.classList.add("uploading");
  showToast(`Indexing ${file.name}…`);

  try {
    const formData = new FormData();
    formData.append("file", file);
    const document = await api("/api/documents", {
      method: "POST",
      body: formData,
    });
    showToast(`Added ${document.name} · ${document.chunk_count} chunks`);
    await Promise.all([refreshDocuments(), refreshStats()]);
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    els.dropZone.classList.remove("uploading");
    els.fileInput.value = "";
  }
}

async function loadSamples() {
  els.demoBtn.disabled = true;
  const originalLabel = els.demoBtn.textContent;
  els.demoBtn.textContent = "Loading…";

  try {
    const result = await api("/api/demo", { method: "POST" });
    await Promise.all([refreshDocuments(), refreshStats()]);
    if (result.added > 0) {
      showToast(`Loaded ${result.added} sample document${result.added === 1 ? "" : "s"}.`);
    } else {
      showToast("Sample notes are already loaded.");
    }
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    els.demoBtn.disabled = false;
    els.demoBtn.textContent = originalLabel;
  }
}

async function deleteDocument(id) {
  const document = state.documents.find((item) => item.id === id);
  if (!document) return;
  if (!window.confirm(`Delete "${document.name}" from your notes?`)) return;

  try {
    await api(`/api/documents/${encodeURIComponent(id)}`, { method: "DELETE" });
    showToast(`Deleted ${document.name}.`);
    await Promise.all([refreshDocuments(), refreshStats()]);
  } catch (error) {
    showToast(error.message, "error");
  }
}

function appendUserMessage(text) {
  const article = document.createElement("article");
  article.className = "message user";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;

  article.append(bubble);
  els.messages.append(article);
}

function avatarElement() {
  const avatar = document.createElement("div");
  avatar.className = "avatar";
  avatar.setAttribute("aria-hidden", "true");
  avatar.innerHTML = ICONS.logo;
  return avatar;
}

function appendTypingMessage() {
  const article = document.createElement("article");
  article.className = "message assistant";

  const body = document.createElement("div");
  body.className = "message-body";

  const meta = document.createElement("div");
  meta.className = "message-meta";
  const metaLabel = document.createElement("span");
  metaLabel.textContent = "Notes Copilot";
  const mode = document.createElement("span");
  mode.className = "mode-tag";
  mode.textContent = "Searching";
  meta.append(metaLabel, mode);

  const typing = document.createElement("div");
  typing.className = "typing";
  typing.setAttribute("aria-label", "Searching your notes");
  typing.innerHTML = "<span></span><span></span><span></span>";

  body.append(meta, typing);
  article.append(avatarElement(), body);
  els.messages.append(article);
  return article;
}

function appendAssistantMessage(data) {
  const article = document.createElement("article");
  article.className = "message assistant";
  article.__sources = Array.isArray(data.sources) ? data.sources : [];

  const body = document.createElement("div");
  body.className = "message-body";

  const meta = document.createElement("div");
  meta.className = "message-meta";
  const metaLabel = document.createElement("span");
  metaLabel.textContent = "Notes Copilot";
  const mode = document.createElement("span");
  mode.className = "mode-tag";
  mode.textContent = modeLabel(data.mode);
  const latency = document.createElement("span");
  latency.textContent = `${data.latency_ms} ms`;
  meta.append(metaLabel, mode, latency);

  const answer = document.createElement("div");
  answer.className = "answer";
  answer.innerHTML = renderMarkdown(data.answer);

  body.append(meta, answer);

  if (data.notice) {
    const notice = document.createElement("div");
    notice.className = "message-notice";
    notice.textContent = data.notice;
    body.append(notice);
  }

  if (article.__sources.length) {
    const sources = document.createElement("div");
    sources.className = "message-sources";

    for (const source of article.__sources) {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "source-chip";
      chip.dataset.source = source.id;

      const id = document.createElement("strong");
      id.textContent = source.id;

      const label = document.createElement("span");
      label.textContent = source.page
        ? `${source.document_name} · p.${source.page}`
        : source.document_name;

      chip.append(id, label);
      sources.append(chip);
    }
    body.append(sources);
  }

  article.append(avatarElement(), body);
  els.messages.append(article);
}

function appendErrorMessage(message) {
  const article = document.createElement("article");
  article.className = "message assistant";

  const body = document.createElement("div");
  body.className = "message-body";

  const meta = document.createElement("div");
  meta.className = "message-meta";
  meta.textContent = "Something went wrong";

  const answer = document.createElement("div");
  answer.className = "answer";
  const paragraph = document.createElement("p");
  paragraph.textContent = message;
  answer.append(paragraph);

  body.append(meta, answer);
  article.append(avatarElement(), body);
  els.messages.append(article);
}

async function sendQuestion(rawQuestion) {
  const question = rawQuestion.trim();
  if (!question || state.busy) return;

  if (!state.documents.length) {
    showToast("Add a document or load the sample notes first.", "error");
    return;
  }

  els.welcome.classList.add("hidden");
  appendUserMessage(question);
  const typing = appendTypingMessage();
  setBusy(true);
  els.question.value = "";
  autoGrow();
  clearSources();
  scrollToBottom();

  try {
    const data = await api("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    typing.remove();
    appendAssistantMessage(data);
    renderSources(data.sources || []);
  } catch (error) {
    typing.remove();
    appendErrorMessage(error.message);
    showToast(error.message, "error");
  } finally {
    setBusy(false);
    els.question.focus();
    scrollToBottom();
  }
}

function renderSources(sources) {
  state.sources = Array.isArray(sources) ? sources : [];
  els.sourcesList.replaceChildren();

  if (!state.sources.length) {
    els.sourcesList.hidden = true;
    els.sourcesEmpty.hidden = false;
    return;
  }

  els.sourcesEmpty.hidden = true;
  els.sourcesList.hidden = false;

  for (const source of state.sources) {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "source-card";
    card.dataset.source = source.id;

    const top = document.createElement("div");
    top.className = "source-top";

    const badge = document.createElement("span");
    badge.className = "source-badge";
    badge.textContent = source.id;

    const doc = document.createElement("span");
    doc.className = "source-doc";
    doc.textContent = source.document_name;
    doc.title = source.document_name;

    const page = document.createElement("span");
    page.className = "source-page";
    page.textContent = source.page ? `p.${source.page}` : "doc";

    top.append(badge, doc, page);

    const snippet = document.createElement("p");
    snippet.className = "source-snippet";
    snippet.textContent = source.snippet;

    const score = document.createElement("div");
    score.className = "source-score";
    score.textContent = `Relevance ${Number(source.score).toFixed(2)}`;

    card.append(top, snippet, score);
    els.sourcesList.append(card);
  }
}

function clearSources() {
  state.sources = [];
  state.activeSource = null;
  els.sourcesList.replaceChildren();
  els.sourcesList.hidden = true;
  els.sourcesEmpty.hidden = false;
}

function highlightSource(id) {
  const cards = els.sourcesList.querySelectorAll(".source-card");
  cards.forEach((card) => {
    card.classList.toggle("active", card.dataset.source === id);
  });
  const active = els.sourcesList.querySelector(`[data-source="${id}"]`);
  if (active) {
    active.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }
}

function findSource(id, scope) {
  const list = Array.isArray(scope) ? scope : state.sources;
  return list.find((source) => source.id === id) || null;
}

function openSource(id, scope) {
  const source = findSource(id, scope);
  if (!source) return;

  state.activeSource = source;
  els.modalTitle.textContent = source.document_name;
  els.modalMeta.textContent = `${source.id} · ${
    source.page ? `page ${source.page}` : "document"
  } · relevance ${Number(source.score).toFixed(2)}`;
  els.modalText.textContent = source.text || source.snippet;
  els.sourceModal.hidden = false;
  highlightSource(source.id);
  els.modalClose.focus();
}

function closeModal() {
  els.sourceModal.hidden = true;
  state.activeSource = null;
}

function openSidebar() {
  els.sidebar.classList.add("open");
  els.scrim.classList.add("show");
}

function openSourcesPanel() {
  els.sourcesPanel.classList.add("open");
  els.scrim.classList.add("show");
}

function closePanels() {
  els.sidebar.classList.remove("open");
  els.sourcesPanel.classList.remove("open");
  els.scrim.classList.remove("show");
}

function clearChat() {
  if (!els.messages.children.length && els.welcome.classList.contains("hidden") === false) {
    return;
  }
  els.messages.replaceChildren();
  els.welcome.classList.remove("hidden");
  clearSources();
  showToast("Chat cleared.");
}

function bindEvents() {
  els.uploadBtn.addEventListener("click", () => els.fileInput.click());
  els.dropZone.addEventListener("click", () => els.fileInput.click());
  els.dropZone.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      els.fileInput.click();
    }
  });

  els.fileInput.addEventListener("change", () => {
    const file = els.fileInput.files && els.fileInput.files[0];
    if (file) uploadFile(file);
  });

  let dragDepth = 0;
  els.dropZone.addEventListener("dragenter", (event) => {
    event.preventDefault();
    dragDepth += 1;
    els.dropZone.classList.add("dragover");
  });
  els.dropZone.addEventListener("dragover", (event) => {
    event.preventDefault();
  });
  els.dropZone.addEventListener("dragleave", (event) => {
    event.preventDefault();
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) els.dropZone.classList.remove("dragover");
  });
  els.dropZone.addEventListener("drop", (event) => {
    event.preventDefault();
    dragDepth = 0;
    els.dropZone.classList.remove("dragover");
    const file = event.dataTransfer.files && event.dataTransfer.files[0];
    if (file) uploadFile(file);
  });

  window.addEventListener("dragover", (event) => event.preventDefault());
  window.addEventListener("drop", (event) => event.preventDefault());

  els.demoBtn.addEventListener("click", loadSamples);

  els.docList.addEventListener("click", (event) => {
    const button = event.target.closest("[data-delete]");
    if (button) deleteDocument(button.dataset.delete);
  });

  els.chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    sendQuestion(els.question.value);
  });

  els.question.addEventListener("input", autoGrow);
  els.question.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendQuestion(els.question.value);
    }
  });

  els.suggestions.addEventListener("click", (event) => {
    const button = event.target.closest("[data-question]");
    if (!button) return;
    els.question.value = button.dataset.question;
    autoGrow();
    sendQuestion(button.dataset.question);
  });

  els.messages.addEventListener("click", (event) => {
    const citation = event.target.closest(".citation");
    if (citation) {
      const message = citation.closest(".message.assistant");
      openSource(citation.dataset.source, message ? message.__sources : state.sources);
      return;
    }

    const chip = event.target.closest(".source-chip");
    if (chip) {
      const message = chip.closest(".message.assistant");
      openSource(chip.dataset.source, message ? message.__sources : state.sources);
    }
  });

  els.sourcesList.addEventListener("click", (event) => {
    const card = event.target.closest(".source-card");
    if (card) openSource(card.dataset.source, state.sources);
  });

  els.menuBtn.addEventListener("click", openSidebar);
  els.sourcesToggle.addEventListener("click", openSourcesPanel);
  els.closeSources.addEventListener("click", () => {
    els.sourcesPanel.classList.remove("open");
    if (!els.sidebar.classList.contains("open")) els.scrim.classList.remove("show");
  });

  els.scrim.addEventListener("click", closePanels);
  els.clearChat.addEventListener("click", clearChat);

  els.modalClose.addEventListener("click", closeModal);
  els.sourceModal.addEventListener("click", (event) => {
    if (event.target === els.sourceModal) closeModal();
  });
  els.modalCopy.addEventListener("click", async () => {
    if (!state.activeSource) return;
    try {
      await navigator.clipboard.writeText(
        state.activeSource.text || state.activeSource.snippet
      );
      showToast("Passage copied.");
    } catch {
      showToast("Could not copy to the clipboard.", "error");
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    if (!els.sourceModal.hidden) {
      closeModal();
    } else {
      closePanels();
    }
  });

  window.addEventListener("resize", () => {
    if (window.innerWidth > 860) els.sidebar.classList.remove("open");
    if (window.innerWidth > 1240) els.sourcesPanel.classList.remove("open");
    if (
      !els.sidebar.classList.contains("open") &&
      !els.sourcesPanel.classList.contains("open")
    ) {
      els.scrim.classList.remove("show");
    }
  });
}

async function init() {
  cacheElements();
  bindEvents();
  els.sourcesList.hidden = true;
  updateComposerState();
  await Promise.all([refreshDocuments(), refreshStats()]);
  els.question.focus();
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init);
} else {
  init();
}