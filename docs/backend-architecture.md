# Diya AI 2.0 — Backend Architecture

The backend follows a clean, layered architecture so each module has a single, clear responsibility.

## Directory Structure

```text
backend/
  app/
    main.py                 # FastAPI app factory, CORS, request logging, router wiring
    core/
      config.py             # Environment-based settings (pydantic-settings)
      logging.py            # Structured JSON logging configuration
      exceptions.py         # Global exception handlers & standardized error payloads
    api/
      routes/
        health.py           # GET /health
        diya.py             # GET /api/v1/diya/status, POST /api/v1/diya/test-message
    schemas/
      health.py             # Health response schema
      diya.py               # Status & test-message request/response validation schemas
    services/
      diya_service.py       # Business logic orchestration
    ai/
      generator.py          # ResponseGenerator interface & MockResponseGenerator
  tests/
    conftest.py             # Shared FastAPI TestClient fixture
    test_health.py          # Health endpoint tests
    test_diya_api.py        # Status, test-message, validation, and error handling tests
  requirements.txt
  .env.example
```

## Request Flow

1. **Middleware (`main.py`)**: Logs method, path, HTTP status code, and duration in milliseconds.
2. **API Routes (`api/routes/`)**: Receive HTTP requests and validate payloads using Pydantic schemas (`schemas/`).
3. **Services (`services/diya_service.py`)**: Coordinate application logic without knowing HTTP details.
4. **AI Module (`ai/generator.py`)**: Defines the `ResponseGenerator` interface. In Stage 1, `MockResponseGenerator` returns deterministic mock replies without calling external APIs.
5. **Error Handling (`core/exceptions.py`)**: Catches validation errors, HTTP errors, and unexpected exceptions, returning a consistent JSON error envelope without leaking stack traces or secrets.
