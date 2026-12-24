# Stage 7I: Reliability Architecture

## 1. Overview
Stage 7I validates sustained local stability, Windows resource monitoring accuracy, SQLite recovery, timestamped backup/restore, failure injection, and capacity limits on top of Stages 1–7H.

## 2. Queue & Background Task Assessment (Workstream F)
- **Synchronous / Request-Scoped Async:** All HTTP endpoints (`auth`, `knowledge`, `diya/chat`, `evaluation`, `monitoring`) execute within the request lifecycle and commit directly to SQLite.
- **In-Process Background Task:** Only `VoiceConversationEngine.handle_utterance()` spawns a per-turn `asyncio.create_task` for cancellable simulated playback (`InterruptionManager`). Interrupted tasks are cancelled cleanly; they are not persisted as a durable job queue across server restarts.
- **No Message Broker Introduced:** In-process execution is sufficient for single-worker local mode; future multi-worker/background ingestion would require a dedicated durable queue.
