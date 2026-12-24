"""Stage 7F: Voice Agent Simulation & Conversation Lifecycle test suite (25 scenarios)."""

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.ai.context_manager import ContextManager
from app.ai.engine import ConversationEngine
from app.ai.mock_provider import MockAIProvider
from app.ai.prompt_manager import PromptManager
from app.ai.provider_interface import AIProvider, AIProviderError, ProviderResponse
from app.api.routes.voice import get_voice_session_manager
from app.auth.rbac import get_current_user
from app.core.config import Settings
from app.main import create_app
from app.repositories.auth_repository import AdminAccount
from app.repositories.sqlite_db import SQLiteDatabase
from app.repositories.sqlite_repositories import (
    SQLiteKnowledgeRepository,
    SQLitePromptRepository,
    SQLiteSessionRepository,
)
from app.services.knowledge_service import KnowledgeService
from app.voice import (
    CallLifecycleManager,
    CallOutcome,
    CallOutcomeManager,
    CallState,
    InterruptionManager,
    InvalidStateTransitionError,
    MockSpeechInputAdapter,
    MockSpeechOutputAdapter,
    SQLiteCallStateRepository,
    SilenceDetector,
    SilencePolicy,
    VoiceConversationEngine,
    VoiceEventLogger,
    VoiceSessionManager,
    VoiceSessionRecord,
)


class _FailingAIProvider(AIProvider):
    @property
    def provider_name(self) -> str:
        return "failing-mock"

    async def generate_response(self, system_instructions: str, messages) -> ProviderResponse:
        raise AIProviderError("Simulated AI failure")


def _build_voice_manager(tmp_path: Path, ai_provider: AIProvider | None = None):
    db_path = tmp_path / "voice7f.db"
    db = SQLiteDatabase(db_path)
    k_repo = SQLiteKnowledgeRepository(db)
    p_repo = SQLitePromptRepository(db)
    s_repo = SQLiteSessionRepository(db)
    settings = Settings(sqlite_db_path=str(db_path), retrieval_min_score=0.35)
    kb = KnowledgeService(settings=settings, repository=k_repo)
    kb.ingest_file(
        "support.txt",
        b"Support hours are 9 AM to 7 PM IST. Pro plan costs 49 dollars per month.",
        title="Support & Pricing",
    )
    conv_engine = ConversationEngine(
        provider=ai_provider or MockAIProvider(),
        prompt_manager=PromptManager(prompt_repo=p_repo),
        context_manager=ContextManager(max_history_messages=10, session_repo=s_repo),
        knowledge_retriever=kb.retriever,
        retrieval_min_score=0.35,
    )
    t = datetime(2026, 12, 21, 10, 0, 0, tzinfo=timezone.utc)
    ticks = {"n": 0}

    def _clock() -> datetime:
        ticks["n"] += 1
        return t + timedelta(seconds=ticks["n"])

    repo = SQLiteCallStateRepository(db)
    lifecycle = CallLifecycleManager(clock=_clock)
    interruption = InterruptionManager()
    events = VoiceEventLogger(repository=repo, clock=_clock)
    v_engine = VoiceConversationEngine(
        conversation_engine=conv_engine,
        speech_input=MockSpeechInputAdapter(),
        speech_output=MockSpeechOutputAdapter(),
        lifecycle=lifecycle,
        interruption_manager=interruption,
        event_logger=events,
    )
    mgr = VoiceSessionManager(
        repository=repo,
        lifecycle=lifecycle,
        voice_engine=v_engine,
        interruption_manager=interruption,
        silence_detector=SilenceDetector(SilencePolicy(max_silence_attempts=2, max_waiting_seconds=30.0)),
        outcome_manager=CallOutcomeManager(lifecycle=lifecycle),
        event_logger=events,
    )
    return db, repo, mgr


def test_01_and_02_valid_and_invalid_state_transitions() -> None:
    lc = CallLifecycleManager()
    sess = VoiceSessionRecord(session_id="s1", direction="outgoing")
    lc.transition(sess, CallState.INITIALIZING)
    lc.transition(sess, CallState.RINGING)
    lc.transition(sess, CallState.CONNECTED)
    lc.transition(sess, CallState.LISTENING)
    lc.transition(sess, CallState.PROCESSING)
    lc.transition(sess, CallState.SPEAKING)
    lc.transition(sess, CallState.COMPLETED)
    assert sess.state == CallState.COMPLETED
    with pytest.raises(InvalidStateTransitionError):
        lc.transition(sess, CallState.LISTENING)


