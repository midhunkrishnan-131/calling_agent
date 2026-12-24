# Stage 7D: Language Quality Report

## 1. Scope & Test Method

- **Mock Validation:** Executed via `test_stage7d_multilingual_english_malayalam_manglish` in `backend/tests/test_stage7d_llm_qa.py` using `httpx.MockTransport` wired to `SarvamChatProvider` through `/api/v1/diya/chat`.
- **Real Model Inference:** **BLOCKED / NOT TESTED** (`SARVAM_API_KEY` unavailable). Live multilingual fluency, Malayalam morphology, and Manglish code-switching quality cannot be scored until a real `SARVAM_API_KEY` is provided.

## 2. Controlled Multilingual Test Cases (Mock Transport)

| Case | Language / Register | Input Sample | Mock Validation Result |
| --- | --- | --- | --- |
| Formal English | English | Grounded support query via `/api/v1/diya/chat` | **PASS** (UTF-8 payload preserved, grounded response returned) |
| Malayalam script | Malayalam | `നിങ്ങളുടെ സഹായം എപ്പോൾ ലഭിക്കും? മലയാളം` | **PASS** (UTF-8 Malayalam characters preserved end-to-end across FastAPI, ContextManager, and `SarvamChatProvider`) |
| Manglish (code-switched) | Malayalam-English | `Ningalude support hours enthaanu?` | **PASS** (Code-switched query routed, retrieved context attached, response returned cleanly) |

## 3. Observations

- End-to-end UTF-8 handling in FastAPI schemas, SQLite persistence, RAG retrieval, and `SarvamChatProvider` preserves Malayalam Unicode and Manglish queries without encoding corruption.
- Live answer correctness, tone, and concise voice-friendly phrasing remain **pending real `SARVAM_API_KEY` inference**.
