# Stage 7F: Test Report

## 1. Full Suite Execution
- **Command:** `.\.venv\Scripts\python.exe -m pytest -v` (in `backend/`)
- **Result:** **`90 passed in 19.99s`** (0 failed, 0 skipped).
- **Stage 7F Suite (`backend/tests/test_stage7f_voice_simulation.py`):** **9 test functions passed in 1.35s**, covering all 25 required scenarios:
  1-2. Valid & invalid state transitions (`test_01_and_02_valid_and_invalid_state_transitions`)
  3-4. Incoming & outgoing calls (`test_03_and_04_incoming_and_outgoing_calls`)
  5-10. Multi-turn conversation, Malayalam, Manglish, user corrections, session isolation (`test_05_to_10_conversation_multilingual_corrections_and_isolation`)
  11-12. Barge-in & repeated interruption (`test_11_and_12_user_interruption_and_repeated_interruption`)
  13-16. Silence timeout, no-answer, busy, connection failure (`test_13_to_16_silence_no_answer_busy_and_connection_failed`)
  17-18. AI processing failure & speech playback failure (`test_17_and_18_ai_failure_and_playback_failure`)
  19-22. User/agent hangup, event ordering, SQLite outcome persistence (`test_19_to_22_hangup_events_and_outcome_persistence`)
  23. RBAC enforcement (`test_23_rbac_enforcement`)
  24-25. Concurrent independent simulations & cancellation safety (`test_24_and_25_concurrent_simulations_and_cancellation_safety`)

## 2. Regressions
Zero regressions across Stages 1–7E (all 81 prior tests remain passing).
