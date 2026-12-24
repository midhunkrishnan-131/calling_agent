# Stage 7F: Admin Dashboard Voice Simulation Report

## 1. Dashboard Integration
Added **Voice Simulation** (`#page-voice`) to [frontend/index.html](file:///c:/Users/<user>/OneDrive/Desktop/diya2.0/frontend/index.html), [frontend/js/api.js](file:///c:/Users/<user>/OneDrive/Desktop/diya2.0/frontend/js/api.js), and [frontend/js/app.js](file:///c:/Users/<user>/OneDrive/Desktop/diya2.0/frontend/js/app.js):
- **Controls:** Direction (`outgoing`/`incoming`), language (`en`/`ml`/`manglish`), start scenario (`answered`, `no_answer`, `busy`, `connection_failed`), Create/Start/Hangup buttons, predefined English/Malayalam/Manglish utterance selector, custom utterance input, Simulate Silence, and Simulate Interrupt.
- **Displays:** Call state badge, outcome, turn/interruption/silence counters, conversation transcript, event timeline, and global error/success alerts.
- **Authentication & RBAC:** Uses existing `DiyaApiClient` cookie session + `X-CSRF-Token`; backend enforces `401` for anonymous and `403` for `viewer` mutations.
