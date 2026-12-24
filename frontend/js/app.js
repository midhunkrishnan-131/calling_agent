import { ApiError, DiyaApiClient } from "./api.js";
import { createCalls } from "./calls.js";
import { createErrorLog } from "./errorlog.js";

const api = new DiyaApiClient();
const errorLog = createErrorLog(api);

const state = {
  documents: [],
  faqs: [],
  health: null,
  status: null,
};

const PAGE_TITLES = {
  overview: "Dashboard Overview",
  knowledge: "Knowledge Management",
  faqs: "FAQ Management",
  prompts: "Prompt Manager",
  testing: "Conversation Testing",
  voice: "Voice Simulation (Local)",
  evaluation: "Quality & Evaluation",
  monitoring: "System Monitoring & Observability",
  accounts: "Accounts & Audit Logs",
  errors: "Error Logs",
  calls: "Calls & Recordings",
  leads: "Interested Leads",
};

// Helpers
const $ = (id) => document.getElementById(id);

function showError(msg) {
  const el = $("globalError");
  el.textContent = msg;
  el.classList.add("visible");
  $("globalSuccess").classList.remove("visible");
}

function showSuccess(msg) {
  const el = $("globalSuccess");
  el.textContent = msg;
  el.classList.add("visible");
  $("globalError").classList.remove("visible");
  setTimeout(() => el.classList.remove("visible"), 4000);
}

function clearAlerts() {
  $("globalError").classList.remove("visible");
  $("globalSuccess").classList.remove("visible");
}

function handleError(err) {
  if (err instanceof ApiError && err.status === 401) {
    setAuthenticatedUser(null);
    showLoginModal("Your session has expired or is invalid. Please sign in.");
    return;
  }
  if (err instanceof ApiError) {
    showError(`${err.message} (${err.code})`);
  } else {
    // A bug in the dashboard itself: API failures are logged by the server.
    errorLog.report("UI_ERROR", err?.message || String(err), err?.stack || "");
    showError(err?.message || "An unexpected error occurred.");
  }
}

function formatDate(iso) {
  if (!iso) return "-";
  return new Date(iso).toLocaleString();
}

function openModal({ title, bodyNode, actions }) {
  $("modalTitle").textContent = title;
  const bodyEl = $("modalBody");
  bodyEl.innerHTML = "";
  bodyEl.appendChild(bodyNode);

  const actionsEl = $("modalActions");
  actionsEl.innerHTML = "";
  actions.forEach((act) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `btn ${act.className || "btn-secondary"}`;
    btn.textContent = act.label;
    btn.onclick = () => act.onClick(closeModal);
    actionsEl.appendChild(btn);
  });

  $("modalBackdrop").classList.add("open");
}

function closeModal() {
  $("modalBackdrop").classList.remove("open");
}

function confirmAction(title, message, onConfirm) {
  const p = document.createElement("p");
  p.textContent = message;
  openModal({
    title,
    bodyNode: p,
    actions: [
      { label: "Cancel", className: "btn-secondary", onClick: (close) => close() },
      {
        label: "Confirm",
        className: "btn-danger",
        onClick: async (close) => {
          close();
          await onConfirm();
        },
      },
    ],
  });
}

const callPages = createCalls(api, { openModal, showSuccess, handleError });

// Navigation
function switchPage(pageName) {
  clearAlerts();
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.page === pageName);
  });
  document.querySelectorAll(".page").forEach((sec) => {
    sec.classList.toggle("active", sec.id === `page-${pageName}`);
  });
  $("topbarTitle").textContent = PAGE_TITLES[pageName] || "Diya AI 2.0";
  $("sidebar").classList.remove("open");
}

document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => switchPage(btn.dataset.page));
});

$("mobileMenuBtn").addEventListener("click", () => {
  $("sidebar").classList.toggle("open");
});

// Overview
function renderOverview() {
  const docs = state.documents;
  const faqs = state.faqs;
  const publishedCount = docs.filter((d) => d.is_published).length;

  $("statDocs").textContent = String(docs.length);
  $("statFaqs").textContent = String(faqs.length);
  $("statPublished").textContent = String(publishedCount);

  const healthy = state.health?.status === "healthy";
  $("statHealth").textContent = healthy ? "Healthy" : "Unavailable";
  const provider = state.status?.provider || "unknown";
  const env = state.status?.status || "unknown";
  $("statProviderSub").textContent = `Env: ${env} | Provider: ${provider}`;
  $("providerPill").textContent = `Provider: ${provider} (${env})`;

  $("sysService").textContent = state.health?.service || "-";
  $("sysProvider").textContent = `${provider} (mock / local)`;
  api.getReadiness()
    .then((ready) => {
      const name = ready.storage_backend === "supabase" ? "Supabase" : "Local SQLite";
      $("sysStorage").textContent = `${name} (${ready.database_ok ? "connected" : "unavailable"})`;
    })
    .catch(() => { $("sysStorage").textContent = "Unknown"; });
  $("sysKnowledgeStatus").textContent = `${docs.length} docs indexed (${publishedCount} published)`;

  const activityBox = $("recentActivityList");
  activityBox.innerHTML = "";
  if (!docs.length) {
    activityBox.className = "empty-state";
    activityBox.textContent = "No knowledge activity yet. Upload a document or create an FAQ.";
    return;
  }

  activityBox.className = "";
  const sorted = [...docs].sort((a, b) => new Date(b.updated_at) - new Date(a.updated_at)).slice(0, 5);
  const ul = document.createElement("ul");
  ul.style.margin = "0";
  ul.style.paddingLeft = "18px";
  sorted.forEach((doc) => {
    const li = document.createElement("li");
    li.style.marginBottom = "6px";
    li.textContent = `${doc.title} (${doc.source_type.toUpperCase()}, v${doc.version}) — updated ${formatDate(doc.updated_at)}`;
    ul.appendChild(li);
  });
  activityBox.appendChild(ul);
}