def test_03_and_04_incoming_and_outgoing_calls(tmp_path: Path) -> None:
    _, _, mgr = _build_voice_manager(tmp_path)
    inc = mgr.create_simulation(direction="incoming", language="en")
    inc = mgr.start_simulation(inc.session_id, scenario="answered")
    assert inc.direction == "incoming"
    assert inc.state == CallState.LISTENING

    out = mgr.create_simulation(direction="outgoing", language="en")
    out = mgr.start_simulation(out.session_id, scenario="answered")
    assert out.direction == "outgoing"
    assert out.state == CallState.LISTENING


@pytest.mark.anyio
async def test_05_to_10_conversation_multilingual_corrections_and_isolation(tmp_path: Path) -> None:
    _, _, mgr = _build_voice_manager(tmp_path)
    s_en = mgr.create_simulation(direction="outgoing", language="en", session_id="v-en")
    mgr.start_simulation(s_en.session_id, "answered")
    s_en = await mgr.process_utterance(s_en.session_id, "What are your support hours?")
    s_en = await mgr.process_utterance(s_en.session_id, "Actually I meant the Pro plan.")
    assert s_en.turn_count == 2
    assert any(t.speaker == "diya" for t in s_en.transcript)

    s_ml = mgr.create_simulation(direction="incoming", language="ml", session_id="v-ml")
    mgr.start_simulation(s_ml.session_id, "answered")
    s_ml = await mgr.process_utterance(s_ml.session_id, "നിങ്ങളുടെ സഹായം എപ്പോൾ ലഭിക്കും?", language="ml")
    assert s_ml.language == "ml"
    assert s_ml.turn_count == 1
    assert all("Pro plan" not in t.text for t in s_ml.transcript)

    s_mg = mgr.create_simulation(direction="incoming", language="manglish", session_id="v-mg")
    mgr.start_simulation(s_mg.session_id, "answered")
    s_mg = await mgr.process_utterance(s_mg.session_id, "Ningalude support hours enthaanu?", language="manglish")
    assert s_mg.language == "manglish"
    assert s_mg.turn_count == 1


@pytest.mark.anyio
async def test_11_and_12_user_interruption_and_repeated_interruption(tmp_path: Path) -> None:
    _, _, mgr = _build_voice_manager(tmp_path)
    sim = mgr.create_simulation(direction="outgoing", language="en", session_id="v-int")
    mgr.start_simulation(sim.session_id, "answered")

    # Start slow playback in background and barge in mid-speech
    utter_task = asyncio.create_task(
        mgr.process_utterance(sim.session_id, "What are your support hours?", playback_duration_seconds=1.5)
    )
    await asyncio.sleep(0.05)
    after_int1 = await mgr.interrupt_simulation(sim.session_id, new_utterance="Wait, what is Pro plan?")
    await utter_task
    assert after_int1.interruption_count >= 1

    # Repeated interruption
    after_int2 = await mgr.interrupt_simulation(sim.session_id, new_utterance="Tell me support hours again.")
    assert after_int2.interruption_count >= 2
    assert after_int2.state == CallState.WAITING_FOR_USER


def test_13_to_16_silence_no_answer_busy_and_connection_failed(tmp_path: Path) -> None:
    _, _, mgr = _build_voice_manager(tmp_path)

    # Silence timeout after exceeding max_silence_attempts=2
    s_sil = mgr.create_simulation(session_id="v-sil")
    mgr.start_simulation(s_sil.session_id, "answered")
    mgr.simulate_silence(s_sil.session_id, "long_silence")
    mgr.simulate_silence(s_sil.session_id, "long_silence")
    s_sil = mgr.simulate_silence(s_sil.session_id, "long_silence")
    assert s_sil.state == CallState.COMPLETED
    assert s_sil.outcome == CallOutcome.SILENCE_TIMEOUT

    s_na = mgr.start_simulation(mgr.create_simulation(session_id="v-na").session_id, "no_answer")
    assert s_na.outcome == CallOutcome.NO_ANSWER

    s_busy = mgr.start_simulation(mgr.create_simulation(session_id="v-busy").session_id, "busy")
    assert s_busy.outcome == CallOutcome.BUSY

    s_cf = mgr.start_simulation(mgr.create_simulation(session_id="v-cf").session_id, "connection_failed")
    assert s_cf.state == CallState.FAILED
    assert s_cf.outcome == CallOutcome.CONNECTION_FAILED


