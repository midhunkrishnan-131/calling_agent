# Stage 7F: Voice Simulation API Reference

All endpoints are local simulation only (`simulated: true`), protected by HTTP-only session cookies, CSRF (`X-CSRF-Token` on mutations), and RBAC (`owner`/`admin` for mutations, `owner`/`admin`/`viewer` for reads with transcript redacted for `viewer`).

| Method | Path | Roles | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/v1/voice/simulations` | `owner`, `admin` | Create a new simulated call (`incoming`/`outgoing`, `en`/`ml`/`manglish`) |
| `POST` | `/api/v1/voice/simulations/{session_id}/start` | `owner`, `admin` | Run start scenario (`answered`, `no_answer`, `busy`, `connection_failed`) |
| `POST` | `/api/v1/voice/simulations/{session_id}/utterances` | `owner`, `admin` | Submit simulated user utterance through STT -> ConversationEngine -> TTS |
| `POST` | `/api/v1/voice/simulations/{session_id}/interrupt` | `owner`, `admin` | Simulate barge-in and optionally process a new utterance |
| `POST` | `/api/v1/voice/simulations/{session_id}/silence` | `owner`, `admin` | Simulate `no_initial_response`, `short_pause`, `long_silence`, `speech_timeout` |
| `POST` | `/api/v1/voice/simulations/{session_id}/hangup` | `owner`, `admin` | End simulation (`user`, `agent`, `cancel`) |
| `GET` | `/api/v1/voice/simulations` | `owner`, `admin`, `viewer` | List simulations (transcript omitted for `viewer`) |
| `GET` | `/api/v1/voice/simulations/{session_id}` | `owner`, `admin`, `viewer` | Get simulation state, outcome, and history (transcript omitted for `viewer`) |
| `GET` | `/api/v1/voice/simulations/{session_id}/events` | `owner`, `admin`, `viewer` | Get ordered voice simulation event timeline |