// Knowledge Documents
function renderDocuments() {
  const container = $("documentsContainer");
  const filter = ($("docSearchInput").value || "").trim().toLowerCase();
  const filtered = state.documents.filter(
    (d) =>
      !filter ||
      d.title.toLowerCase().includes(filter) ||
      d.category.toLowerCase().includes(filter) ||
      d.source_name.toLowerCase().includes(filter)
  );

  container.innerHTML = "";
  if (!filtered.length) {
    container.className = "empty-state";
    container.textContent = filter
      ? "No documents match your search."
      : "No documents uploaded yet.";
    return;
  }

  container.className = "table-wrap";
  const table = document.createElement("table");
  table.innerHTML =
    "<thead><tr><th>Title</th><th>Type</th><th>Category</th><th>Chunks</th><th>Status</th><th>Version</th><th>Actions</th></tr></thead>";
  const tbody = document.createElement("tbody");

  filtered.forEach((doc) => {
    const tr = document.createElement("tr");

    const tdTitle = document.createElement("td");
    tdTitle.textContent = doc.title;

    const tdType = document.createElement("td");
    tdType.textContent = doc.source_type.toUpperCase();

    const tdCat = document.createElement("td");
    tdCat.textContent = doc.category;

    const tdChunks = document.createElement("td");
    tdChunks.textContent = `${doc.chunk_count} (Indexed)`;

    const tdStatus = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `badge ${doc.is_published ? "badge-success" : "badge-muted"}`;
    badge.textContent = doc.is_published ? "Published" : "Unpublished";
    tdStatus.appendChild(badge);

    const tdVer = document.createElement("td");
    tdVer.textContent = `v${doc.version}`;

    const tdActions = document.createElement("td");
    const row = document.createElement("div");
    row.className = "btn-row";

    const viewBtn = document.createElement("button");
    viewBtn.className = "btn btn-secondary btn-sm";
    viewBtn.textContent = "View";
    viewBtn.onclick = async () => {
      try {
        const res = await api.getDocument(doc.document_id);
        const pre = document.createElement("div");
        pre.className = "preview-box";
        pre.textContent = res.document.content;
        openModal({
          title: res.document.title,
          bodyNode: pre,
          actions: [{ label: "Close", onClick: (c) => c() }],
        });
      } catch (err) {
        handleError(err);
      }
    };

    const pubBtn = document.createElement("button");
    pubBtn.className = "btn btn-secondary btn-sm";
    pubBtn.textContent = doc.is_published ? "Unpublish" : "Publish";
    pubBtn.onclick = async () => {
      try {
        await api.toggleDocumentPublish(doc.document_id, !doc.is_published);
        showSuccess(`Document "${doc.title}" ${doc.is_published ? "unpublished" : "published"}.`);
        await loadAllData();
      } catch (err) {
        handleError(err);
      }
    };

    const delBtn = document.createElement("button");
    delBtn.className = "btn btn-danger btn-sm";
    delBtn.textContent = "Delete";
    delBtn.onclick = () =>
      confirmAction(
        "Delete Document",
        `Are you sure you want to permanently delete "${doc.title}"?`,
        async () => {
          try {
            await api.deleteDocument(doc.document_id);
            showSuccess("Document deleted.");
            await loadAllData();
          } catch (err) {
            handleError(err);
          }
        }
      );

    row.append(viewBtn, pubBtn, delBtn);
    tdActions.appendChild(row);
    tr.append(tdTitle, tdType, tdCat, tdChunks, tdStatus, tdVer, tdActions);
    tbody.appendChild(tr);
  });

  table.appendChild(tbody);
  container.appendChild(table);
}

$("docSearchInput").addEventListener("input", renderDocuments);

$("uploadDocForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  clearAlerts();
  const fileInput = $("docFile");
  if (!fileInput.files.length) {
    showError("Please select a PDF, DOCX, or TXT file.");
    return;
  }

  const formData = new FormData();
  formData.append("file", fileInput.files[0]);
  if ($("docTitle").value.trim()) formData.append("title", $("docTitle").value.trim());
  formData.append("category", $("docCategory").value.trim() || "general");
  formData.append("tags", $("docTags").value.trim());
  formData.append("is_published", String($("docPublished").checked));

  const btn = $("uploadDocBtn");
  btn.disabled = true;
  btn.textContent = "Uploading...";
  try {
    await api.uploadDocument(formData);
    $("uploadDocForm").reset();
    $("docCategory").value = "general";
    $("docPublished").checked = true;
    showSuccess("Document uploaded and indexed successfully.");
    await loadAllData();
  } catch (err) {
    handleError(err);
  } finally {
    btn.disabled = false;
    btn.textContent = "Upload & Process Document";
  }
});

