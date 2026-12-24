# Stage 7E: Knowledge Base Report

## 1. Supported Formats & Validation
Verified in `backend/app/knowledge/extraction.py` and `backend/tests/test_stage7e_offline_qa.py` (`test_stage7e_knowledge_base_lifecycle`) + `test_knowledge_base.py`:
- **Supported formats:** `.txt` (UTF-8), `.pdf` (`pypdf`), `.docx` (`python-docx`), and manual FAQs. Unsupported extensions and binary null bytes in `.txt` are rejected.
- **Security & size limits:** Path traversal sanitized via `sanitize_filename()`, empty files rejected, max upload size enforced (`Settings.max_upload_size_bytes`).

## 2. Lifecycle Verification Results
- **Duplicate detection:** Identical content hashes raise `DuplicateDocumentError` (`test_stage7e_knowledge_base_lifecycle`).
- **Versioning & re-ingestion:** `KnowledgeService.update_document()` increments `version` (e.g. `1 -> 2`), replaces chunks, and cleans stale chunks (`"Initial onboarding"` no longer returned after update).
- **Safe deletion:** `KnowledgeService.delete_document()` cascades deletion to `knowledge_chunks` in SQLite (`all(c.document_id != pdf_doc.document_id)` verified).
- **Embedding consistency:** Chunks record `embedding_model` metadata (`test_sqlite_stores_embedding_model_metadata_and_concurrent_retrieval` passed).

## 3. Limitations
- Only `.txt`, `.pdf`, and `.docx` are supported; scanned image-only PDFs without embedded text require OCR (not implemented).
