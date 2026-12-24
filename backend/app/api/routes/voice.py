"""Local Voice Simulation API routes (Stage 7F — no live telephony or Sarvam calls)."""

from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException

from app.auth.rbac import get_current_user, require_roles
from app.repositories.auth_repository import AdminAccount
from app.core.config import get_settings
from app.monitoring import get_voice_metrics
from app.repositories import factory
from app.schemas.voice import (
    CreateVoiceSimulationRequest,
    StartVoiceSimulationRequest,
    StateTransitionSchema,
    TranscriptTurnSchema,
    VoiceEventSchema,
    VoiceEventsResponse,
    VoiceHangupRequest,
    VoiceInterruptRequest,
    VoiceSilenceRequest,
    VoiceSimulationListResponse,
    VoiceSimulationResponse,
    VoiceUtteranceRequest,
)
from app.services.conversation_service import get_conversation_service
from app.voice.engine import VoiceConversationEngine
from app.voice.events import VoiceEventLogger
from app.voice.interruption import InterruptionManager
from app.voice.lifecycle import CallLifecycleManager, InvalidStateTransitionError
from app.voice.models import VoiceSessionRecord
from app.voice.outcomes import CallOutcomeManager
from app.voice.session_manager import VoiceSessionManager, VoiceSessionNotFoundError
from app.voice.silence import SilenceDetector
from app.voice.speech_adapters import MockSpeechInputAdapter, MockSpeechOutputAdapter

router = APIRouter(prefix="/api/v1/voice", tags=["voice-simulation"])


@lru_cache
def get_voice_session_manager() -> VoiceSessionManager:
    """Construct and cache the local VoiceSessionManager."""
    settings = get_settings()
    repo = factory.call_state_repository(settings)
    lifecycle = CallLifecycleManager()
    interruption = InterruptionManager()
    event_logger = VoiceEventLogger(repository=repo, clock=lifecycle.now)
    conv_service = get_conversation_service()
    voice_engine = VoiceConversationEngine(
        conversation_engine=conv_service.engine,
        speech_input=MockSpeechInputAdapter(),
        speech_output=MockSpeechOutputAdapter(),
        lifecycle=lifecycle,
        interruption_manager=interruption,
        event_logger=event_logger,
    )
    return VoiceSessionManager(
        repository=repo,
        lifecycle=lifecycle,
        voice_engine=voice_engine,
        interruption_manager=interruption,
        silence_detector=SilenceDetector(),
        outcome_manager=CallOutcomeManager(lifecycle=lifecycle),
        event_logger=event_logger,
        metrics_tracker=get_voice_metrics(),
    )


def _to_response(session: VoiceSessionRecord, include_transcript: bool = True) -> VoiceSimulationResponse:
    return VoiceSimulationResponse(
        session_id=session.session_id,
        direction=session.direction,
        state=session.state.value,
        outcome=session.outcome.value if session.outcome else None,
        failure_category=session.failure_category,
        turn_count=session.turn_count,
        interruption_count=session.interruption_count,
        silence_count=session.silence_count,
        language=session.language,
        started_at=session.started_at,
        ended_at=session.ended_at,
        duration_ms=session.duration_ms,
        transcript=[
            TranscriptTurnSchema(
                speaker=t.speaker,
                text=t.text,
                language=t.language,
                timestamp=t.timestamp,
                interrupted=t.interrupted,
            )
            for t in session.transcript
        ] if include_transcript else [],
        state_history=[
            StateTransitionSchema(
                from_state=h.from_state.value if h.from_state else None,
                to_state=h.to_state.value,
                timestamp=h.timestamp,
                reason=h.reason,
            )
            for h in session.state_history
        ],
    )