// FAQs
function renderFaqs() {
  const container = $("faqsContainer");
  const filter = ($("faqSearchInput").value || "").trim().toLowerCase();
  const filtered = state.faqs.filter(
    (f) =>
      !filter ||
      f.question.toLowerCase().includes(filter) ||
      f.answer.toLowerCase().includes(filter) ||
      f.category.toLowerCase().includes(filter)
  );

  container.innerHTML = "";
  if (!filtered.length) {
    container.className = "empty-state";
    container.textContent = filter ? "No FAQs match your search." : "No FAQs created yet.";
    return;
  }

  container.className = "table-wrap";
  const table = document.createElement("table");
  table.innerHTML =
    "<thead><tr><th>Question</th><th>Answer</th><th>Category</th><th>Status</th><th>Actions</th></tr></thead>";
  const tbody = document.createElement("tbody");

  filtered.forEach((faq) => {
    const tr = document.createElement("tr");

    const tdQ = document.createElement("td");
    tdQ.textContent = faq.question;

    const tdA = document.createElement("td");
    tdA.textContent = faq.answer.length > 90 ? `${faq.answer.slice(0, 90)}...` : faq.answer;

    const tdCat = document.createElement("td");
    tdCat.textContent = faq.category;

    const tdStatus = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `badge ${faq.is_published ? "badge-success" : "badge-muted"}`;
    badge.textContent = faq.is_published ? "Published" : "Unpublished";
    tdStatus.appendChild(badge);

    const tdActions = document.createElement("td");
    const row = document.createElement("div");
    row.className = "btn-row";

    const editBtn = document.createElement("button");
    editBtn.className = "btn btn-secondary btn-sm";
    editBtn.textContent = "Edit";
    editBtn.onclick = () => openEditFaqModal(faq);

    const pubBtn = document.createElement("button");
    pubBtn.className = "btn btn-secondary btn-sm";
    pubBtn.textContent = faq.is_published ? "Unpublish" : "Publish";
    pubBtn.onclick = async () => {
      try {
        await api.updateFaq(faq.faq_id, { is_published: !faq.is_published });
        showSuccess(`FAQ ${faq.is_published ? "unpublished" : "published"}.`);
        await loadAllData();
      } catch (err) {
        handleError(err);
      }
    };

    const delBtn = document.createElement("button");
    delBtn.className = "btn btn-danger btn-sm";
    delBtn.textContent = "Delete";
    delBtn.onclick = () =>
      confirmAction("Delete FAQ", `Delete FAQ "${faq.question}"?`, async () => {
        try {
          await api.deleteFaq(faq.faq_id);
          showSuccess("FAQ deleted.");
          await loadAllData();
        } catch (err) {
          handleError(err);
        }
      });

    row.append(editBtn, pubBtn, delBtn);
    tdActions.appendChild(row);
    tr.append(tdQ, tdA, tdCat, tdStatus, tdActions);
    tbody.appendChild(tr);
  });

  table.appendChild(tbody);
  container.appendChild(table);
}

function openEditFaqModal(faq) {
  const wrap = document.createElement("div");

  const qInput = document.createElement("input");
  qInput.type = "text";
  qInput.value = faq.question;

  const aInput = document.createElement("textarea");
  aInput.value = faq.answer;

  const cInput = document.createElement("input");
  cInput.type = "text";
  cInput.value = faq.category;

  const addField = (labelText, node) => {
    const g = document.createElement("div");
    g.className = "form-group";
    const lbl = document.createElement("label");
    lbl.textContent = labelText;
    g.append(lbl, node);
    wrap.appendChild(g);
  };

  addField("Question", qInput);
  addField("Answer", aInput);
  addField("Category", cInput);

  openModal({
    title: "Edit FAQ",
    bodyNode: wrap,
    actions: [
      { label: "Cancel", onClick: (c) => c() },
      {
        label: "Save Changes",
        className: "btn-primary",
        onClick: async (close) => {
          if (qInput.value.trim().length < 3 || !aInput.value.trim()) {
            showError("Question (min 3 chars) and Answer are required.");
            return;
          }
          try {
            await api.updateFaq(faq.faq_id, {
              question: qInput.value.trim(),
              answer: aInput.value.trim(),
              category: cInput.value.trim() || "general",
            });
            close();
            showSuccess("FAQ updated.");
            await loadAllData();
          } catch (err) {
            handleError(err);
          }
        },
      },
    ],
  });
}

$("faqSearchInput").addEventListener("input", renderFaqs);

$("createFaqForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  clearAlerts();
  const question = $("faqQuestion").value.trim();
  const answer = $("faqAnswer").value.trim();
  if (question.length < 3 || !answer) {
    showError("Please provide a valid question (min 3 characters) and answer.");
    return;
  }

  const tags = $("faqTags")
    .value.split(",")
    .map((t) => t.trim())
    .filter(Boolean);

  const btn = $("createFaqBtn");
  btn.disabled = true;
  try {
    await api.createFaq({
      question,
      answer,
      category: $("faqCategory").value.trim() || "general",
      tags,
      is_published: $("faqPublished").checked,
    });
    $("createFaqForm").reset();
    $("faqCategory").value = "general";
    $("faqPublished").checked = true;
    showSuccess("FAQ created and indexed.");
    await loadAllData();
  } catch (err) {
    handleError(err);
  } finally {
    btn.disabled = false;
  }
});

// Prompt Manager
function getPromptPayload() {
  return {
    identity: $("promptIdentity").value.trim(),
    business_info: $("promptBusiness").value.trim(),
    communication_rules: $("promptRules").value.trim(),
    language_instructions: $("promptLanguage").value.trim(),
    response_tone: $("promptTone").value.trim(),
    safety_instructions: $("promptSafety").value.trim(),
  };
}

async function loadPrompts() {
  const res = await api.getPrompts();
  const p = res.prompts;
  $("promptIdentity").value = p.identity;
  $("promptBusiness").value = p.business_info;
  $("promptRules").value = p.communication_rules;
  $("promptLanguage").value = p.language_instructions;
  $("promptTone").value = p.response_tone;
  $("promptSafety").value = p.safety_instructions;
  $("promptPreviewBox").textContent = res.preview;
}

$("previewPromptBtn").addEventListener("click", async () => {
  clearAlerts();
  try {
    const res = await api.previewPrompts(getPromptPayload());
    $("promptPreviewBox").textContent = res.preview;
  } catch (err) {
    handleError(err);
  }
});

$("promptForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  clearAlerts();
  try {
    const res = await api.updatePrompts(getPromptPayload());
    $("promptPreviewBox").textContent = res.preview;
    showSuccess("System prompts saved.");
  } catch (err) {
    handleError(err);
  }
});

// Conversation Testing
function renderChatHistory(messages) {
  const log = $("chatLog");
  log.innerHTML = "";
  if (!messages.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = "No messages in this session yet.";
    log.appendChild(empty);
    return;
  }

  messages.forEach((msg) => {
    const bubble = document.createElement("div");
    bubble.className = `chat-bubble ${msg.role === "user" ? "user" : "assistant"}`;
    bubble.textContent = msg.content;
    const meta = document.createElement("div");
    meta.className = "chat-meta";
    meta.textContent = `${msg.role} • ${formatDate(msg.timestamp)}`;
    bubble.appendChild(meta);
    log.appendChild(bubble);
  });
  log.scrollTop = log.scrollHeight;
}

