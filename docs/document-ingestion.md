# Diya AI 2.0 — Document Ingestion Pipeline

## Supported Formats

- **PDF** (`.pdf`) via `pypdf`
- **DOCX** (`.docx`) via `python-docx`
- **TXT** (`.txt`) UTF-8 plain text
- **Manual FAQs** via `POST /api/v1/knowledge/faqs`

## Ingestion Steps

1. **Filename Sanitization**: Strips directory paths (`../`, `..\`) and unsafe characters to prevent path traversal.
2. **File Validation**: Checks extension, non-empty payload, maximum upload size (`MAX_UPLOAD_SIZE_BYTES`, default 5 MB), and file content signatures (`%PDF-` header, DOCX `word/document.xml`, or valid UTF-8 without null bytes).
3. **Text Extraction & Cleaning**: Extracts raw text, strips control characters, and normalizes whitespace.
4. **Duplicate Detection**: Computes SHA-256 of the cleaned text; rejects duplicates with `409 Conflict` (`DUPLICATE_DOCUMENT`).
5. **Versioning & Metadata**: Stores `version`, `version_history`, `category`, `tags`, and `is_published`.
6. **Chunking & Persistence**: Splits text into overlapping chunks, generates local embeddings, and saves to `data/knowledge_store.json`.
