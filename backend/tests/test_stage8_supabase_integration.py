"""Stage 8: Supabase repositories, configuration, migration and rollback.

By default every test runs against an in-memory PostgREST fake. Set
DIYA_TEST_POSTGREST_URL, DIYA_TEST_SERVICE_KEY and DIYA_TEST_ANON_KEY to run the
same tests against a real, DISPOSABLE PostgREST/Supabase project that has
sql/diya2_schema.sql applied. All data in the diya2 schema there is deleted.
"""

import hashlib
import json
import os
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.context_manager import ContextEntry
from app.ai.prompt_manager import DEFAULT_PROMPT_CONFIG, PromptConfig
from app.api.routes.voice import get_voice_session_manager
from app.auth.security import hash_password
from app.core.config import EnvironmentConfigError, Settings, get_settings, validate_runtime_environment
from app.evaluation.models import UnansweredQuestion
from app.knowledge.models import FAQEntry, KnowledgeChunk, KnowledgeDocument
from app.main import create_app
from app.repositories import factory
from app.repositories import migrate_sqlite_to_supabase as migration
from app.repositories.auth_repository import SQLiteAuthRepository
from app.repositories.call_repository import CallRecord, SQLiteCallRecordRepository
from app.repositories.sqlite_db import SQLiteDatabase
from app.repositories.sqlite_repositories import (
    SQLitePromptRepository,
    SQLiteSessionRepository,
)
from app.repositories.supabase_client import (
    SupabaseAuthError,
    SupabaseClient,
    SupabaseError,
    SupabaseUnavailableError,
)
from app.repositories.supabase_repositories import (
    SupabaseAuthRepository,
    SupabaseCallRecordRepository,
    SupabaseCallStateRepository,
    SupabaseEvaluationRepository,
    SupabaseKnowledgeRepository,
    SupabasePromptRepository,
    SupabaseSessionRepository,
    SupabaseSettingsRepository,
)
from app.services.call_service import get_call_service
from app.services.auth_service import AuthService, DuplicateAccountError, get_auth_service
from app.services.conversation_service import get_conversation_service
from app.services.evaluation_service import get_evaluation_service
from app.services.knowledge_service import get_knowledge_service
from app.voice.models import CallState, TranscriptTurn, VoiceEventRecord, VoiceSessionRecord

REAL_URL = os.environ.get("DIYA_TEST_POSTGREST_URL", "")
FAKE_KEY = "sb_secret_test_key_not_real"
NOW = datetime(2026, 1, 2, 3, 4, 5, 678900, tzinfo=timezone.utc)
KEYS = {t.name: t.key for t in migration.TABLES} | {"admin_sessions": "token_hash"}


