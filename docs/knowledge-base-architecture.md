# Diya AI 2.0 — Knowledge Base & RAG Architecture

This document describes the modular Knowledge Base and Retrieval-Augmented Generation (RAG) architecture for Diya AI 2.0.

## Core Modules

- **Validation & Extraction (`app/knowledge/extraction.py`)**: Validates file extensions, magic bytes/ZIP signatures, size limits, and sanitized filenames; extracts and cleans text from PDF, DOCX, and TXT files.
- **Chunking (`app/knowledge/chunking.py`)**: Splits documents into configurable fixed-size overlapping chunks (`CHUNK_SIZE`, `CHUNK_OVERLAP`) while preserving metadata and source document IDs.
- **Embeddings (`app/knowledge/embeddings.py`)**: Defines `EmbeddingProvider` and a local deterministic `HashingEmbeddingProvider` for zero-dependency vector similarity.
- **Retriever (`app/knowledge/retriever.py`)**: Implements `keyword`, `semantic`, and `hybrid` retrieval with Top-K ranking and metadata filtering.
- **Persistent Repository (`app/repositories/knowledge_store.py`)**: Defines `KnowledgeRepository` and `LocalKnowledgeRepository`, persisting documents, chunks, and FAQs to `data/knowledge_store.json` so knowledge survives server restarts.
- **Knowledge Service (`app/services/knowledge_service.py`)**: Manages ingestion, duplicate detection (SHA-256), versioning, publish/unpublish status, FAQs, and search.
- **Conversation Integration (`app/ai/engine.py`)**: Queries `KnowledgeRetriever` before calling the `AIProvider`, attaches retrieved facts, and returns a controlled fallback when no verified knowledge matches.
