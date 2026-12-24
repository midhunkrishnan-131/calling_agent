# Diya AI 2.0 — Round 2 Production Architecture

## 1. High-Level Topology

```text
+--------------------+        HTTPS + JWT        +--------------------------------+
|  Reach Us OS UI    | ------------------------> |  FastAPI Intelligence Backend  |
|  (Admin & Ops)     |                           |  (Auth, RAG, Prompts, Eval)    |
+--------------------+                           +---------------+----------------+
                                                                 |
         +-------------------------------------------------------+-------------------------------------------------------+
         |                                                       |                                                       |
         v                                                       v                                                       v
+---------------------------+                    +-------------------------------+                    +-----------------------------------+
|  Supabase PostgreSQL      |                    |  Sarvam AI Voice Agent        |                    |  Observability & Audit Store      |
|  - Existing tables (intact)|                   |  (Samvaad STT / LLM / TTS)    |                    |  - Structured logs, latency,      |
|  - Existing RLS & RPCs    |                    |  - on_start / run / on_end    |                    |    call outcomes, audit trail     |
|  - pgvector (approved     |                    +---------------+---------------+                    +-----------------------------------+
|    additive tables only)  |                                    ^
+---------------------------+                                    | SIP / Media
                                                 +---------------+---------------+
                                                 |  Vobiz Telephony              |
                                                 |  (DID, SIP Trunk, Call Route) |
                                                 +---------------+---------------+
                                                                 ^
                                                                 | PSTN
                                                          [ Customer ]
```

## 2. Responsibility Boundaries

| Layer | Owner | Responsibilities |
| --- | --- | --- |
| **Vobiz Telephony** | Vobiz (existing) | PSTN/SIP trunking, DID routing, carrier media transport, call initiation/termination at telephony layer. |
| **Sarvam AI (Samvaad)** | Sarvam AI | Real-time ASR/TTS, conversational turn-taking, invoking `on_start`, mid-call `run` tool webhooks, and `on_end` webhooks. |
| **Diya Python Backend** | FastAPI (`backend/`) | Admin auth & RBAC, `PromptManager`, `KnowledgeRetriever` (hybrid RAG), `EvaluationRunner`, unanswered question tracking, `SarvamConversationAdapter`. |
| **Supabase** | PostgreSQL + Edge Functions | Existing production records, RLS policies, RPCs, auth provider, and (after explicit schema approval) additive `pgvector` knowledge/evaluation storage. |
| **Reach Us OS / Admin UI** | Frontend | Admin control centre for Knowledge, FAQs, Prompts, Conversation Testing, and Quality Monitoring (authenticating via JWT). |
