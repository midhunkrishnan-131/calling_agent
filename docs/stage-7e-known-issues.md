# Stage 7E: Known Issues

1. **Live Sarvam Chat Inference Blocked (No `SARVAM_API_KEY`):**
   - `sarvam-105b-conversations` live answer quality, multilingual fluency, streaming TTFT, and adversarial jailbreak resistance remain unverified against the live API.
2. **Lexical-Hash Embedding Trade-off (`HashingEmbeddingProvider`):**
   - Default local `HashingEmbeddingProvider` is deterministic and fast (`2.02 ms`), but paraphrases with several non-matching filler words can fall below `retrieval_min_score=0.35`/`0.40` when `NeuralEmbeddingProvider` is not enabled.
3. **Contradictory Documents:**
   - When conflicting documents both match a query, the retriever returns both as grounded evidence; resolving contradictions in natural language depends on a live LLM.
4. **Malayalam Morphology & OCR:**
   - Malayalam tokenization handles exact/fuzzy Unicode tokens (`[\u0d00-\u0d7f]+`) but does not perform Malayalam morphological stemming. Image-only scanned PDFs without embedded text are not supported (no OCR).
5. **Production Supabase Discovery Pending:**
   - Live Reach Us OS Supabase schema/RLS inspection remains blocked until authorized read-only access is granted.
