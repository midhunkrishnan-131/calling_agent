# Stage 7G: Integration Architecture (Beginner-Friendly Guide)

## How the Modules Fit Together
Diya AI 2.0 is organized into clean layers so each part can be tested and upgraded independently:
1. **Admin Dashboard (`frontend/`)**: HTML/CSS/JS UI that talks to FastAPI using HTTP-only session cookies and `X-CSRF-Token`.
2. **API & RBAC (`backend/app/api/routes/`, `backend/app/auth/`)**: Validates inputs with Pydantic, checks who is logged in (`owner`, `admin`, `viewer`), and routes requests to services.
3. **Knowledge Base & RAG (`backend/app/knowledge/`, `KnowledgeService`)**: Extracts text from `.txt`/`.pdf`/`.docx`, splits into chunks, indexes embeddings, searches with hybrid BM25 + embeddings, sanitizes prompt injections, and checks evidence grounding.
4. **Conversation Engine (`backend/app/ai/`)**: Combines system prompts (`PromptManager`), per-session history (`ContextManager`), RAG evidence, and the AI provider (`MockAIProvider` locally; `SarvamChatProvider` when `SARVAM_API_KEY` is configured).
5. **Voice Simulation (`backend/app/voice/`)**: Simulates incoming/outgoing calls, STT/TTS adapters, barge-in interruptions, silence policies, and call outcomes on top of `ConversationEngine`.
6. **SQLite Persistence (`backend/app/repositories/sqlite_db.py`)**: Stores accounts, sessions, audit logs, documents, chunks, FAQs, prompt versions, conversation turns, evaluations, voice simulations, and voice events locally.
