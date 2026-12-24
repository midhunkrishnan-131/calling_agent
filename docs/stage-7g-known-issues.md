# Stage 7G: Known Issues

1. **Live Sarvam AI Integration Blocked (No `SARVAM_API_KEY`):** Live `sarvam-105b-conversations` LLM responses, Sarvam STT, and Sarvam TTS remain unverified against the live API.
2. **Vobiz Telephony & Real Calls Not Connected:** All voice calls in Stage 7F/7G use local simulation (`simulated: true`) without real PSTN/SIP media streams.
3. **Production Supabase Discovery Pending (Stage 6C-1):** Live Reach Us OS Supabase schema/RLS inspection requires authorized read-only credentials.
4. **Local Embedding Trade-off:** Default `HashingEmbeddingProvider` is fast and offline-safe, but lower on pure-paraphrase recall than `NeuralEmbeddingProvider` (`all-MiniLM-L6-v2`).
5. **Modal Focus Trap:** Vanilla JS modals do not programmatically trap `Tab` focus inside the dialog backdrop.
