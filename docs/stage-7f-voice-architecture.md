# Stage 7F: Voice Architecture

## 1. Scope & Simulation Boundary
This stage implements **local voice-agent lifecycle simulation only**. No real Vobiz telephony calls, no real customer calls, no live Sarvam STT/TTS/Chat API requests, and no fake audio files are produced.

## 2. Modular Components (`backend/app/voice/`)
1. `VoiceSessionManager` (`session_manager.py`): High-level coordinator for simulation creation, start scenarios, utterances, barge-in, silence, hangup, and queries.
2. `CallLifecycleManager` (`lifecycle.py`): Enforces `VALID_TRANSITIONS` across all 12 `CallState` values and records timestamped `StateTransitionRecord`s.
3. `SpeechInputAdapter` / `MockSpeechInputAdapter` (`speech_adapters.py`): STT boundary supporting English, Malayalam, Manglish, empty, unclear, delayed, repeated, and recognition-error simulations.
4. `SpeechOutputAdapter` / `MockSpeechOutputAdapter` (`speech_adapters.py`): TTS boundary supporting cancellable simulated playback, interruption status, and playback-failure simulation.
5. `VoiceConversationEngine` (`engine.py`): Bridges `SpeechInputAdapter` -> existing `ConversationEngine` (RAG + grounding + prompt + context) -> `SpeechOutputAdapter`.
6. `InterruptionManager` (`interruption.py`): Cancellation-safe `asyncio.Task` tracking and generation counters to prevent stale playback after barge-in.
7. `SilenceDetector` (`silence.py`): Evaluates `SilencePolicy` for `no_initial_response`, `short_pause`, `long_silence`, and `speech_timeout`.
8. `CallStateRepository` / `SQLiteCallStateRepository` (`repository.py`): Persists `voice_simulations` and `voice_events` in SQLite.
9. `CallOutcomeManager` (`outcomes.py`): Finalizes `CallOutcome`, `failure_category`, and `duration_ms`.
10. `VoiceEventLogger` (`events.py`): Emits structured `VoiceEventRecord`s without secrets or PII.