class FakePostgrest:
    """The subset of PostgREST and of sql/diya2_schema.sql that the client uses."""

    def __init__(self, max_rows: int = 1000) -> None:
        self.tables = {name: {} for name in KEYS}
        self.max_rows = max_rows
        self.sequence = 0
        self.writes = 0

    def _next(self) -> int:
        self.sequence += 1
        return self.sequence

    def _add(self, table: str, row: dict, resolution: str = "") -> None:
        if table == "prompt_versions":
            row.setdefault("version_id", self._next())
        if table == "conversation_messages":
            row.setdefault("message_id", self._next())
        if table == "voice_events":
            row.setdefault("seq", self._next())
        key = row[KEYS[table]]
        if key in self.tables[table]:
            if resolution == "ignore-duplicates":
                return
            if resolution != "merge-duplicates":
                raise KeyError("23505")
        for column in ("username", "email") if table == "admin_accounts" else ():
            if any(r[column] == row[column] and k != key for k, r in self.tables[table].items()):
                raise KeyError("23505")
        self.tables[table][key] = {**self.tables[table].get(key, {}), **row}

    def _delete(self, table: str, rows: list) -> None:
        for row in rows:
            del self.tables[table][row[KEYS[table]]]
            for child, parent_column in (("knowledge_chunks", "document_id"), ("voice_events", "session_id")):
                parent = "knowledge_documents" if child == "knowledge_chunks" else "voice_simulations"
                if table == parent:
                    value = row[parent_column]
                    self._delete(child, [r for r in self.tables[child].values() if r[parent_column] == value])

    def _rpc(self, name: str, args: dict):
        if name == "save_knowledge_document":
            doc = args["p_document"]
            self._add("knowledge_documents", doc, "merge-duplicates")
            chunks = self.tables["knowledge_chunks"]
            self._delete("knowledge_chunks", [r for r in chunks.values() if r["document_id"] == doc["document_id"]])
            for chunk in args["p_chunks"]:
                self._add("knowledge_chunks", chunk)
        elif name == "save_prompt":
            for row in self.tables["prompt_versions"].values():
                row["is_active"] = False
            row = {**args["p_prompt"], "is_active": True}
            self._add("prompt_versions", row)
            return row["version_id"]
        elif name == "append_turn":
            for entry in args["p_entries"]:
                self._add("conversation_messages", {**entry, "session_id": args["p_session_id"]})
            mine = sorted(
                (r for r in self.tables["conversation_messages"].values() if r["session_id"] == args["p_session_id"]),
                key=lambda r: r["message_id"],
            )
            self._delete("conversation_messages", mine[: max(0, len(mine) - args["p_max_messages"])])
        elif name == "reset_identity_sequences":
            used = [r["version_id"] for r in self.tables["prompt_versions"].values()]
            used += [r["message_id"] for r in self.tables["conversation_messages"].values()]
            self.sequence = max([self.sequence, *used])
        return None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.split("/rest/v1/")[1]
        params = dict(request.url.params)
        prefer = request.headers.get("prefer", "")
        body = json.loads(request.content) if request.content else None
        if request.method != "GET":
            self.writes += 1
        try:
            if path.startswith("rpc/"):
                result = self._rpc(path[4:], body)
                return httpx.Response(204) if result is None else httpx.Response(200, json=result)
            if request.method == "POST":
                resolution = prefer.partition("resolution=")[2]
                for row in body if isinstance(body, list) else [body]:
                    self._add(path, dict(row), resolution)
                return httpx.Response(201)
            rows = list(self.tables[path].values())
            for column, value in params.items():
                if value.startswith("eq."):
                    want = value[3:]
                    rows = [r for r in rows if (str(r[column]).lower() if isinstance(r[column], bool) else str(r[column])) == want]
            if request.method == "PATCH":
                for row in rows:
                    row.update(body)
                return httpx.Response(200, json=rows)
            if request.method == "DELETE":
                removed = [dict(r) for r in rows]
                self._delete(path, rows)
                return httpx.Response(200, json=removed)
            for term in reversed(params.get("order", "").split(",")):
                if term:
                    column, _, direction = term.partition(".")
                    rows.sort(key=lambda r: r[column], reverse=direction == "desc")
            total = len(rows)
            offset = int(params.get("offset", 0))
            rows = rows[offset : offset + min(int(params.get("limit", self.max_rows)), self.max_rows)]
            if params.get("select", "*") != "*":
                rows = [{c: r[c] for c in params["select"].split(",")} for r in rows]
            return httpx.Response(200, json=rows, headers={"content-range": f"0-0/{total}"})
        except KeyError as exc:
            return httpx.Response(409, json={"code": exc.args[0], "details": "Key (email)=(secret@x.test) exists"})


def _wipe(client: SupabaseClient) -> None:
    for table in ["admin_sessions", *[t.name for t in reversed(migration.TABLES)]]:
        client._request("DELETE", table, params={KEYS[table]: "not.is.null"})


@pytest.fixture
def supabase():
    if REAL_URL:
        client = SupabaseClient(REAL_URL, os.environ["DIYA_TEST_SERVICE_KEY"])
        _wipe(client)
    else:
        client = SupabaseClient("https://test.invalid", FAKE_KEY, transport=httpx.MockTransport(FakePostgrest()))
    yield client
    client.close()


def _document(document_id="doc-1", content_hash="hash-1") -> KnowledgeDocument:
    return KnowledgeDocument(
        document_id=document_id, title="Fees ഫീസ്", source_name="fees.txt", source_type="txt",
        content="Course fee is 5000.", content_hash=content_hash, file_size_bytes=19,
        category="general", tags=["a", "b"], is_published=True, version=1,
        version_history=[], created_at=NOW, updated_at=NOW,
    )


def _chunk(chunk_id="c-1", document_id="doc-1") -> KnowledgeChunk:
    return KnowledgeChunk(chunk_id, document_id, 0, "Course fee is 5000.", {"k": "v"}, [0.125, -0.5])


# --- Repository contracts ----------------------------------------------------


