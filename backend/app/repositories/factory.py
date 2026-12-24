"""Chooses SQLite or Supabase repositories from STORAGE_BACKEND."""

import time
from functools import lru_cache
from typing import Tuple

from app.core.config import Settings, validate_runtime_environment
from app.repositories.supabase_client import SupabaseClient


@lru_cache
def _cached_client(url: str, key: str) -> SupabaseClient:
    return SupabaseClient(url, key)


def get_supabase_client(settings: Settings) -> SupabaseClient:
    # Same fail-closed rules as startup, so scripts cannot bypass them.
    validate_runtime_environment(settings)
    return _cached_client(settings.supabase_url, settings.supabase_service_role_key)


def check_supabase(settings: Settings) -> Tuple[bool, float]:
    """Return (reachable, latency_ms) from one small read. Never raises."""
    started = time.perf_counter()
    try:
        get_supabase_client(settings).ping()
    except Exception:
        return False, 0.0
    return True, round((time.perf_counter() - started) * 1000, 2)


def _sqlite(settings: Settings):
    from app.repositories.sqlite_db import SQLiteDatabase

    return SQLiteDatabase(settings.sqlite_db_path)


def knowledge_repository(settings: Settings):
    if settings.storage_backend == "supabase":
        from app.repositories.supabase_repositories import SupabaseKnowledgeRepository

        return SupabaseKnowledgeRepository(get_supabase_client(settings))
    from app.repositories.sqlite_repositories import SQLiteKnowledgeRepository

    return SQLiteKnowledgeRepository(_sqlite(settings))


def prompt_repository(settings: Settings):
    if settings.storage_backend == "supabase":
        from app.repositories.supabase_repositories import SupabasePromptRepository

        return SupabasePromptRepository(get_supabase_client(settings))
    from app.repositories.sqlite_repositories import SQLitePromptRepository

    return SQLitePromptRepository(_sqlite(settings))


def session_repository(settings: Settings):
    if settings.storage_backend == "supabase":
        from app.repositories.supabase_repositories import SupabaseSessionRepository

        return SupabaseSessionRepository(get_supabase_client(settings))
    from app.repositories.sqlite_repositories import SQLiteSessionRepository

    return SQLiteSessionRepository(_sqlite(settings))


def evaluation_repository(settings: Settings):
    if settings.storage_backend == "supabase":
        from app.repositories.supabase_repositories import SupabaseEvaluationRepository

        return SupabaseEvaluationRepository(get_supabase_client(settings))
    from app.repositories.sqlite_repositories import SQLiteEvaluationRepository

    return SQLiteEvaluationRepository(_sqlite(settings))


def auth_repository(settings: Settings):
    if settings.storage_backend == "supabase":
        from app.repositories.supabase_repositories import SupabaseAuthRepository

        return SupabaseAuthRepository(get_supabase_client(settings))
    from app.repositories.auth_repository import SQLiteAuthRepository

    return SQLiteAuthRepository(_sqlite(settings))


def call_state_repository(settings: Settings):
    if settings.storage_backend == "supabase":
        from app.repositories.supabase_repositories import SupabaseCallStateRepository

        return SupabaseCallStateRepository(get_supabase_client(settings))
    from app.voice.repository import SQLiteCallStateRepository

    return SQLiteCallStateRepository(_sqlite(settings))


def call_record_repository(settings: Settings):
    if settings.storage_backend == "supabase":
        from app.repositories.supabase_repositories import SupabaseCallRecordRepository

        return SupabaseCallRecordRepository(get_supabase_client(settings))
    from app.repositories.call_repository import SQLiteCallRecordRepository

    return SQLiteCallRecordRepository(_sqlite(settings))
