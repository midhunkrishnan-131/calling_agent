/**
 * Diya AI 2.0 Frontend API Service Layer
 * All HTTP communication with the FastAPI backend lives here.
 */

const DEFAULT_BASE_URL = window.location.origin.startsWith("http")
  ? window.location.origin
  : "http://127.0.0.1:8012";

export class ApiError extends Error {
  constructor(message, status = 0, code = "API_ERROR", details = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export class DiyaApiClient {
  constructor(baseUrl = DEFAULT_BASE_URL) {
    this.baseUrl = baseUrl.replace(/\/+$/, "");
  }

  _getCookie(name) {
    const prefix = `${name}=`;
    const parts = document.cookie ? document.cookie.split(";") : [];
    for (const part of parts) {
      const trimmed = part.trim();
      if (trimmed.startsWith(prefix)) {
        return decodeURIComponent(trimmed.slice(prefix.length));
      }
    }
    return "";
  }

  async _request(path, options = {}) {
    const url = `${this.baseUrl}${path}`;
    const method = (options.method || "GET").toUpperCase();
    const headers = new Headers(options.headers || {});
    if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
      const csrf = this._getCookie("diya_csrf");
      if (csrf) {
        headers.set("X-CSRF-Token", csrf);
      }
    }
    let response;
    try {
      response = await fetch(url, {
        ...options,
        headers,
        credentials: "include",
      });
    } catch (networkErr) {
      // Not for the error-report call itself, which would loop.
      if (path !== "/api/v1/monitoring/client-errors") {
        this.onNetworkError?.(method, path.split("?")[0], networkErr);
      }
      throw new ApiError(
        "Unable to reach the Diya backend. Verify the server is running.",
        0,
        "NETWORK_ERROR"
      );
    }

    let data = null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      data = await response.json();
    }

    if (!response.ok) {
      const errObj = data && data.error ? data.error : {};
      throw new ApiError(
        errObj.message || `Request failed with status ${response.status}`,
        response.status,
        errObj.code || `HTTP_${response.status}`,
        errObj.details || null
      );
    }

    return data;
  }

