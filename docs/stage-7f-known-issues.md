# Stage 7F: Known Issues

1. **Real Speech & Telephony Not Connected:**
   - `MockSpeechInputAdapter` and `MockSpeechOutputAdapter` simulate text/events only; real audio streaming, Sarvam STT/TTS, and Vobiz SIP/telephony remain unimplemented until credentials and staging access are provided.
2. **Real-Time Audio Barge-In:**
   - `InterruptionManager` validates async task cancellation and event/state transitions in simulation; real-time acoustic echo cancellation and VAD barge-in are out of scope for offline simulation.
3. **Live Sarvam LLM Quality:**
   - `VoiceConversationEngine` uses `MockAIProvider` locally; live `sarvam-105b-conversations` voice response quality remains blocked pending `SARVAM_API_KEY`.
