# Diya AI 2.0 — Module Dependency Map

```text
frontend/ (index.html, css/styles.css, js/api.js, js/app.js)
   │  HTTP/JSON (fetch)
   ▼
backend/app/main.py
   ├── core/ (config.py, logging.py, exceptions.py)
   └── api/routes/
         ├── health.py ──→ core/config.py, schemas/health.py
         ├── diya.py ────→ services/diya_service.py, services/conversation_service.py
         ├── knowledge.py → services/knowledge_service.py
         ├── evaluation.py → services/evaluation_service.py
         └── sarvam.py ──→ integrations/sarvam/{client.py, webhook_handler.py, schemas.py}

services/
   ├── diya_service.py ────────→ ai/generator.py
   ├── conversation_service.py → ai/{engine.py, mock_provider.py, prompt_manager.py, context_manager.py}
   │                             + knowledge/retriever.py + evaluation_service.py (unanswered hook)
   ├── knowledge_service.py ───→ knowledge/{extraction.py, chunking.py, embeddings.py, retriever.py}
   │                             + repositories/knowledge_store.py
   └── evaluation_service.py ──→ evaluation/{dataset.py, metrics.py, runner.py, models.py}
                                 + repositories/evaluation_store.py + knowledge_service.py

integrations/sarvam/
   ├── adapter.py ────────→ ai/{prompt_manager.py, context_manager.py} + knowledge/retriever.py
   ├── client.py ─────────→ authentication.py, schemas.py, adapter.py, exceptions.py
   └── webhook_handler.py → exceptions.py
```