  // Auth
  login(username, password) {
    return this._request("/api/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
  }

  logout() {
    return this._request("/api/v1/auth/logout", { method: "POST" });
  }

  getMe() {
    return this._request("/api/v1/auth/me");
  }

  listAccounts() {
    return this._request("/api/v1/auth/accounts");
  }

  createAccount(payload) {
    return this._request("/api/v1/auth/accounts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  listAuditLogs() {
    return this._request("/api/v1/auth/audit-logs");
  }

  // Health & Status
  getHealth() {
    return this._request("/health");
  }

  getDiyaStatus() {
    return this._request("/api/v1/diya/status");
  }

  getReadiness() {
    return this._request("/ready");
  }

  // Knowledge Documents
  listDocuments() {
    return this._request("/api/v1/knowledge/documents");
  }

  getDocument(documentId) {
    return this._request(`/api/v1/knowledge/documents/${encodeURIComponent(documentId)}`);
  }

  uploadDocument(formData) {
    return this._request("/api/v1/knowledge/documents", {
      method: "POST",
      body: formData,
    });
  }

  toggleDocumentPublish(documentId, isPublished) {
    return this._request(
      `/api/v1/knowledge/documents/${encodeURIComponent(documentId)}/publish`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ is_published: Boolean(isPublished) }),
      }
    );
  }

  deleteDocument(documentId) {
    return this._request(
      `/api/v1/knowledge/documents/${encodeURIComponent(documentId)}`,
      { method: "DELETE" }
    );
  }

  searchKnowledge(payload) {
    return this._request("/api/v1/knowledge/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  // FAQs
  listFaqs() {
    return this._request("/api/v1/knowledge/faqs");
  }

  createFaq(payload) {
    return this._request("/api/v1/knowledge/faqs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  updateFaq(faqId, payload) {
    return this._request(`/api/v1/knowledge/faqs/${encodeURIComponent(faqId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  deleteFaq(faqId) {
    return this._request(`/api/v1/knowledge/faqs/${encodeURIComponent(faqId)}`, {
      method: "DELETE",
    });
  }

  // Prompts
  getPrompts() {
    return this._request("/api/v1/diya/prompts");
  }

  updatePrompts(payload) {
    return this._request("/api/v1/diya/prompts", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  previewPrompts(payload) {
    return this._request("/api/v1/diya/prompts/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  // Conversation Testing
  sendChat(sessionId, message) {
    return this._request("/api/v1/diya/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId, message }),
    });
  }

  getSessionHistory(sessionId) {
    return this._request(`/api/v1/diya/sessions/${encodeURIComponent(sessionId)}`);
  }

  resetSession(sessionId) {
    return this._request(`/api/v1/diya/sessions/${encodeURIComponent(sessionId)}`, {
      method: "DELETE",
    });
  }

  // Evaluation & Quality Monitoring
  listDatasets() {
    return this._request("/api/v1/evaluation/datasets");
  }

  runEvaluation(datasetId = "default-diya-eval-v1") {
    return this._request("/api/v1/evaluation/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dataset_id: datasetId }),
    });
  }

  listEvaluationRuns() {
    return this._request("/api/v1/evaluation/runs");
  }

  getEvaluationRun(runId) {
    return this._request(`/api/v1/evaluation/runs/${encodeURIComponent(runId)}`);
  }

  compareEvaluationRuns(baselineRunId, candidateRunId) {
    return this._request("/api/v1/evaluation/runs/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        baseline_run_id: baselineRunId,
        candidate_run_id: candidateRunId,
      }),
    });
  }

  listUnansweredQuestions() {
    return this._request("/api/v1/evaluation/unanswered");
  }

  convertUnansweredToFaq(questionId, payload) {
    return this._request(
      `/api/v1/evaluation/unanswered/${encodeURIComponent(questionId)}/convert-to-faq`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    );
  }

  // Voice Simulation (Stage 7F)
  createVoiceSimulation(payload) {
    return this._request("/api/v1/voice/simulations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  startVoiceSimulation(sessionId, scenario = "answered") {
    return this._request(`/api/v1/voice/simulations/${encodeURIComponent(sessionId)}/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario }),
    });
  }

  sendVoiceUtterance(sessionId, payload) {
    return this._request(`/api/v1/voice/simulations/${encodeURIComponent(sessionId)}/utterances`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  interruptVoiceSimulation(sessionId, newUtterance = null, language = null) {
    return this._request(`/api/v1/voice/simulations/${encodeURIComponent(sessionId)}/interrupt`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ new_utterance: newUtterance, language }),
    });
  }

  simulateVoiceSilence(sessionId, silenceType = "long_silence") {
    return this._request(`/api/v1/voice/simulations/${encodeURIComponent(sessionId)}/silence`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ silence_type: silenceType }),
    });
  }

  hangupVoiceSimulation(sessionId, actor = "user") {
    return this._request(`/api/v1/voice/simulations/${encodeURIComponent(sessionId)}/hangup`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ actor }),
    });
  }

  getVoiceSimulationEvents(sessionId) {
    return this._request(`/api/v1/voice/simulations/${encodeURIComponent(sessionId)}/events`);
  }

  listVoiceSimulations() {
    return this._request("/api/v1/voice/simulations");
  }

  getVoiceSimulation(sessionId) {
    return this._request(`/api/v1/voice/simulations/${encodeURIComponent(sessionId)}`);
  }

  // Calls and leads
  getCallSetup() {
    return this._request("/api/v1/calls/setup");
  }

  syncCalls() {
    return this._request("/api/v1/calls/sync", { method: "POST" });
  }

  dialCall(phone, contactName) {
    return this._request("/api/v1/calls/dial", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ phone, contact_name: contactName }),
    });
  }

  listCalls() {
    return this._request("/api/v1/calls");
  }

  addCall(formData) {
    return this._request("/api/v1/calls", { method: "POST", body: formData });
  }

  updateCall(callId, changes) {
    return this._request(`/api/v1/calls/${encodeURIComponent(callId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(changes),
    });
  }

  deleteCall(callId) {
    return this._request(`/api/v1/calls/${encodeURIComponent(callId)}`, { method: "DELETE" });
  }

  // Error logs
  getErrorLogs(limit = 500) {
    return this._request(`/api/v1/monitoring/errors?limit=${limit}`);
  }

  clearErrorLogs() {
    return this._request("/api/v1/monitoring/errors", { method: "DELETE" });
  }

  reportClientError(payload) {
    return this._request("/api/v1/monitoring/client-errors", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  }

  // Monitoring (Stage 7H)
  getMonitoringSummary() {
    return this._request("/api/v1/monitoring/summary");
  }
}
