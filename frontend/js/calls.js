/**
 * "Calls" and "Interested Leads" pages.
 *
 * Names, numbers and transcripts come from callers, so everything is written
 * with textContent and never interpreted as HTML.
 */

const $ = (id) => document.getElementById(id);

const LEAD_LABELS = {
  "": "Not marked",
  interested: "Interested",
  follow_up: "Follow up",
  converted: "Joined",
  not_interested: "Not interested",
};
const LEAD_BADGES = {
  interested: "badge-success",
  follow_up: "badge-warning",
  converted: "badge-primary",
};

function el(tag, text = "", className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function button(label, onClick, className = "btn-secondary") {
  const node = el("button", label, `btn btn-sm ${className}`);
  node.type = "button";
  node.addEventListener("click", onClick);
  return node;
}

const when = (iso) => (iso ? new Date(iso).toLocaleString() : "-");
const length = (s) => (s ? `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}` : "-");
const badge = (status) => el("span", LEAD_LABELS[status], `badge ${LEAD_BADGES[status] || "badge-muted"}`);

function phoneLink(phone) {
  if (!phone) return el("span", "-");
  const link = el("a", phone);
  link.href = `tel:${phone.replace(/[^\d+]/g, "")}`;
  return link;
}

function table(headings, rows, emptyText) {
  if (!rows.length) return el("div", emptyText, "empty-state");
  const wrap = el("div", "", "table-wrap");
  const node = el("table");
  const head = node.createTHead().insertRow();
  headings.forEach((heading) => head.appendChild(el("th", heading)));
  const body = node.createTBody();
  rows.forEach((cells) => {
    const row = body.insertRow();
    cells.forEach((content) => {
      const cell = row.insertCell();
      cell.append(content);
    });
  });
  wrap.appendChild(node);
  return wrap;
}

export function createCalls(api, { openModal, showSuccess, handleError }) {
  let calls = [];
  let user = null;

  const allowed = () => user && (user.role === "owner" || user.role === "admin");

  async function refreshSetup() {
    const setup = await api.getCallSetup();
    const canCall = !setup.calling_missing.length;
    const canSync = !setup.sync_missing.length;
    $("dialBtn").disabled = !canCall;
    $("syncCallsBtn").disabled = !canSync;
    $("callingBadge").textContent = canCall ? "Ready" : "Not set up";
    $("callingBadge").className = `badge ${canCall ? "badge-success" : "badge-warning"}`;
    let help = canCall
      ? "Diya calls within your Sarvam campaign hours. The recording appears below after the call ends."
      : `To switch this on, add to backend/.env and restart: ${setup.calling_missing.join(", ")}`;
    if (setup.last_sync_error) help += ` Last fetch failed: ${setup.last_sync_error}`;
    $("callSetupHelp").textContent = help;
  }

  async function refresh() {
    if (!allowed()) return;
    try {
      await refreshSetup();
      calls = (await api.listCalls()).calls;
      render();
    } catch (err) {
      handleError(err);
    }
  }

  function leads() {
    return calls.filter((c) => ["interested", "follow_up", "converted"].includes(c.lead_status));
  }

  function render() {
    const query = $("callSearch").value.trim().toLowerCase();
    const shown = calls.filter((c) => `${c.contact_name} ${c.phone}`.toLowerCase().includes(query));
    $("callsContainer").replaceChildren(
      table(
        ["Date", "Name", "Phone", "Length", "Recording", "Lead", "Actions"],
        shown.map((c) => [
          when(c.started_at),
          c.contact_name || "-",
          phoneLink(c.phone),
          length(c.duration_seconds),
          c.has_recording || c.recording_url ? "Yes" : "No",
          badge(c.lead_status),
          button("Open", () => open(c)),
        ]),
        query ? "No calls match your search." : "No calls yet. Calls appear here when Diya finishes one, or add one above."
      )
    );
    $("leadsContainer").replaceChildren(
      table(
        ["Name", "Phone", "Status", "What they said", "Last call", "Actions"],
        leads().map((c) => [
          c.contact_name || "-",
          phoneLink(c.phone),
          badge(c.lead_status),
          c.lead_reason || c.notes || "-",
          when(c.started_at),
          button("Open", () => open(c)),
        ]),
        "No interested people yet."
      )
    );
    const count = leads().length;
    $("leadNavCount").textContent = String(count);
    $("leadNavCount").style.display = count ? "inline-block" : "none";
    $("exportLeadsBtn").disabled = !count;
  }

  function open(call) {
    const body = el("div", "", "call-detail");
    body.append(el("p", `${call.phone || "No number"}  |  ${when(call.started_at)}  |  ${length(call.duration_seconds)}`, "stat-sub"));

    if (call.has_recording || call.recording_url) {
      const player = el("audio");
      player.controls = true;
      player.preload = "metadata";
      player.src = call.has_recording ? `/api/v1/calls/${call.call_id}/recording` : call.recording_url;
      body.append(player);
    } else {
      body.append(el("div", "No recording was received for this call.", "empty-state"));
    }

    if (call.transcript.length) {
      const log = el("div", "", "chat-log");
      call.transcript.forEach((turn) => {
        const fromCaller = ["user", "caller", "customer", "human"].includes(turn.role.toLowerCase());
        const bubble = el("div", turn.content, `chat-bubble ${fromCaller ? "user" : "assistant"}`);
        bubble.append(el("div", fromCaller ? "Caller" : "Diya", "chat-meta"));
        log.append(bubble);
      });
      body.append(log);
    }

    const field = (label, control) => {
      const group = el("div", "", "form-group");
      const caption = el("label", label);
      caption.htmlFor = control.id;
      group.append(caption, control);
      body.append(group);
      return control;
    };
    const name = field("Name", Object.assign(el("input"), { type: "text", id: "editCallName", value: call.contact_name }));
    const status = el("select");
    status.id = "editCallStatus";
    Object.entries(LEAD_LABELS).forEach(([value, label]) => status.add(new Option(label, value)));
    status.value = call.lead_status;
    field("Lead status", status);
    if (call.lead_set_by === "diya") {
      body.append(el("p", `Suggested by Diya from: "${call.lead_reason}". Please check it.`, "stat-sub"));
    }
    const notes = field("Notes", Object.assign(el("textarea"), { id: "editCallNotes", value: call.notes }));

    const actions = [
      { label: "Close", onClick: (close) => close() },
      {
        label: "Save",
        className: "btn-primary",
        onClick: async (close) => {
          try {
            await api.updateCall(call.call_id, {
              contact_name: name.value,
              lead_status: status.value,
              notes: notes.value,
            });
            close();
            showSuccess("Call updated.");
            await refresh();
          } catch (err) {
            handleError(err);
          }
        },
      },
    ];
    if (user.role === "owner") {
      actions.unshift({
        label: "Delete",
        className: "btn-danger",
        onClick: async (close) => {
          if (!window.confirm("Delete this call and its recording? This cannot be undone.")) return;
          try {
            await api.deleteCall(call.call_id);
            close();
            showSuccess("Call deleted.");
            await refresh();
          } catch (err) {
            handleError(err);
          }
        },
      });
    }
    openModal({ title: call.contact_name || call.phone || "Call", bodyNode: body, actions });
  }

  function exportLeads() {
    // A leading = + - @ would run as a formula in a spreadsheet, so it is quoted off.
    const safe = (value) => {
      const text = String(value ?? "");
      return `"${(/^[=+\-@\t\r]/.test(text) ? `'${text}` : text).replaceAll('"', '""')}"`;
    };
    const rows = [["Name", "Phone", "Status", "What they said", "Notes", "Last call"]].concat(
      leads().map((c) => [c.contact_name, c.phone, LEAD_LABELS[c.lead_status], c.lead_reason, c.notes, when(c.started_at)])
    );
    // The byte-order mark makes Excel read Malayalam correctly.
    const blob = new Blob(["\ufeff" + rows.map((r) => r.map(safe).join(",")).join("\r\n")], { type: "text/csv" });
    const link = el("a");
    link.href = URL.createObjectURL(blob);
    link.download = "diya-interested-leads.csv";
    link.click();
    URL.revokeObjectURL(link.href);
  }

  $("dialForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const phone = $("dialPhone").value.trim();
    if (!window.confirm(`Diya will place a real call to ${phone}. Continue?`)) return;
    $("dialBtn").disabled = true;
    try {
      const result = await api.dialCall(phone, $("dialName").value.trim());
      event.target.reset();
      showSuccess(result.message);
    } catch (err) {
      handleError(err);
    } finally {
      $("dialBtn").disabled = false;
    }
  });
  $("syncCallsBtn").addEventListener("click", async () => {
    $("syncCallsBtn").disabled = true;
    try {
      const result = await api.syncCalls();
      showSuccess(`Fetched ${result.calls} new calls and ${result.recordings} recordings.`);
    } catch (err) {
      handleError(err);
    }
    await refresh();
  });
  // New recordings arrive in the background; show them while the page is open.
  setInterval(() => {
    const open = $("page-calls").classList.contains("active") || $("page-leads").classList.contains("active");
    if (open && !$("modalBackdrop").classList.contains("open")) refresh();
  }, 30000);
  $("callSearch").addEventListener("input", render);
  $("exportLeadsBtn").addEventListener("click", exportLeads);
  $("addCallForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.target;
    const submit = form.querySelector("button[type=submit]");
    submit.disabled = true;
    try {
      await api.addCall(new FormData(form));
      form.reset();
      showSuccess("Call added.");
      await refresh();
    } catch (err) {
      handleError(err);
    } finally {
      submit.disabled = false;
    }
  });
  document.querySelectorAll(".nav-btn[data-page='calls'], .nav-btn[data-page='leads']").forEach((nav) => {
    nav.addEventListener("click", refresh);
  });
  $("refreshAllBtn").addEventListener("click", refresh);

  return {
    setUser(next) {
      user = next;
      $("navCallsGroup").style.display = allowed() ? "block" : "none";
      $("navCallsBtn").style.display = $("navLeadsBtn").style.display = allowed() ? "flex" : "none";
      if (allowed()) refresh();
      else calls = [];
    },
  };
}