function renderSources(grounded, sources) {
  const badge = $("groundedBadge");
  const box = $("retrievedSourcesBox");
  box.innerHTML = "";

  if (!grounded || !sources.length) {
    badge.className = "badge badge-warning";
    badge.textContent = "No matching knowledge";
    box.className = "empty-state";
    box.textContent = "No verified knowledge chunks matched this query (controlled fallback used).";
    return;
  }

  badge.className = "badge badge-success";
  badge.textContent = `Grounded (${sources.length} source${sources.length > 1 ? "s" : ""})`;
  box.className = "";

  sources.forEach((src) => {
    const card = document.createElement("div");
    card.style.padding = "10px";
    card.style.border = "1px solid var(--border)";
    card.style.borderRadius = "8px";
    card.style.marginBottom = "8px";

    const title = document.createElement("div");
    title.style.fontWeight = "600";
    title.textContent = `${src.title} (score: ${src.score})`;

    const excerpt = document.createElement("div");
    excerpt.style.fontSize = "13px";
    excerpt.style.color = "var(--text-muted)";
    excerpt.style.marginTop = "4px";
    excerpt.textContent = src.excerpt;

    card.append(title, excerpt);
    box.appendChild(card);
  });
}

async function loadSessionHistory() {
  const sessionId = $("chatSessionId").value.trim();
  if (!sessionId) return;
  try {
    const res = await api.getSessionHistory(sessionId);
    renderChatHistory(res.messages);
  } catch (err) {
    handleError(err);
  }
}

$("loadHistoryBtn").addEventListener("click", loadSessionHistory);

$("resetSessionBtn").addEventListener("click", () => {
  const sessionId = $("chatSessionId").value.trim();
  if (!sessionId) {
    showError("Session ID is required.");
    return;
  }
  confirmAction(
    "Reset Conversation Session",
    `Clear in-memory history for session "${sessionId}"?`,
    async () => {
      try {
        await api.resetSession(sessionId);
        renderChatHistory([]);
        $("retrievedSourcesBox").className = "empty-state";
        $("retrievedSourcesBox").textContent = "Session reset.";
        $("groundedBadge").className = "badge badge-muted";
        $("groundedBadge").textContent = "Not queried yet";
        showSuccess("Session history cleared.");
      } catch (err) {
        handleError(err);
      }
    }
  );
});

$("chatForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  clearAlerts();
  const sessionId = $("chatSessionId").value.trim();
  const message = $("chatInput").value.trim();
  if (!sessionId || !message) {
    showError("Both Session ID and Message are required.");
    return;
  }

  const btn = $("sendChatBtn");
  btn.disabled = true;
  try {
    const res = await api.sendChat(sessionId, message);
    $("chatInput").value = "";
    renderSources(res.grounded, res.sources || []);
    await loadSessionHistory();
  } catch (err) {
    handleError(err);
  } finally {
    btn.disabled = false;
  }
});

// Quality & Evaluation
async function loadEvaluationData() {
  try {
    const [dsResp, runsResp, unansResp] = await Promise.all([
      api.listDatasets(),
      api.listEvaluationRuns(),
      api.listUnansweredQuestions(),
    ]);

    const dsSelect = $("evalDatasetSelect");
    dsSelect.innerHTML = "";
    (dsResp.datasets || []).forEach((ds) => {
      const opt = document.createElement("option");
      opt.value = ds.dataset_id;
      opt.textContent = `${ds.name} (${ds.test_case_count} cases)`;
      dsSelect.appendChild(opt);
    });

    const runs = runsResp.runs || [];
    const unanswered = unansResp.questions || [];
    const openUnanswered = unanswered.filter((u) => u.status === "open").length;
    $("evalUnansweredCount").textContent = String(openUnanswered);

    if (runs.length) {
      const latest = await api.getEvaluationRun(runs[0].run_id);
      renderEvaluationSummary(latest.run);
      renderFailedCases(latest.run);
    } else {
      $("evalTotalCases").textContent = "0";
      $("evalPassFail").textContent = "0 / 0";
      $("evalAccuracySub").textContent = "Heuristic accuracy: -";
      $("evalRetrievalScore").textContent = "-";
    }

    renderEvaluationRuns(runs);
    renderUnansweredQuestions(unanswered);
  } catch (err) {
    handleError(err);
  }
}

function renderEvaluationSummary(run) {
  const s = run.summary;
  $("evalTotalCases").textContent = String(s.total_cases);
  $("evalPassFail").textContent = `${s.passed_cases} / ${s.failed_cases}`;
  $("evalAccuracySub").textContent = `Heuristic accuracy: ${Math.round(
    s.avg_answer_correctness_heuristic * 100
  )}% | Avg latency: ${s.avg_latency_ms} ms`;
  $("evalRetrievalScore").textContent = `${Math.round(
    s.avg_retrieval_relevance_heuristic * 100
  )}%`;
}

