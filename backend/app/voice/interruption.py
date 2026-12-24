"""Cancellation-safe barge-in / interruption manager for simulated voice calls."""

import asyncio
from typing import Dict


class InterruptionManager:
    """Tracks and cancels active simulated playback tasks on user barge-in."""

    def __init__(self) -> None:
        self._active_tasks: Dict[str, asyncio.Task[object]] = {}
        self._playback_generations: Dict[str, int] = {}

    def next_generation(self, session_id: str) -> int:
        gen = self._playback_generations.get(session_id, 0) + 1
        self._playback_generations[session_id] = gen
        return gen

    def is_current_generation(self, session_id: str, generation: int) -> bool:
        return self._playback_generations.get(session_id, 0) == generation

    def register_playback(self, session_id: str, task: asyncio.Task[object]) -> None:
        self._active_tasks[session_id] = task

    def clear_playback(self, session_id: str) -> None:
        self._active_tasks.pop(session_id, None)

    async def interrupt(self, session_id: str) -> bool:
        """Advance generation to invalidate stale output and cancel any active playback task."""
        self.next_generation(session_id)
        task = self._active_tasks.pop(session_id, None)
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            return True
        return False
