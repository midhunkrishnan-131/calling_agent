# Stage 7F: Call Lifecycle & Outcomes

## 1. Supported Call States
`CREATED`, `INITIALIZING`, `RINGING`, `CONNECTED`, `LISTENING`, `PROCESSING`, `SPEAKING`, `INTERRUPTED`, `WAITING_FOR_USER`, `COMPLETED`, `FAILED`, `CANCELLED`.

Invalid transitions (for example, `COMPLETED -> LISTENING`) raise `InvalidStateTransitionError` (HTTP `409 Conflict` in the API), verified in `test_01_and_02_valid_and_invalid_state_transitions`.

## 2. Supported Start & Termination Scenarios
- **Directions:** `incoming` and `outgoing` (`test_03_and_04_incoming_and_outgoing_calls`).
- **Start scenarios:** `answered`, `no_answer` (`CallOutcome.NO_ANSWER`), `busy` (`CallOutcome.BUSY`), `connection_failed` (`CallState.FAILED`, `CallOutcome.CONNECTION_FAILED`).
- **Outcomes:** `SUCCESS`, `NO_ANSWER`, `BUSY`, `CONNECTION_FAILED`, `USER_HANGUP`, `AGENT_HANGUP`, `SILENCE_TIMEOUT`, `SPEECH_RECOGNITION_FAILED`, `AI_PROCESSING_FAILED`, `PLAYBACK_FAILED`, `CANCELLED`.

## 3. Structured Event Ordering
Verified in `test_19_to_22_hangup_events_and_outcome_persistence`:
`call.created` -> `call.initializing` -> `call.ringing` -> `call.connected` -> `call.completed`.
All sessions, state histories, outcomes, and events persist in SQLite (`voice_simulations`, `voice_events`).
