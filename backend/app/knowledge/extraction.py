"""Secure file validation, text extraction (PDF/DOCX/TXT), and text cleaning."""

import hashlib
import io
import re
import zipfile
from pathlib import Path
from typing import Tuple

from docx import Document as DocxDocument
from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class DocumentValidationError(Exception):
    """Raised when an uploaded file fails security, format, or size validation."""


class DocumentExtractionError(Exception):
    """Raised when text cannot be extracted from a validated document."""


def sanitize_filename(raw_filename: str | None) -> str:
    """Strip directory components and unsafe characters to prevent path traversal."""
    if not raw_filename or not isinstance(raw_filename, str):
        raise DocumentValidationError("Filename is required.")
    # Prevent path traversal across Windows and POSIX separators
    normalized = raw_filename.replace("\\", "/")
    base_name = Path(normalized).name.strip()
    if not base_name or base_name in {".", ".."}:
        raise DocumentValidationError("Invalid filename.")
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", base_name)
    return safe_name


def compute_content_hash(text: str) -> str:
    """Compute SHA-256 hash of cleaned text for duplicate detection and versioning."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def clean_text(raw_text: str) -> str:
    """Normalize whitespace and strip non-printable control characters."""
    if not raw_text:
        return ""
    # Remove control chars except newline and tab
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", raw_text)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def validate_file_bytes(
    filename: str,
    file_bytes: bytes,
    max_size_bytes: int,
) -> Tuple[str, str]:
    """Validate filename, extension, size, and file signature/content.

    Returns (sanitized_filename, extension_without_dot).
    """
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentValidationError(
            f"Unsupported file type '{ext}'. Allowed types: .pdf, .docx, .txt."
        )

    if not file_bytes:
        raise DocumentValidationError("Uploaded file is empty.")

    if len(file_bytes) > max_size_bytes:
        raise DocumentValidationError(
            f"File exceeds maximum allowed size of {max_size_bytes} bytes."
        )

    if ext == ".pdf":
        if not file_bytes.lstrip().startswith(b"%PDF-"):
            raise DocumentValidationError("File content does not match a valid PDF header.")
    elif ext == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
                if "word/document.xml" not in zf.namelist():
                    raise DocumentValidationError(
                        "DOCX archive is missing word/document.xml."
                    )
        except zipfile.BadZipFile as exc:
            raise DocumentValidationError("Invalid DOCX file structure.") from exc
    elif ext == ".txt":
        if b"\x00" in file_bytes:
            raise DocumentValidationError("TXT file contains binary null bytes.")
        try:
            file_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise DocumentValidationError("TXT file must be valid UTF-8 text.") from exc

    return safe_name, ext.lstrip(".")


def extract_text_from_bytes(file_type: str, file_bytes: bytes) -> str:
    """Extract and clean text from validated PDF, DOCX, or TXT bytes."""
    try:
        if file_type == "txt":
            raw = file_bytes.decode("utf-8")
        elif file_type == "pdf":
            reader = PdfReader(io.BytesIO(file_bytes))
            pages = [page.extract_text() or "" for page in reader.pages]
            raw = "\n".join(pages)
        elif file_type == "docx":
            doc = DocxDocument(io.BytesIO(file_bytes))
            paragraphs = [p.text for p in doc.paragraphs if p.text]
            raw = "\n".join(paragraphs)
        else:
            raise DocumentExtractionError(f"Unsupported file type: {file_type}")
    except DocumentExtractionError:
        raise
    except Exception as exc:
        raise DocumentExtractionError(
            f"Failed to extract text from {file_type.upper()} document."
        ) from exc

    cleaned = clean_text(raw)
    if not cleaned:
        raise DocumentExtractionError(
            "No readable text could be extracted from the document."
        )
    return cleaned
