"""Health and readiness check response schemas."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Schema returned by GET /health."""

    status: str
    service: str


class ReadinessResponse(BaseModel):
    """Schema returned by GET /ready."""

    status: str
    service: str
    storage_backend: str
    database_ok: bool
    ai_provider: str
    provider_status: str
    ai_provider_available: bool = True
    neural_model_loaded: bool = False
    neural_model_available: bool = False
    voice_simulation_available: bool = True
    startup_ms: float = 0.0
    live_inference_verified: bool
