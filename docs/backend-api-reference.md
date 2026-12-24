# Diya AI 2.0 — Backend API Reference

Base URL (local development): `http://127.0.0.1:8000`

---

## 1. Health Check

`GET /health`

Verifies that the FastAPI backend is running.

### Example Request

```bash
curl http://127.0.0.1:8000/health
```

### Response (`200 OK`)

```json
{
  "status": "healthy",
  "service": "diya-backend"
}
```

---

## 2. Diya Status

`GET /api/v1/diya/status`

Returns the current environment status and active response provider.

### Example Request

```bash
curl http://127.0.0.1:8000/api/v1/diya/status
```

### Response (`200 OK`)

```json
{
  "agent": "diya",
  "status": "development",
  "provider": "mock"
}
```

---

## 3. Send Test Message

`POST /api/v1/diya/test-message`

Sends a message to the mock Diya service for local development and testing.

### Request Body

```json
{
  "message": "Hello Diya",
  "session_id": "test-session-001"
}
```

### Example Request

```bash
curl -X POST http://127.0.0.1:8000/api/v1/diya/test-message \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello Diya", "session_id": "test-session-001"}'
```

### Response (`200 OK`)

```json
{
  "success": true,
  "message": "Hello! How can I help you?",
  "session_id": "test-session-001",
  "provider": "mock"
}
```

---

## Error Responses

All errors use a consistent JSON structure and never expose stack traces or secrets.

### Validation Error (`422 Unprocessable Entity`)

Triggered when `message` or `session_id` is missing, empty, whitespace-only, or when the request body is invalid JSON:

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid request payload.",
    "details": [
      {
        "field": "body.message",
        "message": "Value error, Field must not be empty or whitespace only.",
        "type": "value_error"
      }
    ]
  }
}
```

### Internal Server Error (`500 Internal Server Error`)

```json
{
  "success": false,
  "error": {
    "code": "INTERNAL_SERVER_ERROR",
    "message": "An unexpected internal error occurred."
  }
}
```
