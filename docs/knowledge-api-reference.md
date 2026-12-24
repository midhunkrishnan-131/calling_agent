# Diya AI 2.0 — Knowledge Base API Reference

Base URL: `http://127.0.0.1:8000`

## Endpoints

### 1. Upload Document
`POST /api/v1/knowledge/documents` (`multipart/form-data`)
- Fields: `file` (required: `.pdf`, `.docx`, `.txt`), `title` (optional), `category` (default `general`), `tags` (comma-separated), `is_published` (default `true`).
- Returns `201 Created` with `document` metadata and `chunk_count`.

### 2. List Documents
`GET /api/v1/knowledge/documents`
- Returns `200 OK` with `count` and `documents`.

### 3. Get Document Detail
`GET /api/v1/knowledge/documents/{document_id}`
- Returns `200 OK` with document metadata, `content`, and `content_hash`, or `404` (`KNOWLEDGE_NOT_FOUND`).

### 4. Delete Document
`DELETE /api/v1/knowledge/documents/{document_id}`
- Deletes the document and its chunks. Returns `200 OK` or `404`.

### 5. Create Manual FAQ
`POST /api/v1/knowledge/faqs` (`application/json`)
- Body: `{"question": "...", "answer": "...", "category": "general", "tags": [], "is_published": true}`.
- Returns `201 Created` with `faq` and linked `document_id`.

### 6. List FAQs
`GET /api/v1/knowledge/faqs`
- Returns `200 OK` with `count` and `faqs`.

### 7. Search Knowledge
`POST /api/v1/knowledge/search` (`application/json`)
- Body: `{"query": "...", "top_k": 3, "mode": "hybrid", "category": null, "tags": null, "published_only": true, "source_type": null}`.
- Returns `200 OK` with ranked `results` (`chunk_id`, `document_id`, `content`, `score`, `retrieval_mode`, `metadata`).