def test_knowledge_documents_chunks_and_faqs(supabase):
    repo = SupabaseKnowledgeRepository(supabase)
    repo.save_document(_document(), [_chunk()])
    assert repo.get_document("doc-1") == _document()
    assert repo.find_document_by_hash("hash-1").document_id == "doc-1"
    assert repo.list_chunks() == [_chunk()]

    repo.save_document(_document(), [_chunk("c-2")])  # chunks are replaced, not appended
    assert [c.chunk_id for c in repo.list_chunks()] == ["c-2"]

    faq = FAQEntry("faq-1", "Q?", "A.", "general", ["x"], True, 1, "doc-1", NOW, NOW)
    repo.save_faq(faq)
    repo.save_faq(faq)
    assert repo.list_faqs() == [faq] and repo.get_faq("faq-1") == faq
    assert repo.delete_faq("faq-1") is True and repo.delete_faq("faq-1") is False

    assert repo.delete_document("doc-1") is True
    assert repo.delete_document("doc-1") is False
    assert repo.list_chunks() == []  # cascade


def test_prompt_versions_keep_one_active(supabase):
    repo = SupabasePromptRepository(supabase)
    assert repo.get_active_prompt() == DEFAULT_PROMPT_CONFIG
    changed = PromptConfig(**{**DEFAULT_PROMPT_CONFIG.__dict__, "identity": "New identity"})
    repo.save_prompt(changed, note="second")
    assert repo.get_active_prompt().identity == "New identity"
    versions = repo.list_versions()
    assert [v["is_active"] for v in versions] == [1, 0]
    assert versions[0]["note"] == "second"


def test_session_history_is_windowed_and_resettable(supabase):
    repo = SupabaseSessionRepository(supabase)
    odd_id = "call-1,(2).x &=*"  # ids are data, not filter syntax
    for n in range(3):
        repo.append_turn(odd_id, ContextEntry("user", f"q{n}", NOW), ContextEntry("assistant", f"a{n}", NOW), 4)
    assert [m.content for m in repo.get_messages(odd_id)] == ["q1", "a1", "q2", "a2"]
    assert repo.session_exists(odd_id) and not repo.session_exists("other")
    assert repo.reset_session(odd_id) is True and repo.reset_session(odd_id) is False


def test_evaluation_and_settings(supabase):
    repo = SupabaseEvaluationRepository(supabase)
    assert len(repo.list_datasets()) == 1  # default dataset seeded once
    SupabaseEvaluationRepository(supabase)
    assert len(repo.list_datasets()) == 1
    item = UnansweredQuestion("u-1", "Why?", "s", NOW, ["doc"], "no_evidence", "open", None)
    repo.save_unanswered(item)
    item.status = "converted"
    repo.save_unanswered(item)
    assert repo.list_unanswered() == [item] and repo.get_unanswered("u-1") == item
    settings_repo = SupabaseSettingsRepository(supabase)
    settings_repo.set_setting("k", {"n": 1})
    assert settings_repo.get_setting("k") == {"n": 1} and settings_repo.get_setting("none", 7) == 7


def test_auth_accounts_sessions_and_audit(supabase):
    repo = SupabaseAuthRepository(supabase)
    service = AuthService(Settings(app_env="staging"), repository=repo)
    service.create_account("Boss", "boss@local.test", "a-long-password-1", "owner")
    with pytest.raises(DuplicateAccountError):
        service.create_account("boss", "other@local.test", "a-long-password-1", "admin")
    with pytest.raises(DuplicateAccountError):  # same email, different name
        service.create_account("second", "boss@local.test", "a-long-password-1", "admin")

    raw, _csrf, session, account = service.login("boss", "a-long-password-1")
    assert account.password_hash.startswith("$argon2id$")
    assert session.token_hash != raw and repo.get_session(raw) is None  # only the hash is stored
    assert service.authenticate_session(raw).username == "boss"
    service.logout(raw)
    assert repo.get_session(session.token_hash).revoked is True
    assert repo.count_accounts() == 1
    assert {"ACCOUNT_CREATE", "LOGIN"} <= {e.action for e in repo.list_audit_logs()}
    assert len(repo.list_audit_logs(limit=1)) == 1