function renderEvaluationRuns(runs) {
  const container = $("evalRunsContainer");
  container.innerHTML = "";
  if (!runs.length) {
    container.className = "empty-state";
    container.textContent = 'No evaluation runs yet. Click "Run Evaluation" to execute the dataset.';
    return;
  }

  container.className = "table-wrap";
  const table = document.createElement("table");
  table.innerHTML =
    "<thead><tr><th>Run ID</th><th>Provider</th><th>Pass Rate</th><th>Heuristic Accuracy</th><th>Avg Latency</th><th>Timestamp</th><th>Action</th></tr></thead>";
  const tbody = document.createElement("tbody");

  runs.slice(0, 8).forEach((run) => {
    const tr = document.createElement("tr");
    const tdId = document.createElement("td");
    tdId.textContent = run.run_id;
    const tdProv = document.createElement("td");
    tdProv.textContent = run.provider;
    const tdRate = document.createElement("td");
    tdRate.textContent = `${run.summary.passed_cases}/${run.summary.total_cases} (${Math.round(
      run.summary.pass_rate * 100
    )}%)`;
    const tdAcc = document.createElement("td");
    tdAcc.textContent = `${Math.round(run.summary.avg_answer_correctness_heuristic * 100)}%`;
    const tdLat = document.createElement("td");
    tdLat.textContent = `${run.summary.avg_latency_ms} ms`;
    const tdTime = document.createElement("td");
    tdTime.textContent = formatDate(run.created_at);
    const tdAct = document.createElement("td");
    const btn = document.createElement("button");
    btn.className = "btn btn-secondary btn-sm";
    btn.textContent = "Inspect";
    btn.onclick = async () => {
      const detail = await api.getEvaluationRun(run.run_id);
      renderEvaluationSummary(detail.run);
      renderFailedCases(detail.run);
    };
    tdAct.appendChild(btn);
    tr.append(tdId, tdProv, tdRate, tdAcc, tdLat, tdTime, tdAct);
    tbody.appendChild(tr);
  });

  table.appendChild(tbody);
  container.appendChild(table);
}

function renderFailedCases(run) {
  const container = $("evalFailedContainer");
  $("evalInspectedRunBadge").textContent = run.run_id;
  container.innerHTML = "";
  const failed = (run.results || []).filter((r) => !r.passed);
  if (!failed.length) {
    container.className = "empty-state";
    container.textContent = "All test cases passed in this run.";
    return;
  }

  container.className = "";
  failed.forEach((item) => {
    const card = document.createElement("div");
    card.style.padding = "10px";
    card.style.border = "1px solid var(--border)";
    card.style.borderRadius = "8px";
    card.style.marginBottom = "8px";

    const title = document.createElement("div");
    title.style.fontWeight = "600";
    title.textContent = `${item.test_id} (${item.category})`;

    const q = document.createElement("div");
    q.style.fontSize = "13px";
    q.textContent = `Q: ${item.user_question}`;

    const reason = document.createElement("div");
    reason.style.fontSize = "12px";
    reason.style.color = "var(--danger)";
    reason.style.marginTop = "4px";
    reason.textContent = `Failure: ${item.failure_reason || "Criteria not met"}`;

    card.append(title, q, reason);
    container.appendChild(card);
  });
}

function renderUnansweredQuestions(questions) {
  const container = $("unansweredContainer");
  container.innerHTML = "";
  if (!questions.length) {
    container.className = "empty-state";
    container.textContent = "No unanswered questions recorded yet.";
    return;
  }

  container.className = "table-wrap";
  const table = document.createElement("table");
  table.innerHTML = "<thead><tr><th>Question</th><th>Status</th><th>Action</th></tr></thead>";
  const tbody = document.createElement("tbody");

  questions.slice(0, 10).forEach((item) => {
    const tr = document.createElement("tr");
    const tdQ = document.createElement("td");
    tdQ.textContent = item.question;
    const tdS = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `badge ${item.status === "converted" ? "badge-success" : "badge-warning"}`;
    badge.textContent = item.status;
    tdS.appendChild(badge);

    const tdAct = document.createElement("td");
    if (item.status === "open") {
      const btn = document.createElement("button");
      btn.className = "btn btn-primary btn-sm";
      btn.textContent = "Convert to FAQ";
      btn.onclick = () => openConvertFaqModal(item);
      tdAct.appendChild(btn);
    } else {
      tdAct.textContent = item.converted_faq_id || "-";
    }

    tr.append(tdQ, tdS, tdAct);
    tbody.appendChild(tr);
  });

  table.appendChild(tbody);
  container.appendChild(table);
}

function openConvertFaqModal(item) {
  const wrap = document.createElement("div");
  const qText = document.createElement("p");
  qText.textContent = `Question: "${item.question}"`;
  const ansInput = document.createElement("textarea");
  ansInput.placeholder = "Enter verified FAQ answer...";
  const catInput = document.createElement("input");
  catInput.type = "text";
  catInput.value = "general";

  wrap.append(qText, ansInput, catInput);
  openModal({
    title: "Convert Unanswered Question to FAQ",
    bodyNode: wrap,
    actions: [
      { label: "Cancel", onClick: (c) => c() },
      {
        label: "Create FAQ",
        className: "btn-primary",
        onClick: async (close) => {
          if (!ansInput.value.trim()) {
            showError("Answer is required.");
            return;
          }
          try {
            await api.convertUnansweredToFaq(item.question_id, {
              answer: ansInput.value.trim(),
              category: catInput.value.trim() || "general",
              tags: [],
              is_published: true,
            });
            close();
            showSuccess("Converted unanswered question to FAQ.");
            await Promise.all([loadEvaluationData(), loadAllData()]);
          } catch (err) {
            handleError(err);
          }
        },
      },
    ],
  });
}

$("runEvalBtn").addEventListener("click", async () => {
  clearAlerts();
  const btn = $("runEvalBtn");
  btn.disabled = true;
  btn.textContent = "Running...";
  try {
    const dsId = $("evalDatasetSelect").value || "default-diya-eval-v1";
    await api.runEvaluation(dsId);
    showSuccess("Evaluation run completed.");
    await loadEvaluationData();
  } catch (err) {
    handleError(err);
  } finally {
    btn.disabled = false;
    btn.textContent = "Run Evaluation";
  }
});

// Initial Load
async function loadAllData() {
  try {
    const [health, status, docsResp, faqsResp] = await Promise.all([
      api.getHealth(),
      api.getDiyaStatus(),
      api.listDocuments(),
      api.listFaqs(),
    ]);
    state.health = health;
    state.status = status;
    state.documents = docsResp.documents || [];
    state.faqs = faqsResp.faqs || [];

    renderOverview();
    renderDocuments();
    renderFaqs();
  } catch (err) {
    handleError(err);
  }
}

