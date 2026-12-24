/**
 * "Error Logs" page: shows backend, request and browser errors, and reports
 * errors that happen in this browser to the backend.
 *
 * All values are written with textContent: error messages can contain text
 * supplied by outside callers and must never be interpreted as HTML.
 */

const PENDING_KEY = "diyaPendingErrors";
const SEEN_KEY = "diyaErrorsSeenAt";
const MAX_PENDING = 50;
const REFRESH_MS = 5000;

const $ = (id) => document.getElementById(id);

function readPending() {
  try {
    return JSON.parse(localStorage.getItem(PENDING_KEY)) || [];
  } catch {
    return [];
  }
}

function writePending(items) {
  try {
    localStorage.setItem(PENDING_KEY, JSON.stringify(items.slice(-MAX_PENDING)));
  } catch {
    // Storage full or blocked: reporting is best effort.
  }
}

function cell(text, className) {
  const td = document.createElement("td");
  td.textContent = text;
  if (className) td.className = className;
  return td;
}

export function createErrorLog(api) {
  let user = null;
  let entries = [];
  let flushing = false;
  let lastReport = { key: "", at: 0 };
  const openRows = new Set();

  const canView = () => user && (user.role === "owner" || user.role === "admin");
  const isOpen = () => $("page-errors").classList.contains("active");

  /** Queue a browser-side error; it is sent as soon as the backend accepts it. */
  function report(code, message, detail = "") {
    const key = `${code}|${message}`;
    const now = Date.now();
    // The same error firing repeatedly is recorded once per 10 seconds.
    if (key === lastReport.key && now - lastReport.at < 10000) return;
    lastReport = { key, at: now };

    const pending = readPending();
    pending.push({
      code: String(code).slice(0, 100),
      message: String(message || "Unknown error").slice(0, 1000),
      detail: String(detail || "").slice(0, 6000),
      page: document.querySelector(".page.active")?.id || "",
      occurred_at: new Date(now).toISOString(),
    });
    writePending(pending);
    flush();
    if (isOpen()) render();
  }

  async function flush() {
    if (flushing || !user) return;
    flushing = true;
    try {
      let pending = readPending();
      while (pending.length) {
        await api.reportClientError(pending[0]);
        pending = readPending().slice(1);
        writePending(pending);
      }
    } catch {
      // Backend unreachable or session ended: keep the queue for later.
    } finally {
      flushing = false;
    }
  }

  function updateNavCount() {
    const seen = localStorage.getItem(SEEN_KEY) || "";
    const unread = entries.filter((e) => e.timestamp > seen).length;
    const badge = $("errorNavCount");
    badge.textContent = unread > 99 ? "99+" : String(unread);
    badge.style.display = unread && !isOpen() ? "inline-block" : "none";
  }

  function markSeen() {
    if (entries.length) localStorage.setItem(SEEN_KEY, entries[0].timestamp);
    updateNavCount();
  }

  function filtered() {
    const level = $("errorLevelFilter").value;
    const source = $("errorSourceFilter").value;
    const needle = $("errorSearch").value.trim().toLowerCase();
    // Errors that have not reached the backend yet (e.g. it is down).
    const unsent = readPending()
      .map((p, i) => ({
        id: `pending-${i}-${p.occurred_at}`,
        timestamp: p.occurred_at,
        level: "error",
        source: "browser",
        code: p.code,
        message: `${p.message} (not yet saved to the server)`,
        path: p.page,
        detail: p.detail,
      }))
      .reverse();
    return [...unsent, ...entries].filter(
      (e) =>
        (!level || e.level === level) &&
        (!source || e.source === source) &&
        (!needle ||
          [e.code, e.message, e.path, e.detail, e.request_id]
            .join(" ")
            .toLowerCase()
            .includes(needle))
    );
  }

  function detailText(e) {
    return [
      `Time: ${new Date(e.timestamp).toLocaleString()}`,
      `Source: ${e.source}`,
      `Code: ${e.code || "-"}`,
      e.status ? `Status: ${e.status}` : "",
      e.path ? `Where: ${e.method || ""} ${e.path}` : "",
      e.request_id ? `Request ID: ${e.request_id}` : "",
      e.user ? `User: ${e.user}` : "",
      `Message: ${e.message}`,
      e.detail ? `\n${e.detail}` : "",
    ]
      .filter(Boolean)
      .join("\n");
  }

  function render() {
    const box = $("errorLogBox");
    const rows = filtered();
    $("errorLogSummary").textContent = `${rows.length} shown, ${entries.length} stored`;
    box.innerHTML = "";
    if (!rows.length) {
      box.className = "empty-state";
      box.textContent = "No errors recorded.";
      return;
    }
    box.className = "table-wrap";
    const table = document.createElement("table");
    const head = document.createElement("tr");
    ["Time", "Level", "Source", "Code", "Where", "Message"].forEach((title) => {
      const th = document.createElement("th");
      th.textContent = title;
      head.appendChild(th);
    });
    const thead = document.createElement("thead");
    thead.appendChild(head);
    const body = document.createElement("tbody");

    rows.forEach((e) => {
      const tr = document.createElement("tr");
      tr.className = "error-row";
      tr.tabIndex = 0;
      const badge = document.createElement("span");
      badge.className = `badge ${e.level === "error" ? "badge-danger" : "badge-warning"}`;
      badge.textContent = e.level;
      const levelCell = document.createElement("td");
      levelCell.appendChild(badge);
      tr.append(
        cell(new Date(e.timestamp).toLocaleString()),
        levelCell,
        cell(e.source),
        cell(e.status ? `${e.code} (${e.status})` : e.code || "-"),
        cell(`${e.method || ""} ${e.path || "-"}`.trim(), "error-wrap"),
        cell(e.message, "error-wrap")
      );

      const detailRow = document.createElement("tr");
      const detailCell = document.createElement("td");
      detailCell.colSpan = 6;
      const pre = document.createElement("pre");
      pre.className = "error-detail";
      pre.textContent = detailText(e);
      detailCell.appendChild(pre);
      detailRow.appendChild(detailCell);
      detailRow.hidden = !openRows.has(e.id);

      const toggle = () => {
        detailRow.hidden = !detailRow.hidden;
        if (detailRow.hidden) openRows.delete(e.id);
        else openRows.add(e.id);
      };
      tr.addEventListener("click", toggle);
      tr.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter") toggle();
      });
      body.append(tr, detailRow);
    });
    table.append(thead, body);
    box.appendChild(table);
  }

  async function load() {
    await flush();
    if (!canView()) return;
    try {
      const resp = await api.getErrorLogs();
      entries = resp.errors || [];
      $("errorLogStatus").textContent = `Updated ${new Date().toLocaleTimeString()}`;
    } catch (err) {
      $("errorLogStatus").textContent = `Could not load errors: ${err.message}`;
    }
    if (isOpen()) {
      render();
      markSeen();
    } else {
      updateNavCount();
    }
  }

  function setUser(nextUser) {
    user = nextUser;
    $("navErrorsBtn").style.display = canView() ? "flex" : "none";
    $("clearErrorsBtn").style.display = user?.role === "owner" ? "inline-flex" : "none";
    if (!user) entries = [];
    load();
  }

  // Capture anything the page itself fails on.
  window.addEventListener("error", (ev) => {
    report("JS_ERROR", ev.message, ev.error?.stack || `${ev.filename}:${ev.lineno}`);
  });
  window.addEventListener("unhandledrejection", (ev) => {
    const reason = ev.reason;
    report("UNHANDLED_PROMISE", reason?.message || String(reason), reason?.stack || "");
  });
  api.onNetworkError = (method, path, cause) => {
    report("NETWORK_ERROR", `${method} ${path}: backend unreachable`, cause?.message || "");
  };

  $("navErrorsBtn").addEventListener("click", () => {
    render();
    load();
  });
  $("refreshErrorsBtn").addEventListener("click", load);
  ["errorLevelFilter", "errorSourceFilter"].forEach((id) =>
    $(id).addEventListener("change", render)
  );
  $("errorSearch").addEventListener("input", render);

  $("downloadErrorsBtn").addEventListener("click", () => {
    const blob = new Blob([JSON.stringify(filtered(), null, 2)], { type: "application/json" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `diya-errors-${new Date().toISOString().slice(0, 10)}.json`;
    link.click();
    URL.revokeObjectURL(link.href);
  });

  $("clearErrorsBtn").addEventListener("click", async () => {
    if (!window.confirm("Delete all recorded errors? This cannot be undone.")) return;
    try {
      await api.clearErrorLogs();
      writePending([]);
      openRows.clear();
      await load();
    } catch (err) {
      $("errorLogStatus").textContent = `Could not clear errors: ${err.message}`;
    }
  });

  setInterval(() => {
    // The Refresh button still works when auto refresh is off.
    if ($("errorAutoRefresh").checked) load();
  }, REFRESH_MS);

  return { report, setUser };
}
