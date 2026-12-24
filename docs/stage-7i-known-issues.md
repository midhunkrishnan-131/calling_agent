# Stage 7I: Known Issues

1. **Multi-Minute Wall-Clock Soak Tests Not Executed:** `5/15/30/60`-minute continuous wall-clock soak runs were not executed in this interactive session; only a `250`-iteration (`1.19s`) local soak run and `60`-turn test were executed.
2. **Single-Worker Architecture:** Rate limiting, metrics, error buffers, and voice playback tasks are stored in process memory; multi-worker deployment is not supported without externalized state.
3. **Live Sarvam & Vobiz Dependencies:** Live Sarvam LLM/STT/TTS (`SARVAM_API_KEY`), Vobiz telephony, and Stage 6C-1 Supabase schema discovery remain pending external credentials/access.
4. **No Durable Background Job Queue:** Voice playback tasks are ephemeral per-turn `asyncio.Task` objects and do not resume after a process crash.