$("refreshAllBtn").addEventListener("click", async () => {
  clearAlerts();
  await Promise.all([loadAllData(), loadPrompts(), loadEvaluationData()]);
  showSuccess("Dashboard refreshed.");
});

function showLoginModal(message = "") {
  $("loginBackdrop").classList.add("open");
  const errEl = $("loginError");
  if (message) {
    errEl.textContent = message;
    errEl.classList.add("visible");
  } else {
    errEl.classList.remove("visible");
  }
}

function hideLoginModal() {
  $("loginBackdrop").classList.remove("open");
  $("loginError").classList.remove("visible");
}

function setAuthenticatedUser(user) {
  errorLog.setUser(user);
  callPages.setUser(user);
  const badge = $("userRoleBadge");
  const logoutBtn = $("logoutBtn");
  const navAccounts = $("navAccountsBtn");
  const writeBtnIds = [
    "uploadDocBtn",
    "createFaqBtn",
    "previewPromptBtn",
    "savePromptBtn",
    "sendChatBtn",
    "resetSessionBtn",
    "runEvalBtn",
    "voiceCreateBtn",
    "voiceStartBtn",
    "voiceHangupBtn",
    "voiceSendUtteranceBtn",
    "voiceSilenceBtn",
    "voiceInterruptBtn",
  ];
  if (user) {
    badge.textContent = `${user.username} (${user.role})`;
    badge.style.display = "inline-flex";
    logoutBtn.style.display = "inline-flex";
    navAccounts.style.display = user.role === "owner" ? "flex" : "none";
    const isReadOnly = user.role === "viewer";
    writeBtnIds.forEach((id) => {
      const btn = $(id);
      if (btn) btn.disabled = isReadOnly;
    });
  } else {
    badge.style.display = "none";
    logoutBtn.style.display = "none";
    navAccounts.style.display = "none";
    switchPage("overview");
  }
}

async function loadOwnerAdminData(user) {
  if (!user || user.role !== "owner") return;
  try {
    const [acctResp, logsResp] = await Promise.all([
      api.listAccounts(),
      api.listAuditLogs(),
    ]);
    renderAccounts(acctResp.accounts || []);
    renderAuditLogs(logsResp.logs || []);
  } catch (err) {
    handleError(err);
  }
}