def test_voice_session_and_event_order(supabase):
    repo = SupabaseCallStateRepository(supabase)
    session = VoiceSessionRecord("v-1", "inbound", state=CallState.LISTENING, started_at=NOW)
    session.transcript = [TranscriptTurn("user", "നമസ്കാരം", "ml", NOW, True)]
    session.created_at = session.updated_at = NOW
    repo.save_session(session)
    repo.save_session(session)
    assert repo.list_sessions() == [session] and repo.get_session("v-1") == session
    for name in ("z", "a", "m"):  # insertion order, not id order
        repo.append_event(VoiceEventRecord(f"e-{name}", "v-1", name, NOW, {"n": name}))
    assert [e.event_type for e in repo.list_events("v-1")] == ["z", "a", "m"]


def test_reads_past_the_server_row_cap(supabase):
    rows = [
        {"question_id": f"u-{n:05}", "question": "q", "session_id": "s", "timestamp": NOW.isoformat(),
         "retrieved_sources_json": [], "reason_for_fallback": "r", "status": "open", "converted_faq_id": None}
        for n in range(2345)
    ]
    supabase.insert("unanswered_questions", rows)
    assert len(supabase.select("unanswered_questions", order="question_id")) == 2345
    assert len(supabase.select("unanswered_questions", order="question_id", limit=1500)) == 1500


# --- Failures and configuration ---------------------------------------------


def _client_that(handler) -> SupabaseClient:
    return SupabaseClient("https://test.invalid", FAKE_KEY, transport=httpx.MockTransport(handler))


@pytest.mark.parametrize(
    "outcome, expected",
    [
        (httpx.ConnectTimeout("slow"), SupabaseUnavailableError),
        (httpx.ConnectError("down"), SupabaseUnavailableError),
        (401, SupabaseAuthError),
        (403, SupabaseAuthError),
        (503, SupabaseUnavailableError),
        (409, SupabaseError),
    ],
)
def test_failures_are_typed_and_leak_nothing(outcome, expected):
    def handler(request):
        if isinstance(outcome, Exception):
            raise outcome
        return httpx.Response(outcome, json={"code": "X1", "details": "Key (email)=(secret@x.test)"})

    with pytest.raises(expected) as error:
        _client_that(handler).select("admin_accounts")
    assert FAKE_KEY not in str(error.value) and "secret@x.test" not in str(error.value)


def test_client_refuses_plain_http_and_unfiltered_delete():
    with pytest.raises(SupabaseError, match="https"):
        SupabaseClient("http://project.supabase.co", FAKE_KEY)
    with pytest.raises(SupabaseError, match="filter"):
        _client_that(lambda r: httpx.Response(200, json=[])).delete("faqs", {})


def test_key_headers_match_key_format():
    seen = {}

    def handler(request):
        seen.update(request.headers)
        return httpx.Response(200, json=[])

    _client_that(handler).ping()
    assert seen["apikey"] == FAKE_KEY and "authorization" not in seen
    assert seen["accept-profile"] == "diya2"
    SupabaseClient("https://t.invalid", "eyJ.legacy.jwt", transport=httpx.MockTransport(handler)).ping()
    assert seen["authorization"] == "Bearer eyJ.legacy.jwt"


def test_startup_guard_stays_fail_closed():
    complete = dict(storage_backend="supabase", supabase_url="https://abc.supabase.co",
                    supabase_service_role_key="key", supabase_jwt_secret="jwt")
    validate_runtime_environment(Settings(app_env="isolated_dev", **complete))
    with pytest.raises(EnvironmentConfigError, match="development"):
        validate_runtime_environment(Settings(app_env="development", **complete))
    with pytest.raises(EnvironmentConfigError, match="SERVICE_ROLE"):
        validate_runtime_environment(Settings(app_env="staging", **{**complete, "supabase_service_role_key": ""}))
    with pytest.raises(EnvironmentConfigError):  # factory applies the same guard
        factory.get_supabase_client(Settings(app_env="development", **complete))


# --- Whole application on the Supabase backend -------------------------------

_CACHED = (get_settings, get_auth_service, get_conversation_service, get_evaluation_service,
           get_knowledge_service, get_voice_session_manager, get_call_service)


