"""Voice simulation lifecycle telemetry (explicitly labeled as simulated)."""

import threading
from collections import defaultdict
from typing import Any, Dict


class VoiceMetricsTracker:
    """Tracks simulated voice session counts, state transitions, interruptions, and silence."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sessions_created = 0
        self._sessions_completed = 0
        self._sessions_failed = 0
        self._interruption_events = 0
        self._silence_events = 0
        self._transition_counts: Dict[str, int] = defaultdict(int)
        self._engine_latencies_ms: list[float] = []
        self._speech_adapter_latencies_ms: list[float] = []

    def record_created(self) -> None:
        with self._lock:
            self._sessions_created += 1

    def record_transition(self, to_state: str) -> None:
        with self._lock:
            self._transition_counts[to_state] += 1
            if to_state == "COMPLETED":
                self._sessions_completed += 1
            elif to_state == "FAILED":
                self._sessions_failed += 1

    def record_interruption(self) -> None:
        with self._lock:
            self._interruption_events += 1

    def record_silence(self) -> None:
        with self._lock:
            self._silence_events += 1

    def record_turn_latencies(self, engine_ms: float, speech_adapter_ms: float) -> None:
        with self._lock:
            self._engine_latencies_ms.append(max(0.0, engine_ms))
            self._speech_adapter_latencies_ms.append(max(0.0, speech_adapter_ms))
            if len(self._engine_latencies_ms) > 500:
                self._engine_latencies_ms.pop(0)
            if len(self._speech_adapter_latencies_ms) > 500:
                self._speech_adapter_latencies_ms.pop(0)

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            eng = self._engine_latencies_ms
            sp = self._speech_adapter_latencies_ms
            return {
                "simulated_only": True,
                "sessions_created": self._sessions_created,
                "sessions_completed": self._sessions_completed,
                "sessions_failed": self._sessions_failed,
                "interruption_events": self._interruption_events,
                "silence_events": self._silence_events,
                "transition_counts": dict(self._transition_counts),
                "avg_conversation_engine_ms": round(sum(eng) / len(eng), 2) if eng else 0.0,
                "avg_speech_adapter_sim_ms": round(sum(sp) / len(sp), 2) if sp else 0.0,
            }