function renderAccounts(accounts) {
  const container = $("accountsContainer");
  container.innerHTML = "";
  if (!accounts.length) {
    container.className = "empty-state";
    container.textContent = "No accounts found.";
    return;
  }
  container.className = "table-wrap";
  const table = document.createElement("table");
  table.innerHTML = "<thead><tr><th>Username</th><th>Email</th><th>Role</th></tr></thead>";
  const tbody = document.createElement("tbody");
  accounts.forEach((a) => {
    const tr = document.createElement("tr");
    const tdU = document.createElement("td");
    tdU.textContent = a.username;
    const tdE = document.createElement("td");
    tdE.textContent = a.email;
    const tdR = document.createElement("td");
    tdR.textContent = a.role;
    tr.append(tdU, tdE, tdR);
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  container.appendChild(table);
}

function renderAuditLogs(logs) {
  const container = $("auditLogsContainer");
  container.innerHTML = "";
  if (!logs.length) {
    container.className = "empty-state";
    container.textContent = "No audit events recorded yet.";
    return;
  }
  container.className = "table-wrap";
  const table = document.createElement("table");
  table.innerHTML = "<thead><tr><th>Actor</th><th>Action</th><th>Resource</th><th>Status</th><th>Time</th></tr></thead>";
  const tbody = document.createElement("tbody");
  logs.slice(0, 20).forEach((l) => {
    const tr = document.createElement("tr");
    const tdA = document.createElement("td");
    tdA.textContent = l.actor_username;
    const tdAct = document.createElement("td");
    tdAct.textContent = l.action;
    const tdRes = document.createElement("td");
    tdRes.textContent = l.resource;
    const tdSt = document.createElement("td");
    tdSt.textContent = l.status;
    const tdT = document.createElement("td");
    tdT.textContent = formatDate(l.created_at);
    tr.append(tdA, tdAct, tdRes, tdSt, tdT);
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  container.appendChild(table);
}

$("createAccountForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  clearAlerts();
  try {
    await api.createAccount({
      username: $("acctUsername").value.trim(),
      email: $("acctEmail").value.trim(),
      password: $("acctPassword").value,
      role: $("acctRole").value,
    });
    $("createAccountForm").reset();
    showSuccess("Local account created.");
    const acctResp = await api.listAccounts();
    renderAccounts(acctResp.accounts || []);
    const logsResp = await api.listAuditLogs();
    renderAuditLogs(logsResp.logs || []);
  } catch (err) {
    handleError(err);
  }
});

$("loginForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const btn = $("loginSubmitBtn");
  btn.disabled = true;
  try {
    const res = await api.login(
      $("loginUsername").value.trim(),
      $("loginPassword").value
    );
    $("loginPassword").value = "";
    hideLoginModal();
    setAuthenticatedUser(res.user);
    await Promise.all([
      loadAllData(),
      loadPrompts(),
      loadSessionHistory(),
      loadEvaluationData(),
      loadOwnerAdminData(res.user),
      loadVoiceSimulations(),
    ]);
    showSuccess(`Signed in as ${res.user.username}.`);
  } catch (err) {
    $("loginError").textContent = err?.message || "Sign in failed.";
    $("loginError").classList.add("visible");
  } finally {
    btn.disabled = false;
  }
});

$("logoutBtn").addEventListener("click", async () => {
  try {
    await api.logout();
  } catch (_) {
    // Ignore errors during logout cleanup
  }
  setAuthenticatedUser(null);
  showLoginModal("You have been signed out.");
});

(async function init() {
  try {
    const me = await api.getMe();
    setAuthenticatedUser(me.account);
    hideLoginModal();
    await Promise.all([
      loadAllData(),
      loadPrompts(),
      loadSessionHistory(),
      loadEvaluationData(),
      loadOwnerAdminData(me.account),
      loadVoiceSimulations(),
    ]);
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) {
      setAuthenticatedUser(null);
      showLoginModal();
    } else {
      handleError(err);
    }
  }
})();

// Voice Simulation (Stage 7F)
let activeVoiceSessionId = null;

function renderVoiceSimulation(sim, events = []) {
  if (!sim) return;
  activeVoiceSessionId = sim.session_id;
  $("voiceActiveSessionId").textContent = sim.session_id;
  $("voiceStateBadge").textContent = sim.state;
  $("voiceMetaSession").textContent = sim.session_id;
  $("voiceMetaDirLang").textContent = `${sim.direction} / ${sim.language}`;
  $("voiceMetaOutcome").textContent = sim.outcome || "-";
  $("voiceMetaCounts").textContent = `${sim.turn_count} / ${sim.interruption_count} / ${sim.silence_count}`;

  const tBox = $("voiceTranscriptContainer");
  tBox.innerHTML = "";
  if (!sim.transcript || !sim.transcript.length) {
    tBox.className = "empty-state";
    tBox.textContent = "No transcript turns yet.";
  } else {
    tBox.className = "";
    sim.transcript.forEach((turn) => {
      const row = document.createElement("div");
      row.style.marginBottom = "8px";
      row.innerHTML = `<strong>${turn.speaker}</strong> [${turn.language}]${turn.interrupted ? " (interrupted)" : ""}: `;
      const span = document.createElement("span");
      span.textContent = turn.text;
      row.appendChild(span);
      tBox.appendChild(row);
    });
  }

  const eBox = $("voiceEventsContainer");
  eBox.innerHTML = "";
  if (!events.length) {
    eBox.className = "empty-state";
    eBox.textContent = "No voice events yet.";
  } else {
    eBox.className = "";
    events.forEach((ev) => {
      const row = document.createElement("div");
      row.style.fontSize = "13px";
      row.style.marginBottom = "4px";
      row.textContent = `${formatDate(ev.timestamp)} — ${ev.event_type}`;
      eBox.appendChild(row);
    });
  }
}

async function refreshVoiceEvents(sessionId) {
  const evResp = await api.getVoiceSimulationEvents(sessionId);
  return evResp.events || [];
}

function renderVoiceSimulationsList(simulations) {
  const box = $("voiceSimulationsList");
  if (!box) return;
  box.innerHTML = "";
  if (!simulations || !simulations.length) {
    box.className = "empty-state";
    box.textContent = "No saved simulations yet.";
    return;
  }
  box.className = "table-wrap";
  const table = document.createElement("table");
  table.innerHTML = "<thead><tr><th>Session</th><th>Direction</th><th>State</th><th>Outcome</th><th>Turns</th><th>Action</th></tr></thead>";
  const tbody = document.createElement("tbody");
  simulations.forEach((s) => {
    const tr = document.createElement("tr");
    const tdId = document.createElement("td");
    tdId.textContent = s.session_id;
    const tdDir = document.createElement("td");
    tdDir.textContent = `${s.direction} (${s.language})`;
    const tdState = document.createElement("td");
    tdState.textContent = s.state;
    const tdOut = document.createElement("td");
    tdOut.textContent = s.outcome || "-";
    const tdTurns = document.createElement("td");
    tdTurns.textContent = String(s.turn_count);
    const tdAct = document.createElement("td");
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-secondary btn-sm";
    btn.textContent = "Open";
    btn.onclick = async () => {
      try {
        const [fullSim, evs] = await Promise.all([
          api.getVoiceSimulation(s.session_id),
          refreshVoiceEvents(s.session_id),
        ]);
        renderVoiceSimulation(fullSim, evs);
      } catch (err) {
        handleError(err);
      }
    };
    tdAct.appendChild(btn);
    tr.append(tdId, tdDir, tdState, tdOut, tdTurns, tdAct);
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  box.appendChild(table);
}

async function loadVoiceSimulations() {
  try {
    const resp = await api.listVoiceSimulations();
    const sims = resp.simulations || [];
    renderVoiceSimulationsList(sims);
    if (!activeVoiceSessionId && sims.length > 0) {
      const latest = sims[0];
      const evs = await refreshVoiceEvents(latest.session_id);
      renderVoiceSimulation(latest, evs);
    }
  } catch (_) {
    // Handled by global auth flow if unauthenticated
  }
}

$("voiceRefreshListBtn")?.addEventListener("click", loadVoiceSimulations);

// Monitoring (Stage 7H)
async function loadMonitoringSummary() {
  try {
    const resp = await api.getMonitoringSummary();
    const m = resp.monitoring;
    if (!m) return;

    const liveLabel = m.live_inference_verified ? "Live Verified" : "Live Inference Not Verified";
    $("monProviderBadge").textContent = `${m.provider_status} (${liveLabel})`;
    $("monApiReqs").textContent = String(m.api.total_requests);
    $("monApiErrRate").textContent = `Error rate: ${(m.api.error_rate * 100).toFixed(1)}% (${m.api.requests_per_minute} rpm)`;
    $("monApiLat").textContent = `${m.api.avg_latency_ms} / ${m.api.p95_latency_ms} ms`;

    const ragTotal = m.rag?.avg_stage_latency_ms?.total_ms ?? 0;
    $("monAiRagLat").textContent = `${m.llm.avg_latency_ms} / ${ragTotal} ms`;
    $("monProviderLabel").textContent = m.llm.is_mock
      ? "AI: Mock Provider | RAG: Local"
      : `AI: ${m.llm.provider} (${liveLabel})`;

    const memVal = m.system.process_memory_mb !== null ? `${m.system.process_memory_mb} MB` : `N/A (${m.system.process_memory_status})`;
    $("monCpuMem").textContent = `${m.system.cpu_percent}% / ${memVal}`;
    $("monDbInfo").textContent = `${m.system.database_backend === "supabase" ? "Supabase" : "SQLite"}: ${m.system.database_ok ? "OK" : "Error"} (${m.system.database_read_latency_ms} ms)`;

    $("monVoiceCreated").textContent = String(m.voice.sessions_created);
    $("monVoiceCompFail").textContent = `${m.voice.sessions_completed} / ${m.voice.sessions_failed}`;
    $("monVoiceIntSil").textContent = `${m.voice.interruption_events} / ${m.voice.silence_events}`;
    $("monVoiceLat").textContent = `${m.voice.avg_conversation_engine_ms} ms (simulated)`;
    if ($("monRecoveryStatus") && m.recovery) {
      const bakText = m.recovery.last_backup_present ? "Backup present" : "No local backup yet";
      $("monRecoveryStatus").textContent = `${bakText} | Mem: ${m.recovery.memory_status}`;
    }

    const alertsBox = $("monitoringAlertsBox");
    alertsBox.innerHTML = "";
    if (!m.alerts || !m.alerts.length) {
      alertsBox.className = "empty-state";
      alertsBox.textContent = "No active alerts.";
    } else {
      alertsBox.className = "";
      m.alerts.forEach((a) => {
        const div = document.createElement("div");
        div.style.marginBottom = "6px";
        div.innerHTML = `<span class="badge badge-danger">${a.severity}</span> `;
        const txt = document.createElement("span");
        txt.textContent = `${a.rule}: ${a.message}`;
        div.appendChild(txt);
        alertsBox.appendChild(div);
      });
    }

    const errBox = $("monitoringErrorsContainer");
    errBox.innerHTML = "";
    if (!m.recent_errors || !m.recent_errors.length) {
      errBox.className = "empty-state";
      errBox.textContent = "No recent safe errors (or restricted for Viewer).";
    } else {
      errBox.className = "table-wrap";
      const tbl = document.createElement("table");
      tbl.innerHTML = "<thead><tr><th>Code</th><th>Path</th><th>Message</th></tr></thead>";
      const tb = document.createElement("tbody");
      m.recent_errors.slice(0, 10).forEach((e) => {
        const tr = document.createElement("tr");
        const tdC = document.createElement("td");
        tdC.textContent = e.error_code;
        const tdP = document.createElement("td");
        tdP.textContent = e.path || "-";
        const tdM = document.createElement("td");
        tdM.textContent = e.message;
        tr.append(tdC, tdP, tdM);
        tb.appendChild(tr);
      });
      tbl.appendChild(tb);
      errBox.appendChild(tbl);
    }
  } catch (err) {
    handleError(err);
  }
}

$("refreshMonitoringBtn")?.addEventListener("click", loadMonitoringSummary);
setInterval(() => {
  if ($("page-monitoring")?.classList.contains("active")) {
    loadMonitoringSummary();
  }
}, 10000);
document.querySelector("button.nav-btn[data-page='monitoring']")?.addEventListener("click", loadMonitoringSummary);

$("voicePresetUtterance").addEventListener("change", (e) => {
  if (e.target.value) {
    $("voiceUtteranceInput").value = e.target.value;
  }
});

$("voiceCreateBtn").addEventListener("click", async () => {
  clearAlerts();
  try {
    const sim = await api.createVoiceSimulation({
      direction: $("voiceDirection").value,
      language: $("voiceLanguage").value,
    });
    const events = await refreshVoiceEvents(sim.session_id);
    renderVoiceSimulation(sim, events);
    showSuccess(`Created voice simulation ${sim.session_id}.`);
  } catch (err) {
    handleError(err);
  }
});

$("voiceStartBtn").addEventListener("click", async () => {
  if (!activeVoiceSessionId) return showError("Create a voice simulation first.");
  clearAlerts();
  try {
    const sim = await api.startVoiceSimulation(
      activeVoiceSessionId,
      $("voiceStartScenario").value
    );
    const events = await refreshVoiceEvents(sim.session_id);
    renderVoiceSimulation(sim, events);
  } catch (err) {
    handleError(err);
  }
});

$("voiceSendUtteranceBtn").addEventListener("click", async () => {
  if (!activeVoiceSessionId) return showError("Create a voice simulation first.");
  const text = $("voiceUtteranceInput").value.trim();
  clearAlerts();
  try {
    const sim = await api.sendVoiceUtterance(activeVoiceSessionId, {
      text,
      language: $("voiceLanguage").value,
    });
    $("voiceUtteranceInput").value = "";
    const events = await refreshVoiceEvents(sim.session_id);
    renderVoiceSimulation(sim, events);
  } catch (err) {
    handleError(err);
  }
});

$("voiceSilenceBtn").addEventListener("click", async () => {
  if (!activeVoiceSessionId) return showError("Create a voice simulation first.");
  clearAlerts();
  try {
    const sim = await api.simulateVoiceSilence(activeVoiceSessionId, "long_silence");
    const events = await refreshVoiceEvents(sim.session_id);
    renderVoiceSimulation(sim, events);
  } catch (err) {
    handleError(err);
  }
});

$("voiceInterruptBtn").addEventListener("click", async () => {
  if (!activeVoiceSessionId) return showError("Create a voice simulation first.");
  clearAlerts();
  try {
    const text = $("voiceUtteranceInput").value.trim() || null;
    const sim = await api.interruptVoiceSimulation(
      activeVoiceSessionId,
      text,
      $("voiceLanguage").value
    );
    $("voiceUtteranceInput").value = "";
    const events = await refreshVoiceEvents(sim.session_id);
    renderVoiceSimulation(sim, events);
  } catch (err) {
    handleError(err);
  }
});

$("voiceHangupBtn").addEventListener("click", async () => {
  if (!activeVoiceSessionId) return showError("Create a voice simulation first.");
  clearAlerts();
  try {
    const sim = await api.hangupVoiceSimulation(activeVoiceSessionId, "user");
    const events = await refreshVoiceEvents(sim.session_id);
    renderVoiceSimulation(sim, events);
  } catch (err) {
    handleError(err);
  }
});