@pytest.fixture
def supabase_app(supabase, monkeypatch, tmp_path):
    for name, value in {
        "APP_ENV": "isolated_dev", "STORAGE_BACKEND": "supabase", "AI_PROVIDER": "mock",
        "SUPABASE_URL": "https://test.invalid", "SUPABASE_SERVICE_ROLE_KEY": FAKE_KEY,
        "SUPABASE_JWT_SECRET": "test-jwt-secret", "SQLITE_DB_PATH": str(tmp_path / "unused.db"),
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(factory, "get_supabase_client", lambda settings: supabase)
    for cached in _CACHED:
        cached.cache_clear()
    yield create_app(), tmp_path / "unused.db"
    monkeypatch.undo()
    for cached in _CACHED:
        cached.cache_clear()


def test_application_flow_persists_only_to_supabase(supabase, supabase_app):
    app, sqlite_path = supabase_app
    repo = SupabaseAuthRepository(supabase)
    repo.create_account("boss", "boss@local.test", hash_password("a-long-password-1"), "owner")
    repo.create_account("looker", "look@local.test", hash_password("a-long-password-1"), "viewer")
    with TestClient(app) as client:
        assert client.get("/ready").json()["database_ok"] is True
        login = client.post("/api/v1/auth/login", json={"username": "boss", "password": "a-long-password-1"})
        assert login.status_code == 200, login.text
        csrf = {"X-CSRF-Token": login.json()["csrf_token"]}
        assert client.post("/api/v1/diya/chat", json={"session_id": "s1", "message": "hi"}).status_code == 403
        upload = client.post("/api/v1/knowledge/documents", headers=csrf,
                             files={"file": ("fees.txt", b"The course fee is 5000 rupees.", "text/plain")})
        assert upload.status_code == 201, upload.text
        chat = client.post("/api/v1/diya/chat", headers=csrf,
                           json={"session_id": "s1", "message": "What is the course fee?"})
        assert chat.status_code == 200 and "5000" in chat.text
        sim = client.post("/api/v1/voice/simulations", headers=csrf, json={"direction": "incoming"})
        session_id = sim.json()["session_id"]
        client.post(f"/api/v1/voice/simulations/{session_id}/start", headers=csrf, json={})
        assert client.post(f"/api/v1/voice/simulations/{session_id}/utterances", headers=csrf,
                           json={"text": "course fee"}).status_code == 200
        summary = client.get("/api/v1/monitoring/summary").json()["monitoring"]
        assert summary["system"]["database_backend"] == "supabase"
        assert not any(a["rule"].endswith("_unavailable") for a in summary["alerts"])

        client.cookies.clear()
        viewer = client.post("/api/v1/auth/login", json={"username": "looker", "password": "a-long-password-1"})
        denied = client.post("/api/v1/knowledge/faqs",
                             headers={"X-CSRF-Token": viewer.json()["csrf_token"]},
                             json={"question": "q?", "answer": "a"})
        assert denied.status_code == 403
    assert supabase.select("conversation_messages") and supabase.select("voice_events", order="seq")
    assert not sqlite_path.exists()


def test_storage_outage_gives_503_and_degraded_ready(monkeypatch, supabase_app):
    app, _ = supabase_app

    def down(request):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(factory, "get_supabase_client", lambda settings: _client_that(down))
    with TestClient(app, raise_server_exceptions=False) as client:
        ready = client.get("/ready").json()
        assert ready["status"] == "degraded" and ready["database_ok"] is False
        response = client.post("/api/v1/auth/login", json={"username": "boss", "password": "whatever-123"})
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "STORAGE_UNAVAILABLE"


# --- Migration and rollback --------------------------------------------------


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "source.db"
    database = SQLiteDatabase(path)
    SQLiteAuthRepository(database).create_account("boss", "boss@local.test", "hash", "owner")
    prompts = SQLitePromptRepository(database)
    prompts.save_prompt(DEFAULT_PROMPT_CONFIG, note="second")
    SQLiteSessionRepository(database).append_turn(
        "s1", ContextEntry("user", "q", NOW), ContextEntry("assistant", "a", NOW + timedelta(seconds=1)), 10
    )
    with database.connection() as conn:
        conn.execute("INSERT INTO app_settings VALUES ('k', '{\"a\": 1}', ?)", (NOW.isoformat(),))
    SQLiteCallRecordRepository(database).save(
        CallRecord("call-m", "ext-m", NOW.isoformat(), NOW.isoformat(), NOW.isoformat(), phone="+91 2")
    )
    return path


def test_migration_is_verified_idempotent_and_reversible(supabase, source, tmp_path):
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    snapshot = migration.read_sqlite(source)
    first = migration.migrate(supabase, snapshot)
    assert migration.verified(first)
    second = migration.migrate(supabase, snapshot)
    assert second == first
    assert first["prompt_versions"]["target"] == 2 and first["conversation_messages"]["target"] == 2

    # Ids copied explicitly must not collide with the next insert.
    assert SupabasePromptRepository(supabase).save_prompt(DEFAULT_PROMPT_CONFIG) > 2
    SupabaseSessionRepository(supabase).append_turn(
        "s2", ContextEntry("user", "q", NOW), ContextEntry("assistant", "a", NOW), 10
    )

    exported = tmp_path / "rollback.db"
    counts = migration.export_to_sqlite(supabase, exported)
    assert counts["prompt_versions"] == 3 and counts["conversation_messages"] == 4
    assert len(SQLiteSessionRepository(SQLiteDatabase(exported)).get_messages("s2")) == 2
    with pytest.raises(migration.MigrationError, match="already exists"):
        migration.export_to_sqlite(supabase, exported)
    assert hashlib.sha256(source.read_bytes()).hexdigest() == before  # rollback source intact


def test_migration_stops_before_writing_over_different_data(supabase, source):
    snapshot = migration.read_sqlite(source)
    migration.migrate(supabase, snapshot)
    supabase.update("admin_accounts", {"username": "boss"}, {"role": "viewer"})
    supabase.delete("app_settings", {"setting_key": "k"})

    with pytest.raises(migration.MigrationError, match="admin_accounts"):
        migration.migrate(supabase, snapshot)
    assert supabase.select("app_settings", order="setting_key") == []  # nothing was written

    assert migration.verified(migration.migrate(supabase, snapshot, overwrite=True))


def test_cli_defaults_to_dry_run_and_refuses_unsafe_targets(source, monkeypatch, capsys):
    def no_network(settings):
        raise AssertionError("must not connect")

    monkeypatch.setattr(factory, "get_supabase_client", no_network)
    arguments = ["--sqlite", str(source)]
    for app_env, backend, extra, code, text in (
        ("development", "sqlite", [], 0, "Dry run"),
        ("development", "sqlite", ["--execute"], 1, "STORAGE_BACKEND=supabase"),
        ("production", "supabase", ["--execute"], 1, "production"),
    ):
        monkeypatch.setattr(migration, "get_settings", lambda: Settings(app_env=app_env, storage_backend=backend))
        assert migration.main(arguments + extra) == code
        output = capsys.readouterr()
        assert text in output.out + output.err


# --- Row Level Security (real database only) ---------------------------------


@pytest.mark.skipif(not REAL_URL, reason="needs a real PostgREST with the schema applied")
@pytest.mark.parametrize("key_name", ["DIYA_TEST_ANON_KEY", "DIYA_TEST_AUTHENTICATED_KEY"])
def test_public_keys_cannot_touch_any_table_or_function(supabase, key_name):
    SupabaseAuthRepository(supabase).create_account("boss", "boss@local.test", "hash", "owner")
    public = SupabaseClient(REAL_URL, os.environ[key_name])
    for table in KEYS:
        for call in (
            lambda: public.select(table),
            lambda: public.insert(table, {}),
            lambda: public.delete(table, {KEYS[table]: "x"}),
        ):
            with pytest.raises(SupabaseAuthError):
                call()
    for function, arguments in (
        ("save_prompt", {"p_prompt": {}}),
        ("append_turn", {"p_session_id": "s", "p_entries": [], "p_max_messages": 1}),
        ("save_knowledge_document", {"p_document": {}, "p_chunks": []}),
        ("reset_identity_sequences", {}),
    ):
        with pytest.raises(SupabaseAuthError):
            public.rpc(function, arguments)


def test_frontend_never_references_the_service_key():
    frontend = os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
    for folder, _, files in os.walk(frontend):
        for name in files:
            if name.endswith((".js", ".html", ".css")):
                with open(os.path.join(folder, name), encoding="utf-8") as handle:
                    text = handle.read().lower()
                assert "service_role" not in text and "sb_secret" not in text, name


def test_call_records_round_trip(supabase):
    repo = SupabaseCallRecordRepository(supabase)
    record = CallRecord("call-1", "ext-1", NOW.isoformat(), NOW.isoformat(), NOW.isoformat(),
                        phone="+91 1", transcript_json=[{"role": "user", "content": "താൽപ്പര്യമുണ്ട്"}])
    repo.save(record)
    record.lead_status = "interested"
    repo.save(record)
    saved = repo.find_by_external_id("ext-1")
    assert saved.lead_status == "interested" and saved.transcript_json == record.transcript_json
    assert [r.call_id for r in repo.list()] == ["call-1"] and repo.get("nope") is None
    assert repo.delete("call-1") is True and repo.delete("call-1") is False
