# Stage 7F: Performance Report

## 1. Measured Local Simulation Timings
- Dedicated Stage 7F test suite (`9` test functions / `25` scenarios including 6 concurrent `asyncio.gather` simulations and simulated barge-in): **`1.35s`**.
- Full repository `pytest` suite (`90` tests): **`19.99s`**.
- Deterministic injectable clocks (`CallLifecycleManager(clock=...)`) and zero-delay mock adapters ensure fast, reproducible CI execution without real-time sleep bottlenecks.

## 2. Limitations
- Performance measurements reflect local SQLite + `MockSpeechInputAdapter` + `MockSpeechOutputAdapter` + `MockAIProvider` only; real Sarvam STT/TTS/Chat and Vobiz telephony network latencies are **not tested**.
