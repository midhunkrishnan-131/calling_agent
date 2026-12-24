# Diya AI 2.0 — Sarvam AI Capability Matrix (Phase 2)

Capabilities verified against official Sarvam AI Voice Agents (Samvaad) documentation (`docs.sarvam.ai`).

| Capability | Status | Notes |
| --- | --- | --- |
| Agent creation & Canvas instructions | **Verified** | Configured in Sarvam Canvas `Instructions` tab with variable chips (`{var}`). |
| Per-call dynamic variables | **Verified** | System variables (`@current_date`, `@language_name`) + custom Agent Input/Output variables. |
| `on_start` lifecycle webhook | **Verified** | Fires at call start (no LLM in loop) to inject external data into agent variables. |
| Mid-call API tool (`run` webhook) | **Verified** | LLM-callable HTTP webhook; response is fed back into conversation context for the agent to speak. |
| `on_end` post-call webhook | **Verified** | Posts `attempt_id`/`interaction_id`, `status`, `duration`, `final_agent_variables`, `interaction_transcript`. |
| Webhook HMAC-SHA256 verification | **Verified** | Deliveries support HMAC-SHA256 signature headers + custom auth headers. |
| Transcript API retrieval | **Verified** | `GET /v1/organizations/{org_id}/workspaces/{workspace_id}/apps/{app_id}/interactions/{interaction_id}/transcript`. |
| Session identifiers | **Verified** | `interaction_id` / `attempt_id` for voice calls; `x-session-affinity` for Chat Completion APIs. |
| Mid-call full system prompt replacement | **Not documented** | Dynamic knowledge is injected via `on_start` variables and `run` mid-call API tools instead. |
| Live account workspace IDs & Vobiz trunking | **Requires account-level verification** | Not present in local workspace; requires access to live Sarvam & Vobiz accounts. |