@router.post(
    "/simulations",
    response_model=VoiceSimulationResponse,
    status_code=201,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def create_voice_simulation(
    payload: CreateVoiceSimulationRequest,
    manager: VoiceSessionManager = Depends(get_voice_session_manager),
) -> VoiceSimulationResponse:
    session = manager.create_simulation(
        direction=payload.direction,
        language=payload.language,
        session_id=payload.session_id,
    )
    return _to_response(session)


@router.post(
    "/simulations/{session_id}/start",
    response_model=VoiceSimulationResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def start_voice_simulation(
    session_id: str,
    payload: StartVoiceSimulationRequest,
    manager: VoiceSessionManager = Depends(get_voice_session_manager),
) -> VoiceSimulationResponse:
    try:
        session = manager.start_simulation(session_id, scenario=payload.scenario)
    except VoiceSessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _to_response(session)


@router.post(
    "/simulations/{session_id}/utterances",
    response_model=VoiceSimulationResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def send_voice_utterance(
    session_id: str,
    payload: VoiceUtteranceRequest,
    manager: VoiceSessionManager = Depends(get_voice_session_manager),
) -> VoiceSimulationResponse:
    try:
        session = await manager.process_utterance(
            session_id=session_id,
            text=payload.text,
            language=payload.language,
            input_mode=payload.input_mode,
            input_delay_seconds=payload.input_delay_seconds,
            playback_duration_seconds=payload.playback_duration_seconds,
            simulate_playback_failure=payload.simulate_playback_failure,
        )
    except VoiceSessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _to_response(session)


@router.post(
    "/simulations/{session_id}/interrupt",
    response_model=VoiceSimulationResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def interrupt_voice_simulation(
    session_id: str,
    payload: VoiceInterruptRequest,
    manager: VoiceSessionManager = Depends(get_voice_session_manager),
) -> VoiceSimulationResponse:
    try:
        session = await manager.interrupt_simulation(
            session_id=session_id,
            new_utterance=payload.new_utterance,
            language=payload.language,
        )
    except VoiceSessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _to_response(session)


@router.post(
    "/simulations/{session_id}/silence",
    response_model=VoiceSimulationResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def simulate_voice_silence(
    session_id: str,
    payload: VoiceSilenceRequest,
    manager: VoiceSessionManager = Depends(get_voice_session_manager),
) -> VoiceSimulationResponse:
    try:
        session = manager.simulate_silence(
            session_id=session_id,
            silence_type=payload.silence_type,
            elapsed_waiting_seconds=payload.elapsed_waiting_seconds,
        )
    except VoiceSessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _to_response(session)


@router.post(
    "/simulations/{session_id}/hangup",
    response_model=VoiceSimulationResponse,
    dependencies=[Depends(require_roles("owner", "admin"))],
)
async def hangup_voice_simulation(
    session_id: str,
    payload: VoiceHangupRequest,
    manager: VoiceSessionManager = Depends(get_voice_session_manager),
) -> VoiceSimulationResponse:
    try:
        session = manager.hangup_simulation(session_id, actor=payload.actor)
    except VoiceSessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InvalidStateTransitionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _to_response(session)


@router.get(
    "/simulations",
    response_model=VoiceSimulationListResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def list_voice_simulations(
    current_user: AdminAccount = Depends(get_current_user),
    manager: VoiceSessionManager = Depends(get_voice_session_manager),
) -> VoiceSimulationListResponse:
    include_transcript = current_user.role in {"owner", "admin"}
    sims = [_to_response(s, include_transcript=include_transcript) for s in manager.list_simulations()]
    return VoiceSimulationListResponse(simulations=sims, total=len(sims))


@router.get(
    "/simulations/{session_id}",
    response_model=VoiceSimulationResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def get_voice_simulation(
    session_id: str,
    current_user: AdminAccount = Depends(get_current_user),
    manager: VoiceSessionManager = Depends(get_voice_session_manager),
) -> VoiceSimulationResponse:
    try:
        session = manager.get_simulation(session_id)
    except VoiceSessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _to_response(session, include_transcript=current_user.role in {"owner", "admin"})


@router.get(
    "/simulations/{session_id}/events",
    response_model=VoiceEventsResponse,
    dependencies=[Depends(require_roles("owner", "admin", "viewer"))],
)
async def get_voice_simulation_events(
    session_id: str,
    manager: VoiceSessionManager = Depends(get_voice_session_manager),
) -> VoiceEventsResponse:
    try:
        events = manager.get_events(session_id)
    except VoiceSessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return VoiceEventsResponse(
        session_id=session_id,
        events=[
            VoiceEventSchema(
                event_id=e.event_id,
                session_id=e.session_id,
                event_type=e.event_type,
                timestamp=e.timestamp,
                details=e.details,
            )
            for e in events
        ],
        total=len(events),
    )