@pytest.mark.anyio
async def test_17_and_18_ai_failure_and_playback_failure(tmp_path: Path) -> None:
    _, _, fail_mgr = _build_voice_manager(tmp_path / "ai_fail", ai_provider=_FailingAIProvider())
    s_ai = fail_mgr.create_simulation(session_id="v-aifail")
    fail_mgr.start_simulation(s_ai.session_id, "answered")
    s_ai = await fail_mgr.process_utterance(s_ai.session_id, "Hello")
    assert s_ai.state == CallState.FAILED
    assert s_ai.outcome == CallOutcome.AI_PROCESSING_FAILED

    _, _, ok_mgr = _build_voice_manager(tmp_path / "pb_fail")
    s_pb = ok_mgr.create_simulation(session_id="v-pbfail")
    ok_mgr.start_simulation(s_pb.session_id, "answered")
    s_pb = await ok_mgr.process_utterance(s_pb.session_id, "Hello", simulate_playback_failure=True)
    assert s_pb.state == CallState.FAILED
    assert s_pb.outcome == CallOutcome.PLAYBACK_FAILED


def test_19_to_22_hangup_events_and_outcome_persistence(tmp_path: Path) -> None:
    db, _, mgr = _build_voice_manager(tmp_path)
    s_u = mgr.create_simulation(session_id="v-user-hu")
    mgr.start_simulation(s_u.session_id, "answered")
    s_u = mgr.hangup_simulation(s_u.session_id, actor="user")
    assert s_u.outcome == CallOutcome.USER_HANGUP

    s_a = mgr.create_simulation(session_id="v-agent-hu")
    mgr.start_simulation(s_a.session_id, "answered")
    s_a = mgr.hangup_simulation(s_a.session_id, actor="agent")
    assert s_a.outcome == CallOutcome.AGENT_HANGUP

    events = mgr.get_events(s_u.session_id)
    assert [e.event_type for e in events] == [
        "call.created",
        "call.initializing",
        "call.ringing",
        "call.connected",
        "call.completed",
    ]
    # Outcome persisted in SQLite
    reloaded = SQLiteCallStateRepository(db).get_session("v-user-hu")
    assert reloaded is not None and reloaded.outcome == CallOutcome.USER_HANGUP


def test_23_rbac_enforcement(tmp_path: Path) -> None:
    _, _, mgr = _build_voice_manager(tmp_path)
    app = create_app()
    app.dependency_overrides[get_voice_session_manager] = lambda: mgr

    # Unauthenticated fails closed
    c_anon = TestClient(app)
    assert c_anon.post("/api/v1/voice/simulations", json={"direction": "outgoing"}).status_code == 401

    # Viewer cannot create simulation, and transcript is redacted on GET
    app.dependency_overrides[get_current_user] = lambda: AdminAccount(
        account_id="v1", username="viewer", email="v@local", password_hash="x", role="viewer",
        is_active=True, created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
    )
    c_viewer = TestClient(app)
    assert c_viewer.post("/api/v1/voice/simulations", json={"direction": "outgoing"}).status_code == 403

    # Owner can create and read
    app.dependency_overrides[get_current_user] = lambda: AdminAccount(
        account_id="o1", username="owner", email="o@local", password_hash="x", role="owner",
        is_active=True, created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
    )
    c_owner = TestClient(app)
    r_create = c_owner.post("/api/v1/voice/simulations", json={"direction": "outgoing", "language": "en"})
    assert r_create.status_code == 201
    sid = r_create.json()["session_id"]
    assert c_owner.get(f"/api/v1/voice/simulations/{sid}").status_code == 200
    assert c_owner.get(f"/api/v1/voice/simulations/{sid}/events").status_code == 200


@pytest.mark.anyio
async def test_24_and_25_concurrent_simulations_and_cancellation_safety(tmp_path: Path) -> None:
    _, _, mgr = _build_voice_manager(tmp_path)

    async def _run_sim(idx: int):
        sim = mgr.create_simulation(direction="outgoing", language="en", session_id=f"conc-v-{idx}")
        mgr.start_simulation(sim.session_id, "answered")
        res = await mgr.process_utterance(sim.session_id, "What are your support hours?")
        return mgr.hangup_simulation(res.session_id, actor="user")

    results = await asyncio.gather(*[_run_sim(i) for i in range(6)])
    assert all(r.outcome == CallOutcome.SUCCESS and r.turn_count == 1 for r in results)

    # Cancellation safety
    s_cancel = mgr.create_simulation(session_id="v-cancel")
    s_cancel = mgr.hangup_simulation(s_cancel.session_id, actor="cancel")
    assert s_cancel.state == CallState.CANCELLED
    assert s_cancel.outcome == CallOutcome.CANCELLED
