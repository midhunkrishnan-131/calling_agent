# Stage 7F: Interruption & Silence Handling

## 1. Barge-In / Interruption Simulation
- Implemented in `InterruptionManager` (`backend/app/voice/interruption.py`) using per-session `asyncio.Task` tracking and monotonic playback generation IDs.
- Calling `interrupt_simulation()` cancels active simulated playback, marks the interrupted assistant turn (`interrupted=True`), emits `speech.output.interrupted`, transitions `INTERRUPTED -> LISTENING`, preserves session context, and processes any new utterance.
- **Limitation:** This validates simulated event/task cancellation only; real-time audio VAD/barge-in requires live telephony and Sarvam streaming integration.

## 2. Silence & Timeout Policies
- Implemented in `SilenceDetector` (`backend/app/voice/silence.py`) with `SilencePolicy(max_silence_attempts=2, max_waiting_seconds=30.0)`:
  - `short_pause`: tolerated without incrementing failure count.
  - `no_initial_response` / `long_silence`: increments `silence_count` and emits retry prompt (English or Malayalam) until `max_silence_attempts` is exceeded.
  - `speech_timeout` or exceeding `max_silence_attempts` / `max_waiting_seconds`: terminates call with `CallOutcome.SILENCE_TIMEOUT`.
- Verified in `test_11_and_12_user_interruption_and_repeated_interruption` and `test_13_to_16_silence_no_answer_busy_and_connection_failed`.
