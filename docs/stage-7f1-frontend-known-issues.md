# Stage 7F.1: Frontend Known Issues

1. **Modal Focus Trap:** Opening `#loginBackdrop` or `#modalBackdrop` does not programmatically trap `Tab` focus inside the modal; keyboard users can tab behind the backdrop.
2. **Real-Time Audio Controls:** The Voice Simulation UI triggers local simulation endpoints (`simulated: true`) and does not stream microphone audio or play real TTS audio.
3. **Live Sarvam / Vobiz Status:** Provider pill and status reflect local configuration (`mock` / SQLite) rather than live Sarvam or Vobiz connectivity.
